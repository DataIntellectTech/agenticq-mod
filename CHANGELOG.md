# Changelog

`VERSION` follows semver.

## 0.1.0 - unreleased

The first version: agenticq on di.qsp 0.4.0.

### Restructured: point it at qsp

- **agenticq holds no data: it points at a qsp server.** The in-process mode (`-example`, `-large`,
  `-db`/`-policy`) is gone, and with it every way agenticq's process could touch data. The backend
  is one table of messages to a qsp server, as a gateway login. Whatever holds the data - an HDB in
  qsp's process, a gateway qsp evaluates at, an estate qsp's compiler plans across - is qsp's
  business, and agenticq is the same over each. Serve data with qsp-mod's `di/qsp/bin/serve.q`.
- **What was qsp's went to qsp.** The executor orchestration (plan at the compiler, run at the
  executor, finalize) is qsp's now: a compiler with `qsp.executors` answers a plain `execasr`.
  `locate` is a qsp call, evaluated wherever the data is. The cache (`di.qsp.cache`), the
  executor's `exec.q`, the gateway and ticker examples, the estate test setup and the eval scorers
  moved to qsp-mod. `-exec`, `-execlogin`, `-execpass` are gone.
- **One command, one config file.** `agenticq up | core | edge | doctor | test | eval`, from
  `agenticq.toml` (`agenticq.example.toml` lists every setting). `doctor` checks every connection,
  login and key the file names.
- **The agent runs on the server.** The browser's agent loop, its system prompt, compaction and the
  report designer moved into the edge (`agenticq.agent`), served on the websocket (`op: agent`,
  with an event per step, and `op: cancel`) and at `POST /api/agent` (JSON or server-sent events).
  The browser, the JSON api and the eval run the same loop; a conversation survives a closed tab;
  the page holds no prompt and calls no model. The raw model passthrough (`op: chat`) is gone:
  nothing sends a model a client's own prompt.
- **The prompt is domain-neutral.** What an agent should know of a dataset goes in a guidance file
  (`[agent] guidance`); `agents/guidance/equities.md` holds the market-data guidance the prompt
  used to carry.
- **The eval asks the server's agent** (`agenticq eval`), and writes the records qsp-mod's scorers
  read. `eval/chat_eval.mjs`, which loaded `chat.js` into Node, is gone.
- **The repository:** the q module in `di/agenticq/` (with `plan/` and `query/` split out of
  `init.q`), the Python package `agenticq` in `src/` (the edge, the agent, the command line), `ui/`,
  `agents/`, `tests/`, `deploy/` (a systemd unit, a container for the edge), `docs/`
  (architecture, operations, development, design-note, demo). `bin/ci.sh` runs every check.

### Calls: a desk you can see, monitors that keep running, boards handed to a colleague

- **The Desk tab.** Everything that runs for someone without them asking each time is in the
  sidebar: monitors (state, condition, last run and alert; pause, resume, edit, cancel), the last
  50 alerts with their receipts, background and scheduled analyses with their answers, and saved
  boards (open, delete, save the one on screen). A chip in the top bar counts the monitors running
  and flags unread alerts. The Files tab is now **Workspace**. The monitors dialog is gone; the call
  limit moved to the call's settings.
