# A kdb+tick estate: qsp's ticker example

The whole path, end to end. A person signs in to agenticq's page and asks a question. The agent
writes q, and agenticq sends it to qsp's **compiler**, which holds the policy and a catalogue of
where each table's rows live, but no data. The compiler rewrites the query as that person, splits it
across the processes that hold the rows, and seals each part as a plan. The ticker's own gateway
runs the plans on the RDBs, the HDB and the reference process, and attests what each returned. The
compiler joins the parts and signs a receipt. qsp is nowhere in the data path, and the ticker's
processes run as they are, plus one handler on the gateway.

```
 browser ── agenticq edge ── core ──(execasr, as the person)──▶ compiler :5020   policy, catalogue, keys
 (sign in)   (agent, page)                                        │ rewrite, split, seal
                                                                  ▼
                                                        gateway :5023 (the ticker's gateway + exec.q)
                                                    rdb1 :5011   rdb2 :5016   hdb :5012   reference :5018
                                                     trade        orders        history     instruments
                                                     quote        routes                    clients, venues
                                                     (today)      execs (today)             algos
```

## How it's put together

This is the shape for an estate you already run: data spread over many processes, and a gateway in
front of them that you don't want to replace.

- **The compiler** (qsp-mod's `examples/ticker/compiler.q`, on 5020) holds the policy, a catalogue
  of which process holds which table's rows (today on the RDBs, history on the HDB), and the key it
  seals plans with. It has no data and runs no queries.
- **The estate's gateway** (5023) is the ticker's own, plus qsp's `exec.q`: it runs a plan only if
  the compiler's seal checks, and attests what each process returned.
- **agenticq** is the same as in every other example. It talks to the compiler as if it were any
  qsp, so nothing in agenticq knows the estate is spread out.
- Every process runs in a screen session (`screen -ls`, `screen -r rdb1`).

## Run it

Needs the ticker stack checked out at `~/projects/ticker` (or `TICKER`), and qsp-mod beside this
repository.

```bash
export TICKER=~/projects/ticker
q ../qsp-mod/di/qsp/examples/ticker/backfill.q -q        # its history, once, if the HDB is empty
examples/run.sh ticker                                   # then open http://localhost:8082/, password demo
```

`run.sh ticker` starts whatever isn't already up, in order: the tick stack (qsp-mod's
`examples/ticker/run.sh`), then the compiler and its gateway (`demo.sh`). When you stop it, it stops
what it started and leaves alone what was already running. Every login is in the ticker example,
password `demo`, with its keys: a demo only.

## Who sees what

| sign in as | sees |
|---|---|
| `trader1` | all market and reference data; orders, routes and fills of clients C1 and C2 only |
| `trader2` | the same, for client C3 only |
| `tca1`, `tca2` | everything but who the client is: no `clientId`, no `clients` |
| `delayed1` | `trade` and `quote`, nothing from the last 15 minutes; `instruments`, `venues` |
| `llm1` | history only, nothing from today; execution data without the client |
| `comp1` | everything, including who covers which client |

## Things to ask

**As `trader1`**
- *How did my clients' fills split between lit venues and the dark pool today?* `execs` today
  (rdb2), joined to `orders` (rdb2) and `venues` (reference): one question, two processes, and only
  C1's and C2's fills, by qsp's row filter.
- *What was the slippage against arrival by algo, yesterday and today?* History from the HDB and
  today from rdb2, joined to `algos` on the reference process.
- *What's my share of market volume by venue today?* The market's prints on rdb1 against this
  trader's fills on rdb2.

**As `tca1`**
- *Which algo had the worst implementation shortfall this week?* The `implementation_shortfall`
  term, by day.
- *Which client paid the most in fees?* Refused: the client is hidden from this role. The agent says
  so, and answers by algo or venue instead.

