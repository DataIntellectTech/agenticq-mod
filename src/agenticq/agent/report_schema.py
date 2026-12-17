"""Report v2: the presenter's page, checked against what the turn actually has.

A page is a title, a subtitle and sections of rows; a row is a 12-column grid of blocks (lead,
kpis, text, chart, table, callout, method). validate() lists what is wrong with a page - a block
type that doesn't exist, a receipt or column that isn't in the results, a chart of a text column, a
figure that isn't a claim - so the presenter can be told and try again. normalise() fills the
defaults the page relies on. fallback() builds a plain page from the answer and the results when
the presenter can't. text_of() is what the reader is told, for check.

Figures in a page's words are claims, written [[id]]: the page shows the claim's text, and every
claim is a value copied from a result, checked when the analyst made it.
"""

from __future__ import annotations

import re
from typing import Any

BLOCKS = {"lead", "kpis", "text", "chart", "table", "callout", "method"}

# The chart kinds, one template each: when to use it, the fields that name a result's columns, the
# options it takes, and the rows it needs. The presenter's prompt is written from these (prompt()),
# and validate() checks a chart against them, so the two can't drift apart. A field is
#   ("col", required)        any column: a category, a date or time
#   ("num", required)        a numeric column
#   ("num[]", (least, most)) a list of numeric columns
COMMON = {"title": "the takeaway, as a sentence", "caption": "what is plotted, units, dates, how to read it",
          "unit": "e.g. bps", "format": "int|num|pct|fraction|bps|money",
          "highlight": ["the categories or series the point is about"],
          "marks": [{"at": "max|min|last|first|point", "x": "for point", "label": "e.g. worst"}],
          "refLines": [{"y": 0, "label": "zero, a threshold, an average the answer states"}]}
CHARTS: dict[str, dict] = {
    "bar": {"use": "a measure across a handful of categories (up to ~12), several measures side by side",
            "fields": {"x": ("col", True), "y": ("num[]", (1, 5)), "series": ("col", False)},
            "options": {"stacked": "true to stack the y columns or the series", "sort": "desc|asc|none", "limit": 15}},
    "hbar": {"use": "a ranking, longest first - many categories or long names",
             "fields": {"x": ("col", True), "y": ("num[]", (1, 3)), "series": ("col", False)},
             "options": {"sort": "desc|asc|none", "limit": 15}},
    "line": {"use": "a series over time; up to 6 y columns, or one y split by series (long format)",
             "fields": {"x": ("col", True), "y": ("num[]", (1, 6)), "series": ("col", False)},
             "options": {"step": "true for a level that jumps (a position, a book level, a limit)"}},
    "area": {"use": "a level or a cumulative total over time; stacked, a whole made of parts over time",
             "fields": {"x": ("col", True), "y": ("num[]", (1, 6)), "series": ("col", False)},
             "options": {"stacked": "true to stack the series"}},
    "combo": {"use": "a level and a rate on one time or category axis: y[0] as bars, y[1] as a line on a second axis",
              "fields": {"x": ("col", True), "y": ("num[]", (2, 2))}, "options": {}},
    "scatter": {"use": "two measures against each other, one point a row; size makes it a bubble chart",
                "fields": {"x": ("num", True), "y": ("num[]", (1, 1)), "size": ("num", False), "label": ("col", False)},
                "options": {}},
    "heatmap": {"use": "a measure on a grid of two categories (hour x venue, algo x difficulty)",
                "fields": {"x": ("col", True), "series": ("col", True), "y": ("num[]", (1, 1))}, "options": {}},
    "donut": {"use": "a mix that adds to a whole, at most 8 parts",
              "fields": {"x": ("col", True), "y": ("num[]", (1, 1))}, "options": {}},
    "candlestick": {"use": "price bars over time: open, high, low and close, with volume if the result has it",
                    "fields": {"x": ("col", True), "open": ("num", True), "high": ("num", True), "low": ("num", True),
                               "close": ("num", True), "volume": ("num", False)}, "options": {}},
    "histogram": {"use": "the distribution of one measure: the result's rows are the observations (10 or more), binned on the page",
                  "fields": {"y": ("num[]", (1, 1))}, "options": {"bins": "5 to 60, default about 20"}, "rows": 10},
    "boxplot": {"use": "distributions side by side: the spread of a measure per category (x), from the rows as observations",
                "fields": {"y": ("num[]", (1, 1)), "x": ("col", False)}, "options": {}, "rows": 5},
    "waterfall": {"use": "how parts add up to a total, in order: a cost broken into its causes, a P&L bridge",
                  "fields": {"x": ("col", True), "y": ("num[]", (1, 1))},
                  "options": {"total": "a label to end with a total bar, e.g. \"Total\""}},
    "dumbbell": {"use": "two values per category - before and after, bid and ask, one period against another",
                 "fields": {"x": ("col", True), "y": ("num[]", (2, 2))}, "options": {"sort": "desc|asc|none"}},
    "radar": {"use": "a profile across 3 to 8 measures, one polygon a row (at most 6 rows: algos, venues, desks)",
              "fields": {"x": ("col", True), "y": ("num[]", (3, 8))}, "options": {}},
    "treemap": {"use": "the composition of a total across many parts, optionally grouped by a parent category",
                "fields": {"x": ("col", True), "y": ("num[]", (1, 1)), "series": ("col", False)}, "options": {}},
    "funnel": {"use": "stages in order, each a part of the one before: orders, routed, filled",
               "fields": {"x": ("col", True), "y": ("num[]", (1, 1))}, "options": {}},
}
KINDS = set(CHARTS)
WHAT = {"col": "<column>", "num": "<numeric column>"}


