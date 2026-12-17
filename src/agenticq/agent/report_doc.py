"""Report v3: the presenter's document - an article, not a grid.

The presenter, the report's designer, writes the report as one sequence: the analyst's own answer,
block by block and word for word, with figures placed where the words discuss them, a few words of
its own, and notes. The page lays it out as an article: a readable column, each figure floated
beside the paragraphs about it (or set wide), numbered, and referenced from the text.

The API, as the presenter writes it:

  {"headline": "the finding, in at most 12 words",
   "dek": "the scope, in one line",
   "stats": [{"label": "...", "value": "2.90 bps", "note": "...", "tone": "bad"}],     0 to 4
   "body": [{"answer": 1},                          the analyst's answer block 1, as written
            {"answer": [2, 3], "see": "f1"},        blocks 2 and 3, pointing at figure f1
            {"figure": {"id": "f1", "place": "right", "kind": "hbar", "receiptId": "...", ...}},
            {"heading": "By venue"},
            {"text": "markdown of the presenter's own, which may cite [[fig:f1]]"},
            {"note": {"tone": "warn", "title": "...", "text": "..."}}],
   "method": [6]}                                   answer blocks for "How this was worked out"

A figure is a chart, one of report_schema.CHARTS by its kind, or {"kind": "table", ...}; place is
right or left (floated, the paragraphs after it wrap around it), wide (the full width, between
paragraphs) or column. Answer blocks are placed by number, so their words reach the page exactly as
the analyst wrote them and the check traced them. The presenter's own words - headline, dek, stats,
text, notes, figure titles and captions - may state only figures the answer states.

validate() lists what can't be drawn, for the presenter to put right; complete() puts back, in its
place, every answer block the page left out whose figures it doesn't show another way; salvage()
leaves out what is still wrong; fallback() lays out the answer and its results with no presenter.
normalise() writes the page as the browser draws it: answer blocks resolved to their words, figures
numbered in reading order, every place set.
"""

from __future__ import annotations

import re
from typing import Any

from . import report_schema as RS

VERSION = 3
PLACES = {"right", "left", "wide", "column"}
AS = {"lead", "note"}                 # how an answer block may be set: the opening, or a caveat apart
ITEMS = ("answer", "text", "heading", "figure", "note")
FIGREF = re.compile(r"\[\[\s*fig:([A-Za-z0-9_\-]+)\s*\]\]")
MAX_FIGURES = 8
MAX_STATS = 4
WIDE_KINDS = {"line", "area", "candlestick", "heatmap", "combo"}


# ---------------------------------------------------------------- the answer, as numbered blocks

def answer_blocks(md: str) -> list[dict]:
    """the analyst's answer as blocks, numbered from 1: paragraphs, lists, tables, headings and code,
    each as written. A fence keeps its blank lines; a heading is a block of its own"""
    out: list[dict] = []
    cur: list[str] = []
    fence = False

    def flush() -> None:
        if cur and any(x.strip() for x in cur):
            text = "\n".join(cur).strip("\n")
            first = text.lstrip()
            kind = ("code" if first.startswith("```") else "heading" if first.startswith("#") else
                    "table" if first.startswith("|") else
                    "list" if re.match(r"([-*+]|\d+[.)])\s", first) else "quote" if first.startswith(">") else "p")
            out.append({"n": len(out) + 1, "kind": kind, "md": text})
        cur.clear()

    for line in (md or "").replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if fence:
            cur.append(line)
            if s.startswith("```"):
                fence = False
                flush()
            continue
        if s.startswith("```"):
            flush()
            cur.append(line)
            fence = True
            continue
        if not s:
            flush()
            continue
        if s.startswith("#"):
            flush()
            cur.append(line)
            flush()
            continue
        cur.append(line)
    flush()
    return out


