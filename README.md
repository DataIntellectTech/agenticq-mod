<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/demo/img/di_logo_white.svg">
  <img alt="Data Intellect" src="docs/demo/img/di_logo_black.svg" height="56">
</picture>

# agenticq

**Governed AI analytics on kdb+. Point it at a qsp server and ask questions of your data.**

agenticq lets people and LLM agents ask questions of any kdb+ database and get answers they can
trust. Every query runs through [qsp](../qsp-mod/di/qsp/qsp.md) (qSQL Security Policy) as the
signed-in user, so an agent sees exactly what that user may see and nothing more. Around that,
agenticq adds what an agent needs to answer well:

- **plan:** says whether a question can be answered from what the user can see, before any q is written;
- **query:** runs q or a script of named steps. A refused query comes back with fixes qsp has already allowed;
- **receipts:** each result has an audit trail and a signature when QSP signing keys are configured.
- **[Investigations](docs/investigations.md)** let you challenge a result, replay observations, test a scenario,
  save a watch and share comparisons that recalculate for each reader. Stewards can rehearse policy changes offline.
- **check:** traces every number in an answer to the receipted results it cites;
- **workspaces:** results saved for other tools, with their receipts beside them;
- **learning:** the questions agents struggle with become candidate business terms, and probing raises alerts.

> **qsp decides and attests. agenticq advises and composes.** Whatever agenticq produces goes
> back through qsp as the same user. A bug in agenticq, or a prompt injection, can make an agent
> slower or less helpful, but can never let it read more. agenticq's process holds no data.

