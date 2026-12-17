# di.agenticq: asking a qsp-policed kdb+ database, through an agent

agenticq gives people and LLM agents a way to ask questions of a kdb+ database policed by
[qsp](../../../qsp-mod/di/qsp/qsp.md), and get correct, traceable answers. This module is its q
core: it points at a qsp server, holds no data, and answers kdb IPC. Its edge (the repository's
`src/agenticq`) serves the browser chat, MCP, the JSON api and the agent.

qsp decides what each user may read. agenticq helps them get an answer within that:

- **plan** says whether a question can be answered from what the user can see, before any q is
  written;
- **query** runs q as the user. A refused query comes back with fixes qsp has already allowed,
  names the writer may have meant, and a warning if it was refused before;
- every result comes with a **receipt**, signed by qsp;
- **save** writes results to the user's own workspace, with the receipt beside them, for other
  tools;
- **check** looks for every number in an answer in the results it cites;
- **suggestions**, **alerts** and **metrics** tell an admin what agents struggle with, what looks
  like probing, and how well agents do.

Everything agenticq produces goes back through qsp as the same user. It can make an agent slower
or less helpful, never let it read more. [docs/architecture.md](../../docs/architecture.md) is how
it fits together; [docs/design-note.md](../../docs/design-note.md) is why.

## Run it

From the repository root, with one config file for agenticq's q process and its edge (the
repository's README and `docs/operations.md`):

```sh
q ../qsp-mod/di/qsp/bin/serve.q -p 5100 -U users.txt -example -gateway agenticq   # a qsp server
agenticq up                                                                        # agenticq.toml
```

or this process alone, pointed at a qsp server as one of its policy's gateway logins:

```sh
q di/agenticq/bin/serve.q -port 8090 -qsp localhost:5100 -login agenticq -U users.txt -edge edge
```

Each login, the edge's too, is a line of the `-U` file, `user:password`, the password as written: q's `-U` has no comments and no hashes.
`bin/serve.q` lists every option. It loads di.qsp (the library agenticq uses for parse trees and
refusal codes) from `QSPROOT`, else from beside di.agenticq, else from the `qsp-mod` repository
beside this one, and refuses one older than 0.4.0.

## In q