def numbers_of(v: Any) -> list[int]:
    """an answer reference as block numbers: 3, "3", [2, 3]"""
    xs = v if isinstance(v, list) else [v]
    out = []
    for x in xs:
        if isinstance(x, bool):
            continue
        if isinstance(x, int):
            out.append(x)
        elif isinstance(x, str) and x.strip().isdigit():
            out.append(int(x.strip()))
    return out


# ---------------------------------------------------------------- the figures, for the presenter's prompt

def figure_template(kind: str) -> dict:
    """a figure of chart kind as the presenter writes it: its id and place, then its template"""
    b = {k: v for k, v in RS.chart_template(kind).items() if k not in ("type", "span")}
    return {"id": "f1", "place": "right|left|wide|column", **b}


def charts_prompt() -> str:
    """the chart kinds, for the presenter's prompt: each with its use and its template"""
    import json
    out = [f"- **{kind}**: {k['use']}.\n  `{json.dumps(figure_template(kind))}`" for kind, k in RS.CHARTS.items()]
    out.append("\nEvery chart may also take: `" + json.dumps({k: v for k, v in RS.COMMON.items() if k not in ("title", "caption")}) + "`")
    return "\n".join(out)


# ---------------------------------------------------------------- slips with one meaning

def coerce(doc: Any) -> Any:
    """doc with the slips a model makes that have one meaning put right: a body item written as a
    bare string (text) or number (an answer block), an answer written as "3", a figure with its kind
    as its type, a figure without an id, y as one column, stats as a single object"""
    if not isinstance(doc, dict):
        return doc
    out = dict(doc)
    if isinstance(out.get("stats"), dict):
        out["stats"] = [out["stats"]]
    body = []
    n = 0
    for it in out.get("body") if isinstance(out.get("body"), list) else []:
        if isinstance(it, str):
            it = {"text": it}
        elif isinstance(it, int) and not isinstance(it, bool):
            it = {"answer": it}
        if not isinstance(it, dict):
            body.append(it)
            continue
        it = dict(it)
        if "answer" in it and not isinstance(it["answer"], (int, list)):
            ns = numbers_of(it["answer"])
            if ns:
                it["answer"] = ns[0] if len(ns) == 1 else ns
        f = it.get("figure")
        if isinstance(f, dict):
            f = dict(f)
            if f.get("type") in RS.KINDS or f.get("type") == "table":
                f.setdefault("kind", f["type"])
            f.pop("type", None)
            n += 1
            if not f.get("id"):
                f["id"] = f"f{n}"
            f["id"] = str(f["id"])
            if "y" in f and not isinstance(f["y"], list) and f.get("kind") in RS.CHARTS:
                f["y"] = RS.ylist(f["y"])
            it["figure"] = f
        body.append(it)
    out["body"] = body
    if "method" in out and not isinstance(out["method"], list):
        out["method"] = numbers_of(out["method"])
    return out


# ---------------------------------------------------------------- checks

def as_block(f: dict) -> dict:
    """a figure as report_schema checks and draws a block: a table, or a chart of its kind"""
    b = {k: v for k, v in f.items() if k not in ("id", "place", "kind")}
    return {**b, "type": "table"} if f.get("kind") == "table" else {**b, "type": "chart", "kind": f.get("kind")}


def figures_of(doc: dict) -> list[dict]:
    return [it["figure"] for it in doc.get("body") or [] if isinstance(it, dict) and isinstance(it.get("figure"), dict)]


def placed(doc: dict) -> list[int]:
    """the answer blocks the page places, body then method, in that order"""
    out: list[int] = []
    for it in doc.get("body") or []:
        if isinstance(it, dict) and "answer" in it:
            out += numbers_of(it["answer"])
    return out + numbers_of(doc.get("method") or [])


