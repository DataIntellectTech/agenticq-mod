# agenticq and the surveillance agent

agenticq builds on two pieces of work: **qsp**, which decides what each user may read, and the
**surveillance agent** (`surveillance_ai_agent`), which showed how to put an LLM in front of a
qsp-policed KDB-X database for real users. This note sets the two side by side: what they share,
where they differ, and how each could feed the other.

In short: the surveillance agent is a **surveillance platform** (investigations, alert queues,
precedents, reports, document search, Slack and Teams, SSO and an AWS deployment) and it uses qsp
for its talk-to-your-data path. agenticq was built as a focused exercise to test whether **qsp alone
is enough to build a governed, agentic talk-to-your-data system on top of - and it is**: a
**q-native way to ask a qsp-policed database a question** and get an answer whose every number can
be traced to a result qsp signed. They solve different problems, and agenticq takes much of its
approach from the surveillance agent's work.

[showcase.md](showcase.md) shows agenticq running.

## What they share

- **qsp enforces, as the user.** The surveillance agent connects to qsp as one gateway login and
  sends `` (`.qsp.execas; query; user) `` (`dataaccess/qsp_connection.py`), so qsp parses,
  rewrites and filters each query for the person asking. agenticq does the same, in process or
  over IPC as a gateway.
- **A refusal is information.** Both hand qsp's refusal back to the model as a tool result, so it
  can correct itself or explain what the user cannot see.
- **Reviewed measures over free-form formulas.** The surveillance agent has named measure
  templates (`run_measure`, `config/named_queries.yaml`); agenticq runs qsp's business terms
  (`term`), filled with typed arguments.
- **Answers point back to evidence.** The surveillance agent gives each tool result an evidence id
  (`e1`, `e2`, ...) that the answer cites; agenticq cites receipt ids.
- **The same questions.** `agenticq eval` runs the surveillance question set - 22 single
  questions and 20 conversational turns, as `llmu2` and `llmu3` - through the same server-side agent
  the browser chat uses, and it is scored with the surveillance eval's own code
  ([eval/README.md](../../eval/README.md)).

## Side by side

| | surveillance agent | agenticq |
|---|---|---|
| **Purpose** | Trade surveillance: insider trading and front-running typologies, alert queue, investigations, precedent library, reports, plus talk-to-your-data | Asking a qsp-policed database questions, with traceable answers |
| **Stack** | Python 3.12 / FastAPI, React 18 + Vite UI, Postgres (pgvector), Keycloak, KDB-X, Docker | One q process (KDB-X), plain HTML/CSS/JS UI with no build step |
| **Models** | OpenAI, Anthropic (with prompt caching) and local Ollama | Any OpenAI-compatible chat endpoint (`-models`); keys held server-side |
| **Tools** | Over 20 MCP tools: qSQL through qsp, measures, purpose-built HDB searches, document and news search, instrument lookup, web news | qsp's calls plus `plan`, `term`, `save`, `check`, over MCP (HTTP), a JSON api, a websocket and IPC |
| **Policy** | qsp for qSQL, plus a default-deny Rego decision point (tool allow-list, entitlements, information barriers, obligations such as masks and row limits) | qsp only. agenticq can make an agent slower or less helpful, never let it read more |
| **Identity** | Keycloak OIDC, CSRF, bearer tokens for the remote MCP server, chat ownership | The user from an SSO proxy header, basic auth, or the IPC login; sessions bound to their user |
| **Audit** | Hash-chained audit trail with HMAC-SHA256-signed checkpoints, verify and export screens, and a live view of qsp's audit log | qsp's audit log, with each query's session, turn and question recorded in it; a journal of sessions, checks and model usage |
| **Provenance** | Evidence ids on tool results; the eval replays cited queries | A receipt signed by qsp for every result; `check` matches each number in an answer to a receipt |
| **Refused queries** | The model sees qsp's reason and retries | The same, plus fixes for refusals of shape, each validated by qsp as the user before it is offered |
| **Documents** | pgvector RAG over news, handbooks and Confluence | None |
| **Channels** | Web UI, Slack, Teams, remote MCP (e.g. Claude Desktop) | Browser cockpit, MCP (e.g. Claude Code), JSON api, IPC |
| **Deployment** | Terraform on AWS (EC2, Secrets Manager, CloudWatch), images in ECR | `agenticq up` from one config file, pointed at a qsp server; a systemd unit, and a container for the edge |
| **Tests and eval** | About 200 pytest files, Jest and Playwright suites, an eval harness with an LLM judge, replay and a red-team suite, 17 ADRs | k4unit tests on agenticq and on qsp, the edge, agent and eval against real processes (`bin/ci.sh`); the shared question set |

## On the same questions

The surveillance question set (22 single questions and 20 conversational turns, as `llmu2`),
single questions scored by surveillance's `score` and `replay_verdict`, conversation turns graded
by its check functions and judge:

| model | single (/22) | conversations (/20) | total (/42) | cost | per question | input tokens per question |
|---|---:|---:|---:|---:|---:|---:|
| GPT-5.5 | 21 | 20 | **41** | $5.08 | ~15 s | ~90k (89% cached) |

843 of the 863 numbers in agenticq's answers (97.7%) matched a result qsp signed. Its one miss,
`h-5`, averaged a five-level book walk over time (0.0316) where the truth takes a plain average
(0.0314).

## What agenticq tries

These are the parts agenticq adds. Each is small, and most are about making an answer checkable.

- **Receipts from qsp.** Every result carries a receipt that qsp itself issues and signs (HMAC-SHA1
  over a key ring, new in qsp 0.4.0): who ran it, the row filter and partitions applied, and
  hashes of the result and the policy. The inspector verifies the signature with qsp.
- **`plan` before q.** The model says which tables, columns and dates it needs; agenticq answers
  whether that is answerable from what the user can see, before any query is written.
- **Fixes that qsp approves.** For refusals of shape (a stray `where`, a shadowed alias,
  `select[n]` on a partitioned table, ...) agenticq makes the one meaning-preserving correction and
  has qsp validate it as the user. Permission refusals never get a fix.
- **`check`.** Each number in the answer is matched to a cited result: matched, derived (one step
  of arithmetic) or unsupported. The cockpit shows the count, and lists what it could not trace.
- **Charts from receipts only.** The presentation step may only reference receipted results, and
  the charts read numbers from those results, never from the model's text.
- **One process, in q.** No Python or database beside the HDB; the store is one journal file.
- **Learning from use.** `suggestions` proposes new business terms from queries agents struggled
  with; `alerts` flags probing patterns; `metrics` reports first-try admissibility, fix uptake and
  traced numbers per model, client or user.

## What agenticq does not do

The surveillance agent covers a great deal that agenticq does not attempt:

- surveillance workflows: typologies, alert triage, investigations, precedents and reports;
- document and news retrieval (RAG), external instrument and news lookups;
- more than one kind of model provider, including local models;
- a second policy layer (Rego) for tools, entitlements and information barriers, and obligations
  applied to results;
- enterprise identity (Keycloak), Slack and Teams, and an AWS deployment with monitoring;
- a durable agent loop with checkpoints and resume.

agenticq is version 0.1.0, unreleased, and has run only on example databases.

## Where they meet

The qsp 0.4.0 features that agenticq needed were added to qsp itself, in general form, so any
gateway can use them, including the surveillance agent:

- **Receipts** (`` `.qsp.execasr ``) could back the surveillance agent's evidence ids with a
  signature from qsp, verifiable later with qsp's `verify`.
- **Context** (a fourth item on `execas`: session, turn, question, model, client) puts the question
  each query answered into qsp's own audit log, next to the agent's own trail.
- **Refusal codes** (`classify`: code, kind, subject) let an agent tell a permission refusal from
  a mistake in the query without parsing text.
- **Gateway scope**, **asynchronous requests** and **parameterised terms** are general, and an
  existing client sees no difference.

In the other direction, agenticq would gain from the surveillance agent's Anthropic and Ollama
providers, its eval rigour (judge, replay, red team), and its approach to identity and
deployment.
