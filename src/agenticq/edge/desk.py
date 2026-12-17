"""Private dashboard definitions, boards handed to a colleague, and bounded briefing jobs."""
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import tempfile
import time

from starlette.responses import JSONResponse

from .analysis import recipe

RUNNING, RUNNING_EACH = 128, 8      # jobs running at once: in all, and for one user
SHARED_EACH = 50                    # boards waiting in one person's Shared with you, the newest
KEEP, KEEP_EACH = 2000, 50          # finished results kept to be read: in all, and for one user


def board_layout(data, count):
    """Logical grid tied to the serialized reading order. Older boards have no layout."""
    if "layout" not in data:
        return {}
    plan = data["layout"]
    if not isinstance(plan, dict):
        raise ValueError
    cols, lead, sizes = plan.get("columns"), plan.get("lead", -1), plan.get("sizes")
    if (type(cols) is not int or not 1 <= cols <= 4 or type(lead) is not int
            or (lead != -1 and not (count == 3 and cols == 2 and 0 <= lead < count))
            or not isinstance(sizes, list) or len(sizes) != count
            or any(size not in ("compact", "standard", "large", "wide") for size in sizes)):
        raise ValueError
    return {"layout": {"columns": cols, "lead": lead, "sizes": sizes, "grouped": plan.get("grouped") is True}}


def board_item(item):
    if not isinstance(item, dict) or not isinstance(item.get("spec"), dict):
        raise ValueError
    spec = item["spec"]
    if spec.get("kind") == "text":
        title, text = spec.get("title", ""), spec.get("text")
        if (not isinstance(text, str) or not text.strip() or len(text) > 4000
                or not isinstance(title, str) or len(title) > 160):
            raise ValueError
        return {"spec": {"kind": "text", "title": title, "text": text}}
    if not isinstance(item.get("query"), str):
        raise ValueError
    if "finding" in item:
        return {**item, "finding": recipe(item["finding"])}
    return item