def figure_errors(f: dict, results: dict[str, dict], allowed: set[str]) -> list[str]:
    e = []
    if f.get("kind") != "table" and f.get("kind") not in RS.KINDS:
        return [f"figure {f.get('id')!r}: kind {f.get('kind')!r} - use one of {', '.join(RS.CHARTS)}, or table"]
    if f.get("place") is not None and f["place"] not in PLACES:
        e.append(f"figure {f.get('id')!r}: place {f['place']!r} - use right, left, wide or column")
    e += [f"figure {f.get('id')!r}: {x}" for x in RS.block_errors(as_block(f), results, {}, allowed)]
    return e


def item_errors(it: Any, i: int, ids: set[str], nblocks: int, results: dict[str, dict], allowed: set[str]) -> list[str]:
    at = f"body item {i + 1}"
    if not isinstance(it, dict):
        return [f"{at}: an item is an object with one of {', '.join(ITEMS)}"]
    keys = [k for k in ITEMS if k in it]
    if len(keys) != 1:
        return [f"{at}: give exactly one of {', '.join(ITEMS)} (it has {', '.join(keys) or 'none'})"]
    k = keys[0]
    if k == "answer":
        ns = numbers_of(it["answer"])
        e = [] if ns else [f"{at}: answer is a block number, or a list of them"]
        e += [f"{at}: there is no answer block {n} (they are 1 to {nblocks})" for n in ns if not 1 <= n <= nblocks]
        if it.get("see") is not None and str(it["see"]) not in ids:
            e.append(f"{at}: see {it['see']!r} is not a figure on the page")
        if it.get("as") is not None and it["as"] not in AS:
            e.append(f"{at}: as {it['as']!r} - use lead or note")
        if it.get("tone") is not None and it["tone"] not in RS.TONES:
            e.append(f"{at}: tone {it['tone']!r} - use info, ok, warn or bad")
        return e
    if k == "figure":
        return figure_errors(it["figure"], results, allowed) if isinstance(it["figure"], dict) else [f"{at}: figure must be an object"]
    if k == "note":
        nt = it["note"]
        if not isinstance(nt, dict):
            return [f"{at}: note is an object: tone, title, text"]
        e = [f"{at} note: {x}" for x in RS.words_errors(f"{nt.get('title', '')} {nt.get('text', '')}", {}, allowed)]
        if nt.get("tone") and nt["tone"] not in RS.TONES:
            e.append(f"{at}: note tone {nt['tone']!r} - use info, ok, warn or bad")
        return e + ref_errors(f"{nt.get('title', '')} {nt.get('text', '')}", ids, at)
    v = it[k]
    if not isinstance(v, str) or not v.strip():
        return [f"{at}: {k} must be text"]
    return [f"{at} {k}: {x}" for x in RS.words_errors(FIGREF.sub(" ", v), {}, allowed)] + ref_errors(v, ids, at)


def ref_errors(text: str, ids: set[str], at: str) -> list[str]:
    return [f"{at}: [[fig:{r}]] is not a figure on the page" for r in FIGREF.findall(text or "") if r not in ids]


def validate(doc: Any, results: dict[str, dict], blocks: list[dict], allowed: set[str] | None = None) -> list[str]:
    """what can't be drawn, as sentences the presenter can act on; empty when the page can be"""
    allowed = allowed or set()
    if not isinstance(doc, dict):
        return ["the page must be a JSON object: headline, dek, stats, body, method"]
    body = doc.get("body")
    if not isinstance(body, list) or not body:
        return ["body must be a non-empty list of items"]
    errs: list[str] = []
    figs = figures_of(doc)
    ids = [str(f.get("id")) for f in figs]
    errs += [f"figure id {x!r} is used twice" for x in sorted({x for x in ids if ids.count(x) > 1})]
    if len(figs) > MAX_FIGURES:
        errs.append(f"{len(figs)} figures: keep the {MAX_FIGURES} that matter most")
    for i, it in enumerate(body):
        errs += item_errors(it, i, set(ids), len(blocks), results, allowed)
    ps = placed(doc)
    errs += [f"answer block {n} is placed twice" for n in sorted({n for n in ps if ps.count(n) > 1})]
    errs += [f"method: there is no answer block {n}" for n in numbers_of(doc.get("method") or []) if not 1 <= n <= len(blocks)]
    for w in ("headline", "dek"):
        if w in doc and not isinstance(doc[w], str):
            errs.append(f"{w} must be text")
        elif isinstance(doc.get(w), str):
            errs += [f"{w}: {x}" for x in RS.words_errors(doc[w], {}, allowed)]
    stats = doc.get("stats") or []
    if not isinstance(stats, list):
        errs.append("stats must be a list")
    else:
        if len(stats) > MAX_STATS:
            errs.append(f"{len(stats)} stats: keep at most {MAX_STATS}")
        for s in stats:
            errs += stat_errors(s, allowed)
    return errs