![The browser cockpit answering a question on qsp's windfleet example](docs/demo/img/03-answer-gearbox.png)

## Architecture

```
  Browser chat ─┐  MCP clients ─┐  REST / eval ─┐               q clients ─┐
                ▼               ▼               ▼                          │
  ┌──────────── agenticq edge (Python) ──────────────────────────┐         │
  │ sign-in (SSO header, OIDC, users file) · MCP (official SDK) │          │
  │ the agent: one server-side loop for every client            │          │
  │ model gateway: keys, deadlines, retries, limits · /metrics  │          │
  └────────────────────────────┬─────────────────────────────────┘         │
                               │ kdb IPC, as an edge login naming the user │
                               ▼                                           ▼
  ┌──────────── agenticq core (KDB-X module di.agenticq) ── holds no data ─────┐
  │ sessions · plan · query (scripts, checked fixes) · receipts · check         │
  │ workspaces · learning · the store (a journal)                               │
  └────────────────────────────┬────────────────────────────────────────────────┘
                               │ kdb IPC, as a gateway login of the policy
                               ▼
  ┌──────────── qsp server (qsp-mod: di/qsp/bin/serve.q) ───────────────────────┐
  │ whatever holds the data: an HDB in its process · a gateway it evaluates at   │
  │ (with its cache) · an estate its compiler plans across (executors)            │
  └──────────────────────────────────────────────────────────────────────────────┘
```

agenticq knows one thing about the data: the address of a qsp server. Where the data lives, how
it is cached, and which processes run a query are qsp's business. The same agenticq works over a
single HDB or a whole kdb+tick estate.

## Quick start

You need KDB-X (`q`), [qsp-mod](../qsp-mod) (beside this repository, or `QSPROOT`), Python 3.11+ and
[uv](https://docs.astral.sh/uv/).

```bash
# 1. install agenticq's command and edge
uv venv -p 3.12 .venv && uv pip install -p .venv/bin/python -e ".[test]"

# 2. logins: the policy's users, agenticq's gateway login at qsp, and the edge's login at agenticq
mkdir -p ~/.agenticq && chmod 700 ~/.agenticq
export QSP_PASS=$(openssl rand -hex 12) EDGE_PASS=$(openssl rand -hex 12)
printf "quant1:x\nllm1:x\nsales_na:x\nagenticq:$QSP_PASS\nedge:$EDGE_PASS\n" > ~/.agenticq/users.txt
chmod 600 ~/.agenticq/users.txt

# 3. a qsp server - here qsp's equities example, with agenticq as a gateway login
q ../qsp-mod/di/qsp/bin/serve.q -p 5100 -U ~/.agenticq/users.txt -example -gateway agenticq -export quant &

# 4. agenticq, from one config file
cp agenticq.example.toml agenticq.toml          # its defaults match this example; edit for your own
export OPENAI_API_KEY=sk-...                     # or a models file: [models] file
.venv/bin/agenticq doctor                        # checks every connection, login and key
.venv/bin/agenticq up                            # the q process and the edge
```

Open **http://localhost:8080/** and sign in as `quant1`.

Or let [examples/run.sh](examples/README.md) do all of that: `examples/run.sh equities` (a trading
desk, seven people in five roles) or `examples/run.sh windfleet` (a wind fleet's telemetry and
maintenance), each with questions to ask as each person.

Use any other data the same way: serve it with qsp (`-db DIR -policy DIR`, or `-gw HOST:PORT` to
leave it in your gateway), and point `[qsp] address` at it. For an estate across RDBs and HDBs,
[docs/plug-in.md](docs/plug-in.md) puts qsp and agenticq in front of it step by step; qsp's
[docs/estate.md](../qsp-mod/di/qsp/docs/estate.md) explains the design.

## Ways in

| client | how |
|---|---|
| **Browser** | `http://HOST:8080/`: a sign-in page (or your SSO), then the chat, with live tool calls, reports and charts drawn from receipts, and a receipt inspector. With `[voice]`, a call: talk it through with a realtime voice in front of the analyst, charts on a board, live views and server monitors (the Desk tab), scheduled briefings, and boards handed to a colleague that run again under their own permissions ([ui/README.md](ui/README.md)) |
| **MCP** (Claude Code, any MCP client) | `claude mcp add --transport http agenticq http://localhost:8080/mcp`. Or run `claude` in [agents/](agents/README.md), which brings a skill and an analyst subagent |
| **REST: the agent** | `POST /api/agent {"question": ..., "session"?: ...}` returns the answer, report, receipts and check. With `Accept: text/event-stream` you get each step as it happens |
| **REST: the tools** | `POST /api/<call>` (`open`, `brief`, `plan`, `query`, `check`, ...) for programs that bring their own logic |
| **q** | `(`.agenticq;call;args)` over IPC as a policy user, a gateway or an admin login ([di/agenticq/agenticq.md](di/agenticq/agenticq.md)) |

## Commands

| command | does |
|---|---|
| `agenticq up` | start agenticq's q process and the edge from `agenticq.toml`; stop both on Ctrl-C |
| `agenticq core` / `agenticq edge` | start one of them; flags after the config override it (`agenticq edge --help`) |
| `agenticq doctor` | check q, di.qsp, the users file, qsp's answer and gateway login, the edge's login, and the model keys |
| `agenticq test` | the q tests and the edge's (`bin/ci.sh` adds the static checks) |
| `agenticq eval` | ask a question set of the agent and record what qsp-mod's scorers read ([eval/](eval/README.md)) |

## Results

On the 42-question surveillance benchmark (`largeequitiesdb`, 22 single questions and 20
conversation turns, scored by the surveillance eval's own code), on GPT-5.5:

| single (/22) | conversation (/20) | total (/42) | cost | per question | input tokens per question |
|---:|---:|---:|---:|---:|---:|
| 21 | 20 | **41** | $5.08 | ~15 s | ~90k (89% cached) |

843 of the 863 numbers in agenticq's answers (97.7%) were traced to signed receipts. More in
[docs/demo/comparison.md](docs/demo/comparison.md).

## Repository

```
agenticq.example.toml   every setting, for both processes
bin/ci.sh               every check, for CI
di/agenticq/            the q module: init.q (sessions, the calls, orchestration), plan/, query/,
                        fix/, check/, work/, learn/, store/, backend/ (the qsp server), ipc/ (the
                        calls over IPC, and the tools), logs/; primer.md; bin/serve.q, bin/test.q
src/agenticq/           the Python package: cli.py (agenticq), edge/ (HTTP, MCP, sign-in, models,
                        metrics), agent/ (the loop and its gate, the prompt, the presenter), eval.py
ui/                     the browser chat: HTML, CSS and JavaScript, no build
agents/                 AGENTS.md, CLAUDE.md, a Claude Code skill and subagent; guidance/ for the agent
tests/                  the edge, the agent and the eval, against a real qsp and agenticq
examples/               run.sh: qsp's examples with agenticq on them; api/ (Python, shell, q clients);
                        production/ (TLS, SSO, systemd, Prometheus)
deploy/                 a systemd unit, and a container for the edge
docs/                   architecture, operations, development, design-note; demo/; site/ (the docs site)
```

## Documentation

| document | for |
|---|---|
| [docs/architecture.md](docs/architecture.md) | how it fits together: the boundary, the processes, a question's path, the qsp contract, security |
| [examples/](examples/README.md) | examples to run, clients for the api, and a layout for a team |
| [docs/operations.md](docs/operations.md) | running it: configuration, sign-in, the models, deployment, monitoring, the store |
| [docs/development.md](docs/development.md) | changing it: the module, the continuation model, q's traps, adding a fix or a call, tests |
| [di/agenticq/agenticq.md](di/agenticq/agenticq.md) | the q module's reference: every call, fix, setting and message |
| [docs/design-note.md](docs/design-note.md) | why it is built this way |
| [ui/README.md](ui/README.md) | the browser: what it draws, the call and its tools, the Desk tab, sending a board to a colleague |
| [docs/voice-lab.html](docs/voice-lab.html) | a hands-on test guide for calls on the largeequities example: the voice, the board, the investigation room, boards handed between three policies and a steward's policy rehearsal, with the answers to expect from its planted patterns. [docs/voice-lab-classic.html](docs/voice-lab-classic.html) keeps the earlier ticker checks |
| [docs/investigations-internals.md](docs/investigations-internals.md) | how the investigation room works: the exact calculations behind Challenge, what-if and replay, findings, watches, bound handoffs and the policy rehearsal, with worked figures and limits |
| [docs/investigations-lab.html](docs/investigations-lab.html) | whether the investigation room earns its place: nine A/B tests against plain chat on the same questions, negative tests, and the keep, cut back or drop decision worked out from the results |
| [docs/demo/](docs/demo/showcase.md) | screenshots, a demo script, and the comparison with the surveillance agent |
| [docs/site/](docs/site/build.py) | a site for both qsp and agenticq: what each is, a system map, a real query traced end to end, and a reference generated from both codebases. `python3 docs/site/build.py`. Once built, `examples/run.sh` serves it at `/docs/` on the example's port (e.g. http://localhost:8084/docs/); or `python3 -m http.server -d docs/site/dist` |
