"""Private investigations and durable, model-free rechecks on the single Desk edge."""
import asyncio
import json
import logging
import re
import secrets
import time

from starlette.responses import JSONResponse

from .analysis import Invalid, evaluate, recipe
from .qconn import QRefused, QUnavailable

log = logging.getLogger(__name__)


def text(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise Invalid(f"Expected text of at most {limit} characters.")
    return value.strip()


def public(item):
    return {k: v for k, v in item.items() if k not in ("owner", "query", "next")}


def summary(item):
    return {k: item.get(k) for k in ("id", "title", "watch", "updated", "changed", "paused", "state", "measure")}


class Findings:
    def __init__(self, desk, q, challenge):
        self.desk, self.q, self.challenge = desk, q, challenge
        self.pending = set()

    def directory(self, user):
        folder = self.desk.home(user) / "findings"
        folder.mkdir(mode=0o700, exist_ok=True)
        return folder

    def path(self, user, fid):
        if not isinstance(fid, str) or not re.fullmatch("[a-f0-9]{24}", fid):
            raise Invalid("Choose a finding.")
        return self.directory(user) / (fid + ".json")

    def read(self, user, fid):
        try:
            item = json.loads(self.path(user, fid).read_text())
        except FileNotFoundError:
            raise Invalid("Finding no longer available.") from None
        if item["owner"] != user:
            raise Invalid("Unknown finding.")
        return item

    def items(self, user):
        return sorted((self.read(user, p.stem) for p in self.directory(user).glob("*.json")),
                      key=lambda x: x["updated"], reverse=True)

    def write(self, item):
        item["updated"] = time.time()
        self.desk.write(self.path(item["owner"], item["id"]), item)

    async def source(self, user, d):
        # No caller-supplied query, rows, rewritten expression or principal.
        sid = text(d.get("session"), 64)
        rid = text(d.get("receipt"), 64)
        reply = await self.q.call(user, "receipt", {"id": rid}, sid)
        rc = reply.get("data") or {}
        # Development servers can issue unsigned receipts. The definition still
        # comes from QSP itself, never from the browser. Reject an invalid signature.
        source = rc.get("receipt") or {}
        if not reply.get("ok") or (source.get("sig") and not rc.get("verified")) or not source.get("query"):
            raise Invalid("Source receipt unavailable or unverified. Refresh the chart and retry.")
        return text(rc["receipt"]["query"], 64000)

    async def calculate(self, user, query, spec, d):
        reply = await self.q.json("evidence", user, {"query": query})
        if not reply.get("ok"):
            raise Invalid("QSP could not refresh this source. Check access, query and monitor row limit.")
        source = reply["data"]
        receipt = source["receipt"]
        if not receipt.get("id"):
            raise Invalid("Missing QSP receipt.")
        rows = source["full"]
        result = await asyncio.to_thread(evaluate, rows, spec, d.get("scenario"), d.get("cutoff"))
        result["receipt"] = receipt["id"]
        result["signed"] = bool(receipt.get("sig"))
        result["rows"] = len(rows)
        result["columns"] = list(rows[0])
        result["at"] = time.time()
        # Return only the normal row-capped table when mounting a refreshed chart.
        if d.get("chart") is True and not d.get("cutoff"):
            result["chart"] = {**source["head"], "receipt": {"id": receipt["id"]}, "status": "ok"}
        return result

    def record(self, item, result):
        state = result["observed"]["state"]
        objections = sorted(t["name"] for t in result["tests"] if t["changed"])
        previous = item.get("state")
        changed = previous is not None and (state != previous or objections != item.get("objections"))
        if changed or not previous or item.get("paused"):
            entry = dict(at=result["at"], state=state, previous=previous, receipt=result["receipt"],
                         objections=objections)
            item["history"] = (item["history"]+[entry])[-40:]
        if changed:
            before, after = set(item.get("objections", [])), set(objections)
            item["change"] = dict(at=result["at"], previous=previous, state=state,
                                  new=sorted(after-before), resolved=sorted(before-after))
            item["changed"] = result["at"]
        item.update(state=state, objections=objections, paused=False, checked=result["at"],
                    next=time.time()+item["watch"], last=result["receipt"])
        self.write(item)

    async def check_due(self, item):
        fid, user = item["id"], item["owner"]
        if fid in self.pending or not item["watch"] or item["paused"] or item["next"] > time.time():
            return
        self.pending.add(fid)
        try:
            try:
                result = await self.calculate(user, item["query"], item["recipe"], {})
            except (ValueError, KeyError, TypeError, OverflowError, QRefused, QUnavailable, TimeoutError):
                result = None
            # Re-read after awaiting. A stop, delete or note edit may have occurred.
            latest = self.read(user, fid)
            if not latest["watch"] or latest["next"] != item["next"]:
                return
            if result:
                self.record(latest, result)
            else:
                latest.update(paused=True, changed=time.time())
                self.write(latest)
        finally:
            self.pending.discard(fid)

    async def poll(self):
        while True:
            for path in self.desk.root.glob("*/findings/*.json"):
                try:
                    item = json.loads(path.read_text())
                    if path == self.path(item["owner"], item["id"]):
                        await self.check_due(item)
                except (OSError, ValueError, KeyError, TypeError):
                    log.warning("Skipped inaccessible or invalid finding")
                except Exception:
                    log.exception("Finding recheck failed")
            await asyncio.sleep(20)

    async def handle(self, user, d):
        op, fid = d.get("action"), d.get("id")
        if op == "list":
            return {"items": [summary(x) for x in self.items(user)]}
        item = self.read(user, fid) if fid else None
        if op == "details" and item:
            return public(item)
        if op == "ack" and item:
            if d.get("changed") == item.get("changed") and not item.get("paused"):
                item.pop("changed", None)
                self.write(item)
            return public(item)
        if op == "delete" and item:
            self.path(user, fid).unlink()
            return {"deleted": fid}
        if op == "watch" and item:
            minutes = d.get("minutes")
            if type(minutes) is not int or (minutes != 0 and not 5 <= minutes <= 1440):
                raise Invalid("Choose 5 to 1440 minutes or zero to stop.")
            if minutes and not item["watch"] and sum(bool(x["watch"]) for x in self.items(user)) >= 12:
                raise Invalid("Stop a watch first. Twelve are available.")
            item.update(watch=minutes*60, next=time.time()+minutes*60, paused=False)
            self.write(item)
            return public(item)
        if op == "note" and item:
            kind = d.get("kind")
            body = text(d.get("body"), 2000)
            if not body or kind not in ("assumption", "hypothesis", "decision", "question", "evidence"):
                raise Invalid("Choose a note type and enter text.")
            item["notes"] = (item["notes"]+[dict(kind=kind, body=body, at=time.time())])[-60:]
            self.write(item)
            return public(item)
        if op not in ("run", "save", "counter"):
            raise Invalid("Choose a valid action and finding.")
        spec = recipe(d.get("recipe", item["recipe"] if item else {}))
        query = item["query"] if item else await self.source(user, d)
        if op != "run" and (d.get("scenario") is not None or d.get("cutoff")):
            raise Invalid("Return to observed data before saving or requesting a new analysis.")
        result = await self.calculate(user, query, spec, d)
        if op == "counter":
            context = dict(query=query, recipe=result["recipe"], comparison=result["observed"])
            answer = await asyncio.wait_for(self.challenge(user, context), timeout=180)
            if not answer.get("receipts") or not answer.get("answer"):
                raise Invalid("The analyst returned no new evidence. No conclusion was recorded.")
            result["counter"] = {k: answer.get(k) for k in ("answer", "receipts", "check", "session")}
            if item and result["recipe"] == item["recipe"]:
                item = self.read(user, fid)
                item["reviews"] = (item["reviews"] + [dict(at=time.time(), receipts=answer["receipts"][:12],
                                                           session=answer.get("session"))])[-12:]
                self.write(item)
        if op == "save":
            if len(self.items(user)) >= 80:
                raise Invalid("Remove a finding first. Eighty are available.")
            title = text(d.get("title", ""), 100) or spec["metric"]
            measure = text(d.get("measure", ""), 80) or spec["metric"]
            item = dict(id=secrets.token_hex(12), owner=user, title=title, measure=measure, recipe=result["recipe"],
                        query=query, original=result["receipt"], history=[], notes=[], reviews=[], watch=0)
            self.record(item, result)
        elif item:
            item = self.read(user, fid)
            if op == "run" and not d.get("cutoff") and "scenario" not in d and result["recipe"] == item["recipe"]:
                self.record(item, result)
        if item:
            result["finding"] = public(item)
        return result

    async def endpoint(self, request):
        """investigations, as the signed-in user, by action: run a comparison on a receipted result (its
        query taken from qsp's receipt, never the browser, and rerun as the user), with a scenario or a
        replay cutoff; save a finding; details, list, note, watch (5 to 1,440 minutes, 0 stops), ack and
        delete; counter, an independent read-only analyst review that must cite fresh receipts"""
        try:
            raw = await request.body()
            if len(raw) > 32000 or request.headers.get("content-type", "").split(";")[0] != "application/json":
                raise Invalid("Send a small JSON request.")
            d = json.loads(raw)
            if not isinstance(d, dict):
                raise Invalid("Expected an object.")
            data = await self.handle(request.scope["agq.user"], d)
            return JSONResponse(data, headers={"Cache-Control": "no-store"})
        except Invalid as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        except (ValueError, TypeError, OverflowError, KeyError, RecursionError):
            return JSONResponse({"error": "Invalid finding definition or source data."}, status_code=400)
        except (QUnavailable, QRefused, TimeoutError, OSError):
            return JSONResponse({"error": "Could not refresh the finding. Check the connection and permissions."}, status_code=503)

