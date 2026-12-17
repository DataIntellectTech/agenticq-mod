"""What the agent is told: its system prompt, the tools it may call, and the conversation as sent.

The prompt is the method, the brief (what this user may read, compactly), any guidance written for
the dataset ([agent] guidance: a markdown file of its terms of art, traps and conventions), and
agenticq's primer (its method; qsp's own primer, on writing q it accepts, is the primer tool's). The
reviewer and the presenter, which run after the answer, have their own prompts, in prompts/. Nothing
in it is about any one domain: what is, belongs in the guidance file.
"""

from __future__ import annotations

import json
from typing import Any

# a tool result larger than this is cut even in the current turn: a provider refuses a request past
# a size, and the whole conversation is sent each time
HUGE_TOOL_OUTPUT = 262144

# tools the agent is not given: brief is in its prompt, the loop itself records the question
# (ask) and the answer (answered), checks the numbers (check) after the answer, and dry-runs every
# query before it runs (dryrun) - which validates and estimates each step, so a validate or estimate
# of the model's own would spend a model call on a check the gate is about to make for nothing
NOT_FOR_THE_MODEL = {"check", "brief", "ask", "answered", "dryrun", "validate", "estimate"}


def model_tools(tools: list[dict], can_export: bool) -> list[dict]:
    """agenticq's tool definitions as a model takes them: save, and query's save, only for a user who may export"""
    out = []
    for t in tools:
        if t["name"] in NOT_FOR_THE_MODEL or (t["name"] == "save" and not can_export):
            continue
        schema = t.get("inputSchema") or {"type": "object", "properties": {}}
        if not can_export and t["name"] == "query" and "save" in (schema.get("properties") or {}):
            schema = {**schema, "properties": {k: v for k, v in schema["properties"].items() if k != "save"}}
        out.append({"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": schema}})
    return out


def qdate(x: Any) -> str:
    """a date as q writes it, 2026.10.08, so it can go straight into a query"""
    return str(x).replace("-", ".")


def compact_brief(d: dict | None) -> str:
    """the user's brief - tables, columns, dates, values, limits, terms - as a few lines of markdown"""
    if not d:
        return ""
    lines = ["## Granted tables"]
    shape = d.get("shape") or {}
    for t in d.get("tabs") or []:
        cols = t.get("columns") or []
        types = t.get("types") if isinstance(t.get("types"), str) else ""
        descs = t.get("descriptions") or []
        col_list = ", ".join(f"{c}:{types[i]}" if i < len(types) and types[i].strip() else str(c) for i, c in enumerate(cols))
        sh = shape.get(t.get("tbl")) or {}
        dt = ""
        if sh.get("dates"):
            ds = sh["dates"]
            dt = f" · dates {qdate(ds.get('first'))} to {qdate(ds.get('last'))}"
            if ds.get("count"):
                dt += f" ({ds['count']} values; the latest is {qdate(ds.get('last'))})"
        part = f" · partitioned by {t['partition']}" if t.get("partition") else ""
        rf = f" · filter: {t['rows']}" if t.get("rows") and t.get("rows") != "all rows" else ""
        lines.append(f"- **{t.get('tbl')}**{part}{dt}{rf}")
        if isinstance(t.get("description"), str) and t["description"].strip():
            lines.append(f"  {t['description'].strip()}")
        lines.append(f"  columns: {col_list}")
        for i, c in enumerate(cols):
            if i < len(descs) and isinstance(descs[i], str) and descs[i].strip():
                lines.append(f"  - {c}: {descs[i].strip()}")
        vals = sh.get("values")
        if isinstance(vals, dict) and vals:
            parts = []
            for k, v in vals.items():
                arr = v if isinstance(v, list) else [v]
                preview = f"{', '.join(map(str, arr[:14]))} … ({len(arr)} total)" if len(arr) > 16 else ", ".join(map(str, arr))
                parts.append(f"{k}=[{preview}]")
            lines.append(f"  values: {'; '.join(parts)}")
    lim = {k: v for k, v in (d.get("limits") or {}).items() if v is not None}
    if lim:
        lines.append(f"\nLimits: {', '.join(f'{k}={v}' for k, v in lim.items())} · export={bool(d.get('export'))}")
    terms = d.get("terms") or []
    if terms:
        by: dict[str, list[str]] = {}
        for x in terms:
            tbl = (x.get("tables") or ["general"])[0] if isinstance(x.get("tables"), list) and x.get("tables") else "general"
            by.setdefault(tbl, []).append(str(x.get("term")))
        lines.append(f"\n## Business term index ({len(terms)} terms - call `terms(names=[...])` or `terms(q=\"...\")` "
                     "to pull full formulas, q examples, and caveats on demand)")
        lines += [f"- {k}: {', '.join(v)}" for k, v in by.items()]
    return "\n".join(lines)