def stat_errors(s: Any, allowed: set[str]) -> list[str]:
    if not isinstance(s, dict) or not s.get("label") or not s.get("value"):
        return ["each stat needs a label and a value"]
    e = []
    if RS.loose_numbers(str(s["value"]), allowed):
        e.append(f"stat {s['label']!r}: {s['value']!r} is not a figure the answer states - write it exactly as the answer does")
    e += [f"stat {s['label']!r} note: {x}" for x in RS.words_errors(str(s.get("note", "")), {}, allowed)]
    if s.get("tone") and s["tone"] not in RS.TONES:
        e.append(f"stat {s['label']!r}: tone {s['tone']!r} - use accent, ok, bad, warn or muted")
    return e


# ---------------------------------------------------------------- completeness: the whole answer, in place

def own_words(doc: dict) -> str:
    """everything the page writes besides the answer's blocks: for which figures it already states"""
    out = [str(doc.get("headline") or ""), str(doc.get("dek") or "")]
    for s in doc.get("stats") or []:
        if isinstance(s, dict):
            out.append(f"{s.get('value', '')} {s.get('note', '')}")
    for it in doc.get("body") or []:
        if not isinstance(it, dict):
            continue
        if isinstance(it.get("text"), str):
            out.append(it["text"])
        elif isinstance(it.get("note"), dict):
            out.append(f"{it['note'].get('title', '')} {it['note'].get('text', '')}")
        elif isinstance(it.get("figure"), dict):
            out.append(f"{it['figure'].get('title', '')} {it['figure'].get('caption', '')}")
    return "\n".join(out)


def uncovered(doc: dict, blocks: list[dict], question: str, results: dict[str, dict]) -> list[int]:
    """the answer blocks the page leaves out and may not: every block of prose (a paragraph, a list, a
    quote - the analyst's words and caveats all reach the page), the q (to the method), and a table
    whose figures the page doesn't show another way - in its words, or as values a figure draws.
    Only a heading, or a table a figure redraws, may be left out"""
    got = set(placed(doc))
    left = [b for b in blocks if b["n"] not in got and b["kind"] != "heading"]
    if not left:
        return []
    shown = "\n".join([own_words(doc)] + [b["md"] for b in blocks if b["n"] in got])
    page = {"sections": [{"rows": [{"blocks": [as_block(f) for f in figures_of(doc)]}]}]}
    out = []
    for b in left:
        if b["kind"] == "code":
            out.append(b["n"])            # the q the analyst showed: kept, in the method
            continue
        if b["kind"] != "table" or RS.missing(page, b["md"], question + "\n" + shown, results):
            out.append(b["n"])
    return out


def complete(doc: dict, blocks: list[dict], question: str, results: dict[str, dict]) -> dict:
    """doc with each answer block it left out, whose figures it doesn't show another way, put back
    where it belongs: after the body item holding the nearest block before it, or first. The q goes
    to the method"""
    gaps = uncovered(doc, blocks, question, results)
    if not gaps:
        return doc
    kinds = {b["n"]: b["kind"] for b in blocks}
    body = list(doc.get("body") or [])
    method = numbers_of(doc.get("method") or [])
    for n in gaps:
        if kinds.get(n) == "code":
            method.append(n)
            continue
        at = 0
        for i, it in enumerate(body):
            if isinstance(it, dict) and "answer" in it and any(m < n for m in numbers_of(it["answer"])):
                at = i + 1
        body.insert(at, {"answer": n})
    return {**doc, "body": body, "method": sorted(set(method), key=method.index)}


