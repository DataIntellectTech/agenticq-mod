# A trading desk: qsp's equities example

Five days of a small equities business (2026.10.05 to 2026.10.09): trades, quotes, depth of book
and orders across twelve names, with accounts, traders and venues as reference data. Seven people
in five roles see it differently, and every answer comes with a signed receipt.

```bash
examples/run.sh equities          # then open http://localhost:8080/, password demo
```

## How it's put together

The quick start: everything on one machine, and the fewest moving parts.

```
 browser ──┐
 Claude ───┼── agenticq edge :8080 ── agenticq core :8090 ──(as the person)──▶ qsp :5100
 programs ─┘   (page, /mcp, /api)     (q: tools, receipts)                      policy + data, one process
```

- **qsp** serves its own example (`serve.q -example`): the HDB and the policy are in the one
  process, which is how to try qsp before any of your data is involved.
- **agenticq** signs in to qsp with a gateway login and asks every query as the person who is
  signed in to the page, so one agenticq serves all seven people.
- **Three ways in, one policy.** The chat; Claude Code or any MCP client at `/mcp`
  ([agents/](../../agents/)); and programs at `/api` ([api/](../api/): Python, curl, q). Ask the same
  question as `sales_emea` from each and the answer, and what is refused, are the same - the policy is
  in qsp, not in the client.
- `-export quant` lets the quants export results; nobody else can.


## Who sees what

| sign in as | role | sees |
|---|---|---|
| `quant1` | quant | all the market data, every name, depth of book. No account or trader |
| `llm1` | research | trades and quotes for AAPL, MSFT, NVDA and META only, no account, and nothing from the last two days |
| `sales_na`, `sales_emea` | sales | their own region's clients: those accounts' trades, orders and client details |
| `cash_head`, `etf_head` | desk | their desk's orders and its traders' fills |
| `compliance1` | compliance | everything, and qsp's own audit log |

## Things to ask

**As `quant1`: analytics on the market data**
- *What was each name's VWAP on 2026.10.08, and how far was its last trade from it?* The agent
  uses the business's `vwap` term; the receipt shows the query qsp ran.
- *Which three names had the widest quoted spread on 2026.10.09, in basis points?* The `spread`
  term, ranked in q; every figure in the answer is traced to the result.
- *How did NVDA's top-of-book size imbalance move through 2026.10.07?* Depth of book, which only
  quant and compliance can read.
- *Which account traded the most notional on 2026.10.09?* A refusal: quant is never granted
  `account`. The agent says so, and answers the rest.

**As `sales_na`, then `sales_emea`: the same question, two answers**
- *Notional traded by each of my accounts on 2026.10.09.* Each sees only their region's accounts:
  qsp adds the row filter, and the receipt names it.
- *Which trader filled those?* Refused: sales never see `trader`.

**As `llm1`: an outside analyst's view**
- *What's the latest AAPL price?* An answer from 2026.10.07, not the 9th: the policy embargoes the
  two most recent days, and the brief llm1's agent is given shows only the dates it can see.
- *Who were the biggest buyers of MSFT?* Refused: no account, venue or order behind the prints.

**As `cash_head`: a desk head**
- *What was my desk's fill rate by trader on 2026.10.08?* The `fill rate` term, over the desk's own
  orders only.
- *What slippage did our buys get against arrival, by algo?* The `slippage` term.

**As `compliance1`: oversight**
- *How many queries did each user run, and how many were refused?* qsp's audit log, which only
  compliance can read, including every question asked here.

## What to look for

- **The trace.** Each step the agent took: the plan, the queries sent and what qsp ran, refusals
  with qsp's reason, and fixes qsp allowed.
- **Receipts.** Click a receipt id for what was asked, what ran, the row filter, the result's hash
  and whether qsp's signature verifies.
- **The check.** Under each answer, how many of its numbers were traced to a result; any that
  weren't are flagged at the top of the report.
- **Save.** `quant1` may save a result to the workspace, as csv, json or parquet with its receipt;
  `sales_na` may not (the policy's `exportgroup`).