def chart_template(kind: str) -> dict:
    """a chart block of kind as the presenter writes it: its fields, its own options, then the common ones"""
    k = CHARTS[kind]
    b: dict[str, Any] = {"type": "chart", "span": 8, "kind": kind, "receiptId": "<receipt id>"}
    for f, (t, req) in k["fields"].items():
        if t == "num[]":
            b[f] = ["<numeric column>"] * req[0] if req[0] == req[1] else [f"<{req[0]} to {req[1]} numeric columns>"]
        else:
            b[f] = WHAT[t] + ("" if req else " (optional)")
    return {**b, **k["options"], "title": COMMON["title"], "caption": COMMON["caption"]}


def charts_prompt() -> str:
    """the chart kinds, for the presenter's prompt: each with its use and its template"""
    import json
    out = []
    for kind, k in CHARTS.items():
        out.append(f"- **{kind}**: {k['use']}.\n  `{json.dumps(chart_template(kind))}`")
    out.append("\nEvery chart may also take: `" + json.dumps({k: v for k, v in COMMON.items() if k not in ('title', 'caption')}) + "`")
    return "\n".join(out)
FORMATS = {"int", "num", "pct", "fraction", "bps", "money"}
TONES = {"accent", "ok", "bad", "warn", "muted", "info"}
CLAIM = re.compile(r"\[\[\s*([A-Za-z0-9_.\-]+)\s*\]\]")
NUMERIC = set("hijef")              # q's number types
TEMPORAL = set("pmdznuvt")          # q's dates and times: an x axis, not a measure
# a figure typed into the page's words rather than written as a claim: a number with a decimal
# point, a thousands separator or a percent, or one of 100 or more - not a date, not part of a name
LOOSE = re.compile(r"(?<![\w.\-/:])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\d{3,})(%?)(?![\w.\-/:])")


def substitute(text: str, claims: dict[str, dict], missing: str = "") -> str:
    """text with each [[id]] as its claim's text"""
    return CLAIM.sub(lambda m: str(claims.get(m.group(1), {}).get("text", missing or m.group(0))), text or "")


def refs(text: str) -> list[str]:
    return CLAIM.findall(text or "")


def blocks(spec: dict) -> list[dict]:
    out = []
    for s in spec.get("sections") or []:
        for r in (s or {}).get("rows") or []:
            out += [b for b in (r or {}).get("blocks") or [] if isinstance(b, dict)]
    return out


def ylist(y: Any) -> list[str]:
    return [str(v) for v in y] if isinstance(y, list) else ([str(y)] if y else [])


def coltypes(r: dict) -> dict[str, str]:
    cols, types = r.get("columns") or [], r.get("types") if isinstance(r.get("types"), str) else ""
    return {c: (types[i] if i < len(types) else " ") for i, c in enumerate(cols)}