# ---------------------------------------------------------------- what is still wrong, left out

def salvage(doc: Any, results: dict[str, dict], blocks: list[dict], allowed: set[str]) -> dict | None:
    """doc without what is still wrong with it - a figure, an item, a stat, a pointer, a headline -
    or None when nothing is left to lay out"""
    if not isinstance(doc, dict) or not isinstance(doc.get("body"), list):
        return None
    # the figures that can be drawn: the first of each id, at most MAX_FIGURES
    good: dict[str, dict] = {}
    for f in figures_of(doc):
        fid = str(f.get("id"))
        if fid not in good and len(good) < MAX_FIGURES and not figure_errors(f, results, allowed):
            good[fid] = f
    ids = set(good)
    body = []
    for i, it in enumerate(doc["body"]):
        if not isinstance(it, dict):
            continue
        if isinstance(it.get("figure"), dict):
            if good.get(str(it["figure"].get("id"))) is it["figure"]:
                body.append(it)
            continue
        if "answer" in it and it.get("see") is not None and str(it["see"]) not in ids:
            it = {k: v for k, v in it.items() if k != "see"}
        if not item_errors(it, i, ids, len(blocks), results, allowed):
            body.append(it)
    # an answer block placed twice: the first place only
    seen_n: set[int] = set()
    clean = []
    for it in body:
        if "answer" in it:
            ns = [n for n in numbers_of(it["answer"]) if n not in seen_n]
            seen_n.update(ns)
            if not ns:
                continue
            it = {**it, "answer": ns[0] if len(ns) == 1 else ns}
        clean.append(it)
    if not clean:
        return None
    out = {**doc, "body": clean,
           "stats": [s for s in (doc.get("stats") or [])[:MAX_STATS] if not stat_errors(s, allowed)] if isinstance(doc.get("stats"), list) else [],
           "method": [n for n in numbers_of(doc.get("method") or []) if 1 <= n <= len(blocks) and n not in seen_n]}
    for w in ("headline", "dek"):
        out[w] = doc[w] if isinstance(doc.get(w), str) and not RS.words_errors(doc[w], {}, allowed) else ""
    return out


# ---------------------------------------------------------------- the page as it is drawn

def default_place(f: dict, results: dict[str, dict]) -> str:
    """where a figure goes when the presenter didn't say: a table or a long time series across the
    column, a wide category chart wide, anything else beside its paragraphs"""
    if f.get("kind") == "table":
        r = results.get(f.get("receiptId")) or {}
        return "column" if len(f.get("columns") or r.get("columns") or []) > 4 else "right"
    if f.get("kind") in WIDE_KINDS:
        n = len((results.get(f.get("receiptId")) or {}).get("result") or [])
        return "wide" if n > 12 else "right"
    return "right"