- **Monitors no longer pause themselves on a big result.** A monitor is evaluated on every row, up
  to `monitorrows` (10,000), not the 100 a result is cut to for the page - so a day by minute works,
  and `latest` is the real latest; a time series sends the chart its last 100 rows. One that fails
  says why: STOPPED on its chart, the reason in the Desk tab (qsp's refusal, the columns it has),
  and a toast, or on a call the voice. Row names match the page's (dates, strings), a stream pulse
  during a run reruns it, and a saved board reattaches its monitors instead of starting copies.
- **Hand a board to a colleague.** **Send** (or asking the voice) gives the board on screen, or a
  saved one, to another login with a note: the definitions, never the data. It waits in their Desk
  tab's *Shared with you*; opened, each query runs again as them under their own policy, with their
  own receipts, and they are told where their rows differ from the sender's - an escalation that,
  unlike a shared screen, cannot show anyone more than they may see. The edge checks the login exists
  (the core's new `isuser`). The one-to-one voice line between browsers (**Peer**) is gone: a phone
  or Teams call does that better.
- **Fixed.** The figure check passed any figure when a result held a zero (an infinite tolerance);
  receipts from monitors and the inbox no longer push the call's answers out of what is checked; an
  answer with no figures to check is spoken; report charts no longer vanish when price panes
  cannot apply; finished background jobs no longer hold a slot for a day; `serve`'s timer leaves a
  host's own `.z.ts` at its interval; an empty pulse login is refused.
- **`examples/run.sh`** serves the built docs site at `/docs/` on the example's port, without sign-in, and
  prints where. An example config's own `[edge] docs` still wins; unbuilt, it says how to build it.
- **`docs/voice-lab.html`**: 31 hands-on checks on the largeequities example - the call, INTC's
  quote-led gap, an algo ranking that reverses like for like, account A7's edge replayed with and
  without a reporting delay, a board recalculated for llmu4 and refused to llmu3, and a steward's
  policy rehearsal - with the answers to expect, checked through qsp, and a run log to export.
  `docs/voice-lab-classic.html` keeps the earlier 55 checks on the ticker example. Both labs have
  New run in the header, to clear the page's results.
- **`docs/investigations-internals.md`**: how the investigation room works - the recipe, the exact
  calculation behind each Challenge check, what-if and replay, how findings, watches and bound
  handoffs are stored and recalculated, the policy rehearsal's statuses, and the limits - worked on
  largeequities' algo ranking and account A7, with what the checks cannot show.
- **`docs/investigations-lab.html`**: whether the investigation room earns its place. Nine A/B tests
  run plain chat first and then the room on the same question, scored on right conclusion, minutes,
  trust and use again, with the answers to expect; eight negative tests; and a Decision chapter that
  applies the keep, cut back or drop rules to the run's results as they are scored.

### Models: one file names them all

- **One models file names every model.** agenticq ships `src/agenticq/models.json`; `[models] file`
  replaces it. Its `models` are the ones offered, in order, each with its url, key, whether it takes
  a reasoning effort and its list price. Its `use` names the model for each job: the chat's default,
  the presenter and critic, and the call's voice, speech and transcription. `[agent.roles]` and
  `[voice]` settings still win. This replaces four lists in code: the chat's models, the presenter,
  the voice defaults and `eval`'s prices. A file in the older flat format still reads as its models.
- **The chat's default model is gpt-6.2-sol**, and the GPT-6 models are offered (gpt-6.2-sol,
  gpt-6.3-astra, gpt-6.1-sol, gpt-6-luna) beside the GPT-5 ones. Before, nothing chose a default,
  so the chat took whichever model sorted first (gpt-5.4). On four q questions with known answers,
  run and checked in q, gpt-6.2-sol answered 6 of 8 right with a 1.8 s median, against
  gpt-5.4's 4 of 8 at 9 s.
- **Fixed: GPT-6 models were sent no reasoning effort.** Which models take one was decided by
  matching `gpt-5` in the name. The models file now says, and the name guess covers gpt-5 and later.

### Calls: GPT-Live, with a backend that works the board

- **The call's voice is GPT-Live** (`gpt-live-1.1`, the models file's `call`), in place of
  gpt-realtime-2.1. It listens while it talks and decides itself when to speak, so there is no turn
  detection to tune: the call settings' turn eagerness and microphone filtering are gone, and so is
  the call's speed. It costs $0.05 a minute while active ($0.02 on standby), plus the backend's tokens.
- **The call's tools moved to a backend model** (`call_backend`: gpt-6.2-sol), which GPT-Live hands
  anything about the data or the screen. The tools still run in the page; each result goes to the
  backend, and the backend returns the few facts the voice says. A finished answer goes to the
  backend too, which draws what was asked and returns the takeaway. The prompt is split in two: the
  voice's (how it talks, when it delegates) and the backend's (the procedures). **Reasoning** in the
  call settings is now the backend's effort, and changes mid-call.
