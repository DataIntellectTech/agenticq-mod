# The equities desk at scale: qsp-mod's largeequitiesdb

The same kind of equities business as [`equities`](../equities/), but at scale: trades, quotes,
depth of book and orders from 2026.04.24 to 2026.10.08 (12GB), with accounts, instruments, traders
and venues as reference data. Its policy gives the surveillance agent's personas the access they
had in qsp's own agent tests, so the surveillance questions can be asked like for like - and each
persona is refused what it may not see.

```bash
examples/run.sh largeequities     # then open http://localhost:8084/, password demo
```

The database isn't built by this repository: `run.sh` serves qsp-mod's
`di/qsp/examples/equities/largeequitiesdb` under `di/qsp/examples/equities/policylargeequitiesdb`
(or the database `LARGEEQUITIES_DB` names). Without it, run [`equities`](../equities/).

## How it's put together

Agents at scale: the same agenticq answering people in the browser and agents from programs, each
as the person it acts for.

```
 browser ── edge :8084 (sign-in) ──┐
                                   ├── core :8094 ──(as the person)──▶ qsp :5130 ── 12GB HDB
 agents ─── edge :8184 ────────────┘
            X-Agent-User: llmu2
```

- **Two edges, one agenticq.** People sign in on 8084. Agents use 8184, which takes the user from
  the `X-Agent-User` header (`agenticq edge --auth-header`), the way an agent platform behind a
  trusted gateway would. That edge answers this machine only: a header naming a user is trusted only
  from the proxy that set it. Either way qsp sees the person, so an agent acting for `llmu1` is
  refused what `llmu1` is.
- **Models compared.** [`agents.sh`](agents.sh) asks qsp's surveillance questions through the agents'
  edge with each model you name, and [`compare.py`](compare.py) sets them side by side: answered,
  refused, how many figures the check traced to a receipt, the time and the tokens.

  ```bash
  examples/largeequities/agents.sh                            # gpt-5.4-mini against gpt-5.4, six questions
  QUESTIONS=22 examples/largeequities/agents.sh gpt-5.5 gpt-5.6-luna
  ```

  The runs are kept in `~/.agenticq/examples/largeequities/runs/`. Whether the answers are *right*
  is the scorers' job: qsp-mod's `di/qsp/examples/agents/eval/agenticq/` grades a run against the
  true answers ([eval/](../../eval/)).


## Who sees what

| person | role | what they can read |
|---|---|---|
| `llmu1` | external research | volume and top of book: trades (time, sym, size) for VOD and MSFT only, quotes (bid, ask) |
| `llmu2` | everything | all of trades, quotes, orders, depth and the reference data |
| `llmu3` | market data, anonymised | trades, quotes, orders and the top level of the book, with no client, trader or venue |
| `llmu4` | entitled names | trades and orders for the names this user is entitled to |
| `desku1` | the CASH desk | the CASH desk's orders, with their accounts and traders |
| `qspaudit` | audit | qsp's own decision log: who asked what, and what qsp did |

Every query must name its dates (the policy requires a partition), and a result is capped at a
million rows.

## Things to ask

- As `llmu2`: *"Which traders had the most cancelled orders in September, and how does that compare
  with their fills?"* - then the same as `llmu3`, who is refused the trader and told what to ask instead.
- As `llmu1`: *"What was MSFT's daily volume in August?"*, then *"and NVDA?"* - refused, with the
  names this persona may see.
- As `llmu4`: *"Which of my names traded the most notional last week?"* - the rows are cut to the
  user's entitlement before the query runs.
- As `desku1`: *"How many CASH desk orders were rejected each day in July?"*
- As `qspaudit`: *"Who was refused the most in the last hour, and for what?"* - after asking a few
  of the above as the others.

## What to look for

The same agent, the same guidance (`agents/guidance/equities.md`) and the same tools as `equities`:
only the policy and the size of the data change. Watch the receipts on a five-month question - the
query qsp ran, as that person, with the rows it read - and the refusals, each with its fix.