def numeric(r: dict, col: str) -> bool:
    t = coltypes(r).get(col, " ")
    if t.lower() in NUMERIC:
        return True
    if t.strip():
        return False
    rows = r.get("result") or []
    vals = [x.get(col) for x in rows[:20] if isinstance(x, dict) and x.get(col) is not None]
    return bool(vals) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals)


def loose_numbers(text: str, allowed: set[str]) -> list[str]:
    plain = CLAIM.sub(" ", text or "")
    plain = re.sub(r"\d{4}[.\-]\d{2}[.\-]\d{2}", " ", plain)          # dates
    return [m.group(0) for m in LOOSE.finditer(plain) if m.group(1).replace(",", "") not in allowed]


def validate(spec: Any, results: dict[str, dict], claims: dict[str, dict], allowed_numbers: set[str] | None = None) -> list[str]:
    """what is wrong with spec, as sentences the presenter can act on; empty when it can be drawn"""
    if not isinstance(spec, dict):
        return ["the page must be a JSON object with title, subtitle and sections"]
    errs: list[str] = []
    allowed = allowed_numbers or set()
    if not isinstance(spec.get("sections"), list) or not spec["sections"]:
        return ["sections must be a non-empty list"]
    for si, s in enumerate(spec["sections"]):
        if not isinstance(s, dict) or not isinstance(s.get("rows"), list) or not s["rows"]:
            errs.append(f"section {si + 1} needs rows: a list of {{\"blocks\": [...]}}")
            continue
        for ri, r in enumerate(s["rows"]):
            bs = (r or {}).get("blocks") if isinstance(r, dict) else None
            if not isinstance(bs, list) or not bs:
                errs.append(f"section {si + 1} row {ri + 1} needs blocks")
                continue
            span = 0
            for b in bs:
                if not isinstance(b, dict):
                    errs.append(f"section {si + 1} row {ri + 1}: a block must be an object")
                    continue
                sp = b.get("span", 12)
                span += sp if isinstance(sp, int) and 1 <= sp <= 12 else 12
                errs += [f"section {si + 1} row {ri + 1}: {e}" for e in block_errors(b, results, claims, allowed)]
            if span > 12:
                errs.append(f"section {si + 1} row {ri + 1}: the blocks' spans add up to {span}, more than 12 - split the row")
    for w in ("title", "subtitle"):
        if w in spec and not isinstance(spec[w], str):
            errs.append(f"{w} must be text")
    if isinstance(spec.get("title"), str):
        errs += [f"title: {e}" for e in words_errors(spec["title"], claims, allowed)]
    return errs


def words_errors(text: Any, claims: dict[str, dict], allowed: set[str]) -> list[str]:
    if not isinstance(text, str):
        return ["text must be a string"]
    errs = [f"[[{c}]] is not a claim - " + ("write the figure itself, as the answer writes it" if not claims else "use only the claims given")
            for c in refs(text) if c not in claims]
    loose = loose_numbers(text, allowed)
    if loose:
        errs.append(f"figures the answer doesn't state ({', '.join(loose[:4])}): write only figures the answer states, exactly as "
                    "it writes them, or leave them out" if not claims else
                    f"figures typed as text ({', '.join(loose[:4])}): write each as its [[claim id]], or leave it out")
    return errs


def block_errors(b: dict, results: dict[str, dict], claims: dict[str, dict], allowed: set[str]) -> list[str]:
    e = content_errors(b, results, claims, allowed)
    if b.get("type") in ("table", "chart") and not str(b.get("title") or "").strip():
        e.append(f"every {b['type']} needs a title: what it shows, as a takeaway")
    return e