**As `llm1`**
- *What did AAPL trade at today?* No rows: this role sees history only, so qsp filters today out
  (the receipt's rewrite shows the filter). The agent says so, and gives the latest day it can see.

**As `delayed1`**
- *What's the latest quote in NVDA?* Answered, but at least 15 minutes old: the receipt's rewrite shows the time filter.

## On a call

With `OPENAI_API_KEY` set, the phone button beside the mic starts a call. Today's data keeps arriving,
so this is the example for **live views** - a chart that reruns its query as you, every few seconds,
each update with its own receipt - and for being told when something happens:

- As `trader1`: *"Show me today's volume by venue, and keep it live."* - the chart moves as trades
  arrive, and with nothing else asked you hear when a venue takes the lead.
- *"Put NVDA's price by minute up next to it, and tell me if it moves half a percent."* - two live
  views; the voice breaks in with the new price and the one it moved from. Or name a level: *"tell me
  if the dark pool goes above"* a figure you pick.
- *"Brief me on my clients' fills today."* - a walk-through: a few views on the board, spotlighted one at
  a time as the voice tells the story. Cut in with a question; it picks up again after.
- As `delayed1`, the same live view runs fifteen minutes behind: the policy applies to every update.
- *"Send this to trader2 - tell them to look at the dark pool."* - the board goes to `trader2`'s Desk tab
  as definitions, not data. Opened, every view runs as `trader2`, who covers client C3 only, so they see
  their own rows - and are told how many fewer than you saw.

Every monitor, alert, background result and saved board is in the sidebar's **Desk** tab; the chip in
the top bar counts the monitors running and flags new alerts. `docs/voice-lab.html` is a test guide
for all of this on this example, with the answers to expect.

## What to look for

- **The receipt.** Open a figure's receipt in the page's Inspector: the query as asked, what ran as
  this person (with their row filter), and the receipt's `kid` and `sig`, signed by the key in
  `keys/receipts/`. The check of every number in the answer traces to these receipts.
- **The split.** A question over today and history becomes parts on rdb2 and the HDB, run at
  once, and joined by the compiler; the reference tables come from the reference process.
- **The estate as qsp sees it.** In q, as the gateway login:
  ```q
  h:hopen `:localhost:5020:gateway:demo
  h(`.qsp.api;`estate)                    / each table: which process, which dates, how many rows
  h(`.qsp.api;`history;`trader1;10)       / the last 10 queries run as trader1, from any client
  ```
- **Nothing but sealed plans.** The gateway runs only what the compiler sealed: send the gateway a
  plain query as the compiler's login and it's refused.

The guidance the agent carries for this data is `agents/guidance/ticker.md`.

## Server subscriptions

Start with `examples/run.sh ticker`. The example sets `[core] ticker = "localhost:5010"`.
The `agenticq up` launcher runs an isolated q subscriber next to the core with
a temporary notification-only login. Give the relay access only to a trusted
tickerplant. The relay consumes the raw feed via `.u.sub` and sends a constant
pulse to the core on updates or end of day. No market rows travel on that link.
The core coalesces pulses at each subscription's interval and sends the original
query through qsp as its owner. The browser receives signed results through a
dedicated q IPC stream and the edge WebSocket. The server evaluates alerts even
without any browser attached.

- Ask for a streaming monitor to use the relay. A pulse wakes all due streaming
  queries. This is snapshot monitoring, so a move that reverses between samples
  can be missed. A quiet or disconnected feed falls back to a refresh after
  60 seconds or the selected interval, whichever is longer. Leave streaming off
  for a fixed interval, including for clock-dependent queries.
- Use a single qSQL aggregation, ideally one row per symbol or an ordered time
  series. A monitor is evaluated on every row, up to 10,000 (a day by minute is
  fine); its chart shows the latest 100. A refusal, a missing field or more rows
  than that stops the monitor: its badge says STOPPED, the Desk tab gives the
  reason, and on a call the voice says so. Fix the source, then resume it, or
  cancel and replace it.
- The Desk tab shows status and the last 100 alerts. Pause or cancel by ID,
  group or explicitly all. A paused subscription still occupies one slot.
  Twelve subscriptions per login can run independently of the eight board slots.
  The core saves queries, settings, baselines and recent alerts in its private
  store on control changes and alerts. Protect that directory like the chat store.
  After a restart the core reloads the last checkpoint and obtains fresh results.
  Cancel test subscriptions when finished. Calls, dashboards and scheduled
  analyst briefings have their own lifetimes.
- For a standalone core, no relay starts automatically. Use interval mode or
  run the stack with `agenticq up` and the ticker setting. Do not set the pulse
  login to an existing edge or policy user.