def normalise(doc: dict, blocks: list[dict], results: dict[str, dict]) -> dict:
    """the page as the browser draws it: version 3, every answer reference resolved to its words,
    figures numbered in reading order with their place, the method's blocks as markdown"""
    md = {b["n"]: b["md"] for b in blocks}
    body, n = [], 0
    for it in doc.get("body") or []:
        if not isinstance(it, dict):
            continue
        if "answer" in it:
            ns = [x for x in numbers_of(it["answer"]) if x in md]
            if ns:
                body.append({"answer": ns, "md": "\n\n".join(md[x] for x in ns),
                             **({"see": str(it["see"])} if it.get("see") else {}),
                             **({"as": it["as"]} if it.get("as") in AS else {}),
                             **({"tone": it["tone"] if it.get("tone") in RS.TONES else "warn"} if it.get("as") == "note" else {})})
        elif isinstance(it.get("figure"), dict):
            n += 1
            f = dict(it["figure"])
            if f.get("kind") in RS.CHARTS and "y" in RS.CHARTS[f["kind"]]["fields"]:
                f["y"] = RS.ylist(f.get("y"))
            f["place"] = f.get("place") if f.get("place") in PLACES else default_place(f, results)
            body.append({"figure": {**f, "n": n}})
        elif isinstance(it.get("text"), str):
            body.append({"text": it["text"]})
        elif isinstance(it.get("heading"), str):
            body.append({"heading": it["heading"]})
        elif isinstance(it.get("note"), dict):
            nt = it["note"]
            body.append({"note": {"tone": nt.get("tone") if nt.get("tone") in RS.TONES else "info",
                                  "title": str(nt.get("title") or ""), "text": str(nt.get("text") or "")}})
    stats = [{"label": str(s.get("label")), "value": str(s.get("value")), "note": str(s.get("note") or ""),
              "tone": s.get("tone") if s.get("tone") in RS.TONES else "accent"}
             for s in (doc.get("stats") or [])[:MAX_STATS] if isinstance(s, dict) and s.get("label") and s.get("value")]
    meth = [x for x in numbers_of(doc.get("method") or []) if x in md]
    return {"version": VERSION, "headline": str(doc.get("headline") or ""), "dek": str(doc.get("dek") or ""),
            "stats": stats, "body": body, "method": "\n\n".join(md[x] for x in meth)}


def text_of(page: dict) -> str:
    """the page's words and figures: what check traces to the receipts"""
    out = [page.get("headline", ""), page.get("dek", "")]
    out += [f"{s.get('label', '')} {s.get('value', '')} {s.get('note', '')}" for s in page.get("stats") or []]
    for it in page.get("body") or []:
        if "answer" in it:
            out.append(it.get("md", ""))
        elif "text" in it:
            out.append(FIGREF.sub("", it["text"]))
        elif "heading" in it:
            out.append(it["heading"])
        elif "note" in it:
            out.append(f"{it['note'].get('title', '')} {it['note'].get('text', '')}")
    out.append(page.get("method", ""))
    return "\n".join(x for x in out if str(x).strip())


# ---------------------------------------------------------------- with no presenter

NUM = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?")
CAVEAT = re.compile(r"^[*_\s]*(caveats?|notes?|warning|limitations?|bear in mind)\b", re.I)


def label(col: str) -> str:
    """a column name in words: avgFeeUsd -> avg fee usd, isBps -> is bps"""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(col)).replace("_", " ").lower()


def stated(md: str) -> set[float]:
    """the numbers a block of the answer writes, as values: 16,362 -> 16362.0"""
    out = set()
    for x in NUM.findall(md or ""):
        try:
            out.add(round(float(x.replace(",", "")), 2))
        except ValueError:
            pass
    return out


def named(r: dict, col: str, nums: set[float]) -> int:
    """how many of a numeric column's values the answer states (to the precision it writes them)"""
    vals = [x.get(col) for x in (r.get("result") or [])[:200] if isinstance(x, dict)]
    return sum(1 for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)
               and any(abs(v - n) < 0.005 or round(v, 1) == n or round(v) == n for n in nums))


def auto_figure(rid: str, r: dict, n: int, answer: str = "") -> dict | None:
    """a figure for a result, as plainly as it can be drawn: a ranking, a series over time, or a
    table; its measure the column whose values the answer talks about"""
    rows = r.get("result") or []
    cols = r.get("columns") or []
    if len(rows) < 2 or not cols:
        return None
    nums = [c for c in cols if RS.numeric(r, c)]
    cats = [c for c in cols if c not in nums]
    if nums and cats and len(rows) <= 60:
        said = stated(answer)
        nums = sorted(nums, key=lambda c: -named(r, c, said))     # stable: ties keep the result's order
        temporal = RS.coltypes(r).get(cats[0], " ").lower() in RS.TEMPORAL
        kind = "line" if temporal else "hbar"
        y = nums[:1]
        f = {"id": f"f{n}", "kind": kind, "receiptId": rid, "x": cats[0], "y": y,
             "title": f"{y[0]} by {cats[0]}", "caption": f"{len(rows)} rows of the result"}
        if not temporal:
            f["sort"] = "desc"
        return f
    if len(rows) <= 40:
        return {"id": f"f{n}", "kind": "table", "receiptId": rid, "columns": cols[:8], "limit": 25,
                "title": "The result", "caption": ""}
    return None


