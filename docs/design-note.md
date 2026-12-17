# qsp for agents: from refusing to answering

Design note, 2026-11-19. Status: superseded by [spec.md](spec.md), which turns these designs into one system.

qsp is good at saying no to an agent. This note proposes six changes that turn that refusal into
an answer, prove where every number in the answer came from, and harden qsp against the way
agents probe. None of them widens what any user can read.

## 1. The evidence

A real session in the agent example, `gpt-5.4` as `llmu2` on the large equities database,
answering "what would the average walk-the-book VWAP and slippage be to buy 5,000 NVDA shares?",
first for 2026.10.09 and then, when that failed, for 2026.10.08:

| what happened | count | what was missing |
|---|---|---|
| queries for 2026.10.09, a date the user cannot see, all refused for other reasons | 5 | a way to check a question before writing q |
| queries for 2026.10.08 before one ran | 6 | a refusal the agent could act on |
| the identical refused query sent again | 1 | memory of what was already refused |
| refusals from a `where` binding into a nested select | 4 | a clear refusal (fixed, see below) |
| refusals caused by a server global, `px`, shadowing an alias | 2 | an accurate refusal (fixed) |
| refusals for a column computed in one nested query and read where it was not carried through | 4 | a refusal that says where the column was lost |
| nested `update`s the agent wrote by hand to walk the book | 9 | a vetted definition of "walk the book" |

The two refusals that were wrong or unclear are fixed (qsp CHANGELOG, Unreleased). The rest are
structural: the agent cannot check a question before writing q, a refusal never says what would
work, and nothing it learns survives the session. The proposals below address those.

## 2. Principles

Every proposal keeps to these:

- **Nothing widens access.** A suggestion, a term or a plan goes through the same walker as a
  query typed by hand, as the same user. qsp never trusts its own output more than the caller's.
- **No new oracle.** A response may only tell a caller what a query they could already send would
  tell them. Each proposal says how it meets this.