class Desk:
    def __init__(self, run, root=None, known=None):
        self.run = run
        self.known = known          # async (login) -> whether it is a login of the policy: a board goes only to one
        self.root = Path(root or os.getenv("AGENTICQ_DESK_DIR") or Path.home() / ".agenticq" / "boards")
        self.jobs = {}

    async def close(self):
        tasks = [job["task"] for job in self.jobs.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for job in self.jobs.values():
            if job.get("manifest"):
                job["manifest"].unlink(missing_ok=True)

    async def endpoint(self, request):
        """the call's desk, as the signed-in user, by action: saved boards (save, load, list, delete),
        boards handed to a colleague (share; shared, open_shared, dismiss_shared), and analyses run apart
        (background; schedule every_minutes; inbox; cancel_schedule)"""
        try:
            body = await request.body()
            if len(body) > 128000 or request.headers.get("content-type") != "application/json":
                raise ValueError("Expected a small JSON request")
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError("Expected an object")
            if data.get("action") == "share" and self.known:
                to = str(data.get("to") or "").strip()
                if not to or len(to) > 96 or not await self.known(to):
                    return JSONResponse({"error": f"There is no login {to[:96]!r} to send it to"}, status_code=400)
            result = self.handle(request.scope["agq.user"], data)
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except (TypeError, ValueError, KeyError, OSError):
            return JSONResponse({"error": "Check the name, the request or the available slots"}, status_code=400)

    def handle(self, user, data):
        op = data["action"]
        name = str(data.get("name") or "").strip()
        if len(name) > 96:
            raise ValueError
        if op in ("share", "shared", "open_shared", "dismiss_shared"):
            return self.sharing(user, op, name, data)
        if op in ("save", "load", "list", "delete"):
            directory = self.home(user)
            path = directory / (hashlib.sha256(name.encode()).hexdigest() + ".json")
            if op == "list":
                return {"names": [json.loads(f.read_text())["name"] for f in directory.glob("*.json")]}
            if not name:
                raise ValueError
            if op == "load":
                return json.loads(path.read_text())
            if op == "delete":
                path.unlink()
                return {"deleted": name}
            if not path.exists() and len(list(directory.glob("*.json"))) >= 50:
                raise ValueError
            board = data["board"]
            if not isinstance(board, list) or not 1 <= len(board) <= 8:
                raise ValueError
            self.write(path, {"owner": user, "name": name, "board": [board_item(item) for item in board],
                              "linked": bool(data.get("linked")), **board_layout(data, len(board))})
            return {"saved": name}

        self.prune()
        if op == "inbox":
            return {"jobs": [{"name": n, "running": not j["task"].done(), "question": j.get("question", ""),
                              "every_minutes": j.get("every", 0) / 60, **j["latest"]}
                             for (u, n), j in self.jobs.items() if u == user]}
        key = (user, name)
        if op == "cancel_schedule":
            stopped = self.jobs.pop(key)
            stopped["task"].cancel()
            if stopped.get("manifest"):
                stopped["manifest"].unlink(missing_ok=True)
            return {"removed": name}
        if op not in ("background", "schedule") or not name or not str(data.get("question") or "").strip():
            raise ValueError
        # only running jobs hold a slot: a finished one is just its result, kept to be read for a day -
        # and a name whose job has finished may be used again, replacing that result
        running = [k for k, j in self.jobs.items() if not j["task"].done()]
        if key in running or len(running) >= RUNNING or sum(u == user for u, _ in running) >= RUNNING_EACH:
            raise ValueError
        delay = float(data["every_minutes"]) * 60 if op == "schedule" else 0
        if op == "schedule" and not (math.isfinite(delay) and 300 <= delay <= 86400):
            raise ValueError
        question = str(data["question"])[:4000]
        job = {"latest": {}, "expires": time.time() + 86400, "question": question, "every": delay, "started": time.time()}
        if delay:
            folder = self.home(user) / "schedules"
            folder.mkdir(mode=0o700, exist_ok=True)
            for path in folder.glob("*.json"):
                if path.stat().st_mtime < time.time()-86400:
                    path.unlink(missing_ok=True)
            job["manifest"] = folder / (hashlib.sha256(name.encode()).hexdigest()+".json")
            job["name"] = name
        job["task"] = asyncio.create_task(self.worker(user, question, delay, job))
        self.jobs.pop(key, None)
        self.jobs[key] = job
        self.prune()
        return {"started": name, "interval_seconds": delay, "lifetime_hours": 24}

    def prune(self):
        """finished jobs go after a day, and beyond the newest KEEP_EACH a user and KEEP in all"""
        now = time.time()
        done = [(k, j) for k, j in self.jobs.items() if j["task"].done()]
        for key, job in done:
            if job["expires"] < now:
                del self.jobs[key]
        done = sorted(((k, j) for k, j in done if k in self.jobs),
                      key=lambda kj: kj[1]["latest"].get("at") or kj[1].get("started", 0), reverse=True)
        mine: dict[str, int] = {}
        for i, (key, _) in enumerate(done):
            mine[key[0]] = mine.get(key[0], 0) + 1
            if mine[key[0]] > KEEP_EACH or i >= KEEP:
                del self.jobs[key]

    async def worker(self, user, question, delay, job):
        while True:
            try:
                result = await asyncio.wait_for(self.run(user, question), timeout=300)
                if job.get("manifest"):
                    self.write(job["manifest"], dict(owner=user, name=job["name"], expires=job["expires"],
                                                     queries=result.get("queries", [])))
                job["latest"] = {"answer": result["answer"][:4000], "at": time.time(),
                                 "receipts": result.get("receipts", [])[:20]}
            except Exception:
                job["latest"] = {"error": "Briefing failed", "at": time.time()}
                return
            if not delay or time.time() + delay > job["expires"]:
                return
            await asyncio.sleep(delay)

    def home(self, user):
        directory = self.root / hashlib.sha256(user.encode()).hexdigest()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        return directory

    def sharing(self, user, op, name, data):
        """A board handed to a colleague: its definitions - queries, chart specs, questions, the note -
        never its data. Opened, every query runs again as them, under their own policy, with their own
        receipts; the rows the sender saw are kept to say when theirs differ. It waits in their Shared
        with you, the newest SHARED_EACH; monitors are not passed on."""
        if op == "share":
            to = str(data.get("to") or "").strip()
            if not to or len(to) > 96 or to == user:
                raise ValueError
            if "board" in data:
                saved = data
                board, linked, title = data["board"], bool(data.get("linked")), name or "Board"
            else:   # one of the sender's saved boards, by its name
                saved = json.loads((self.home(user) / (hashlib.sha256(name.encode()).hexdigest() + ".json")).read_text())
                board, linked, title = saved["board"], bool(saved.get("linked")), saved["name"]
            if not isinstance(board, list) or not 1 <= len(board) <= 8:
                raise ValueError
            views = []
            for item in board:
                item = board_item(item)
                if item["spec"].get("kind") == "text":
                    views.append(item)
                    continue
                v = {"query": item["query"], "spec": item["spec"], "question": str(item.get("question") or "")[:2000]}
                if "finding" in item:
                    # A portable calculation, never the sender's verdict or observed counts.
                    v["finding"] = item["finding"]
                    v["spec"] = {k: val for k, val in item["spec"].items()
                                 if k not in ("title", "caption", "layers", "highlight", "result")}
                    v.pop("question")
                elif isinstance(item.get("rows"), int) and item["rows"] >= 0:
                    v["rows"] = item["rows"]
                views.append(v)
            entry = {"id": secrets.token_hex(8), "from": user, "name": title[:96], "note": str(data.get("note") or "")[:1000],
                     "at": time.time(), "opened": False, "board": views, "linked": linked, **board_layout(saved, len(views))}
            inbox = self.home(to) / "shared"
            inbox.mkdir(mode=0o700, exist_ok=True)
            self.write(inbox / (entry["id"] + ".json"), entry)
            for old in sorted(inbox.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)[SHARED_EACH:]:
                old.unlink(missing_ok=True)
            return {"shared": entry["name"], "to": to, "views": len(views)}
        inbox = self.home(user) / "shared"
        if op == "shared":
            items = [json.loads(f.read_text()) for f in inbox.glob("*.json")] if inbox.exists() else []
            items.sort(key=lambda e: e["at"], reverse=True)
            return {"boards": [{k: e[k] for k in ("id", "from", "name", "note", "at", "opened")} | {"views": len(e["board"])}
                               for e in items]}
        bid = str(data.get("id") or "")
        if not re.fullmatch(r"[0-9a-f]{16}", bid):
            raise ValueError
        path = inbox / (bid + ".json")
        if op == "dismiss_shared":
            path.unlink()
            return {"dismissed": bid}
        entry = json.loads(path.read_text())
        if not entry["opened"]:
            entry["opened"] = True
            self.write(path, entry)
        return entry

    @staticmethod
    def write(path, value):
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
            json.dump(value, f)
        os.replace(f.name, path)


def monitor_args(raw):
    """Flat allowlist before q interns JSON keys. Owner is always the authenticated user."""
    import uuid
    if not isinstance(raw, dict):
        raise ValueError("Expected monitor arguments")
    op = raw.get("action")
    if op not in ("list", "start", "pause", "resume", "modify", "cancel", "acknowledge"):
        raise ValueError("Unknown monitor action")
    a = {"action": op}
    if op not in ("list", "start"):
        mid = raw.get("id")
        a["id"] = "all" if mid == "all" else str(uuid.UUID(str(mid)))
    if op not in ("start", "modify"):
        return a
    if op == "start":
        query = raw.get("query")
        if not isinstance(query, str) or not 0 < len(query.strip()) <= 32000:
            raise ValueError("Need a single qSQL query")
        a["query"] = query
    for field, default in (("name", "Monitor"), ("group", ""), ("column", ""), ("axis", ""), ("row", "")):
        if op == "modify" and field not in raw:
            continue
        value = raw.get(field, default)
        if not isinstance(value, str) or len(value) > 200:
            raise ValueError("Invalid " + field)
        a[field] = value
    for field, default in (("every", 10), ("cooldown", 20)):
        if op == "modify" and field not in raw:
            continue
        value = raw.get(field, default)
        if type(value) is not int or not (1 if field == "every" else 0) <= value <= 3600:
            raise ValueError("Invalid " + field + " in seconds")
        a[field] = value
    for field in ("latest", "leader", "stream"):
        if field in raw or op == "start":
            a[field] = raw.get(field) is True
    if op == "start" or "column" in raw:
        if not a.get("column"):
            raise ValueError("Choose a numeric column")
        a["second"] = str(raw.get("second") or "")[:200]
        for field in ("above", "below", "move_pct", "and_above", "and_below", "z_score"):
            if raw.get(field) is None:
                continue
            n = float(raw[field])
            if not math.isfinite(n) or (field in ("move_pct", "z_score") and n <= 0):
                raise ValueError("Invalid " + field)
            a[field] = n
    return a
