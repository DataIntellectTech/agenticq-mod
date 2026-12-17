"""Report v3, the presenter's document, without a model or a server: the answer as numbered blocks;
a page placed from them checked, completed and drawn; what is wrong left out; and the plain page."""

from __future__ import annotations

import pytest

from agenticq.agent import report_doc as RD
from agenticq.agent import report_schema as RS
from agenticq.agent import templates as T

ANSWER = """**IS had the worst slippage yesterday**, at 2.90 bps across 16,362 orders, against 1.10 bps for VWAP.

By algo, the ranking was IS, then TWAP at 1.85 bps, then VWAP.

| algo | isBps |
|---|---|
| IS | 2.90 |
| TWAP | 1.85 |
| VWAP | 1.10 |

### Venues

Fills on XNAS were cheapest; UBS_PIN fills captured spread.

Caveat: two days only, clients C1 and C2.

```q
select isBps:avg slipBps by algo from x

where date within 2026.12.01 2026.12.02
```"""
BLOCKS = RD.answer_blocks(ANSWER)
RESULTS = {
    "r1": {"columns": ["algo", "isBps"], "types": "sf",
           "result": [{"algo": "IS", "isBps": 2.9}, {"algo": "TWAP", "isBps": 1.85}, {"algo": "VWAP", "isBps": 1.1}]},
    "r2": {"columns": ["venue", "effBps"], "types": "sf",
           "result": [{"venue": "XNAS", "effBps": 0.4}, {"venue": "UBS_PIN", "effBps": -0.2}, {"venue": "BATS", "effBps": 0.9}]},
}
ALLOWED = {"2.90", "16362", "1.10", "1.85"}
GOOD = {"headline": "IS cost the most yesterday", "dek": "Clients C1 and C2",
        "stats": [{"label": "IS slippage", "value": "2.90 bps", "tone": "bad"}],
        "body": [{"answer": 1, "as": "lead"},
                 {"figure": {"id": "f1", "place": "right", "kind": "hbar", "receiptId": "r1", "x": "algo", "y": "isBps",
                             "title": "IS leads", "highlight": ["IS"]}},
                 {"answer": 2, "see": "f1"},
                 {"heading": "Venues"},
                 {"figure": {"kind": "bar", "receiptId": "r2", "x": "venue", "y": ["effBps"], "title": "Dark captured spread"}},
                 {"answer": 5},
                 {"text": "[[fig:f1]] has the ranking."},
                 {"answer": 6, "as": "note", "tone": "warn"}],
        "method": [7]}


def test_answer_blocks():
    assert [(b["n"], b["kind"]) for b in BLOCKS] == [(1, "p"), (2, "p"), (3, "table"), (4, "heading"), (5, "p"), (6, "p"), (7, "code")]
    code = [b for b in BLOCKS if b["kind"] == "code"]
    assert len(code) == 1 and "where date within" in code[0]["md"]       # a fence keeps its blank line
    assert "\n".join(b["md"] for b in BLOCKS).count("Caveat") == 1


def test_a_good_page_is_drawn_whole():
    doc = RD.coerce(GOOD)
    assert RD.validate(doc, RESULTS, BLOCKS, ALLOWED) == []
    assert RD.figures_of(doc)[1]["id"] == "f2" and RD.figures_of(doc)[0]["y"] == ["isBps"]      # coerced
    full = RD.complete(doc, BLOCKS, "q?", RESULTS)
    assert RD.placed(full) == [1, 2, 5, 6, 7]       # the markdown table is drawn by f1: left out; the heading too
    page = RD.normalise(full, BLOCKS, RESULTS)
    assert page["version"] == 3 and page["method"].startswith("```q")
    figs = [it["figure"] for it in page["body"] if "figure" in it]
    assert [(f["n"], f["place"]) for f in figs] == [(1, "right"), (2, "right")]
    assert page["body"][0] == {"answer": [1], "md": BLOCKS[0]["md"], "as": "lead"}
    assert page["body"][2]["see"] == "f1" and page["body"][-1]["as"] == "note"
    text = RD.text_of(page)
    assert "16,362 orders" in text and "Caveat" in text and "[[fig:" not in text
    assert RS.text_of(page, {}) == text


def test_what_is_wrong_is_said():
    bad = {"headline": "IS cost 3.4 bps",
           "stats": [{"label": "x", "value": "9.99 bps"}],
           "body": [{"figure": {"id": "f1", "kind": "pie", "receiptId": "r1"}},
                    {"figure": {"id": "f2", "kind": "bar", "receiptId": "zz", "x": "algo", "y": ["isBps"], "title": "t"}},
                    {"figure": {"id": "f3", "kind": "bar", "receiptId": "r1", "x": "algo", "y": ["algo"], "title": "t", "place": "middle"}},
                    {"answer": 2, "see": "f9"}, {"answer": 2}, {"answer": 40},
                    {"text": "It was 7.77 bps worse, [[fig:f8]]"}, {"answer": 1, "text": "both"}]}
    e = " | ".join(RD.validate(RD.coerce(bad), RESULTS, BLOCKS, ALLOWED))
    for want in ("kind 'pie'", "receiptId 'zz'", "not numeric", "place 'middle'", "see 'f9'", "placed twice",
                 "no answer block 40", "7.77", "[[fig:f8]]", "exactly one of", "headline", "9.99 bps"):
        assert want in e, (want, e)


