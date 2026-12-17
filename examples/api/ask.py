#!/usr/bin/env python3
"""Ask agenticq's agent a question from a program, and watch it work: Python's standard library only.

  python3 examples/api/ask.py "What was NVDA's VWAP on 2026.10.08?" --user quant1
  python3 examples/api/ask.py "and AAPL's?" --user quant1 --session <the id it printed>

The password is AGENTICQ_PASSWORD (basic auth against the edge's users file), or give an OIDC
bearer token in AGENTICQ_TOKEN. Each step of the agent streams as it happens (server-sent events
from POST /api/agent); the last is the answer, its receipts and the check of its numbers.
"""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request


def events(resp):
    """(event, data) for each server-sent event in a response"""
    ev, data = "", []
    for raw in resp:
        line = raw.decode("utf-8").rstrip("\n")
        if line.startswith("event: "):
            ev = line[7:]
        elif line.startswith("data: "):
            data.append(line[6:])
        elif not line and ev:
            yield ev, json.loads("\n".join(data))
            ev, data = "", []


def short(x, n=100):
    s = x if isinstance(x, str) else json.dumps(x)
    return s if len(s) <= n else s[: n - 1] + "…"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("question")
    p.add_argument("--url", default=os.environ.get("AGENTICQ_URL", "http://localhost:8080"))
    p.add_argument("--user", default=os.environ.get("AGENTICQ_USER", ""))
    p.add_argument("--session", help="continue this conversation")
    p.add_argument("--model", default="", help="a model the edge offers (default: its first)")
    p.add_argument("--report", action="store_true", help="also design a report from the receipted results")
    a = p.parse_args()

    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if os.environ.get("AGENTICQ_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["AGENTICQ_TOKEN"]
    elif a.user:
        cred = f"{a.user}:{os.environ.get('AGENTICQ_PASSWORD', '')}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(cred).decode()
    body = {"question": a.question, "session": a.session, "model": a.model, "report": a.report, "client": "ask.py"}
    req = urllib.request.Request(a.url.rstrip("/") + "/api/agent", json.dumps(body).encode(), headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=900)
    except urllib.error.HTTPError as e:
        sys.exit(f"agenticq: HTTP {e.code}: {e.read().decode()[:300]}")

    for ev, d in events(resp):
        if ev == "session":
            print(f"session {d}")
        elif ev == "status":
            print(f"  … {d}")
        elif ev == "tool_call":
            print(f"  → {d['name']} {short(d['args'])}")
        elif ev == "tool_result":
            r = d["data"]
            if not d["ok"]:
                print(f"  ✗ {d['name']}: {short(r)}")
            elif isinstance(r, dict) and r.get("status") not in (None, "ok"):
                print(f"  ✗ {d['name']} refused ({r.get('code')}): {short(r.get('reason', ''))}"
                      + (f" - a fix is offered" if r.get("fixes") else ""))
            elif isinstance(r, dict) and "rows" in r:
                rid = (r.get("receipt") or {}).get("id", "")
                print(f"  ✓ {d['name']}: {r['rows']} rows, receipt {rid}")
            else:
                print(f"  ✓ {d['name']}")
        elif ev == "done":
            if not d["ok"]:
                sys.exit(f"agenticq: {d['error']}")
            r = d["data"]
            print("\n" + (r["answer"] or "(no answer)"))
            ck = (r.get("check") or {}).get("summary") or {}
            if ck.get("numbers"):
                print(f"\n{ck['matched'] + ck['derived']}/{ck['numbers']} numbers traced to the receipts "
                      f"{', '.join(r['receipts'])}")
            print(f"\n{r['turns']} model calls, {r['seconds']} s · continue with --session {r['session']}")


if __name__ == "__main__":
    main()
