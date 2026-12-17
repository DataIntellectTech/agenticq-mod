"""What a result looks like, for a role that can't be sent every row: per column, its count, nulls,
range, mean and distinct values. Computed here, from the rows the result came back with - a model
told "min 2.29, max 2.93 over 5 rows" reasons about the data without guessing from a sample.
"""

from __future__ import annotations

from typing import Any

NUMERIC = set("hijefbxnpt")     # q's type chars that are numbers (and temporals, kept as given)


def is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def column(values: list) -> dict:
    vals = [v for v in values if v is not None and v != ""]
    out: dict[str, Any] = {"n": len(values), "nulls": len(values) - len(vals)}
    nums = [v for v in vals if is_number(v) and v == v]      # NaN != NaN
    if vals and len(nums) == len(vals):
        out["min"], out["max"] = min(nums), max(nums)
        out["mean"] = round(sum(nums) / len(nums), 6)
        out["sum"] = round(sum(nums), 6)
        return out
    distinct: dict[str, int] = {}
    for v in vals:
        k = str(v)
        distinct[k] = distinct.get(k, 0) + 1
    out["distinct"] = len(distinct)
    top = sorted(distinct.items(), key=lambda x: -x[1])[:8]
    out["top"] = [k for k, _ in top]
    if vals:
        s = sorted(map(str, vals))
        out["first"], out["last"] = s[0], s[-1]
    return out


def of(result: dict) -> dict:
    """{columns: {name: stats}, rows (the full count), shown (rows we have), truncated}"""
    rows = result.get("result") or []
    cols = result.get("columns") or (list(rows[0].keys()) if rows and isinstance(rows[0], dict) else [])
    stats = {c: column([r.get(c) if isinstance(r, dict) else None for r in rows]) for c in cols}
    return {"columns": stats, "rows": result.get("rows") or len(rows), "shown": len(rows),
            "truncated": bool(result.get("truncated")) or (result.get("rows") or 0) > len(rows)}


def sample(result: dict, small: int = 40, head: int = 15) -> list:
    """every row of a small result, the first rows of a large one"""
    rows = result.get("result") or []
    return rows if len(rows) <= small else rows[:head]