def test_salvage_then_complete_keeps_every_word():
    bad = {"headline": "IS cost 3.4 bps",
           "body": [{"figure": {"id": "f1", "kind": "pie", "receiptId": "r1"}}, {"answer": 2, "see": "f1"},
                    {"text": "It was 7.77 bps worse"}]}
    kept = RD.salvage(RD.coerce(bad), RESULTS, BLOCKS, ALLOWED)
    assert kept["headline"] == "" and kept["body"] == [{"answer": 2}]
    assert RD.validate(kept, RESULTS, BLOCKS, ALLOWED) == []
    full = RD.complete(kept, BLOCKS, "q?", RESULTS)
    # every paragraph back, in its place; the table kept (nothing draws it); the q to the method
    assert [n for it in full["body"] for n in RD.numbers_of(it.get("answer"))] == [1, 2, 3, 5, 6] and full["method"] == [7]
    assert RD.salvage({"body": [{"figure": {"kind": "pie"}}]}, RESULTS, BLOCKS, ALLOWED) is None


def test_fallback_is_an_article():
    page = RD.fallback("q?", BLOCKS, RESULTS, [{"severity": "high", "problem": "p", "instruction": "i"}])
    seq = [("fig", it["figure"]["receiptId"], it["figure"]["place"]) if "figure" in it else
           ("ans", it["answer"][0]) if "answer" in it else (next(iter(it)),) for it in page["body"]]
    # each figure just before the paragraph naming its values, sides alternating; the table it redraws gone
    assert seq.index(("fig", "r1", "right")) + 1 == seq.index(("ans", 2))
    assert seq.index(("fig", "r2", "left")) + 1 == seq.index(("ans", 5))
    assert ("ans", 3) not in seq and seq[-1] == ("note",) and page["method"].startswith("```q")


def test_figure_templates_validate():
    for kind in RS.CHARTS:
        t = RD.figure_template(kind)
        assert t["id"] == "f1" and "type" not in t and "span" not in t and t["kind"] == kind
    assert "\"place\": \"right|left|wide|column\"" in RD.charts_prompt()
    # the presenter's prompt names only what it is given
    from agenticq.agent import review as RV
    for f in T.fields(T.load("presenter")):
        assert f.split(".")[0] in RV.ctx("u", "q", "") or f == "charts", f


@pytest.mark.parametrize("place,kind,rows,want", [(None, "line", 30, "wide"), (None, "line", 5, "right"),
                                                  (None, "hbar", 30, "right"), ("left", "line", 30, "left")])
def test_default_place(place, kind, rows, want):
    res = {"r": {"columns": ["d", "v"], "types": "df", "result": [{"d": f"2026.10.{i % 28 + 1:02d}", "v": float(i)} for i in range(rows)]}}
    f = {"id": "f1", "kind": kind, "receiptId": "r", "x": "d", "y": ["v"], "title": "t", **({"place": place} if place else {})}
    page = RD.normalise({"body": [{"figure": f}]}, [], res)
    assert page["body"][0]["figure"]["place"] == want


def test_fallback_reads_like_the_answer():
    res = {"r1": {"columns": ["algo", "orders", "isBps"], "types": "sjf",
                  "result": [{"algo": "IS", "orders": 412, "isBps": 2.9}, {"algo": "TWAP", "orders": 388, "isBps": 1.85},
                             {"algo": "VWAP", "orders": 530, "isBps": 1.1}]},
           "r2": {"columns": ["bucket", "isBps"], "types": "uf",
                  "result": [{"bucket": f"{9 + i // 2:02d}:{30 * (i % 2):02d}", "isBps": v} for i, v in enumerate([4.8, 3.0, 1.6, 2.2, 3.2])]}}
    md = ("**IS was dearest** at 2.90 bps.\n\nTWAP paid 1.85 bps and VWAP 1.10 bps.\n\n### Through the day\n\n"
          "It cost 4.80 bps in the 09:30 bucket and 1.60 bps at 10:30.\n\nCaveat: one day only.")
    page = RD.fallback("q?", RD.answer_blocks(md), res, [])
    body = page["body"]
    assert body[0]["as"] == "lead" and "figure" not in body[0]                       # the lead stands alone
    f1, f2 = (it["figure"] for it in body if "figure" in it)
    assert f1["y"] == ["isBps"] and f1["receiptId"] == "r1"                          # the measure the answer talks about
    assert body.index({"figure": f1}) + 1 == next(i for i, it in enumerate(body) if it.get("answer") == [2])
    assert {"heading": "Through the day"} in body
    assert body.index({"figure": f2}) + 1 == next(i for i, it in enumerate(body) if it.get("answer") == [4])   # times named as 09:30
    assert body[-1]["as"] == "note" and "Caveat" in body[-1]["md"]
