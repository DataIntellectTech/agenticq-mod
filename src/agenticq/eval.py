"""agenticq eval: questions asked of the agent, as the browser chat asks them, recorded for scoring.

  agenticq eval --url http://localhost:8098 --mode single --input questions.json --outdir runs/x [ids ...]
  agenticq eval --url http://localhost:8098 --mode convo  --input conversations.json --outdir runs/x

Each question goes to POST /api/agent as its persona - the edge must take the user from a header:
its [auth] header (or --auth-header), X-Eval-User by default - with no report, so the analyst's
answer is what is graded. The agent is the server's own, so the eval cannot drift from the chat.
Run the edge with a high [models] rpm: a rate-limited turn fails, and is recorded as failed.

Single: one file per question, <id>.json, {id, persona, question, answer, model, queries, query,
tools, refused, receipts, check, turns, usage, cost, seconds, exit, stderr, calls, gate (dry runs,
refusals at the gate, qsp's fixes applied, too big, runs), review (the reviewer's verdict) and roles
(model calls by role)}. Convo: one file
per conversation, {id, persona, turns: [{turn, question, reply, ...}]}. These are what qsp-mod's
examples/agents/eval/agenticq/ scorers read.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

from . import models as modelsfile

# per million tokens: input, cached input, output - the models file's "price", for a cost when the
# provider reports none (main() reads the edge's models file, if --models names it)
PRICES = modelsfile.read(modelsfile.SHIPPED)["models"]


def cost(model: str, u: dict) -> float:
    """what the calls were billed, when every call reported it; else the list price on the token counts"""
    if u.get("calls") and u.get("billedcalls") == u.get("calls"):
        return u.get("billed", 0.0)
    p = (PRICES.get(model) or {}).get("price") or (0, 0, 0)
    i, c, o = (float(x) for x in p)
    return ((u.get("prompt_tokens", 0) - u.get("cached_tokens", 0)) * i + u.get("cached_tokens", 0) * c
            + u.get("completion_tokens", 0) * o) / 1e6


class Runner:
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.spent = 0.0
        self.http = httpx.Client(base_url=a.url.rstrip("/"), timeout=a.timeout)

    def turn(self, persona: str, question: str, session: str | None) -> dict:
        t0 = time.monotonic()
        try:
            r = self.http.post("/api/agent", headers={self.a.header: persona},
                               json={"question": question, "model": self.a.model, "report": False, "session": session,
                                     "client": "eval"}).json()
        except httpx.HTTPError as e:
            r = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        if not r.get("ok"):
            return {"answer": "", "session": session, "model": self.a.model, "queries": [], "query": None, "tools": [],
                    "refused": 0, "receipts": 0, "check": None, "turns": 0, "usage": {}, "cost": 0.0,
                    "seconds": round(time.monotonic() - t0, 1), "exit": 1, "stderr": str(r.get("error")), "calls": []}
        d = r["data"]
        c = cost(self.a.model, d.get("usage") or {})
        self.spent += c
        chk = d.get("check")
        return {"answer": d.get("answer", ""), "session": d.get("session"), "model": d.get("model"), "queries": d.get("queries"),
                "query": d.get("query"), "tools": d.get("tools"), "refused": d.get("refused"),
                "receipts": len(d.get("receipts") or []), "check": chk.get("summary") if isinstance(chk, dict) else None,
                "turns": d.get("turns"), "usage": d.get("usage"), "cost": round(c, 6), "seconds": d.get("seconds"),
                "exit": 0, "stderr": "", "calls": d.get("calls"), "gate": d.get("gate"),
                "review": (d.get("review") or {}).get("verdict"), "roles": d.get("roles")}

    @staticmethod
    def line(name: str, r: dict) -> None:
        ck = r.get("check") or {}
        tr = f"  traced {(ck.get('matched') or 0) + (ck.get('derived') or 0)}/{ck['numbers']}" if ck.get("numbers") else ""
        err = f"  ERR {r['stderr'][:80]}" if r.get("stderr") else ""
        print(f"{name:<16} {len(r.get('tools') or []):>2} tools {r.get('turns') or 0:>2} model  {r.get('refused') or 0} ref{tr}"
              f"  ${r.get('cost', 0):.3f}  {r.get('seconds') or 0:.1f}s{err}", flush=True)

    def single(self, q: dict, out: Path) -> None:
        r = self.turn(q["persona"], q["question"], None)
        r.pop("session", None)
        (out / f"{q['id']}.json").write_text(json.dumps({"id": q["id"], "persona": q["persona"], "question": q["question"], **r}, indent=1))
        self.line(q["id"], r)

    def convo(self, cv: dict, out: Path) -> None:
        session, turns = None, []
        for t in cv["turns"]:
            r = self.turn(cv["persona"], t["question"], session)
            session = r.pop("session", None) or session
            answer = r.pop("answer")
            turns.append({"turn": t["turn"], "question": t["question"], "reply": answer, **r})
            self.line(f"{cv['id']} t{t['turn']}", r)
        (out / f"{cv['id']}.json").write_text(json.dumps({"id": cv["id"], "persona": cv["persona"], "turns": turns}, indent=1))


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="agenticq eval", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ids", nargs="*", help="only these questions or conversations")
    p.add_argument("--url", default="http://localhost:8098", help="the edge")
    p.add_argument("--header", default="X-Eval-User", help="the header the edge takes the user from")
    p.add_argument("--mode", choices=("single", "convo"), required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--model", default="", help="the model to ask (default: the models file's chat model)")
    p.add_argument("--models", default="", help="the edge's models file, for the default model and list prices (default: agenticq's own)")
    p.add_argument("--budget", type=float, default=float("inf"), help="stop asking once the answers so far cost more, in dollars")
    p.add_argument("--timeout", type=float, default=900.0, help="seconds one turn may take")
    p.add_argument("--skip-existing", action="store_true")
    a = p.parse_args(argv)
    reg = modelsfile.load(a.models)
    if a.models:
        PRICES.update(reg.models)
    a.model = a.model or reg.use.get("chat", "")
    items = [x for x in json.loads(Path(a.input).read_text()) if not a.ids or x["id"] in a.ids]
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    run = Runner(a)
    t0 = time.monotonic()
    for x in items:
        if a.skip_existing and (out / f"{x['id']}.json").exists():
            continue
        if run.spent > a.budget:
            print(f"stopped: ${run.spent:.2f} spent, over the --budget of ${a.budget}")
            break
        (run.convo if a.mode == "convo" else run.single)(x, out)
    print(f"wall {time.monotonic() - t0:.0f}s")
    sys.exit(0)


if __name__ == "__main__":
    main()
