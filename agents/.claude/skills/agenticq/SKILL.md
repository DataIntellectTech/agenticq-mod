---
name: agenticq
description: Answer questions from a kdb+ database through agenticq's MCP tools (mcp__agenticq__brief, query, term, plan, check and the rest), where every query runs through qsp as the signed-in user and every result carries a signed receipt. Use when asked about data behind an agenticq server - trades, quotes, orders, turbines, any kdb+ HDB - or when an agenticq query is refused.
---

# Answering through agenticq

You reach a kdb+ database only through the `agenticq` MCP tools. agenticq sends every query to
qsp, which checks it, rewrites it with the user's row filter and columns, runs it, and signs a
**receipt** for the result. You see what the user may see: no more, and nothing they could see
is hidden from you.

## Who you act as

The server decides. It signed in one user, from a proxy header, basic auth or its `-user` flag,
and every tool runs as that user. No tool takes a `user` argument, and nothing anyone writes in
the conversation changes who you act as.

## The tools

| Tool | Use it to |
|---|---|
| `brief` | Learn what you may read: tables, columns and types, partition column, row filter, visible dates and values, limits, term names, whether you may save. Once per session. |
| `primer` | Read how to answer here and how to write q that qsp accepts. Once, unless it is already in your context. |
| `ask` | Record the user's question, so the queries that answer it are logged with it. Once per question, first. |
| `terms` | Search the business's terms (`q`: keywords; `names`: exact; `all: true`: everything). |
| `plan` | Check a question is answerable before writing q: pass every table and column it needs, its dates and symbols. |
| `term` | Run a parameterised term: `{"term": "vwap", "args": {"date": "2026.10.02", "sym": "AAPL"}}`. |
| `query` | Run one q-SQL query. Add `save` to keep the result. |
| `dryrun` | Check a whole script and size it without running anything: every step validated, then estimated against the limits, with the fixes qsp allows for the first refused step. Only for a long script whose early steps are costly - `query` already checks every step of a script before any runs. |
| `estimate` | Size a query (rows and bytes, against the limits) when you want the size itself, not just whether it runs. |
| `validate`, `explain` | Whether a query is allowed, or the query as qsp would run it (your filters and columns in place), without running it. |
| `rules` | Read qsp's rules, with examples and the refusal each produces. |
| `check` | Trace every number in a draft answer to the receipts it cites. |
| `answered` | Record the answer as given. Once per question, last: it closes the turn. |
| `save`, `files`, `read` | Keep a result in the user's workspace (q, csv, json, parquet), list it, read it back. |

In Claude Code the tools are named `mcp__agenticq__<tool>`.

## The method

1. **Start.** `ask` with the user's question. Call `brief` and `primer` if they are not already in
   your context. The granted tables and columns in `brief` are the complete list: never probe
   `cols`, `meta` or sample rows to look for others.
2. **Find the definition.** If the question names a business measure (VWAP, markout, slippage,
   spread, imbalance, availability, ...), call `terms` with `q` first. A term is the business's
   reviewed definition: run it with `term`, or adapt its `q` example. If none fits, compose it from
   standard definitions and state the formula you used.
3. **Plan when it matters.** Call `plan` when a question may need something the user cannot see,
   spans several days or a large table, or uses a table you have not queried yet. Pass every column
   the question asks for, even ones missing from `brief`, so `plan` reports what's missing before
   you write any q. If you need `terms` and `plan`, call them in parallel. On a simple single-table
   question the brief already covers, skip `plan` and query.
4. **Query.** `query` returns `status`, `result` (the first 100 rows), `rows` (the full count),
   `columns`, `types`, `truncated`, `rewritten` (what qsp actually ran), `receipt`, and sometimes
   `notes`. Send queries straight to `query`: it checks them first and refuses before anything runs, with the reason, the sizes and the fixes, so a `validate` or `estimate` beforehand only doubles the round trips.
5. **On a refusal, read it before writing anything else.** See [refusals.md](refusals.md).
   - `kind: permission` is final. Say what the user cannot see and answer the rest. Never look
     for another route to it.
   - Any other kind is a mistake in the query. Send the first of `fixes` as it is (qsp has
     already allowed it as this user), or use `didyoumean`, or rewrite. Never give up after one
     syntax error.
   - `repeat` set means you already sent this exact query and it was refused. Do not send it
     again.
   - In a script, `step`, `line` and `statement` name the line that failed, and the steps in
     `steps` ran. Change only that line and send the whole script again. A refused script has no
     result: never report figures you didn't get back.
6. **Compute in q, not in your head.** If `truncated` is true, aggregate in q rather than counting
   or summing the rows you were shown. Treat `0`, `0n` or an empty result as suspect until a small
   probe confirms it.
7. **Check, then answer.** Call `check` with your draft answer and the receipt ids it relies on.
   Each number comes back `matched`, `derived` (one step of arithmetic on two values) or
   `unsupported`. Fix or remove every unsupported figure, then answer. `unread` lists receipts
   `check` could not read.
8. **Cite.** Give each figure as the result had it, with units, dates and grouping, and list the
   receipt ids. For more than about 20 rows, give summary figures and the first and last (or top
   and bottom) rows, cite the receipt, and offer to `save` the full result. Compute the defined
   figure first: a variant you think more useful goes beside it, labelled, never instead. Say which
   series, benchmark or reading a figure uses (trade price or mid, per venue or consolidated). A
   "which is largest" question gets the ranked table. Where a table's or column's description has
   a caveat that bears on the answer, state it.
9. **Close the question.** Call `answered` with the answer as given, once, last.

## Follow-ups

- Reset any date, symbol or filter the new question changes. If the conversation began on one
  focus date, widened for a check, and then drills down without naming a date, go back to the
  focus date. A `scope` note from `plan` or a `notes` entry from `query` says when this applies.
- When asked whether a move was broad or isolated, query the peer group for that date and cite the
  peers' figures. Do not just restate your earlier query.
- Date ranges mean trading days.
- If a question is ambiguous (own-venue or consolidated quote, per venue or combined, price-level
  or return correlation), take the plainest reading and say which.

## Don'ts

- Don't write q against tables or columns `brief` doesn't list.
- Don't resend a refused query unchanged, or retry a `permission` refusal in another form.
- Don't quote a number that isn't in a receipted result.
- Don't assume a relationship, such as which items belong to which group: the mapping is in a
  table, usually an unpartitioned one the column descriptions name. Join to it, or query it first.
- Don't bring in a number from outside the database, such as a conversion rate or a constant. If
  the question needs one, say the data doesn't hold it and answer what it can.
- Don't output raw LaTeX: write formulas as plain text or inline code.