```q
agq:use`di.agenticq
agq.init[`backend`store`config!(([host:"qsp1";port:5100;login:`agenticq;pass:getenv`QSP_PASS]);"/var/agenticq";([workspaceroot:`:/var/ws]))]
s:agq.open[`alice;`ipc;`]
agq.ask[s;"what was NVDA's VWAP on 2026.10.08?"]
agq.plan[s;`tables`dates`syms!((enlist`trades)!enlist `price`size;2026.10.08;enlist`NVDA)]
r:agq.query[s;"select vwap:size wavg price from trades where date=2026.10.08, sym=`NVDA";()!()]
agq.saveresult[s;r[1;`receipt;`id];"nvda-vwap";`csv]
agq.check[s;"NVDA's VWAP was 135.42";enlist r[1;`receipt;`id]]
agq.serve[]                       / answer IPC on the port: q clients, admins and the edge
```

Every call answers `(1b;data)` or `(0b;refusal)`, the refusal a dictionary: `reason`, `rule`,
`code`, `kind` and `subject`, as qsp gives them.

| call | what |
|---|---|
| `init[d]` | `backend`, the qsp server - `([host;port;login;pass])`, logged in to as one of its policy's gateways; `store`, a directory; `config` (below). qsp must be 0.4.0 or later |
| `open[u;client;model]` | a new session - one conversation - for user `u` |
| `ask[s;question]` | a new turn: the queries until the next are asked for this question, and qsp records it with them |
| `answered[s;answer]` | the turn's answer, kept with the session |
| `close[s]` | end the session |
| `brief[s]` | what the user may read: qsp's `brief`, cached for a minute |
| `plan[s;needs]` | `needs`: `tables` (table -> columns), `dates`, `syms`. Each need's `verdict` - `ok`, `notgranted`, `outsidedates`, `filtered`, `nodata` - with `answerable`, the terms that fit, and an `estimate` of the read |
| `query[s;q;opts]` | the result's first `rowcap` rows, its row count, columns and types, `rewritten`, and a `receipt`. Refused: the refusal, `fixes` (each already allowed by qsp), `didyoumean`, `tableswith`, `repeat`, and for q's own errors `at`, the part that failed. `q` may be a script of named steps (see Scripts): `steps` lists each step's rows and receipt, and `step` names one that failed. `opts`: `autofix` (for a client in `autofixclients`), `save` (a file name) and `formats` |
| `term[s;name;args;opts]` | one of the business's terms, filled in with typed arguments and run |
| `saveresult[s;receipt;name;formats]` | the result to the user's workspace, as `name.qdat` and any of `csv`, `json`, `parquet`, with `name.receipt.json`. Only for a user in qsp's `exportgroup` |
| `folder[s;f]`, `files[s;f]`, `read[s;path;n]`, `remove[s;path]` | the workspace |
| `check[s;answer;receipts]` | each number in the answer: `matched`, `derived` (one step of arithmetic on two values) or `unsupported`, with the receipt and value, and a summary |
| `dryrun[s;q]` | a query or script checked and sized, nothing run: `steps`, each with its statement, whether qsp allows it (`code` and `reason` if not; `blocked` when it only builds on a refused step) and, all allowed, its `estimate` against the limits (`verdict` fits, large or toobig, `rows`); `ok`; and `refused`, the first refused step as `query` gives refusals, with `fixes` (in a script, each also as the whole script with that step replaced). A step or column named for a q function, a table, a column or another step is refused first. The gate the edge's agent puts every query through |
| `validate`, `estimate`, `explain`, `rules`, `history` | qsp's own, as the session's user |
| `suggestions[]` | candidate terms, as `terms.csv` rows plus `evidence`: queries agents answered only after refusals, or wrote deeply nested, generalised and grouped |
| `alerts[]` | probing patterns in the alert window: refusals naming many distinct hidden names (`hiddennames`), refusals and no answer (`stuck`), a gateway naming users outside its scope (`outofscope`) |
| `metrics[by]` | per `` `model ``, `` `client ``, `` `user `` or `` ` ``: turns, first-try admissibility, queries and refusals per turn, fix uptake, repeats, traced numbers, plan coverage |
| `purge[]` | delete workspace files past `workspacettl` |
| `serve[]` | take over the message handlers (below) |

## Fixes

A refusal of shape has one meaning-preserving correction. agenticq makes it, then has qsp
validate it as the user, and offers only what qsp allows:

| code | fix |
|---|---|
| `nesting.stray` | a where after a nested select's last constraint is moved out to a select it sits in, the nested selects in parentheses. Each enclosing select is a candidate, outermost first; qsp keeps the ones it allows |
| `columns.shadowed` | an alias that is also a name on the server is renamed, at its definition and every read |
| `columns.notinscope` | a column the query computes is carried out through the selects between |
| `q.nyi` | `exec`, `select[n]` or a sort on a partitioned table read through a plain select |
| `q.type` | `x within a b`, over two columns, written as two comparisons |
| `language.invalid` (`dup names for cols/groups`) | a column in both the select and the by is dropped from the select: the by returns it |
| `language.head` | `select[n;>;col]` written `select[n;>col]` |
| `partition.fullscan` | a two-sided partition constraint moved first (qsp's rewrite usually does this already) |

A refusal of kind `permission` never gets a fix, only `didyoumean`, from names the user can read.
`autofix` applies a fix only when qsp allowed exactly one: two allowed fixes are two readings of
the query, and which was meant is the writer's to say. A fix in `alwaysfix` (`q.nyi`) is applied
for every client: it changes how q reads the rows, not which.

**Where q's error is.** q names its error but not its place: to q a select is one primitive. For
a refusal of kind `runtime` (`q.type`, `q.length`, ...) agenticq asks qsp's `locate`, which
evaluates each part of the rewrite alone, innermost first, on the first 100 rows of each table it
reads, with the user's row filters in place - wherever the data is. The first part that fails comes
back as `at`, with a caret under it in the query:

```
'type in column y: size+sym
select x:avg price, y:size+sym by sym from trades where date=2026.10.08
                    ^
```

Only q's error and the query's own text come back, never a value. An error that needs more rows
than the sample (`wsfull`, `stop`) is not located.

## Scripts

A query may be written as named steps, then what they make. Steps go one to a line, or are
separated by `;`:

```
r1:select vwap:size wavg price by sym from trades where date=2026.10.08
r2:select bid:last bid by sym from quotes where date=2026.10.08
r1 lj r2
```

- **Every step is checked before any runs.** qsp checks each one as `validate` does (the rewrite,
  permissions, partition limits: nothing evaluated). The first refused is answered at once with
  its `step`, `line` and `statement`, `steps` empty and `checked` saying nothing ran, so a mistake
  in the last line costs milliseconds, not the work of the lines before it.
- **Then the last line runs once.** Each earlier step's name stands for that step's query, in
  parentheses, and qsp polices every step again inside it. `steps` names them.
- **Only a failure runs the steps one at a time.** When the last line fails as it is evaluated (a
  type error, a result too big), each step runs as a query of its own, so the one that fails says
  so by itself, with the steps before it that ran in `steps`.
- **A step used twice is evaluated twice.** `a lj select ... from a` holds `a`'s query twice.
- **A step may not be named for a table, a column, or one of q's own names** (`sv`, `xrank`,
  `til`, `select` ...). Its name would stand in for it: a step named `sv` turned every later
  `x sv y` into `x (that step's query) y`.

## How it is reached

agenticq answers kdb IPC only. Its own HTTP and websocket handlers refuse every request: the
browser chat, MCP, the JSON api and the agent are the edge's ([docs/operations.md](../../docs/operations.md)).

| message | from | |
|---|---|---|
| `(`.agenticq.edge;op;user;payload)` | an `edges` login | the edge, naming the user it signed in; `payload` a JSON string. `call` is answered by deferred response (`-30!`), so the process serves others while a query runs. The other ops: `tools`, `info`, `primer`, `fullprimer`, `usage`, `spent`, `health`, `download`, `subscribe` and `monitor` (below), and `isuser` - whether a login is one of the policy's users, so a board is sent only to someone |
| `(`.agenticq;call;args)` | a policy user, a `gateways` login, an `admins` login | q: a user is themselves, a gateway may name the user in `args`, an admin may make `suggestions`, `alerts`, `metrics` and `purge` |

The tools an agent is given (`brief`, `ask`, `plan`, `terms`, `query`, `term`, `save`, `answered`,
`files`, `read`, `check`, `validate`, `estimate`, `dryrun`, `explain`, `rules`, `primer`: 17) are
defined here, in `ipc/init.q`, and served by the edge to MCP clients; the edge's own agent is given
them less `dryrun` (it dry-runs every query itself) and those it records itself. The edge op
`fullprimer` gives the agent's primer: agenticq's method, then qsp's on writing q it accepts.

**Who.** Never an argument. The login, which must be one of the policy's users, a `gateways`,
`admins` or `edges` login, its password checked by `-u`/`-U` or a `.z.pw` installed before
agenticq: with neither, every login is refused, and `bin/serve.q` will not start without `-U`, nor
with an `-edge` login its `-U` file lacks. A call on a session is refused unless the session is the
caller's. agenticq answers this machine only unless `public` is set (an edge on another host).

## Configuration

| setting | default | |
|---|---|---|
| `rowcap` | `100` | rows of a result sent back; the full count is said |
| `monitorrows` | `10000` | rows a monitor's query may return: it is evaluated on all of them. More stops the monitor, asking for a coarser aggregate |
| `keepcells`, `keepresults` | `1000000`, `20` | a session keeps results this large, and this many of the newest, for save and check |
| `sessionidle` | 2 hours | an open session unused this long leaves memory; the store reopens it on its next call |
| `calltimeout` | 5 minutes | an asynchronous qsp call unanswered this long fails |
| `autofixclients` | none | clients that may have fixes applied for them |
| `maxfixes` | `2` | fixes applied to one query |
| `alwaysfix` | `q.nyi` | fixes applied for every client |
| `workspaceroot` | none | where workspaces are; none turns them off |
| `workspacettl` | forever | how long a saved file is kept (`purge`) |
| `checkmaxbytes` | 200MB | largest saved result check loads |
| `minsessions`, `minusers` | `3`, `2` | a candidate term must come from this many sessions and users |
| `alertwindow`, `alertnames`, `alertrefusals` | 1 hour, 10, 20 | probe alerts |
| `retention` | forever | store table -> how long its rows are kept |
| `port`, `public`, `gateways`, `admins`, `edges` | | how it is reached (above); `edges` are the edge service's logins |
| `loglevel` | `info` | one JSON line per event through `kx.log`: each call (user, call, session, ms, status, refusal code), refused logins, admin calls, failed qsp calls |

## Monitors

A monitor is a user's query, rerun as them through qsp - a fresh policy check and receipt each
time - with conditions to alert on. No connection owns it: it runs with no page open, and a page
the edge subscribes for (`(`.agenticq.edge;`subscribe;...)`, per signed-in user) is sent every
result and alert. The edge's `/api/monitor` and the call's `live_view` tool drive it with the edge
entry's `monitor` op, whose actions are `list`, `start`, `pause`, `resume`, `modify`, `acknowledge`, `cancel` (an `id`, or
`all`).

- **Limits.** Twelve per user; `every` 1-3600 seconds, `cooldown` 0-3600 between alerts.
- **What it watches.** `column`, a number column of the result, per row: each row named by `axis`
  as the page names it (`"2026-10-09"`, `"dark pool"`), one `row`, or only the `latest` by
  `axis`. Conditions: `above`, `below` (on crossing: it must come back before it alerts again;
  already past on the first run, it alerts then), `move_pct` from a per-row baseline that resets
  on each alert, `z_score` of the latest against the rows before (an ordered time series, four
  points or more), `leader` (which row is largest changes), and a `second` column with
  `and_above`/`and_below` for a compound alert.
- **Rows.** Evaluated on every row, up to `monitorrows`; the page is sent `rowcap` of them: the
  latest for a time series (`latest`, or a temporal `axis`), else the first.
- **Streaming.** With `stream`, a tickerplant pulse wakes it (the relay `agenticq up` starts for
  `[core] ticker`, logged in as a notification-only `pulseuser`); with no pulse it still runs at least
  once a minute. A pulse during a run reruns it after.
- **Failure.** A refusal (with qsp's reason), a missing or non-numeric column, or too many rows
  pauses that monitor with its `error`; `resume` clears it. Nothing else pauses one.
- **Kept.** Queries, settings, baselines and the last 100 alerts per user are checkpointed in the
  store (`monitors`), never the results; after a restart each runs again for a fresh result.

## The store

Sessions, turns, messages, queries, workspace actions, checks, model usage and alerts are kept in
memory and appended to one journal, `<store>/agenticq.log`, read back at `init`. A journal needs no
symbol enumeration, so agenticq never touches the database's `sym`. The store holds results too:
`messages` keeps the chat as the browser sent it, its tool results with up to `rowcap` rows of
each query's result. Give `-store` a protected directory (the default is under `$TMPDIR`, and
serve.q says so), and `-retention DAYS` to drop older rows when it opens; left out, everything is
kept.

## Layout

```
init.q        sessions and turns, the calls (each written once with a continuation), workspaces
              and check glue, the admin calls, serve and init
plan/         verdicts on a question's needs, term search, the estimate query - from the brief
query/        scripts, the result as sent (bounded), result lints, names a refusal might have meant
fix/          the fix transforms
check/        numbers in an answer, matched to results
work/         workspaces
learn/        term mining, probe alerts, metrics
store/        the journal
backend/      the qsp server: the ops, sync or async
ipc/          the calls and the tools, over IPC: q clients, admins and the edge
logs/         one JSON line per event
primer.md     the method an agent is given, before qsp's primer
bin/          serve.q, which starts it, test.q, which runs the tests, path.q, which finds di.qsp
test.csv      the tests, with test.q (fixtures)
```

## Tests

```sh
q di/agenticq/bin/test.q -q
```

They start three qsp servers on qsp's equities example, each configured differently, point
agenticq at them, and start an agenticq server of their own for the edge's entry point.