def content_errors(b: dict, results: dict[str, dict], claims: dict[str, dict], allowed: set[str]) -> list[str]:
    t = b.get("type")
    if t not in BLOCKS:
        return [f"unknown block type {t!r}: use one of {', '.join(sorted(BLOCKS))}"]
    if t == "lead":
        return words_errors(b.get("text"), claims, allowed)
    if t == "text":
        return words_errors(b.get("md"), claims, allowed)
    if t == "method":
        return [] if isinstance(b.get("md"), str) else ["method needs md"]
    if t == "callout":
        e = words_errors(f"{b.get('title', '')} {b.get('text', '')}", claims, allowed)
        if b.get("tone") and b["tone"] not in TONES:
            e.append(f"callout tone {b['tone']!r}: use info, ok, warn or bad")
        return e
    if t == "kpis":
        items = b.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 6:
            return ["kpis needs 1 to 6 items"]
        e = []
        for it in items:
            if not isinstance(it, dict) or not it.get("label"):
                e.append("each kpi needs a label")
                continue
            c = it.get("claim")
            if c is not None and c not in claims:
                e.append(f"kpi {it.get('label')!r}: there is no claim {c!r} - leave out \"claim\" and write the figure in "
                         "\"value\", exactly as the answer writes it" if not claims else f"kpi {it.get('label')!r}: claim {c!r} does not exist")
            if c is None and loose_numbers(str(it.get("value", "")), allowed):
                e.append(f"kpi {it.get('label')!r}: {it.get('value')!r} is not a figure the answer states - write a figure "
                         "exactly as the answer writes it, or leave this KPI out" if not claims else
                         f"kpi {it.get('label')!r}: a figure must be a claim (\"claim\": id)")
            if c is None and not it.get("value"):
                e.append(f"kpi {it.get('label')!r} needs a claim or a value")
            e += [f"kpi {it.get('label')!r} sub: {x}" for x in words_errors(str(it.get("sub", "")), claims, allowed)]
            sp = it.get("spark")
            if sp is not None:
                e += [f"kpi {it.get('label')!r} spark: {x}" for x in data_errors(sp, results, need_rows=2, x=sp.get("x") if isinstance(sp, dict) else None, ys=ylist((sp or {}).get("y")) if isinstance(sp, dict) else [])]
        return e
    if t == "table":
        e = data_errors(b, results, need_rows=1)
        if e:
            return e
        r = results[b["receiptId"]]
        cols = r.get("columns") or []
        if b.get("columns") is not None:
            if not isinstance(b["columns"], list):
                e.append("table columns must be a list")
            else:
                e += [f"table column {c!r} is not in the result (it has {', '.join(cols)})" for c in b["columns"] if c not in cols]
        for c, f in (b.get("formats") or {}).items():
            if c not in cols:
                e.append(f"table format for {c!r}: no such column")
            if f not in FORMATS:
                e.append(f"table format {f!r}: use one of {', '.join(sorted(FORMATS))}")
        for c in b.get("bars") or []:
            if c not in cols or not numeric(r, c):
                e.append(f"table bars {c!r}: must be a numeric column of the result")
        return e
    # chart: checked against its kind's template
    kind = b.get("kind")
    if kind not in KINDS:
        return [f"chart kind {kind!r}: use one of {', '.join(CHARTS)}"]
    k = CHARTS[kind]
    rid = b.get("receiptId")
    if rid not in results:
        return [f"receiptId {rid!r} is not one of the results ({', '.join(results) or 'none'})"]
    r = results[rid]
    cols = r.get("columns") or []
    n = len(r.get("result") or [])
    least = k.get("rows", 2)
    e = []
    if n < least:
        e.append(f"a {kind} needs at least {least} rows and result {rid} has {n}: choose another kind, a table, or state it in words")
    for f, (t, req) in k["fields"].items():
        v = b.get(f)
        if t == "num[]":
            ys = ylist(v)
            lo, hi = req
            if not lo <= len(ys) <= hi:
                e.append(f"a {kind} needs {lo if lo == hi else f'{lo} to {hi}'} {f} column(s), not {len(ys)}")
            for y in ys:
                if y not in cols:
                    e.append(f"{f} {y!r} is not a column of {rid} (it has {', '.join(cols)})")
                elif not numeric(r, y):
                    e.append(f"{f} {y!r} is not numeric: chart a number, put text in a table")
        elif v is None or v == "":
            if req:
                e.append(f"a {kind} needs {f}: {WHAT[t]} of the result")
        elif v not in cols:
            e.append(f"{f} {v!r} is not a column of {rid} (it has {', '.join(cols)})")
        elif t == "num" and not numeric(r, v):
            e.append(f"a {kind}'s {f} must be numeric: {v!r} is not")
    if b.get("format") and b["format"] not in FORMATS:
        e.append(f"chart format {b['format']!r}: use one of {', '.join(sorted(FORMATS))}")
    for w in ("title", "caption"):
        if w in b:
            e += [f"chart {w}: {x}" for x in words_errors(b.get(w), claims, allowed)]
    return e