def about(b: dict, r: dict) -> int:
    """how much answer block b is about result r: the category values it names, and the values of
    the result's measures it states"""
    rows = r.get("result") or []
    cols = r.get("columns") or []
    cats = [c for c in cols if not RS.numeric(r, c)]
    names = {str(x.get(c)) for x in rows[:60] if isinstance(x, dict) for c in cats[:2]}
    names |= {v[:5] for v in names if re.fullmatch(r"\d\d:\d\d(:\d\d(\.\d+)?)?", v)}     # 09:30:00 named as 09:30
    words = set(re.findall(r"[A-Za-z0-9_.:]+", b["md"]))
    nums = stated(b["md"])
    return len({x for x in names if len(x) > 1} & words) + sum(named(r, c, nums) for c in cols if RS.numeric(r, c))


def fallback(question: str, blocks: list[dict], results: dict[str, dict], issues: list[dict]) -> dict:
    """the answer as an article with no presenter: its first paragraph as the lead, then its blocks
    in order, each result's figure beside the paragraph that is most about it (else the next one
    without one), floated right and left in turn; its headings as headings, a caveat set apart, the
    q in the method, the reviewer's open issues as notes"""
    prose = [b for b in blocks if b["kind"] not in ("code", "table")]
    answer = "\n\n".join(b["md"] for b in blocks)
    figs = [f for f in (auto_figure(rid, r, i + 1, answer) for i, (rid, r) in enumerate(results.items())) if f]
    at: dict[int, list[dict]] = {}
    words = [b for b in prose if b["kind"] in ("p", "list")]
    lead = words[0]["n"] if words and words[0] is prose[0] and words[0]["kind"] == "p" else None
    spots = [b for b in words if b["n"] != lead] or words or prose
    free = [b["n"] for b in spots]
    for f in figs:
        r = results[f["receiptId"]]
        best = max(spots, key=lambda b: about(b, r), default=None)
        n = best["n"] if best and about(best, r) else (free.pop(0) if free else (prose[-1]["n"] if prose else 0))
        if n in free:
            free.remove(n)
        at.setdefault(n, []).append(f)
    body: list[dict] = []
    side = 0
    for b in prose:
        for f in at.pop(b["n"], []):
            if f["kind"] != "table" and f["kind"] not in WIDE_KINDS:
                f["place"] = ("right", "left")[side % 2]
                side += 1
            body.append({"figure": f})
        if b["kind"] == "heading":
            body.append({"heading": b["md"].lstrip("#").strip()})
            continue
        it = {"answer": b["n"]}
        if b["n"] == lead:
            it["as"] = "lead"
        elif CAVEAT.match(b["md"]):
            it.update({"as": "note", "tone": "warn"})
        body.append(it)
    for fs in at.values():
        body += [{"figure": f} for f in fs]
    for i in issues or []:
        body.append({"note": {"tone": "bad" if i.get("severity") == "high" else "warn", "title": "Reviewer's note",
                              "text": f"{i.get('problem', '')} {i.get('instruction', '')}".strip()}})
    if not body:
        body = [{"text": question}]
    # the answer's tables come back only where no figure draws them
    doc = complete({"headline": "", "dek": "", "stats": [], "body": body,
                    "method": [b["n"] for b in blocks if b["kind"] == "code"]}, blocks, question, results)
    return normalise(doc, blocks, results)