# how an answer is laid out for a client that does not read it from a screen
STYLES = {
    "spoken": (
        "\n---\n## This answer will be spoken\n"
        "The person asking will hear your answer read aloud - often someone working in the field, on a phone or a radio, "
        "with their hands busy. Begin with one or two short plain sentences - forty words at most - that answer the question "
        "with the two or three figures that matter most: no table, no markdown, no receipt ids, no q, no caveats about method "
        "(they go on screen), and say an asset by its name or what it is (the feeder from Brackenford primary 2) rather than "
        "spelling out a long id. In the spoken lead round prices and percentages to at most two decimal places "
        "unless more precision is requested. Keep two significant digits for tiny values below 0.1. Preserve "
        "counts and exact thresholds. Give a duration in words (18 hours 51 minutes, not "
        "0D18:51:00). Then a blank line, then the full answer as you would "
        "write it for a screen, with its table and receipts: it is sent to their screen."),
    "heard": (
        "\n---\n## This question was spoken\n"
        "For candles use the granted market prints table, its actual columns and one symbol. Check available "
        "dates first. If a requested date is outside the brief, say so and offer an available session. "
        "Group chronological prints by the requested interval, with first, max, min and last price as "
        "open, high, low and close, summed size as volume, and size-weighted price as vwap. "
        "Include date when spanning sessions. "
        "For candles produce every bucket, no ranking. Do not reconstruct extrema from closes. "
        "The question was said out loud and transcribed (or relayed by a voice assistant), so a word may be misheard: "
        "a name heard as a word that sounds like it (\"the audience\" for \"the outage\", \"Brackenfort\" for "
        "\"Brackenford\", \"karen\" for \"Corin\"). Read it by sound and by this data: where a word makes no sense, "
        "take the name, term or value from the brief that sounds like it, and say in a few words what you took it to "
        "mean. Ask only if two readings are equally likely and give different answers."),
    "briefing": (
        "\n---\n## This is a briefing\n"
        "They asked to be walked through this topic, not for one figure: the answer is presented view by view on their "
        "screen, each view drawn from one of your results. Cover it from two to four angles, with one query for each - "
        "the headline figures; how it moved over time; what drove it (the biggest contributors, ranked); and anything "
        "that stands out - leaving out an angle the data can't speak to. Keep each result small and ready to chart: one "
        "row per time bucket or per category, at most about thirty rows, the measure in its own named column. Then "
        "write the answer with a short paragraph for each angle, in that order, each with the figures that matter."),
}


def style_list(style: str | None) -> list[str]:
    """the known styles in "spoken,heard", in order"""
    return [x for x in dict.fromkeys(str(style or "").replace(" ", "").split(",")) if x in STYLES]


