"""The report page's templates and checks, without a model or a server: every chart kind's template
validates against a result of the right shape, a wrong one is told what is wrong, and the page is
held to the answer - nothing added, nothing left out."""

from __future__ import annotations

import pytest

from agenticq.agent import report_schema as RS
from agenticq.agent import templates as T

# a result of every shape the kinds need: categories, dates, prices, measures
ROWS = [{"venue": v, "date": f"2026.10.0{d}", "open": 10.0 + d, "high": 11.0 + d, "low": 9.0 + d, "close": 10.5 + d,
         "volume": 1000 * d, "fills": 100 * d + i, "cost": 2.5 * d - i, "before": 3.1 + d, "after": 2.9 + d,
         "fillRate": 0.5 + 0.01 * d, "spread": 1.2 * d, "parent": "lit" if i % 2 else "dark"}
        for i, v in enumerate("ABCDEFGHIJKL") for d in range(1, 2)]
for k, r in enumerate(ROWS):
    r["date"] = f"2026.10.{k + 1:02d}"
COLS = list(ROWS[0])
TYPES = "".join("s" if c in ("venue", "parent") else "d" if c == "date" else "f" for c in COLS)
RESULTS = {"r1": {"columns": COLS, "types": TYPES, "result": ROWS, "rows": len(ROWS)}}

FILL = {"x": "venue", "y": ["fills", "cost", "spread"], "series": "parent", "size": "volume", "label": "venue",
        "open": "open", "high": "high", "low": "low", "close": "close", "volume": "volume"}


def filled(kind: str) -> dict:
    """the kind's template with its fields filled from the result"""
    b = RS.chart_template(kind)
    b["receiptId"] = "r1"
    for f, (t, req) in RS.CHARTS[kind]["fields"].items():
        if t == "num[]":
            b[f] = ["fills", "cost", "spread", "before", "after", "volume", "fillRate", "high"][:req[0]]
        else:
            b[f] = FILL[f]
            if kind in ("candlestick", "line", "area") and f == "x":
                b[f] = "date"
            if t == "num" and f == "x":
                b[f] = "spread"
    for o in RS.CHARTS[kind]["options"]:
        b.pop(o, None)
    b["title"], b["caption"] = "The point", "What it shows"
    return b


def page(*bs: dict) -> dict:
    return {"title": "t", "subtitle": "", "sections": [{"rows": [{"blocks": [{**b, "span": 12}]} for b in bs]}]}


@pytest.mark.parametrize("kind", sorted(RS.CHARTS))
def test_every_template_validates(kind):
    assert RS.validate(page(filled(kind)), RESULTS, {}) == []


def test_new_kinds_are_there():
    assert {"candlestick", "histogram", "boxplot", "waterfall", "dumbbell", "radar", "treemap", "funnel"} <= RS.KINDS


@pytest.mark.parametrize("kind,change,says", [
    ("candlestick", {"close": None}, "needs close"),
    ("candlestick", {"open": "venue"}, "must be numeric"),
    ("dumbbell", {"y": ["before"]}, "needs 2"),
    ("radar", {"y": ["fills", "cost"]}, "3 to 8"),
    ("scatter", {"x": "venue"}, "must be numeric"),
    ("heatmap", {"series": None}, "needs series"),
    ("bar", {"y": ["nope"]}, "not a column"),
    ("line", {"receiptId": "r9"}, "not one of the results"),
])
def test_a_wrong_chart_is_told_why(kind, change, says):
    b = {**filled(kind), **change}
    errs = RS.validate(page(b), RESULTS, {})
    assert any(says in e for e in errs), errs


def test_histogram_needs_observations():
    few = {"r1": {**RESULTS["r1"], "result": ROWS[:4]}}
    assert any("at least 10 rows" in e for e in RS.validate(page(filled("histogram")), few, {}))


def test_the_prompt_lists_every_kind_and_fills():
    text = RS.charts_prompt()
    assert all(f"**{k}**" in text for k in RS.CHARTS)
    T.prompt("presenter", {"user": "u", "question": "q", "guidance": "none", "charts": text})


ANSWER = """Venue **A** filled most: **1,234** fills on 2026.10.02, an average cost of **2.75 bps**.

Venue B's fill rate was 51.0%, and 3 venues were dark.

```q
select n:count i by venue from execs where date=2026.10.02
```
Receipt: `4b1400b3-e1e1-317d-e221-124eaaa0016c`"""
FIG = {"r1": {"columns": ["venue", "fills", "costBps", "fillRate"], "types": "sfff", "rows": 2,
              "result": [{"venue": "A", "fills": 1234, "costBps": 2.7512, "fillRate": 0.498},
                         {"venue": "B", "fills": 999, "costBps": 1.1, "fillRate": 0.51}]}}