- The conductor's cues are now Live's commentary and instructions, said in the voice's own words;
  the workspace's state goes to the backend; a chart image goes to the backend, which can see it.
  `POST /api/voice/call` takes JSON (`sdp`, `voice`, `effort`, `session`, `resume`) and the edge
  creates the session at `/v1/live/sessions`. `[voice] realtime_model`, `eagerness` and `noise` are
  replaced by `call_model` and `backend_model`.

### Removed

- **`examples/voice`, the standalone voice line** (its own server on :8095, phone line, narrator and
  word lists). It was the first test of agenticq by voice; calls are now in the chat itself
  (`src/agenticq/voice`, the edge's `/api/voice`).

### Fixed and hardened

- **A reopened chat lost its first question.** `answered` kept the answer among the chat's
  messages, and `savemessages` counted it as one of the client's, so it skipped the client's first.
  The answer now has a role of its own, and only a conversation's roles are counted.
- **Fixes over a remote qsp were written with qsp's default function list**, not the served
  policy's: agenticq now asks the server (`functions`).
- **agenticq never waits on qsp.** The users who may log in, the function list, the primer and
  qsp's health are read asynchronously on the timer; the login handler and `health` no longer make
  blocking calls.
- **Nothing a client sends becomes a symbol** (a symbol lives as long as the process): call names,
  term names, save formats, message roles and refused-query hashes (now guids). The edge passes
  each call only the arguments its schema names, MCP's too, and refuses `savemessages` from clients.
- **The store finds a row by its index**, not by scanning: keyed rows through a hashed index, a
  session's or user's rows through grouped columns, and a changed row is replaced column by column
  so the columns keep their attributes.
- **A synchronous call that gets no answer signals**, instead of returning `(::)`.
- **`/metrics`**: Prometheus counters from the edge (calls, agent turns, model requests by status,
  tokens).

### The gate, the reviewer, a designed report

- **No query runs unchecked.** `dryrun`, a new agenticq call (and tool), validates every step of a
  query or script and estimates it against the limits, running nothing: the first refused step comes
  back with qsp's fixes (each as the whole script), steps that only build on it are marked blocked,
  and a column named for a step is refused up front. The agent dry-runs every query before it runs
  it: a form qsp can fix is fixed and run with no model call; anything else goes back to the model
  as a refusal, with nothing run.
- **The agent is given qsp's primer again, and thinks.** Its system prompt carries the full primer -
  agenticq's method and qsp's on writing q it accepts - fetched each turn; since the restructure it
  had had agenticq's part only. A reasoning model (gpt-5.x, o-series) is sent a reasoning effort,
  `[agent] reasoning` (low by default: on the eval it scored best, at a third of medium's time) unless the
  chat picks one; it had been sent none.
- **OpenAI's Responses API** for OpenAI's own models (and any models-file entry with `"api":
  "responses"` or a `/responses` url): chat completions takes no reasoning effort with tools for
  gpt-5.4, so the agent was not reasoning at all. The gateway translates the agent's request and the
  reply; reasoning is carried from one tool call to the next statelessly (`store: false`, encrypted
  reasoning items sent back), within the turn. A provider that refuses an effort is remembered and
  not asked again. On the
  eval's first questions the agent went from 5 to 15 model calls and up to 6 refused queries a
  question to 2 or 3 calls and none. `max_steps` is 20, as it was.
- **A reviewer, opt-in** (`[agent] review`): a second model call holds the queries as qsp ran them to
  the question and the answer to the results, and flags what the reader must know. It may send an
  answer back (`revision_rounds`, default 0) - measured on the eval, a reviewer on the same model sent
  most answers back and the fixes made them worse, so it doesn't by default.
- The eval records the query behind the answer as it ran: qsp's fix applied, and a script as the one
  query qsp evaluated.
- **Report v2.** The presenter lays out a page: a headline, a scope line, sections of rows on a
  12-column grid, so prose sits beside the chart it explains; KPIs with sparklines; charts (bar,
  ranked bar, line, area, combo, scatter, heatmap, donut) with takeaway titles, captions, highlighted
  categories, labelled marks and reference lines, keeping the gradients and the glow; sortable tables
  with in-cell bars. The page is checked against the results and the answer's figures, repaired once,
  or replaced by a plain page. The browser shows the stages - answer, review, report - live, and a
  dry run as what it found.
- **The presenter lays out from templates, on a fast model, and is held to the answer.** Each chart
  kind is a template (`report_schema.CHARTS`) that writes the presenter's prompt and checks its page,
  so the two can't drift. Eight kinds added - candlestick, histogram, boxplot, waterfall, dumbbell,
  radar, treemap, funnel - and a stepped line and stacked area. Beside the existing check (nothing on
  the page the answer doesn't state), a page must now be complete: every figure the answer states is
  in its words or in a chart or table of its result, and the answer's own paragraphs holding any it
  left out are added, with no second model call. A page that fails its check is sent back once, then
  keeps what is sound (a bad block or KPI is dropped) rather than falling back to a plain page; slips
  with one meaning are put right without asking. The presenter defaults to `gpt-5.6-luna` without
  reasoning: about 9 s a page on four test questions, where GPT-5.5 took about 20. Why a page was
  sent back, completed or rejected is logged.
- **Report v3: an article, not a grid** (`report_doc.py`). Pages had become rigid boxes, and a page
  that failed its check fell back to the prose with every chart stacked at the end. Now the
  presenter places the analyst's answer by its numbered blocks, which reach the page word for word,
  and sets figures among them: `right`/`left` beside the paragraphs that discuss them (the text
  wraps around a figure, or sits beside it when it is shorter), `wide` or `column` between them.
  Paragraphs point at figures (`see`, `[[fig:id]]` as "Figure 2"); the opening is a lead, a caveat
  a note. Whatever the presenter leaves out goes back where it was, so no word of the answer is
  lost, and the check only drops what is wrong. With no presenter the plain page is an article too:
  each result's chart goes beside the paragraph that names its values, plotting the measure the
  answer talks about. Charts are calm: flat colour, no glow, no toolbox, marks kept inside the
  frame, a long category chart beside the text laid across. v2 pages (saved chats) still draw.
- A multi-role pipeline (planner, writers, fixer, analyst) was built and measured against this design
  and removed: it was slower, cost several times as much, and answered less.
- **Measured on GPT-5.5** (the 42-question surveillance set, its own scorers): **41/42**, $5.08,
  ~15 s a question, 97.7% of numbers traced to receipts ([docs/demo/comparison.md](docs/demo/comparison.md)).
- The roles' prompts are templates (`agent/prompts/`), filled strictly from the turn's context; model
  calls with JSON replies are repaired once (`agent/llm.py`). The default `[models] rpm` is 120.

### Sign-in, the logo, examples

- **A sign-in page** in place of the browser's basic-auth popup, with `[auth] users_file`: `/signin`
  checks the name and password against the users file and sets a signed, HttpOnly session cookie
  (`session_key`, `session_hours`). Failed sign-ins are throttled by name and address. Programs
  still use basic auth. A page request without a login is sent to `/signin`; the chat goes there
  when its session ends (401, or websocket close 4401).
- **https from the edge itself**: `[edge] tls_cert` and `tls_key`. `agenticq cert HOST...` makes a
  private CA, name-constrained to those hosts, and a certificate signed by it; `doctor` checks the
  files and the expiry.
- **Sign-in from a browser was refused as cross-origin**: `Referrer-Policy: no-referrer` makes a
  browser send `Origin: null` with a form. It is `same-origin` now.
- **A Sign out button** in the chat's topbar, for the signed-in user; `/signout` clears the cookie.
- **Data Intellect's logo** in the chat, the sign-in page, the favicon and the README, drawn from one
  vector for both themes.
- **Examples** in `examples/`: `run.sh equities` and `run.sh windfleet` start qsp's example and
  agenticq on it, with people to sign in as and questions for each (`agents/guidance/windfleet.md`
  is the wind fleet's guidance); `api/` has clients in Python (the agent, streamed), the shell and
  q; `production/` is the layout for a team (TLS, SSO with oauth2-proxy, systemd, Prometheus).
- **A documentation site for qsp and agenticq** (`docs/site/`): what each is and how they fit, where Python
  comes in, a real query traced from sign-in to signed receipt, and a reference generated from both
  codebases on every build - every exported function with its comment and examples from the docs, qsp's
  IPC calls, refusal codes and rules, the agent's tools, routes, commands and settings, a source browser,
  and all the markdown. `python3 docs/site/build.py` writes a site any web server can serve, with nothing
  from a CDN; the edge serves it at `/docs/`, without sign-in, when `[edge] docs` names it.
- **`run.sh ticker`: the estate, end to end.** agenticq on qsp's compiler for a kdb+tick stack: the
  compiler plans each query across two RDBs, an HDB and a reference process, the ticker's own gateway
  runs the sealed plans, and receipts are signed with the demo's key (`agents/guidance/ticker.md`).
- **Paths in `agenticq.toml` are taken from the file's directory**, so an example's config works
  from anywhere.

### Before the restructure

The first version: all of [docs/spec.md](docs/spec.md)'s agenticq, on di.qsp 0.4.0.

- **A step may not be named for a q keyword or function.** An agent named a step `sv`, and every
  later `10 sv x` became `10 (that step's query) x`, refused as "expression head is not a function:
  10" - a message about q it could not act on. It is now refused up front, saying to rename it.
- **The edge waits on agenticq without spinning.** PyKX's async connection polls in a loop while
  it waits (`await asyncio.sleep(0)`): a request agenticq took four seconds over cost four seconds
  of CPU, and a long query kept a core busy in the edge throughout. The edge now does its own
  socket I/O on asyncio streams, with PyKX only encoding and decoding.
- **With the data in its own process, serve.q sets a timeout and warns of no memory cap.** A query
  runs in agenticq's process there, and everyone waits while it does: `-T` defaults to 120 s, and a
  missing `-w` is warned of at startup, since only q's command line can set it. The banner shows
  both. q's `-T` cannot stop one long primitive (a sort of 200M floats ran 67 s under `-T 2`), so a
  query that must be stoppable runs in another process: `-qsp` or the compiler and gateways.
- **A script runs once.** Its steps ran one at a time, each later step re-running every earlier
  one inside it: an agent's ten-step script evaluated its four as-of joins some 36 times (310 s).
  Once every step is checked, the last line runs alone, the steps in it (4 s for the same script
  here, where it took 18 s). Only when that run fails as it is evaluated are the steps run one at
  a time, to say which one fails.
- **A script's steps are all checked before any runs.** qsp validates each step (nothing
  evaluated), and the first refused is answered with its step, line and statement, before the
  steps above it run. A mistake in line 6 of a 10-step script came back only after lines 1 to 5
  had been evaluated, every retry paying for them again. The chat's refusal card now shows the
  failing step and line, which the model already had.
- **agenticq answers IPC only.** Its HTTP server, websocket, MCP endpoint, basic auth, signout,
  Host/Origin checks and kurl model proxy are gone (`http/` is now `ipc/`): the edge service does
  all of it. HTTP and websocket requests to the q process are refused. serve.q loses `-user`,
  `-authheader`, `-proxies`, `-hosts`, `-models`, `-modeltokens` and `-modeltimeout` (they are the
  edge's `--user`, `--auth-header`, `--proxies`, `--hosts`, `--models`, `--model-tokens` and
  `--model-timeout`), and needs `-U`. The settings `user`, `authheader`, `proxies`, `hosts`,
  `models`, `modelrpm`, `modeltokens`, `modeltimeout` and `modelstuck` go with them.
- **The edge service (`edge/`, Python).** It is the production front door: HTTP, the browser's
  websocket, MCP (the official SDK's streamable HTTP), sign-in (a bound user, an SSO proxy's
  header, OIDC bearer tokens, or a users file) and the model proxy. It reaches agenticq over kdb
  IPC with PyKX, which runs unlicensed. agenticq answers it through a new entry point,
  `(`.agenticq.edge;op;user;payload)`, open to the logins in the new `edges` setting (`-edge`).
  Calls are answered by deferred response (`-30!`), so a slow query no longer holds every other
  user's request. Model requests time out under asyncio rather than kurl, and a hung provider fails
  only its own request.
- A model whose key variable is not set is said to be so: the server warns at startup for each,
  and a request to one fails with "no key for MODEL: VAR is not set in the server's environment"
  rather than being sent with an empty key, which the provider refused with a 401 that read as
  the user's fault.
- What a query sends back is bounded three ways: `rowcap` rows (now lists too, not only tables),
  `cellcap` items of a list in any one cell (default 20), and `resultbytes` of JSON (default
  256 KB), rows shed to fit. A by query that selected a column without aggregating it returned
  every value of the group in each cell, megabytes that pushed the conversation past a model
  provider's 8 MB request limit. A note says what was cut and why. The chat also trims any one
  tool output over 256 KB before sending the conversation to the model.
- The model proxy keeps its own deadline on each request (`modeltimeout` plus 5 s), enforced by
  the timer: kurl's own timeout was seen not to fire when the proxy was stuck, and one request
  waited 23 minutes past it. A request past its deadline fails as a 504 and counts towards
  `/healthz`; its answer, if it ever comes, is dropped.
- A models-file entry may carry `body`: fields agenticq adds to every request to that model,
  such as OpenRouter's `{"provider":{"sort":"price"}}` so an open-weight model is served by its
  cheapest host (a run was billed 2.4 times the listed price without it). They never replace a
  request's own `model`, `messages` or `tools`.
- The model proxy fails fast and says why: a request that gets no answer within `modeltimeout`
  (default 120 s, `-modeltimeout`) comes back at once as a 504 the chat shows, where it waited
  for 300 s three times over. `/healthz` reports the proxy down after `modelstuck` such requests
  in a row (default 2), so a supervisor can restart a process whose proxy has stopped getting
  answers, the failure only a restart was seen to cure.
- **Compile here, run where the data is.** `serve.q -qsp COMPILER -exec VIA=HOST:PORT`: with a
  compiler (`qsp.planner`) that holds only the policy, `query` asks it for a sealed plan, sends the
  plan to the executor the plan names (a gateway with `examples/ticker/exec.q`), and has the
  compiler finalize it for the receipt, or record the executor's refusal. The answer is
  `execasr`'s, so nothing above the backend changes. A plan of steps - a query over several
  processes - runs each step at the executor and evaluates the plan's glue on their values.
  From the websocket the whole of it is asynchronous - the plan, every step at once, finalize -
  so the process serves others while a query runs. The executor attests each result, and
  finalize takes the attested results, so the receipt is for what the executor returned.
  Tested end to end in `testexec/`.
- `-retention DAYS`, and a warning when the store - which holds the chat's query results - is
  under `$TMPDIR`. `check` loads no saved result over `checkmaxbytes`. MCP's `answered` tool. A
  closed chat leaves the list.
- The chat's brief gives each table's description from the policy. The primer and the chat's
  guidelines carry the answer rules: the defined figure first, a variant beside it; which series,
  benchmark or reading; one figure as one column; units as asked; rankings as tables; caveats that
  bear on the answer; near-miss symbols.
  [docs/production.md](docs/production.md); `examples/ticker` runs it on a kdb+tick estate.

- Sessions and turns, kept in a journal (`store/`) and passed to qsp as context, so qsp's audit log
  records the question each query was asked for.
- `plan`: whether a question can be answered from what the user can see.
- "switch user" in the chat with basic auth: `/signout` makes the browser forget its login.
- `query`, with fixes for refusals of shape, each validated by qsp before it is offered; fixes
  applied for clients in `autofixclients`; `didyoumean` (never the refused name), `tableswith` (the tables that have a refused column) and `repeat`.
- Receipts with every result, and workspaces: results saved as `.qdat`, csv, json or parquet,
  with their receipt, for users in qsp's `exportgroup`.
- `check`: each number in an answer matched to the results it cites - from the session, from
  qsp's kept receipt values, or from a saved copy whose hash matches. One step of arithmetic may
  take its two values from two results (a two-day total from two one-day queries), and dates
  written with a month name (24-25 Nov 2026, Nov 24, 2026) are not figures.
- `suggestions`, `alerts`, `metrics`.
- One port: the browser chat (moved from qsp's `examples/agents/browserChat`, now on a websocket,
  with model keys held server-side), MCP over HTTP, a JSON api and IPC. No Python.
- `bin/serve.q`, and its k4unit tests: 327 on 25 Nov 2026.
- On-demand `terms` search with IDF relevance scoring (`score`, `matched`), full `q`-example indexing, and `all: true` full-glossary pull; `plan` returns full top-matched term definitions and session focus-date scope directives.
- Mechanical fixes for SQL-style `by` after `from` (`nesting.by`) and reserved q keyword aliases (`columns.reserved`), plus `check` filtering of hyphenated window descriptors and inline formula spans.
- Evaluated on the 42-question surveillance benchmark; the current results are in [docs/demo/comparison.md](docs/demo/comparison.md).
- The browser cockpit redesigned: tool calls shown as an execution trace with per-step timings,
  a provenance inspector that verifies receipts with qsp, a grouped command palette, light and
  dark themes, and a phone layout. Still no build step, and nothing loaded from outside.
- [docs/showcase.md](docs/showcase.md), screenshots of real runs on qsp's windfleet example, and
  [docs/comparison.md](docs/comparison.md), agenticq beside the surveillance agent.
- From the first real browser session: a stray where is tried in every enclosing select, not just
  the nearest; fixes for a column in both select and by, and for `select[n;>;col]`; autofix only
  when exactly one fix is allowed; check reads no numbers out of receipt ids.
- Hardening: a login is refused when nothing checks its password (`-u`/`-U` or an earlier
  `.z.pw`), and `serve.q` will not start without a way to know the user; IPC answers this machine
  only unless `public`, as HTTP does; `user` with `public` is refused; `hosts` against DNS
  rebinding; `authheader` only from this machine or `proxies`; the gateway's `-pass` from
  `env:VAR`. IPC logins by policy users, refused before by a users cache that never filled, work.
- Bounded memory and no hung calls: `keepresults` per session, `sessionidle` sessions leave memory
  and reopen from the store, `calltimeout` fails unanswered qsp calls, and a callback that fails
  still answers its caller. The store finds a keyed row with one vector compare, and a turn's
  question is held by its session, not scanned for.
- `GET /healthz`, and `modeltokens`, a daily token budget per user. `POST /v1/chat`, which held
  the whole process while a model answered, is gone: the websocket does it without.
- Logs: one JSON line per event through KX's `kx.log` (`loglevel`, `-loglevel`), from every
  part of agenticq: calls with their time and refusal code, refused logins and requests, admin
  and model calls, failed qsp calls.
- [docs/gateway.md](docs/gateway.md) and `examples/gateway/`: qsp holding only the policy, in
  front of the gateway or HDB that holds the data, which evaluates the rewritten queries. No
  change to agenticq or qsp.
- `cache/`: results kept by the md5 of qsp's rewritten tree, in memory and on disk, for qsp's
  server. A query whose parts are all kept is answered by evaluating only what joins them.
- The cache's `watch` and `check`: each result kept with di.state fingerprints of what it depends
  on (the functions its tree calls, what they read, and `.Q.pv` for a range of partitions), taken
  where the query is evaluated. A result whose dependencies changed is evaluated again; one read
  from disk is checked first. `examples/gateway/data.q`, and `-watch` on its `policy.q`.
- `examples/gateway/bench.q`: replays a store's queries through qsp, with and without the cache,
  against data.q's own counters of what it evaluated. `-large` on data.q and policy.q.
- Scripts: a query written as named steps, each run alone first, then the last whole.
- `at`: where in a query q's own error is, found by evaluating each part on a sample. The `q.nyi`
  fix is applied for every client (`alwaysfix`).

Not yet: alerts for differencing (two aggregates differing by one constraint on a hidden column),
which need real sessions to set their thresholds.
