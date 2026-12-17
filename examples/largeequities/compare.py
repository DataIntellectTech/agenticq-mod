"""the models side by side, from an agents.sh run: python3 compare.py RUNDIR

Per model: how many questions it answered, how many were refused at qsp, how many answers had receipts
(a query qsp ran as the person), how many of the figures in the answers trace to those receipts
(agenticq's check), and the time, tokens and cost. Then each question, model by model: its first line.
Correctness against the true answers is the scorers' job (qsp-mod's examples/agents/eval/agenticq/)."""

import json
import sys
from pathlib import Path


def load(d: Path) -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text()) for f in sorted(d.glob("*.json"))}


def main(run: str) -> None:
    root = Path(run).expanduser()
    models = {d.name: load(d) for d in sorted(root.iterdir()) if d.is_dir()}
    if not models:
        sys.exit(f"compare.py: no runs in {root}")
    head = f"{'model':<16}{'answered':>9}{'refused':>9}{'receipts':>10}{'traced':>10}{'seconds':>9}{'tokens in':>11}{'out':>9}{'cost':>9}"
    print(head)
    print("-" * len(head))
    for m, rs in models.items():
        n = len(rs)
        ok = sum(1 for r in rs.values() if r.get("exit") == 0 and (r.get("answer") or "").strip())
        ref = sum(1 for r in rs.values() if r.get("refused"))
        rec = sum(1 for r in rs.values() if r.get("receipts"))
        nums = sum((r.get("check") or {}).get("numbers") or 0 for r in rs.values())
        tr = sum(((r.get("check") or {}).get("matched") or 0) + ((r.get("check") or {}).get("derived") or 0) for r in rs.values())
        secs = sum(r.get("seconds") or 0 for r in rs.values())
        tin = sum((r.get("usage") or {}).get("prompt_tokens") or 0 for r in rs.values())
        tout = sum((r.get("usage") or {}).get("completion_tokens") or 0 for r in rs.values())
        cost = sum(r.get("cost") or 0 for r in rs.values())
        traced = f"{tr}/{nums}" if nums else "-"
        dollars = f"${cost:.3f}" if cost else "?"
        print(f"{m:<16}{f'{ok}/{n}':>9}{ref:>9}{f'{rec}/{n}':>10}{traced:>10}{secs / max(n, 1):>8.1f}s{tin:>11,}{tout:>9,}{dollars:>9}")
    print("\n'traced': figures in the answers that agenticq's check traced to a receipt. 'seconds': per question.\n"
          "'?': the provider reported no cost and agenticq's eval has no list price for the model (eval.py RATES)")
    ids = sorted({i for rs in models.values() for i in rs}, key=lambda i: (len(i), i))
    for i in ids:
        q = next(rs[i] for rs in models.values() if i in rs)
        print(f"\n{i}  {q.get('question', '')}")
        for m, rs in models.items():
            r = rs.get(i) or {}
            a = (r.get("answer") or r.get("stderr") or "(none)").strip().splitlines()[0][:150]
            print(f"  {m:<14} {a}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