def test_figures_skip_labels():
    assert RS.figures(ANSWER) == ["1234", "2.75", "51.0"]


def test_a_page_that_says_everything_is_complete():
    p = RS.normalise(page({"type": "lead", "text": "A filled most: 1,234 fills at 2.75 bps; B's fill rate was 51.0%."}))
    assert RS.missing(p, ANSWER, "which venue?", FIG) == []


def test_a_figure_in_a_chart_counts_as_shown():
    p = RS.normalise(page({"type": "lead", "text": "A filled most, at 2.75 bps."},
                          {"type": "chart", "kind": "bar", "receiptId": "r1", "x": "venue", "y": ["fills", "fillRate"], "title": "Fills"}))
    assert RS.missing(p, ANSWER, "which venue?", FIG) == []      # 1,234 and 51.0% (0.51 as a percent) drawn


def test_a_page_that_drops_a_figure_is_caught_and_completed():
    p = RS.normalise(page({"type": "lead", "text": "A filled most: 1,234 fills."}))
    gaps = RS.missing(p, ANSWER, "which venue?", FIG)
    assert gaps == ["2.75", "51.0"]
    done = RS.complete(p, ANSWER, gaps)
    assert RS.missing(RS.normalise(done), ANSWER, "which venue?", FIG) == []
    assert RS.validate(done, FIG, {}, {"1234", "2.75", "51.0", "3"}) == []


def test_a_figure_the_answer_does_not_state_is_refused():
    p = page({"type": "lead", "text": "A filled most: 1,234 fills, 17.5% more than B."})
    errs = RS.validate(p, FIG, {}, {f for f in RS.figures(ANSWER)})
    assert any("17.5" in e for e in errs)


def test_a_page_with_a_bad_block_keeps_the_rest():
    bad = page({"type": "lead", "text": "A filled most: 1,234 fills at 2.75 bps."},
               {"type": "kpis", "items": [{"label": "Fills", "claim": "c-fills"}, {"label": "Cost", "value": "2.75 bps"}]},
               {"type": "chart", "kind": "radar", "receiptId": "r1", "x": "venue", "y": ["fills"], "title": "x"})
    allowed = set(RS.figures(ANSWER))
    errs = RS.validate(bad, FIG, {}, allowed)
    assert any('write the figure in "value"' in e for e in errs)
    kept = RS.salvage(bad, FIG, {}, allowed)
    assert RS.validate(kept, FIG, {}, allowed) == []
    kinds = [b.get("kind") or b["type"] for b in RS.blocks(kept)]
    assert kinds == ["lead", "kpis"] and RS.blocks(kept)[1]["items"] == [{"label": "Cost", "value": "2.75 bps"}]
    assert RS.salvage({"sections": [{"rows": [{"blocks": [{"type": "nope"}]}]}]}, FIG, {}, allowed) is None


def test_a_chart_written_as_its_kind_is_put_right():
    slip = page({"type": "donut", "receiptId": "r1", "x": "venue", "y": ["fills"], "title": "Mix"})
    assert any("unknown block type" in e for e in RS.validate(slip, FIG, {}))
    fixed = RS.coerce(slip)
    assert RS.blocks(fixed)[0]["type"] == "chart" and RS.blocks(fixed)[0]["kind"] == "donut"
    assert RS.validate(fixed, FIG, {}) == []


def test_a_row_too_wide_is_split():
    wide = {"title": "", "sections": [{"rows": [{"blocks": [{"type": "lead", "span": 8, "text": "a"}, {"type": "text", "span": 8, "md": "b"},
                                                            {"type": "text", "span": 4, "md": "c"}]}]}]}
    rows = RS.coerce(wide)["sections"][0]["rows"]
    assert [[b["span"] for b in r["blocks"]] for r in rows] == [[8], [8, 4]]
    assert RS.validate(RS.coerce(wide), FIG, {}) == []


def test_a_kpi_figure_not_in_the_answer_says_what_to_do():
    p = page({"type": "kpis", "items": [{"label": "Total", "value": "18,706"}]})
    errs = RS.validate(p, FIG, {}, set(RS.figures(ANSWER)))
    assert any("not a figure the answer states" in e for e in errs) and not any("claim" in e for e in errs)