def data_errors(b: dict, results: dict[str, dict], need_rows: int, x: Any = None, ys: list[str] | None = None) -> list[str]:
    rid = b.get("receiptId")
    if rid not in results:
        return [f"receiptId {rid!r} is not one of the results ({', '.join(results) or 'none'})"]
    r = results[rid]
    cols = r.get("columns") or []
    n = len(r.get("result") or [])
    e = []
    if n < need_rows:
        e.append(f"result {rid} has {n} row(s): too few to draw - state it as a claim instead")
    if x is not None and x not in cols:
        e.append(f"x {x!r} is not a column of {rid} (it has {', '.join(cols)})")
    for y in ys or []:
        if y not in cols:
            e.append(f"y {y!r} is not a column of {rid} (it has {', '.join(cols)})")
    if ys is not None and not ys and b.get("type") != "table":
        e.append("y needs at least one numeric column")
    return e


def coerce(spec: Any) -> Any:
    """spec with the slips a model makes that have one meaning put right: a chart written with its
    kind as the block's type ({"type": "donut"} for {"type": "chart", "kind": "donut"}), and a row
    whose spans add up to more than 12, split into rows that fit"""
    if not isinstance(spec, dict) or not isinstance(spec.get("sections"), list):
        return spec

    def fix(b: Any) -> Any:
        return {**b, "type": "chart", "kind": b["type"]} if isinstance(b, dict) and b.get("type") in KINDS else b

    def span(b: Any) -> int:
        sp = b.get("span") if isinstance(b, dict) else None
        return sp if isinstance(sp, int) and 1 <= sp <= 12 else 12

    def fit(rows: list) -> list:
        out = []
        for r in rows:
            if not isinstance(r, dict) or not isinstance(r.get("blocks"), list):
                out.append(r)
                continue
            line: list = []
            for b in [fix(b) for b in r["blocks"]]:
                if line and sum(map(span, line)) + span(b) > 12:
                    out.append({**r, "blocks": line})
                    line = []
                line.append(b)
            out.append({**r, "blocks": line})
        return out
    return {**spec, "sections": [{**s, "rows": fit(s.get("rows") or [])} if isinstance(s, dict) else s for s in spec["sections"]]}