- **Agent-agnostic.** Everything is an `(`.qsp.api;...)` call or a field on one. No model, SDK or
  prompt format is assumed. A human at the admin UI gets the same help.
- **Measured.** Each proposal names the eval metric that should move. Section 9 defines them.

## 3. Refusals that come with a checked fix

**Problem.** A refusal says what is wrong. The agent then guesses at a rewrite, often several
times. qsp already holds the parse tree and the reason, so it often knows the exact fix.

**Design.** `validate`, and a refused `run` through the api, gain a `fixes` field: a list of
`(rule; what; query)`. Each fix is a deterministic, meaning-preserving tree transform, keyed by
the refusal that triggers it:

| refusal | fix |
|---|---|
| `a where after a value` | lift the stray condition into the outer select's where, and parenthesise the nested select |
| `that name is taken on this server` | rename the alias to a free name, at its definition and every read |
| `unknown column x`, where the query computes `x` in a deeper select or update that a select in between does not project | add `x` to that select's projection. The refusal itself should also say where `x` was lost: `tree.aliases` (added with the `px` fix) already finds the definition |
| q's `type` from `x within (col1;col2)` | `(x>=col1)&x<=col2`, detected statically before the query runs |
| `full table scan`, partition constraint present but not first | move it first |
| `nyi` from `exec` or `select[n]` on a partitioned table | wrap a plain select of the columns used |

**Rules for a fix:**

- A fix is offered only when the intended meaning is unambiguous. `lj` with an unkeyed right side
  has no single fix (which key?), so it gets none.
- Every fix is passed to `validate` as the caller before it is returned. A fix that would itself
  be refused is dropped. **A returned fix is always allowed.**
- Fixes are offered, never applied. Applying a fix silently changes the meaning of a query the
  caller wrote and the caller has not seen. The audit log records each fix offered, and the agent
  example's tools return the fix in the tool result.
- Rendering uses the existing `render`, which already guarantees the text parses back to the
  tree.

**Repeat warning (cheap, ships with this).** If the same user sent the identical query text in
the last few minutes and it was refused, the refusal adds `(refused at HH:MM:SS: same reason)`.
`history` already has the data. The log above had one.

**No new oracle.** A fix is a rewrite of the caller's own query, validated as the caller. Each fix
is admitted by the same checks the caller could run themselves through `validate`.

**Metric.** Turns per answer; refusals per answer. Target for the 2026.10.08 question above: 7
calls to 2.

## 4. A signed receipt for every result

**Problem.** An agent's answer is prose. A reviewer cannot tell whether "1.97 bps" came from a
query the user was entitled to run, from a different query, or from nowhere. In regulated
finance that makes agent answers unusable as evidence.

**Design.**

- Every allowed query through the api returns a **receipt** with its result:
  `id` (guid), `time`, `user`, `policyhash` (md5 of the policy as served), the query as sent, the
  query as rewritten, the row filter applied, partitions read, rows returned, `resulthash`
  (md5 of `-8!` of the result), and `sig`: an HMAC over all of these with a key the server holds
  (from a file named in config, never in the policy).
- The audit log gains `receipt` and `resulthash` columns. For small results (≤ `receiptcells`,
  default 1000 cells) it also keeps the result's values, so numbers can be checked later.
- `(`.qsp.api;`verify;receipt)` checks a receipt's signature and that the audit log holds it.
- `(`.qsp.api;`checkanswer;text;ids)` pulls the numbers out of an answer and matches each one to a
  value in one of the cited receipts. It allows for rounding to the printed precision and for
  scale changes (`1.0000` and `100.00%`, bps and fractions). It returns each number as
  `matched`, `derived` (arithmetic on matched values, one step) or `unsupported`.
- The agent example's system prompt asks the agent to cite receipt ids. The chat UI shows each
  number in the answer with a tick or a warning.

**What this gives.** "Every number this agent quoted traces back to an audited query that this
user was entitled to run, under policy version X." Hallucinated or misremembered figures are
flagged automatically, not found by a reviewer.

**No new oracle.** A receipt describes the caller's own query and result. The row filter in it
is the caller's own filter, which `describe` already shows them.

**Limits.** The HMAC proves the receipt came from this server, not that the server's operator is
honest. That is the right trust boundary for an internal control. `checkanswer` matches numbers,
not reasoning: a correct number used in a wrong argument passes.

**Metric.** Share of numbers in answers that are `matched` or `derived`. Eval truth already
exists to score it.

## 5. Terms learned from where agents struggle

**Problem.** The agent hand-wrote nine nested `update`s to walk the book. The next agent will do
the same, and may get it wrong. `terms.csv` holds the business's definitions, but someone has to
think to write each one.

**Design.**

- **Parameterised terms.** A term's `q` may name parameters: `{date}`, `{sym}`, `{qty}`, each
  with a type. `(`.qsp.api;`term;name;args)` substitutes typed literals and runs the result as an
  ordinary query, walked and filtered as the caller. A term is a convenience, never a privilege:
  it cannot reach anything the caller's own query could not.
- **Mining.** A job over the audit log (with question lineage, section 7) finds sessions that
  ended in success after two or more refusals or failures, or whose successful query is deeply
  nested. It normalises each query's tree (literals become parameters by type and position) and
  groups them. A group seen in enough sessions becomes a candidate term with its generalised
  query, the questions that led to it, and the turns it would have saved.
- **Review in the admin UI.** A Suggestions view lists candidates. An admin names one, edits its
  wording, and saves it to `terms.csv`. `qsp.checkterms` already refuses a term the policy would
  not run.
- `describe` already returns terms. Parameterised terms also appear in the primer's method: "check
  the terms before writing q".

**No new oracle.** Terms are visible only to users who can read their tables (existing
behaviour). Mining reads the audit log, which only admins see.

**Metric.** Turns per answer on questions a term covers, before and after the term exists.

## 6. Check a question before writing a query

**Problem.** The agent learned 2026.10.09 was outside its dates only after five refused queries,
none of which was refused for the date.

**Design.** `(`.qsp.api;`plan;needs)`, where `needs` is a dictionary:
`tables` (table!columns), `dates` (a range), `syms`, and `grain` (e.g. `trade`, `minute`, `day`).
It returns one row per need: `ok`, `not granted`, `outside your dates` (with the dates the user
can see), `filtered` (a row filter applies, with its text) or `no data`. It also returns the
closest terms by table overlap and an `estimate` for the read.

It is built from what `describe`'s `shape`, `access` and `estimate` already compute. The primer's
method gains a step: "plan before you query".

**No new oracle.** Every field comes from the caller's own `describe` and `estimate`.

**Metric.** Refusals of kind `outside your dates`, `not granted` and `full table scan` per
answer, which `plan` should drive to near zero.

## 7. The question behind the queries

**Problem.** The audit log records what ran, not what was asked. A reviewer sees nine queries and
has to guess the question. Sections 5 and 9 need sessions.

**Design.** A gateway may send `(`.qsp.execas;query;user;ctx)`, where `ctx` is a dictionary with
`session`, `turn`, `question` and `model`. The three-item form is unchanged. Only gateway logins
may send `ctx`, since a user could otherwise label their queries with someone else's question.
The audit log gains `session`, `turn`, `question` and `model` columns, and the admin UI gains a
conversation view: question, the queries it caused, refusals and fixes, the answer, and its
receipts.

**Metric.** None directly. It is the measurement base for everything else, so it ships first.

## 8. Defences against inference by agents

**Problem.** Column grants stop a user reading a hidden column. They do not stop a user working
out a hidden value. An agent can send thousands of queries without tiring, so it is a good attacker:

- **Small groups.** With `strictcolumns` off, a where clause can test a hidden column.
  `select count sym from trades where account=`A7` returns a count for one account to a user who
  may not see `account`.
- **Differencing.** Two aggregates whose where clauses differ by one constraint isolate a single
  row: total notional for a desk, with and without one trader.
- **Probing names.** Alias collisions (section 3) and refusals tell a caller that a name exists
  on the server. That one oracle predates this note, and the new refusal tells nobody anything new.

**Design**, in order of confidence:

1. **Make `strictcolumns` the documented default for agent users**, and have `bin/policy.q` warn
   when an agent-facing user has it off. This needs no new mechanism.
2. **`mingroup` (config, per table).** When a query's where or by touches a column the caller is
   not granted, each output row must aggregate at least `mingroup` source rows, or it is
   suppressed. The rewrite adds a hidden count to the select, filters on it, and drops it.
   This covers the outermost aggregate and aggregates over base tables. Nested aggregation needs a
   proof that each level preserves the bound, which is the open part.
3. **Probe detection (alert, not block).** Per user and session: the rate of refusals naming
   distinct unknown names, and pairs of aggregates whose where clauses differ by one constraint
   on a hidden column. These raise an alert in the admin UI and a row in the audit log. They do
   not block, because the false-positive rate is unknown.

**Status.** Item 1 is a policy change. Item 2 needs a spike to settle the nesting question before
it is designed in full. Item 3 needs data from real agent sessions (section 7) to tune.

## 9. Measuring it

The agent eval (`examples/agents/eval`) already replays 22 questions and 20 conversational turns
against known truth. Add these, computed from the audit log by session:

| metric | definition |
|---|---|
| first-try admissibility | share of answers whose first query was allowed |
| turns per answer | queries sent per answered question |
| refusals per answer | refused queries per answered question, by refusal kind |
| repeat rate | share of queries identical to one already refused in the session |
| traced numbers | share of numbers in answers `matched` or `derived` (section 4) |
| accuracy | the eval's existing correctness, which must not drop |

Report them per model, so the same table compares `gpt-5.4`, Claude and anything else.

## 10. Order of work

| phase | work | why then |
|---|---|---|
| 1 | question lineage (7), repeat warning (3), eval metrics (9), `strictcolumns` guidance (8.1) | small, and gives the baseline every later phase is measured against |
| 2 | checked fixes (3) | the largest cut in turns per answer, on the existing walker |
| 3 | receipts and `checkanswer` (4) | the strongest case for regulated customers |
| 4 | `plan` (6), parameterised and mined terms (5) | mining needs phase 1's sessions to have run for a while |
| 5 | `mingroup` spike, probe detection (8.2, 8.3) | research first, then design |

## 11. Open questions

- Should a gateway be able to opt a trusted agent into applying fixes automatically, with the
  fix recorded in the receipt? The default stays off.
- Where does the receipt HMAC key live in a TorQ deployment, and how is it rotated?
- Do receipts' stored result values (section 4) need their own retention setting, separate from
  `auditmax`, for data-retention rules?
- How should `checkanswer` treat numbers the agent computed across two receipts (a ratio of two
  results)? One-step `derived` is proposed; deeper chains would need the agent to show its
  arithmetic.
- Is `mingroup` per table enough, or does it need to be per column?
