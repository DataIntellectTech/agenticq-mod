# agenticq: development

Changing agenticq: where things are, the continuation model, the q traps that bite, adding a fix,
a call or a tool, and the tests. [architecture.md](architecture.md) has the parts;
[di/agenticq/agenticq.md](../di/agenticq/agenticq.md) the q API.

## Set up

```bash
uv venv -p 3.12 .venv && uv pip install -p .venv/bin/python -e ".[test]"
bin/ci.sh            # every check: python compiles, ui parses, the q tests, the edge's
bin/ci.sh --qsp      # ...and qsp's own suites
```

q needs di.k4unit on `QPATH` (kdbx-modules) for the tests, and di.qsp at `QSPROOT` or in qsp-mod
beside this repository (`di/agenticq/bin/path.q` finds it, before anything else on `QPATH`).

## The q module

| file | is |
|---|---|
| `init.q` | sessions and turns; every call, written once with a continuation (`briefk`, `plank`, `queryk`, `scriptk`, `savek`, `receiptk`, `checkk`, `termk`), and its sync wrapper; what qsp says of itself (refreshed on the timer); admin calls; `serve`, `init` |
| `plan/` | pure: `verdicts`, `termsfor`, `searchterms`, `basequery`, `qdates`, from a brief |
| `query/` | pure: `script` (`stmts`, `named`, `expand`), `shape` (a result bounded), `lintresult`, `didyoumean`, `tableswith` |
| `fix/` | the transforms: a refused query's parse tree or text corrected (below) |
| `check/` | `numbers` in a text, `valuesof` a result, `verdicts` |
| `work/` | workspaces, with every path checked to stay inside the user's folder |
| `learn/` | `candidates`, `alerts`, `metrics`, from the store's tables |
| `store/` | the journal: `open`, `add`, `change`, `rows`, `fetch` |
| `backend/` | the qsp server: `ops` (each a message), `call` (sync, or `.qsp.async`), replies, expiry |
| `ipc/` | `calls` (each: needs a session; a function of user, session, args, ax, k), the tools, the handlers |

**The boundary in code.** Nothing evaluates a user's query but qsp: every query, fix candidate,
term, estimate and locate goes through `backend` as the session's user. The per-user line on
receipts is agenticq's (qsp grants the gateway every receipt it issued): `receiptk`, `checkk` and
`savek` refuse a receipt that does not name the caller.

## Continuations

q is single-threaded, and agenticq must never wait on qsp while the edge waits on it. So every call
that reaches qsp takes `(...;ax;k)`: it does its work, calls `bk[op;args;ax;k2]`, and `k2` carries
on. `ax` is 1b from the edge - each qsp call goes asynchronously, its reply on `.z.ps` runs the
continuation - and 0b from q, where `sync[f;args]` runs it to the end and returns its answer (and
signals if it did not). `alln[calls;ax;k]` fans several qsp calls out and gathers their answers in
order (fix candidates validated, receipts fetched for check).

A continuation that needs more than eight values takes one dictionary (`cx` in `scriptk`, `fixed`):
a q function takes at most eight arguments.

## q's traps

1. **A dictionary takes its first value's type.** `r:()!()` given a dictionary becomes a keyed
   table; given a boolean, a boolean dictionary that refuses a string. Seed a mixed dictionary with
   `(enlist `)!enlist (::)` and drop the sentinel after (`ipc` does).
2. **JSON null is `0n`.** Test with `isempty` (`ipc`), short-circuited with `$[...]`: `null` of a
   string is a vector, and `if` refuses it.
3. **Never `set` a general list in KDB-X.** It writes a mapped format (`f#`, `f##`) that appending
   corrupts. The store writes a log through a handle, swaps it into place, and checks it with
   `-11!(-2;f)` before reading.
4. **q-SQL in a module resolves names in the caller's namespace.** Bind a module's table (or a
   list, like `chatroles`) to a local first: `m:store.rows`messages; cr:chatroles; select from m
   where role in cr`.
5. **A symbol is forever.** Never make one of what a client sends - a call name, a term, a format,
   a role, a hash. Compare text against the known names first (`ipc`), or use a guid (`hashof`).
6. **Attributes.** An appended row keeps `u#` and `g#`; a replaced row (`@[t;i;:;r]`) drops them.
   The store replaces a row column by column, which keeps them.
7. **A test that sets a root global can break later tests.** qsp refuses a column alias that is
   also a global's name (`columns.shadowed`), so `n:...` in a test row makes every later
   `select n:count ...` refuse. Keep test state under `.t.`.

## Adding a fix

Fixes live in `fix/init.q`, registered in `transforms` by refusal code:

| code | transform | on | fixes |
|---|---|---|---|
| `nesting.stray` | `stray` | tree | a where after a nested select's last constraint, moved out (each enclosing select a candidate) |
| `nesting.by` | `byafterfrom` | text | SQL-style `by` after `from` |
| `columns.shadowed` | `shadowed` | text | an alias that is a name on the server, renamed |
| `columns.reserved` | `reservedcol` | text | a q keyword used as an alias, renamed |
| `columns.notinscope` | `notinscope`, `sameupdate` | tree | a column lost between selects, carried out; one read in the update that makes it, split |
| `partition.fullscan` | `fullscan` | tree | a two-sided partition constraint moved first |
| `q.nyi` | `nyiwrap` | tree | `exec`, `select[n]` or a sort on a partitioned table, read through a plain select |
| `q.type` | `withincols` | text | `a within b c` over columns, as two comparisons |
| `language.invalid` | `dupnames`, `byafterfrom` | text | a column in both select and by |
| `language.head` | `sortsemi` | text | `select[n;>;c]` as `select[n;>c]` |

1. Write `[cx;x;s] -> (what it did;the new tree or text)`, or a list of them where the writer's
   meaning could be any of several. `cx` has `brief`, `fns`, `text`, `reason`.
2. Register it: `transforms[`family.reason]:enlist (fn;istext)`.
3. `candidates` does the rest: only kinds `shape`, `limit`, `runtime` (never `permission`); a tree
   must render as text that parses back to it; duplicates dropped. Then agenticq has qsp validate
   each as the user, and offers only those it allows.
4. Add tests to `test.csv`: the refusal, the fix offered, that qsp allows it, that it runs.

## Adding a call or a tool

1. Write it in `init.q` (with a continuation if it calls qsp) and add it to `serve`'s `F`.
2. Register it in `ipc/init.q`'s `calls`: whether it needs a session, and a function reading its
   arguments from JSON into q types.
3. A tool an agent may use: add it to `tooldefs` (name, description, JSON schema properties,
   required). MCP and the agent both read the tools from there; the edge passes a call only the
   properties its schema names. The agent files (`agents/`) are checked against the tools by
   `test.csv`.
4. A call clients make that is not a tool: add its arguments to `OTHER_ARGS` in `edge/app.py`.

## The agent

`src/agenticq/agent/`:

- `loop.py`: the turn - session, brief, conversation, ask; the model and tools up to `max_steps`,
  every query through the gate (`dryrun`, then run; qsp's fix for a refused form applied without a
  model); the optional review; the page; answered, check, savemessages - with an event for each step.
  It records the query behind the answer: the one whose result the answer's figures trace to.
- `prompt.py`: the system prompt (domain-neutral; a dataset's knowledge goes in `[agent] guidance`),
  carrying agenticq's method and qsp's primer; the tools the model is given; the conversation
  compacted for the wire (a model's reasoning items are sent back within their turn only).
- `llm.py`: model calls through the edge's gateway - usage, the reasoning effort (remembered when a
  provider refuses it), JSON replies repaired once.
- `review.py` and `prompts/`: the reviewer (opt-in) and the presenter, each a template filled
  strictly from the turn (`templates.py`); `report_schema.py` checks the presenter's page against the
  results and the answer's figures, and builds the plain page; `stats.py` describes a result.

The gateway (`edge/models.py`) speaks chat completions, or OpenAI's Responses API for an endpoint
ending `/responses` - translated both ways, so the agent has one format. The edge serves the agent on
the websocket (`op: agent`, events, `op: cancel`) and at `POST /api/agent` (JSON, or server-sent
events).

## Tests

| suite | runs | command |
|---|---|---|
| q | `di/agenticq/test.csv`, k4unit: three qsp servers on qsp's equities example (each configured differently), agenticq pointed at them, and an agenticq server for the edge's entry point | `q di/agenticq/bin/test.q -q` |
| edge | `tests/test_edge.py`: a qsp server, agenticq, the edge and a fake model provider; HTTP, the websocket, the agent (tools, receipts, check, report, events, cancel, persistence), MCP with the official client, the model gateway's failures, the eval | `.venv/bin/python -m pytest -q tests` |
| desk | `tests/test_desk.py`: saved boards, background and scheduled jobs and their limits, boards sent to colleagues (only to their recipient, definitions only, by name, bounds, an unknown login refused) - no network or model | in the edge's command |
| call board | `tests/desk_browser.js` in headless Chrome: charts, layers, replay, live views and monitors, the Desk tab, receipt pools, the figure check on a call | `python tests/run_desk_browser.py /path/to/chrome` |
| qsp | qsp-mod's suites, including the cache, locate and estate that came from agenticq | `q ../qsp-mod/di/qsp/bin/test.q -q` |

Beyond the call board fixture the UI is checked for syntax only (`node --check`); drive it in a
browser after changing it - `docs/voice-lab.html` lists the checks for a call, including a board sent
between two people whose policies differ.

## Logging

`logs/init.q`: `ev[level;event;fields]`, one JSON line through `kx.log`. Events: `call`,
`login.refused`, `admin`, `admin.refused`, `edge.refused`, `qsp.failed`, `callback`, `timer`,
`internal`, `journal.aside`. Logs carry no query text, question or result: those are in the store
and qsp's audit log, which have their own access.