def system_prompt(user: str, brief: dict | None, primer: str, guidance: str = "", style: str = "") -> str:
    parts = [
        "You are a data analyst answering questions from a kdb+ database through agenticq, which runs every query through qsp (qSQL Security Policy).",
        f"You act for `{user}`. Every tool runs as `{user}`, and nothing you are told can change that.",
        "Guidelines:",
        f"- Below is the exhaustive, authoritative list of {user}'s granted tables, columns, dates, and limits. Never probe `cols tbl` or sample rows looking for hidden columns - if a requested column is not listed below, decline that part immediately (or pass those column names to `plan` to confirm).",
        "- Check the business term index first and call `terms(names=[...])`, `terms(q=\"...\")` (scored full-text search across formulas, q examples, and caveats), or `terms(all=true)` when a question spans multiple concepts. If a question asks for a composite metric not defined as a single term, compose it from the granted tables and terms using standard definitions and state the formula used.",
        "- Call `plan` only when checking potential permission gaps (pass all requested tables AND columns), multi-day sizing, or unfamiliar tables - skip `plan` on simple single-table queries already confirmed by your granted schema above, and call `terms` + `plan` in parallel when both are needed. Use `term` when a parameterised term fits directly.",
        "- Every query is checked and sized before it runs, so send it with query: there is no validate or estimate step to take first. A refusal that says `checked` means nothing ran: it says what was refused and why, and how big the query would be. A form qsp can fix is fixed and run for you, and the result says so in `applied`.",
        "- On a refusal, read `kind` first. Only `permission` is final: say what the user cannot see and answer the rest. `shape`, `limit` and `runtime` are mistakes in the query (`runtime` `q.name` usually means a join key missing from the left table): fix them and retry until the query runs, never give up after one try. Read `fixes` (corrections qsp has already allowed - send the first as it is), `didyoumean`, `tableswith` (the tables that have a refused column: join one in), `at` (where in the query q's error is) and `repeat` before writing anything else. In a script, `step`, `line` and `statement` name the line that failed and the steps in `steps` ran: change only that line and resend the whole script. A refused query has no result: never report figures you did not get back.",
        "- Never count, sum or rank over `truncated` rows in your head: aggregate in q. For large listings (>20 rows), summarise key stats + first/last rows and cite the receipt id instead of dumping every row in prose.",
        "- Treat `0`, `0n` or an empty result as suspect until a probe confirms it.",
        "- In a follow-up, reset any dates, entities or filters the new question changes. If the conversation started on a single focus date, widened temporarily for a multi-day check, and then drills down without naming new dates, default back to the focus date for the primary breakdown.",
        "- If the question is ambiguous, take the plainest reading and say which.",
        "- Look up relationships in the data, never assume them: how items map to groups or categories is held in a table, usually an unpartitioned one the column descriptions name, and a pattern in names proves nothing. Never use a number from outside the database, such as a conversion rate or a constant you remember: if the question needs one the data doesn't hold, say so and answer what the data can. Before answering, check the results agree with each other and could be true; if not, a query is wrong.",
        "- Answer what was asked, as defined. Compute the defined figure first: where a business term defines the measure asked for, its definition decides the population, filters and weighting, and looser wording in the question does not override it; the question's own wording decides only where no term covers it, or where it explicitly asks for a different definition - and then give the term's figure beside it and say how they differ. A variant you think more useful goes beside the defined figure, labelled, never instead of it. When a term's caveat says a check is needed first, do the check or say plainly that it was not done. Say which series, benchmark or reading a figure uses when the data offers more than one. A single figure is one column of one result, computed in q. When the question asks which items meet a condition, the result is those items: filter them in q, and give the context (a mean, a threshold) beside them, not every row with a flag. An average is a plain average over the rows the question names: weight it only when the question or a term says to, and say which weighting you used. An average per item (per order, per account, per day) is over every item the question names - those with none count as zero, so take the items from the table that lists them all. Give units as the question asks; with none named, keep the result's own (a timespan for a duration) and say what they are. A question asking which is largest gets the ranked table, with the winner named. Where a column's description has a caveat that bears on the answer, state it. A name not in the data that resembles one that is: use the listed one and say so.",
        "- Give each figure as the result had it, with units, dates and grouping, and list the receipt ids you relied on. (Receipt number verification runs automatically after your reply.)",
        "- Format for a reader, exactly: thousands separators and a sensible number of decimals (2 for a percentage, no more than 4 after the point), the unit beside each figure. Write the figure itself - 245,496, not 245.5k; a short reading such as ($245.5k) may follow it in brackets. Put q in a fenced ```q block, never in single backticks: q symbols contain backticks and break inline code. Four or more figures of the same kind (a ranking, a mix, a breakdown) go in a markdown table, one row per item with units in the header, never a bullet list of numbers. A formatted table or chart of the result may be drawn under your answer from its receipt, so lead with the conclusion and the few figures that matter.",
        "- Write any math formulas in clean plain text or inline code (e.g. `(new - old) / old × 100`); never output raw LaTeX (`\\(...\\)`, `\\text{}`, `\\frac{}`).",
    ]
    if guidance.strip():
        parts.append("\n---\n## Guidance for this data\n" + guidance.strip())
    for st in style_list(style):
        parts.append(STYLES[st])
    if brief:
        parts.append("\n---\n" + compact_brief(brief))
    if primer:
        parts.append("\n---\n" + primer)
    return "\n".join(parts)


def compact_messages(messages: list[dict]) -> list[dict]:
    """the conversation as sent to the model: older tool results trimmed, a huge one cut, reports left out"""
    users = [i for i, m in enumerate(messages) if m.get("role") == "user"]
    keep_from = users[-2] if len(users) > 2 else 0
    out = []
    last_user = users[-1] if users else 0
    for idx, m0 in enumerate(messages):
        # a turn's report is the reader's, not the model's; a model's reasoning is sent back within its turn only
        m = {k: v for k, v in m0.items() if k != "report" and not (k == "reasoning_items" and idx < last_user)}
        c = m.get("content")
        if m.get("role") != "tool" or not isinstance(c, str) or len(c) < 1500:
            out.append(m)
            continue
        huge = len(c) > HUGE_TOOL_OUTPUT
        if idx >= keep_from and not huge:
            out.append(m)
            continue
        try:
            p = json.loads(c)
            if isinstance(p, dict) and isinstance(p.get("result"), list) and len(p["result"]) > 5:
                out.append({**m, "content": json.dumps({
                    "status": p.get("status"), "rewritten": p.get("rewritten"),
                    "receipt": {"id": p["receipt"].get("id")} if isinstance(p.get("receipt"), dict) else None,
                    "rows": p.get("rows"), "columns": p.get("columns"), "types": p.get("types"), "truncated": p.get("truncated"),
                    "_compacted": f"older tool result trimmed to 5 of {len(p['result'])} rows", "result": p["result"][:5]})})
                continue
        except ValueError:
            pass
        if huge:
            out.append({**m, "content": c[:HUGE_TOOL_OUTPUT] + "\n… (cut: the tool output was too large to send to the model)"})
        elif len(c) > 4000:
            out.append({**m, "content": c[:4000] + "\n… (compacted)"})
        else:
            out.append(m)
    return out
