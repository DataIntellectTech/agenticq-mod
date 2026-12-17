# agenticq: architecture

How agenticq fits together: the rule it is built on, its three parts, a question's path through
them, what it needs from qsp, and its security. The q API is in
[di/agenticq/agenticq.md](../di/agenticq/agenticq.md); running it is in
[operations.md](operations.md); why it is built this way is in [design-note.md](design-note.md).

## The boundary

> **qsp decides and attests. agenticq advises and composes.**

Anything that decides what runs, rewrites a query, or vouches for a result is qsp's. Everything
else is agenticq's: planning, checked fixes, scripts, receipts kept and checked, workspaces,
learning, the agent. Whatever agenticq produces goes back through qsp as the same user, so a fault
in agenticq can make an agent slower or less helpful, but never let it read more.

Two consequences shape the whole system:

- **agenticq holds no data.** It reaches data only as messages to a qsp server, as a gateway login
  that names the user. A bug in agenticq's process cannot read unpoliced data, because there is
  none in it.
- **agenticq knows nothing of the data's topology.** qsp serves one HDB in its own process, or
  fronts a gateway it evaluates at (with its cache), or compiles plans for an estate's executors.
  To agenticq these are the same server with the same answers.

## The parts

| part | is | holds | does |
|---|---|---|---|
| **qsp server** | qsp-mod's `di/qsp/bin/serve.q`, or a compiler with executors | the policy, its receipt keys, the audit log; the data, or the way to it | rewrite, refuse, run, sign receipts, locate q's errors, estimate |
| **agenticq core** | the KDB-X module `di.agenticq`, served by `di/agenticq/bin/serve.q` | sessions and chats (the store), users' workspaces | plan, query (scripts, checked fixes), receipts, check, learning, the calls and their tool definitions |
| **agenticq edge** | the Python package `agenticq` (`agenticq edge`) | model API keys, in its environment; saved boards (`AGENTICQ_DESK_DIR`) | sign-in, HTTP, the browser chat, MCP, the agent (its loop, the gate, the reviewer, the presenter), the model gateway, metrics; on a call: the realtime voice session, the desk (`/api/desk`: saved boards, boards sent to colleagues, background and scheduled analyses) and the monitor stream |

`agenticq up` runs the core and the edge from one config file. The qsp server is its own process,
and often a different team's.

### The core (q)

```
di/agenticq/
  init.q       sessions and turns; the calls, each written once with a continuation; workspaces
               glue; receipts and check glue; admin calls; serve and init
  plan/        verdicts on a question's needs, from the user's brief; term search; the estimate query
  query/       scripts (named steps), the result as sent (bounded), result lints, did-you-mean
  fix/         the mechanical fixes: parse-tree and text transforms of a refused query
  check/       the numbers in an answer, matched to receipted values (matched, derived, unsupported)
  work/        per-user workspaces: qdat, csv, json, parquet, each with its receipt beside it
  learn/       candidate terms, probe alerts, metrics - from the store
  store/       the journal: tables in memory, appended to one q log, indexed by key
  backend/     the qsp server: the ops, sync or async, and its replies
  monitor/     server monitors: each a user's query rerun as them on an interval or a feed's pulse,
               its alert conditions, the results streamed to their pages; kept in the store
  ipc/         the calls over IPC - q clients, gateways, admins, the edge - and the tool definitions
  logs/        one JSON line per event, through kx.log
  primer.md    the method an agent is given, before qsp's primer
```

Every call that waits on qsp is written once, in continuation-passing style (`queryk`, `plank`,
`checkk` ...), and taken two ways:

- **from the edge**, asynchronously: each qsp call goes as `(`.qsp.async;id;msg)` and the
  continuation runs when `(`.qsp.reply;id;answer)` arrives. The edge's request is parked with
  `-30!(::)` and answered with `-30!(w;0b;json)`, so the process serves everyone else meanwhile.
  agenticq never blocks on qsp: even what qsp says of itself (its users, its function list, its
  primer, whether it answers) is refreshed asynchronously on the timer;
- **from q**, synchronously: `sync` runs the same function and returns its answer, and signals if
  the continuation did not run.

### The edge (Python)

```
src/agenticq/
  cli.py       agenticq up | core | edge | doctor | test | eval, from agenticq.toml
  edge/        app.py (routes, the guard, the websocket), auth.py (sign-in), qconn.py (the IPC pool),
               mcp_server.py (MCP, official SDK), models.py (the model gateway), metrics.py
  agent/       loop.py (the agent: its loop and the gate), prompt.py (its system prompt and tools),
               review.py (the reviewer and the presenter), prompts/ (their templates), templates.py,
               llm.py (model calls, JSON with repair), report_schema.py (the page, checked), stats.py
  eval.py      a question set asked of the agent, recorded for scoring
```

The edge reaches the core over a pool of kdb IPC connections on asyncio streams, one request in
flight on each (a kdb handle carries no request ids). PyKX only encodes and decodes, unlicensed. A
request waiting on the core costs no CPU.

**The agent runs here, once, for every client.** The browser chat, `POST /api/agent` and the eval
all run the same agent. So they answer alike, the conversation survives a closed tab, and the
model keys never reach a browser: there is no route that sends a model a client's own prompt.

## A question's path

```
browser ──{op:agent, question}──▶ edge: sign-in names the user
  agent: open (or resume) the session; brief; the conversation so far (messages); ask
  loop: one model with the tools, at most max_steps calls:
    model gateway ──▶ provider            (deadline, retries, rate and token limits, usage recorded)
    each query ──▶ the gate: core: dryrun ──▶ qsp: validate each step, then estimate it
                     refused, qsp has a fix for its form ──▶ the fix, dry-run, run - no model
                     refused or too big ──▶ back to the model as a refusal: nothing ran
                     passed ──▶ core: query ──▶ qsp: execasr as the user, with ctx (session, turn, question)
                         refused? ──▶ qsp: locate (where q's error is), brief ──▶ fix candidates
                                   ──▶ qsp: validate each as the user ──▶ only allowed fixes offered
                                       (or one applied, for a client allowed it)
                         ok ──▶ the result bounded (rows, cells, bytes), lints, the receipt
    events stream to the browser: stage, tool_call, tool_result, text, usage
  answer ──▶ reviewer: the queries that ran held to the question, the answer to the results
             ──▶ pass | revise (back to the loop once, with instructions) | flag (shown to the reader)
         ──▶ presenter (a fast model): the page from the chart templates, checked accurate and complete
             against the results and the answer (sent back once; gaps filled from the answer; or a plain page)
         ──▶ core: answered; check (every number in what the reader sees, against the receipts)
         ──▶ core: savemessages (the conversation, kept in the store)
```

## What agenticq needs from qsp

qsp 0.4.0 or later, over IPC, with agenticq as one of the policy's gateway logins:

| need | qsp gives |
|---|---|
| run a query as a user, with context | `(`.qsp.execasr;q;user;ctx)`: the result, what ran, a signed receipt; refused, the refusal as data |
| refusals an agent can act on | `code` (`family.reason`), `kind` (`permission`, `shape`, `limit`, `runtime`), `subject`, `reason`, `rule` |
| receipts | `receipt` and `verify` over the api; values kept for small results (`receiptcells`) |
| what a user may read | `brief`: tables, columns, types, descriptions, row filters, dates and values, limits, terms, `export` |
| checks without running | `validate`, `estimate`, `explain`, `rules`, `history` |
| where q's error is | `locate`, evaluated wherever the data is |
| fixes written as q | `functions` (the whitelist), and di.qsp loaded as a library for its parse trees and renderer |
| no waiting | `(`.qsp.async;id;msg)`, answered `(`.qsp.reply;id;answer)`; a compiler answers execasr by deferred response |
| terms with arguments | `term`, typed arguments substituted as literals |
| export permission | the policy's `exportgroup`, reported as `export` in `brief` |
| gateway scope | a gateway login limited to the members of one group (`users.outofscope`) |

## The store

Sessions, turns, chat messages, queries, workspace actions, checks, model usage and alerts are
tables in memory, appended to one journal, `<store>/agenticq.log`. It is a q log file, read back at
start with `-11!` and moved aside, not read, if it is not whole. Keyed rows (sessions, turns) are
found by a hashed index, and lookups by session or user read only their rows (`g#`). `retention`
drops older rows when the store opens, and rewrites the journal with the rest.

The store has one writer: run one core per store. A standby can replay the journal to take over.

## Security

**Trust.** qsp is the enforcement point. agenticq is trusted to name the right user, and to
compose; the edge is trusted to authenticate. Model providers and the models are not trusted with
anything but the prompts they are sent.

| threat | defence |
|---|---|
| an agent reads what its user may not | every query, fix, term and estimate goes through qsp as the user; a `permission` refusal gets no fix, only names the user can read |
| prompt injection asks for more | nothing in a conversation changes who the tools run as; the user is the login, never an argument |
| one user reads another's results | sessions are their user's own; receipts, checks and saves are refused unless the receipt names the caller (qsp grants the gateway every receipt it issued: agenticq holds the per-user line) |
| a forged login | the core takes only its policy's users, its gateways, admins and edges, with passwords checked by `-U`; the edge signs people in (SSO header from known proxies, OIDC bearer tokens, a users file), checks Host and Origin, and answers this machine only unless public |
| the model keys | in the edge's environment, named `env:VAR`; never in a file, a command line, or a browser |
| a client spends the models on its own prompts | no route sends a model a client's prompt: the agent builds every request |
| a path out of a workspace | names from a fixed set of characters; every path resolved, links and all, and refused unless inside the user's folder (mode 0700) |
| memory growth from client input | q never makes a symbol of a call name, term, format, role or query hash a client sends, and the edge passes each call only the arguments it declares |
| a slow or hung model | one deadline per request in the edge; `/healthz` reports the gateway down after requests in a row go unanswered |
| a slow or hung qsp | every async qsp call fails after `calltimeout`; nothing in the core waits on qsp |

**Not defended here:** injection carried in the data itself (results go to the model as data; the
model decides what to make of them), and a compromised qsp (it is the enforcement point).
