# agenticq in use

These screenshots are real runs of the browser cockpit on qsp's windfleet example: turbine
telemetry, faults and maintenance for 30 wind turbines over 10 days. They were taken on 2026-11-22
with `gpt-5.4`. Every tool call went through qsp, every result has a receipt signed by qsp, and
the charts and tiles were drawn from those results. Nothing was mocked.

[comparison.md](comparison.md) sets agenticq beside the surveillance agent.

## The welcome screen

![Welcome screen, dark theme](img/01-welcome-dark.png)

The badge comes from qsp's `brief` for the signed-in user: what they may read (here `ops_lead`:
10 days, 5 tables, 5 business terms). The prompt cards are chosen from the tables the user can
see. The moon/sun button switches to the light theme, and the choice is remembered:

![Welcome screen, light theme](img/02-welcome-light.png)

## A question, end to end

*"Which turbine looks like it was heading for a failure? Show me the evidence from gearbox
temperature and vibration."*

![The gearbox answer: execution trace, KPI tiles, two charts and the answer](img/03-answer-gearbox.png)

From top to bottom:

- **The execution trace.** Each tool call is one step, with its duration and outcome. The model
  started the turn (`ask`), checked the question could be answered from what `ops_lead` can see
  (`plan`, *answerable*), looked up the business's terms, then ran five queries.
- **KPI tiles and charts.** After the answer, a second model call (a smaller model, when one is
  configured) lays out tiles and charts. It may only reference results that have a receipt, and the charts read their numbers from
  those results, never from the model. Each chart's footer links to its source receipt.
- **The answer.** It names T07 at HORNSEA, with the lead-up in gearbox temperature and vibration
  before the critical gearbox fault.
- **The check.** `25/25 numbers traced`: every number in the answer was found in a result it cites.
  The turn took 24 s and produced 5 receipts.

Opening a step shows what the model sent, what qsp actually ran (here qsp has parenthesised the
`aj` the model wrote), the result, and its receipt:

![One step of the trace, expanded](img/04-trace-step.png)

Clicking any receipt opens the provenance inspector. qsp signs receipts with HMAC-SHA1 over a key
ring (`receiptkeys` in the policy's `config.csv`); the inspector asks qsp to verify the signature,
and shows who the query ran as, the row filter and partitions qsp applied, and the result and
policy hashes:

![The provenance inspector, signed and verified](img/05-receipt-inspector.png)

Without a key ring, receipts are still issued and kept, but marked unsigned.

## Business terms, and an honest check

*"Across 2026.10.01 to 2026.10.10, which turbine manufacturer looks worst on raw fault rate, and
is that fair once we control for calm vs gale wind regimes?"*

![The paradox answer: business terms, a bar chart and a heatmap](img/06-answer-paradox.png)

The model found two of the policy's business terms, `fault_rate` and
`fair_reliability_comparison`, and ran them (`term`) rather than writing the formulas itself. The
presentation step chose a heatmap for the two-key result: fault rate by manufacturer and wind
regime.

The check reads `28/32 numbers traced` and lists what it could not find in a cited result: the
14 m/s threshold, which came from the question, and two ratios the model worked out across
results. It shows what it could not trace instead of hiding it.

## What a user cannot see

The same database, signed in as `researcher`, a persona that cannot see repair costs, technicians
or warranty contracts. The Policy tab shows exactly what this user is granted; the hidden columns
are simply not there:

![The researcher's policy: granted tables and columns, and limits](img/08-policy-researcher.png)

Asked to run `select sum repairCostUsd by site from faults ...`, the model's `plan` came back
*blocked* before any query was written. The answer says which column is not permitted, lists what
the user can see in that table, and offers questions it can answer. No query ran, so no receipt:

![A plan blocked by policy](img/07-plan-blocked.png)

A permission refusal never gets a fix. agenticq only suggests names the user is allowed to read.

## Getting around

`Ctrl+K` / `⌘K` opens the command palette: actions, navigation, recent chats and suggested
questions.

![The command palette](img/09-command-palette.png)

On a phone the sidebar becomes a drawer, and the trace, results and composer reflow to the screen:

![The cockpit at phone width](img/10-mobile.png)

## Taking these screenshots again

The windfleet example lives in qsp (`di/qsp/examples/windfleet`). Build its database once, then
serve it as one of its personas (`ops_lead`, `northsea_eng` or `researcher`):

```sh
q ../qsp-mod/di/qsp/examples/windfleet/mkhdb.q ../qsp-mod/di/qsp/examples/windfleet/windfleetdb -q

q ../qsp-mod/di/qsp/bin/serve.q -p 5100 -U ~/.qsp/users.txt -gateway agenticq -export ops_lead \
  -db ../qsp-mod/di/qsp/examples/windfleet/windfleetdb -policy ../qsp-mod/di/qsp/examples/windfleet/policy &
.venv/bin/agenticq core &                                    # agenticq.toml pointed at localhost:5100
OPENAI_API_KEY=... .venv/bin/agenticq edge --user ops_lead
```

For signed receipts, give the policy a key ring: make one with
`` qsp.newreceiptkey`:/path/to/keys `` and add `` receiptkeys,`:/path/to/keys `` to its
`config.csv`. The path is a q symbol, so it must not contain characters such as `-`.