def salvage(spec: Any, results: dict[str, dict], claims: dict[str, dict], allowed: set[str]) -> dict | None:
    """spec without what is wrong with it: each block (each KPI) that fails its check left out, a
    title that does, and rows and sections left empty - or None when nothing sound is left"""
    if not isinstance(spec, dict) or not isinstance(spec.get("sections"), list):
        return None
    sections = []
    for s in spec["sections"]:
        rows = []
        for r in (s or {}).get("rows") or [] if isinstance(s, dict) else []:
            keep = []
            for b in (r or {}).get("blocks") or [] if isinstance(r, dict) else []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "kpis" and isinstance(b.get("items"), list):
                    items = [i for i in b["items"] if not block_errors({**b, "items": [i]}, results, claims, allowed)]
                    b = {**b, "items": items[:6]} if items else None
                if b and not block_errors(b, results, claims, allowed):
                    keep.append(b)
            if keep:
                if sum(b.get("span", 12) if isinstance(b.get("span"), int) else 12 for b in keep) > 12:
                    keep = [{**b, "span": max(1, 12 // len(keep))} for b in keep]
                rows.append({"blocks": keep})
        if rows:
            sections.append({**s, "rows": rows})
    if not sections:
        return None
    title = spec.get("title") if isinstance(spec.get("title"), str) and not words_errors(spec["title"], claims, allowed) else ""
    return {**spec, "title": title, "subtitle": spec.get("subtitle") if isinstance(spec.get("subtitle"), str) else "", "sections": sections}


def normalise(spec: dict) -> dict:
    """the page with its defaults: version, spans, y as a list, the strings the page shows"""
    out = {"version": 2, "title": str(spec.get("title") or ""), "subtitle": str(spec.get("subtitle") or ""), "sections": []}
    for s in spec.get("sections") or []:
        rows = []
        for r in s.get("rows") or []:
            bs = []
            for b in r.get("blocks") or []:
                b = dict(b)
                sp = b.get("span")
                b["span"] = sp if isinstance(sp, int) and 1 <= sp <= 12 else 12
                if b.get("type") == "chart" and "y" in CHARTS.get(b.get("kind"), {}).get("fields", {}):
                    b["y"] = ylist(b.get("y"))
                bs.append(b)
            if bs:
                rows.append({"blocks": bs})
        if rows:
            out["sections"].append({"heading": str(s.get("heading") or ""), "rows": rows})
    return out


def text_of(spec: dict, claims: dict[str, dict]) -> str:
    """the page's words and figures, claims written out: what check traces to the receipts"""
    if spec.get("version") == 3:
        from . import report_doc
        return report_doc.text_of(spec)
    if spec.get("version") != 2:
        return text_of_v1(spec)
    out = [substitute(spec.get("title", ""), claims), substitute(spec.get("subtitle", ""), claims)]
    for b in blocks(spec):
        t = b.get("type")
        if t == "lead":
            out.append(substitute(b.get("text", ""), claims))
        elif t == "kpis":
            for i in b.get("items") or []:
                v = claims.get(i.get("claim"), {}).get("text", i.get("value", ""))
                out.append(f"{i.get('label', '')} {v} {substitute(str(i.get('sub', '')), claims)}")
        elif t in ("text", "method"):
            out.append(substitute(b.get("md", ""), claims))
        elif t == "callout":
            out.append(substitute(f"{b.get('title', '')} {b.get('text', '')}", claims))
    return "\n".join(x for x in out if x.strip())


def text_of_v1(spec: dict) -> str:
    """the report's words and figures, for check: what the reader is told, besides the receipts' own rows"""
    out = []
    for b in spec.get("blocks") or []:
        t = b.get("type")
        if t == "lead":
            out.append(str(b.get("text", "")))
        elif t == "kpis":
            out += [" ".join(str(i.get(k, "")) for k in ("label", "value", "sub")) for i in b.get("items") or []]
        elif t in ("text", "method"):
            out.append(str(b.get("md", "")))
        elif t == "callout":
            out.append(f"{b.get('title', '')} {b.get('text', '')}")
    return "\n".join(out)


# ---------------------------------------------------------------- coverage: the answer, all of it on the page
#
# The page may say nothing the answer doesn't (validate: every figure in its words is one the answer
# states), and it must leave out nothing the answer says: each of the answer's figures is in the
# page's words, or is a value a chart or table on the page draws from its result. Figures that are
# only labels - dates, times, the question's own numbers, single digits, code and receipt ids - are
# not counted.

FIGURE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w])")
NOT_FIGURES = [re.compile(p, re.S | re.I) for p in (
    r"```.*?```", r"`[^`\n]*`",                                            # code
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",   # receipt ids
    r"\b0D\d{2}:\d{2}[:\d.]*",                                             # q timespans
    r"\b\d{4}[.\-]\d{2}[.\-]\d{2}(?:[DT ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?\b",   # dates
    r"\b\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?\b")]                            # times
SCALES = (1, 100, 0.01, 1e-3, 1e-6, 1e-9, 1e3, 1e6, 1e9)


def figures(text: str) -> list[str]:
    """the figures in text, as written (commas dropped), leaving out what is only a label"""
    t = text or ""
    for p in NOT_FIGURES:
        t = p.sub(" ", t)
    out = []
    for m in FIGURE.finditer(t):
        f = m.group(0).replace(",", "")
        if "." not in f and abs(int(f)) < 10:
            continue
        out.append(f)
    return out


def same(f: str, v: Any) -> bool:
    """value v, at some scale (a percent, thousands, nanoseconds), is figure f as written"""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    d = len(f.split(".")[1]) if "." in f else 0
    x = float(f)
    for s in SCALES:
        try:
            if round(float(v) * s, d) == x:
                return True
        except (OverflowError, ValueError):
            pass
    return False


def page_words(spec: dict) -> str:
    """everything the page writes: its words, and its charts' and tables' titles and captions"""
    out = [text_of(spec, {})]
    for b in blocks(spec):
        if b.get("type") in ("chart", "table"):
            out.append(f"{b.get('title', '')} {b.get('caption', '')}")
    return "\n".join(out)


def drawn(spec: dict, results: dict[str, dict]) -> list[Any]:
    """the values the page's charts and tables draw: each block's columns of its result"""
    vals: list[Any] = []
    for b in blocks(spec):
        r = results.get(b.get("receiptId")) if b.get("type") in ("chart", "table") else None
        if not r:
            continue
        if b["type"] == "table":
            cs = b.get("columns") or (r.get("columns") or [])[:10]
        else:
            cs = [c for f, (t, _) in CHARTS.get(b.get("kind"), {"fields": {}})["fields"].items()
                  for c in (ylist(b.get(f)) if t == "num[]" else [b.get(f)]) if c]
        for row in r.get("result") or []:
            if isinstance(row, dict):
                vals += [row.get(c) for c in cs]
    return vals


def missing(spec: dict, answer: str, question: str, results: dict[str, dict]) -> list[str]:
    """the answer's figures the page doesn't show, in the answer's order"""
    asked = set(figures(question))
    words = set(figures(page_words(spec)))
    words_f = {float(w) for w in words}
    vals = None
    out: list[str] = []
    for f in figures(answer):
        if f in asked or f in out or f in words or float(f) in words_f:
            continue
        if vals is None:
            vals = [v for v in drawn(spec, results) if isinstance(v, (int, float))]
        if not any(same(f, v) for v in vals):
            out.append(f)
    return out


def complete(spec: dict, answer: str, gaps: list[str]) -> dict:
    """spec with the answer's paragraphs that hold the figures it left out, as they are in the answer"""
    paras = [p for p in re.split(r"\n\s*\n", re.sub(r"```.*?```", "", answer or "", flags=re.S)) if p.strip()]
    keep = [p for p in paras if any(f in figures(p) for f in gaps)]
    if not keep:
        return spec
    out = dict(spec)
    out["sections"] = [*spec.get("sections", []),
                       {"heading": "More from the answer", "rows": [{"blocks": [{"type": "text", "span": 12, "md": "\n\n".join(keep)}]}]}]
    return out


def fallback(question: str, answer_md: str, claims: dict[str, dict], caveats: list[str], issues: list[dict],
             results: dict[str, dict], purposes: dict[str, str]) -> dict:
    """a plain page from the answer and the results, when the presenter can't make one"""
    paras = [p for p in re.split(r"\n\s*\n", answer_md or "") if p.strip()]
    rows: list[dict] = [{"blocks": [{"type": "lead", "span": 12, "text": paras[0] if paras else question}]}]
    short = lambda x: (x.split(". ")[0][:80].rstrip(".") if x else "")
    items = [{"label": str(c.get("what") or c.get("column") or k)[:40], "claim": k, "tone": "accent"} for k, c in list(claims.items())[:4]]
    if items:
        rows.append({"blocks": [{"type": "kpis", "span": 12, "items": items}]})
    if len(paras) > 1:
        rows.append({"blocks": [{"type": "text", "span": 12, "md": "\n\n".join(paras[1:])}]})
    for rid, r in results.items():
        data = r.get("result") or []
        cols = r.get("columns") or []
        if len(data) < 2 or not cols:
            continue
        nums = [c for c in cols if numeric(r, c)]
        cats = [c for c in cols if c not in nums]
        title = short(purposes.get(rid, ""))
        if nums and cats and len(data) <= 60:
            t = coltypes(r).get(cats[0], " ").lower()
            kind = "line" if t in TEMPORAL else "hbar"
            rows.append({"blocks": [{"type": "chart", "span": 12, "kind": kind, "receiptId": rid, "x": cats[0],
                                     "y": nums[:3 if kind == "line" else 1], "title": title or "The result", "caption": ""}]})
        rows.append({"blocks": [{"type": "table", "span": 12, "receiptId": rid, "title": title or "The result",
                                 "columns": cols[:10], "limit": 25}]})
    if caveats:
        rows.append({"blocks": [{"type": "callout", "span": 12, "tone": "warn", "title": "Caveats" if len(caveats) > 1 else "Caveat",
                                 "text": " ".join(caveats)}]})
    for i in issues or []:
        rows.append({"blocks": [{"type": "callout", "span": 12, "tone": "bad" if i.get("severity") == "high" else "warn",
                                 "title": "Reviewer's note", "text": f"{i.get('problem', '')} {i.get('instruction', '')}".strip()}]})
    return normalise({"title": "", "subtitle": "", "sections": [{"heading": "", "rows": rows}]})
