# Examples

Each example is a qsp policy over some data, and agenticq pointed at it. `run.sh` starts both, on
this machine, with demo logins. Then you sign in as one of the example's people and ask questions.

```bash
examples/run.sh equities        # a trading desk              http://localhost:8080/
examples/run.sh windfleet       # a wind fleet                http://localhost:8081/
examples/run.sh ticker          # a kdb+tick estate           http://localhost:8082/
examples/run.sh gridops         # an electricity network      http://localhost:8083/
examples/run.sh largeequities   # the trading desk, at scale  http://localhost:8084/
```

Each also shows a different way to put qsp and agenticq together, from the simplest to an estate.
`run.sh` prints the layout when it starts, and each README has a "How it's put together" section:

| example | the layout | learn it for |
|---|---|---|
| [`equities`](equities/) | one qsp process with its own example data and policy; the chat, MCP clients and programs on one edge | trying it in five minutes; seeing that the policy holds whichever client asks |
| [`windfleet`](windfleet/) | one qsp process that loads your HDB and a policy folder (`-db -policy`) | starting with a database you have: the policy is CSVs, checked like code |
| [`gridops`](gridops/) | the data in a plain kdb process; qsp in front with only the policy and a cache (`-gw`) | leaving data where it lives - an HDB or gateway you already run. Plus voice |
| [`ticker`](ticker/) | qsp's compiler plans each query across a tick stack's RDBs, HDB and reference process; the estate's gateway runs the sealed plans | an estate already in production, with its own gateway |
| [`largeequities`](largeequities/) | one agenticq, two edges: people sign in on one, agents name who they act for in a header on the other | agents at scale, and comparing models on a question set |

Each is laid out the same way, and each runs the same way:

| where | what |
|---|---|
| `examples/NAME/agenticq.toml` | the configuration. `run.sh` reads it - qsp's address and login, the logins file, the ports - so change them there. Every example's has the same sections in the same order |
| `examples/NAME/README.md` | the data, who sees what, things to ask, what to look for |
| `~/.agenticq/examples/NAME/users.txt` | the logins, made on the first run: the people with the password `demo`, and qsp's and the edge's logins with random passwords (`run.sh` sets `QSP_PASS` and `EDGE_PASS` from it). One file: qsp's `-U` and agenticq's sign-in both use it |
| `~/.agenticq/examples/NAME/store`, `workspaces`, `qsp.log` | the sessions and receipts, the people's saved files, qsp's log (and `data.log`, `cache`, `runs` where an example has them) |
| `~/.agenticq/examples/NAME/db` | the data, for an example that builds its own (windfleet, gridops) |

The ports follow one pattern: the page on 808N, agenticq on 809N, qsp on 51N0 (gridops' data process
on 5121, largeequities' agents' edge on 8184; the ticker's qsp is the estate's own, on 5020). Stopping
`run.sh` (Ctrl-C) stops everything it started. With `OPENAI_API_KEY` set, the chat can also talk (`[voice] enabled =
"auto"`).

| example | the data | people | what it shows |
|---|---|---|---|
| [`equities`](equities/) | five days of trades, quotes, depth of book and orders over twelve names, with accounts and traders | seven people in five roles: quant, research, sales by region, desk heads, compliance | business terms (`vwap`, `spread`), rows and columns hidden by role, an embargo on recent days, refusals with fixes, and receipts |
| [`windfleet`](windfleet/) | turbine telemetry, faults and maintenance across three sites | an operations lead, an engineer for one region, a researcher | the same agent on data it has never seen: only the policy and a page of guidance change |
| [`ticker`](ticker/) | a kdb+tick stack: today on two RDBs, history in an HDB, reference data on its own process | seven people in five roles: traders by client, TCA, delayed data, research, compliance | the whole path in production shape: qsp's compiler plans each query across the estate, the ticker's own gateway runs the sealed plans, and receipts are signed. Needs the ticker stack ([its README](ticker/)) |
| [`largeequities`](largeequities/) | qsp-mod's `largeequitiesdb`: five months of the desk's trades, quotes, depth and orders, 12 GB (built outside this repository) | six personas: the surveillance agent's four levels of access, a desk, and qsp's audit | the same agent on a database a hundred times the size, with the access an agent doing surveillance would have |
| [`gridops`](gridops/) | an electricity distribution network over an autumn and a storm: SCADA, smart meters, faults, per-customer interruptions, the Priority Services Register, welfare calls, crews and contractors - 7 GB | eleven people in nine roles: control room, field crews by depot, welfare, planning, regulatory, a contractor, the public power cut line, data protection, a director | a real-world policy beyond finance: depot-scoped rows, personal data split three ways, a privacy threshold on smart meter data, critical-infrastructure secrecy for the public, and Ofgem's measures as terms |
| [`voice`](voice/) | any (gridops by default) | any | agenticq by voice, in the browser and on a phone line: a question is a job, narrated while it works, the answer made speakable and its figures checked aloud, and sent by text if you hang up |
| [`api`](api/) | either of the above | any | agenticq from a program: Python (the agent, streamed), the shell (the tools, with curl) and q (over IPC) |
| [`teams`](teams/) | any | mapped from Teams / Entra ID | a Microsoft Teams bot (Microsoft 365 Agents SDK) calling `POST /api/agent` over SSE and replying with Adaptive Cards and receipts |
| [`production`](production/) | yours | yours | the layout for a team: qsp on the data host, agenticq behind TLS and your SSO, systemd, monitoring |

`run.sh` needs q (KDB-X) on `PATH`, qsp-mod beside this repository (or `QSPROOT`), agenticq installed
in `.venv` ([README](../README.md#quick-start)), and a model key: `OPENAI_API_KEY`, or a models file
named in the example's `agenticq.toml`. The people's password is `demo`, and the edge answers this
machine only. To start an example afresh, delete `~/.agenticq/examples/NAME` (its `db` too, if you want
the data rebuilt).

## Your own data

An example is three things, so yours is too:

1. **A qsp policy** over your data: which tables each group of people may read, which rows and
   columns, and the business's terms. With the HDB loaded, `` qsp.scaffold[`:policy;`] `` writes a
   starting policy that grants nothing until you decide, and `bin/policy.q -dir policy` checks
   it (qsp's `qsp.md`, "Keeping a policy in files").
2. **qsp serving it**, with agenticq's gateway login: `q di/qsp/bin/serve.q -db DIR -policy DIR
   -gateway agenticq` (or `-gw HOST:PORT` to keep the data where it is).
3. **An `agenticq.toml`** pointing at that qsp, and optionally a page of guidance for the agent
   (`agents/guidance/`): terms of art and traps, what a person would tell a new analyst.

agenticq itself does not change between examples.
