# agenticq: operations

Running agenticq: its config file, signing people in, the models, deployment, monitoring and the
store. [architecture.md](architecture.md) has the parts and how they fit.

## What runs

| process | started by | listens |
|---|---|---|
| a qsp server | qsp-mod: `q di/qsp/bin/serve.q ...` (or a compiler with executors) | kdb IPC, e.g. 5100 |
| agenticq's core | `agenticq core`, or `agenticq up` | kdb IPC, `[core] port` (8090) |
| agenticq's edge | `agenticq edge`, or `agenticq up` | HTTP, `[edge] port` (8080) |

`agenticq up` starts the core, waits for it, runs the edge, and stops the core when the edge stops.
Run it under a supervisor (`deploy/systemd/agenticq.service`).

## The config file

One TOML file for both processes, `agenticq.toml` (`-c FILE`, or `$AGENTICQ_CONFIG`).
`agenticq.example.toml` lists every setting. A secret is never written in it: `"env:VAR"` names the
environment variable that holds it.

| section | settings |
|---|---|
| `[qsp]` | `address` (host:port), `login` (a gateway login of the policy), `password` |
| `[core]` | `port`, `users` (q's `-U` file), `store`, `retention_days`, `workspace`, `autofix`, `admins`, `public`, `q` |
| `[edge]` | `port`, `login` and `password` (its login at the core), `public`, `hosts`, `base_url`, `tls_cert`, `tls_key`, `core_host`, `ui` |
| `[auth]` | one of `users_file` (+ `session_key`, `session_hours`), `user`, `header` (+ `proxies`), `oidc_issuer` + `oidc_audience` |
| `[agent]` | `guidance` (a markdown file about the data), `max_steps`, `reasoning`, `review`, `revision_rounds`; `[agent.roles]` the reviewer's and the presenter's models |
| `[models]` | `file`, `timeout`, `retries`, `rpm`, `tokens_per_day` |

`agenticq doctor` checks what the file names: q on PATH, di.qsp found, the users file's mode and its
edge line, qsp's answer to the gateway login, that every policy user can log in, the core's answer
to the edge login (when running), and the model keys.

### Logins

The users file (`[core] users`) is q's `-U` format: `user:password` lines, and nothing else. q has no
comments here: it reads every line as a login, so a line `# the password is demo` is a user named
`# the password is demo` with the password ` demo` (`doctor` fails on one). KDB-X's `-U` takes the
password as written. The edge's sign-in (`[auth] users_file`) also accepts the password's md5 (32 hex
characters), so a person whose line holds an md5 signs in at the browser and the api with the
password, but over q IPC only with the md5 itself. Service logins (the edge's, agenticq's at qsp)
are plain. It needs:

- every user of the policy who will use agenticq (the core admits only its policy's users);
- the edge's login (`[edge] login`, `edge` by default), whose password is in `EDGE_PASS`;
- any `[core] admins` logins.

The qsp server has its own `-U` file. agenticq's gateway login (`[qsp] login`) must be in it, and in
the policy's gateways (`serve.q -gateway agenticq`, or `gateways.csv`). Scope it to the group of
users agents act for (`gateways.csv` `users`), so a compromised agenticq cannot name anyone else.

## Signing in

The edge decides who a request is from, in one way:

| `[auth]` | for | the user is |
|---|---|---|
| `user = "U"` | one person on their own machine | `U` for every request (this machine only) |
| `header = "H"`, `proxies = [...]` | the browser, behind your SSO proxy (oauth2-proxy, an ingress) | the header, taken only from the proxies |
| `oidc_issuer`, `oidc_audience` | MCP clients and APIs with bearer tokens | the token's `oidc_user_claim` (default `preferred_username`), checked against the issuer's keys |
| `users_file` | development, small teams | a browser: the name given at the sign-in page. A program: basic auth. Both against the users file |

With `users_file`, a browser that is not signed in is sent to `/signin`, a page of the edge's own
(never the browser's basic-auth popup). A good name and password there sets a cookie, `agq_session`:
HttpOnly, SameSite=Lax, Secure when the edge is served over https, signed with HMAC-SHA256, and
lasting `session_hours` (12 by default). The cookie names the user; each request also checks that
they are still in the users file, so removing a line signs them out. Sign-in is throttled: 10
failures for a name from one address in 5 minutes, or 50 from one address, and that address waits.
The chat's **Sign out** button clears the cookie (`/signout`). The cookie key is `session_key`
(`"env:AGENTICQ_SESSION_KEY"`); without it each edge makes its own at start, so a restart signs
everyone out and two edges behind one name do not accept each other's cookies.

With OIDC, `/.well-known/oauth-protected-resource` publishes MCP's OAuth metadata, and a request
without a token gets the challenge MCP clients follow. Every request is also checked: the caller is
on this machine unless `[edge] public`; the Host is localhost or one of `hosts` (DNS rebinding); the
Origin is absent or the edge's own. Responses carry a strict CSP and security headers.

## The models

Every model name agenticq uses is in one models file. agenticq ships one,
[`src/agenticq/models.json`](../src/agenticq/models.json), used with `OPENAI_API_KEY`; `[models] file`
replaces it:

```json
{"use":    {"chat": "gpt-6.2-sol", "presenter": "gpt-5.6-luna",
            "call": "gpt-live-1.1", "call_backend": "gpt-6.2-sol",
            "speech": "gpt-4o-mini-tts", "transcribe": "gpt-transcribe"},
 "models": {"gpt-6.2-sol": {"url": "https://api.openai.com/v1/responses", "key": "env:OPENAI_API_KEY",
                            "reasoning": true, "price": [2.0, 0.1, 10.0]},
            "z-ai/glm-5.3-flashx": {"url": "https://openrouter.ai/api/v1/chat/completions",
                                    "key": "env:OPENROUTER_API_KEY", "body": {"provider": {"sort": "price"}}}}}
```

- **`models`** are the ones the agent may call, offered in the chat in this order.
  - `url`: chat completions, or OpenAI's Responses API (a url ending `/responses`, or
    `"api": "responses"`). A reasoning model needs the Responses API to think while it calls tools; the
    gateway translates to and from it.
  - `key`: `env:VAR`.
  - `reasoning`: whether it takes a reasoning effort. Left out, it is guessed from the name (gpt-5 and
    later, o-series).
  - `price`: list price per million tokens (input, cached input, output), for `agenticq eval`'s cost
    when the provider reports none.
  - `body`: fields added to every request to that model, such as a router's provider preferences.
- **`use`** says which model does each job:
  - `chat`: the chat's default (else the first model).
  - `presenter` and `critic`: the roles (else the chat's).
  - `call`: the call's voice, a GPT-Live model; `call_backend`: the Responses model it hands the call's
    tools to. Both go to `[voice] url` with its key, so the backend must be an OpenAI model.
  - `speech` and `transcribe`: an answer read out, and the mic's transcription.

  A file's `use` is laid over the shipped one, so a file of models alone keeps the shipped call.
  `[agent.roles]` and `[voice]` settings win over both.

A file in the older format, `{"name": {...}, ...}`, is read as its `models`. Without a file and
without `OPENAI_API_KEY`, no model is offered. `agenticq doctor` checks the file, its keys, and that
the chat's and the roles' models are offered; the edge prints which file it read.

- **Deadline:** `timeout` seconds covers connect, send, wait and read together.
- **Retries:** a request that could not connect, or got 429/502/503, is retried with backoff
  (`retries`), within the deadline. A 429 that says the account has no credit is not.
- **Limits:** `rpm` requests per user per minute; `tokens_per_day` per user (0: none), counted in
  the core's store.
- **Health:** `/healthz` reports the gateway down after requests in a row go unanswered.

## The agent

`[agent] guidance` is a markdown file the roles' prompts carry: the data's terms of art, its traps,
its conventions. The core is domain-neutral; this is where a dataset's knowledge goes.
`agents/guidance/equities.md` is the one for market data.

The agent is one model with agenticq's tools, in a loop of at most `max_steps` calls. Around it:

- **The gate:** every query is dry-run before it runs - each step validated, then estimated against
  the limits. A form qsp can fix is fixed with qsp's own fix and run, with no model call; anything
  else goes back to the model as a refusal (the failing step, its reason, the fixes, the sizes), and
  nothing has run.
- **The primer and reasoning:** the agent's system prompt carries agenticq's method and qsp's primer
  on writing q it accepts; a reasoning model (`"reasoning": true` in the models file) thinks at `reasoning` (low by
  default) unless the chat picks an effort.
- **The reviewer** (`review = true`, off by default): a second model call with its own prompt
  (`prompts/critic.md`) holds the queries as qsp ran them to the question, and the answer to the
  results and the number check, and flags what the reader must know. `revision_rounds` lets it send
  an answer back; on the eval, with the same model reviewing, that made answers worse.
- **The presenter** (`prompts/presenter.md`) lays the answer out as a page: sections of rows on a
  12-column grid, charts and tables drawn from the receipts' rows. It only lays out: each chart is
  written from a template for its kind (`report_schema.CHARTS`: bar, hbar, line, area, combo,
  scatter, heatmap, donut, candlestick, histogram, boxplot, waterfall, dumbbell, radar, treemap,
  funnel), and the same templates write its prompt and check its page. The page is checked two
  ways: accurate (every block names a real result and columns of the right kind; every figure in
  its words is one the answer states) and complete (every figure the answer states is on the page,
  in words or in a chart or table of its result). A page that isn't accurate is sent back once with
  what is wrong, then what is still wrong is left out (a block, a KPI); a page that leaves figures
  out gets the answer's own paragraphs that hold them, with no second call. Only a page with nothing
  sound left is replaced by a plain one. Slips with one meaning (a chart written with its kind as
  the block's type, a row wider than 12) are put right without asking.

`[agent.roles]` names the model the reviewer or the presenter uses, over the models file's `use`.
The reviewer's default is the chat's; the shipped file's presenter is `gpt-5.6-luna`, a small fast
model (the chat's, if it isn't offered): about 9 s a page, where GPT-5.5 took about 20. A question typically makes 2 to 5 model calls.

## Deployment

### https without a proxy

The edge serves https itself with `[edge] tls_cert` and `tls_key`: a demo on a shared server, or a
team without a TLS proxy. Without a certificate from your company's CA, make one:

```bash
agenticq cert homer.example.com homer --dir ~/.agenticq/tls
```

That makes a private CA once (`ca.crt`, `ca.key`; kept for renewals) and a certificate for those
names signed by it, valid 397 days. The CA is name-constrained to the hosts first given, so someone
who imports `ca.crt` to stop the browser's warning trusts it for those hosts only. Until they do,
the browser warns once and lets them continue: the edge sends no HSTS header, which would forbid
that. The sign-in cookie is then `Secure`. If people will come through an SSH tunnel
(`ssh -L 8443:localhost:8443 HOST`, then `https://localhost:8443/`), give `localhost` and `127.0.0.1`
too: the browser checks the certificate against the name in its address bar, and the CA only signs
the names first given. `agenticq doctor` checks the files, the key's mode, and
that the certificate has two weeks left. Programs need the CA too: `curl --cacert ca.crt`,
`SSL_CERT_FILE=ca.crt python3 examples/api/ask.py ...`.

For a team, [examples/production](../examples/production/README.md) has the whole layout: qsp as a
service on the data host, agenticq behind Caddy with oauth2-proxy for SSO, its config, and a
Prometheus scrape with the queries worth alerting on.

- **One host:** `agenticq up` under systemd (`deploy/systemd/agenticq.service`), the secrets in an
  `EnvironmentFile` readable by root and the service user only.
- **The edge apart:** `deploy/Dockerfile.edge` builds the edge alone (no kdb licence needed). Set
  `[core] public = true` on the core and `[edge] core_host` on the edge, and put the edge behind
  your TLS proxy (`[edge] public = true`, `hosts`, `base_url`).
- **qsp:** however its team runs it. For data in an existing gateway, `serve.q -gw HOST:PORT`
  (with `-cache`); for an estate across RDBs and HDBs, a compiler with executors (qsp's
  `docs/estate.md`). agenticq is the same either way.
- **Many users:** one core per store. The edge is stateless but for MCP sessions; run more than one
  only with sticky sessions for MCP.

## Monitoring

| | where |
|---|---|
| health | `GET /healthz` (no login): the core, qsp as last seen (within 30 s), the model gateway. 503 when not ok |
| metrics | `GET /metrics` (this machine only), Prometheus text: calls, agent turns, model requests by status, tokens |
| logs | the core: one JSON line per call (user, call, session, ms, status, refusal code), refused logins, admin calls, failed qsp calls (`kx.log`, stdout). The edge: one JSON line per call and per model request |
| learning | admin logins: `suggestions[]` (candidate terms), `alerts[]` (probing), `metrics[by]` (first-try rate, refusals, fix uptake, traced numbers) |

## Calls: the desk, monitors and shared boards

With `[voice]` on, the edge also serves the call's desk (`/api/desk`) and the monitor stream.

| | |
|---|---|
| `AGENTICQ_DESK_DIR` | saved boards, one private directory per user (`0700`; default `~/.agenticq/boards`). A board holds queries, titles, questions and annotations - protect it like the store. Loading one reruns its queries as whoever loads it |
| background and scheduled analyses | edge memory: 8 running per user (128 in all); a schedule repeats for up to a day; finished results are kept a day, the newest 50 per user. A restart ends them. They use model credits after a hang-up |
| monitors | the core, kept in the store: 12 per user, evaluated on up to `monitorrows` (10,000) rows. A streaming monitor needs `[core] ticker` (the relay `agenticq up` starts) |
| boards sent to colleagues | `AGENTICQ_DESK_DIR` too, in the recipient's directory: the newest 50 each. Definitions only - queries, chart settings, questions, a note - each rerun as the recipient when opened |

Background and scheduled analyses live in one edge's memory: run a single edge process for them.
Saved and sent boards are files, so any edge sharing the directory serves them.

## The store and workspaces

The store (`[core] store`) holds sessions, the conversations (with up to `rowcap` rows of each
query's result), queries, checks, usage and alerts, and the monitors (their queries, settings and
last 100 alerts - never their results). Keep it on a private, durable disk, and set
`retention_days`. Back it up by copying `agenticq.log` (a q log file; opening a store rewrites it,
so copy it out rather than pointing a second core at it).

Workspaces (`[core] workspace`) hold what users save, each file with its receipt. Only users in the
policy's `exportgroup` may save. `purge[]` (admin) deletes files past `workspacettl`.

## Upgrading

agenticq needs di.qsp 0.4.0 or later both as the library it loads and on the server, and checks
both at start. The journal format is a q log file of `(table;row)`; new columns are filled with
nulls when an old journal is read.
