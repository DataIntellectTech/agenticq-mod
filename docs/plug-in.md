# Plugging qsp and agenticq into your kdb+ estate

This guide takes an estate you already run (a gateway in front of RDBs, HDBs and other processes)
and puts qsp and agenticq in front of it. When you're done, people and agents can query it from a
browser, Claude Code, an IDE, REST or q. Each query runs as the person who asked, under one policy,
and every result carries a signed receipt.

You add four things. Nothing else in the estate changes:

| you add | where | what it is |
|---|---|---|
| a policy | beside the compiler, in git | who may read which tables, columns and rows |
| a catalogue | beside the policy | which process holds which slice of each table |
| a connector | loaded into your gateway | a small q file that runs plans the compiler signed, and nothing else from its login |
| the compiler and agenticq | their own processes | qsp checks, rewrites and signs; agenticq handles people and agents |

```
 browser · Claude Code · IDE · REST · q
              │  signed in as a person
              ▼
          agenticq ───────────────── sign-in, the agent, MCP, the web page; no data
              │  every query, as that person
              ▼
        qsp compiler ─────────────── policy, catalogue, keys; no data
              │  signed plans   ▲ attested results
              ▼                 │
     your gateway + connector ───── routes as it always has
        │        │        │
      RDBs      HDB    reference ── unchanged
```

The worked example throughout is qsp's ticker estate (`di/qsp/examples/ticker` in qsp-mod): a
kdb+tick stack with two RDBs, an HDB, a reference process and a gateway. `examples/run.sh ticker`
runs the whole path (see [examples/ticker](../examples/ticker/README.md)).

> **A single HDB doesn't need any of this.** If your data is in one process, or your gateway can
> evaluate any q it's given, serve it with `bin/serve.q -db DIR` or `-gw HOST:PORT` and follow the
> [Quick start](../README.md#quick-start). This guide is for data spread across processes.

## Before you start

- **KDB-X** (`q`) on every host that runs qsp or agenticq's core.
- **qsp-mod** on `QPATH`, so `` use`di.qsp `` finds it: `export QPATH=$QPATH:/path/to/qsp-mod`.
- **Python 3.11+** and [uv](https://docs.astral.sh/uv/) for agenticq.
- **A model key:** `OPENAI_API_KEY`, or a models file (`[models] file`).
- **Your estate's layout:**
  - the name your gateway gives each process it routes to;
  - which tables each process holds, and for which dates;
  - how a client sends the gateway a query.

## 1. Write one policy, over logical tables

Grants name logical tables (`trade`, `execs`), never processes. The same rows move from an RDB to
the HDB every night, and a user's view of yesterday shouldn't change at midnight. So there is one
policy for the whole estate.

1. **Scaffold it** from a process that has every table loaded, usually the HDB:
   ```q
   qsp:use`di.qsp
   qsp.scaffold["/path/to/policies/estate";`]
   ```
   This writes `tables.csv`, `schema.csv` (each column's type, so the compiler can check queries
   without the data), and empty `grants.csv`, `members.csv`, `gateways.csv` and `config.csv`.
   Add any table that only another process holds, such as reference data, to `tables.csv` and
   `schema.csv` by hand.
2. **Fill in the grants and members.** qsp's [docs/setup.md](../../qsp-mod/di/qsp/docs/setup.md)
   walks through it. Time rules (`qsp.aged`, `qsp.NOW`) are how you keep a group out of today's
   data, or give it delayed data.
3. **Set the policy clock** if your data is stamped in local time. qsp's clock is UTC by default.
   The ticker policy's `defs.q` defines `tickerclock` and sets `clock,fn:tickerclock` in
   `config.csv`. See qsp's [docs/time.md](../../qsp-mod/di/qsp/docs/time.md).
4. **Set limits** in `config.csv`. For anything an agent talks to, at least:
   ```
   requirepartition,1b
   maxpartitions,31
   maxrows,1000000
   ```
5. **Name agenticq's login as a gateway**, scoped to the group agents may act for:
   ```
   login,users
   agenticq,analysts
   ```
   A scoped gateway that names anyone outside the group is refused (`users.outofscope`).
6. **Turn on receipt signing.** Make a key with `qsp.newreceiptkey "/etc/qsp/keys/receipts"`, and
   point `receiptkeys` in `config.csv` at that directory. Give an absolute path.
7. **Test it in CI:** `q di/qsp/bin/policy.q -dir policy -test` runs the policy's `tests.csv`.

## 2. Write the catalogue

`catalogue.csv` tells the compiler which process holds which rows of each logical table. It grants
nothing.

```
table,source,rows,via
trade,rdb1,today,gw
quote,rdb1,today,gw
orders,rdb2,today,gw
execs,rdb2,today,gw
trade,hdb,history,gw
orders,hdb,history,gw
execs,hdb,history,gw
instruments,reference,all,gw
```

| column | means |
|---|---|
| `table` | a logical table of the policy |
| `source` | the process holding those rows, **by the name your gateway routes to** |
| `rows` | `today`: the policy clock's date, held without a `date` column (an RDB); qsp adds the date to the plan. `history`: every earlier date, partitioned by date (an HDB). `all`: not partitioned |
| `via` | the executor class that runs plans for this source. Each class has its own plan key (step 4) |

A table split across RDBs and an HDB appears once per source. Each date belongs to exactly one
source: at end of day, a query for yesterday goes to the HDB.

## 3. Add the connector to your gateway

The connector is what lets your gateway run the compiler's plans. A plan is ordinary q, already
rewritten for the user and split into one part per process, in your gateway's own routing format.
The connector checks the plan's signature and hands the parts to your gateway's routing, which runs
them as it runs any request.

**If your gateway is shaped like the ticker example's gateway,** use qsp's `di/qsp/estate/exec.q`
as it is. It expects a `route` function and a `ports` dictionary, plus that gateway's request table
(`id`, `pc`, `pn`, `pr`, `pt`, `pp`, `send`, `done`). Load it after the gateway's own code:

```bash
q gw.q -p 5013 -U gw-users.txt -plankeys /etc/qsp/keys/plans/gw -agents qsp
```
```q
\l /path/to/qsp-mod/di/qsp/estate/exec.q     / the last line of gw.q
```

The ticker example does this in `examples/ticker/gw-exec.q`. It's nine lines: it loads the
ticker's gateway, then `exec.q`.

**Any other gateway** (TorQ's, or your own) needs its own connector. `exec.q` is the reference, at
about 120 lines with comments. A connector must:

1. **Accept a sync plan,** `` (`plan;p) ``. `p` is a dictionary ending in `kid` and `sig`. Refuse it
   unless:
   - its `kid` is a key in your plan-key directory;
   - `sig` is HMAC-SHA1, under that key, of `-8!` of every field before `sig`;
   - `expires` hasn't passed;
   - its `id` hasn't run before;
   - every part names a process your gateway routes to.
2. **Run each part** `(process; expr)` through your gateway's own routing, so `expr` is evaluated on
   that process. Keep your gateway's timeouts and its joining of results.
3. **Attest the result.** Return `` `value`hash`sig! `` where `hash` is the hex SHA-1 of `-8!value`
   and `sig` is HMAC-SHA1 of `-8!(planId;hash)` under the plan's key. This is what makes the
   receipt cover what your estate actually returned.
4. **Accept an async plan,** `` (`planasync;cid;p) ``, checked the same way. Answer it with
   `` (`.exec.done;cid;ok;value) `` on the caller's handle. The compiler uses this every few
   seconds to learn which dates each source holds.
5. **Refuse everything else from the compiler's login.** Logins named in `-agents` may send plans
   and nothing else, so that login can't be used to query the data directly.

qsp's estate tests (`q di/qsp/bin/test.q -suite di.qsp.estate`) start a small estate you can run a
new connector against.

**The connector assumes your estate is already secured:**
- the gateway authenticates its clients (`-U` or `.z.pw`), otherwise anyone could claim the
  compiler's login;
- the RDBs, the HDB and the other processes accept connections only from the gateway.

The ticker demo does neither, so anyone can read its RDBs directly. Don't copy that part.

## 4. Make the keys

| key | made with | held by |
|---|---|---|
| a plan key per executor class (`via`) | `qsp.newplankey "/etc/qsp/keys/plans/gw"` | the compiler, and that class's gateways (`-plankeys`) |
| receipt keys | `qsp.newreceiptkey "/etc/qsp/keys/receipts"` | the compiler only |

- Keep the keys out of git, with directories `700` and files `600`. The ticker example's keys are in
  its repository: they're for the demo only.
- A key rotates by adding a file: every `<kid>.key` in the directory verifies, and the newest signs.
- The example's `compiler.q` makes a plan key for any class that has none. Make yours once,
  deliberately, and copy each class's key only to its gateways.

## 5. Start the compiler

Copy qsp's `examples/ticker/compiler.q` into the directory that holds your `policy/` and
`catalogue.csv`. It reads both from its own directory. Then:

```bash
export EXEC_PASS=...     # the compiler's password at your gateway
q compiler.q -p 5020 -U /etc/qsp/compiler-users.txt \
  -keys /etc/qsp/keys/plans -exec gw=gwhost:5013 -execlogin qsp \
  -audit /var/log/qsp/audit.jsonl
```

| flag | |
|---|---|
| `-U` | who may connect to the compiler: agenticq's gateway login, and any q users or admins who query it directly |
| `-keys` | the plan keys, one directory per executor class |
| `-exec gw=HOST:PORT` | the gateway that runs class `gw`'s plans. `-execlogin` (default `qsp`) and `-execpass` (default `env:EXEC_PASS`) are the compiler's login there; that login must be in the connector's `-agents` |
| `-audit FILE` | every decision as a line of JSON, appended as it is made. qsp's in-memory log is trimmed at `auditmax` |

When it starts, the compiler prints "asking each source what it holds". Check it from q, as
agenticq's login:

```q
h:hopen `:compilerhost:5020:agenticq:PASSWORD
h(`.qsp.api;`estate)            / each table: its source, dates and rows. Empty dates: the connector isn't answering
q:"select n:count price by sym from trade where date=",string .z.D
h(`.qsp.execasr;q;`alice)       / run as alice: status, result, rewritten, receipt
```

Use `.qsp.execasr`, not `.qsp.execas`. The compiler holds no data, so `execas` would run the query
in the compiler and fail with "not found when the query ran".

Then check that the compiler's own login can't go around qsp:

```q
g:hopen `:gwhost:5013:qsp:EXEC_PASS
g(`query;`rdb1;"select from trade")    / 'exec: qsp may send only signed plans
```

At this point qsp is complete without agenticq. q users and other gateways can send
`` (`.qsp.execasr;query;user) `` to the compiler as a gateway login.

## 6. Install and configure agenticq

```bash
git clone <agenticq> && cd agenticq
uv venv -p 3.12 .venv && uv pip install -p .venv/bin/python -e .
cp agenticq.example.toml agenticq.toml
```

The settings that point agenticq at your estate (every key is in `agenticq.example.toml`):

```toml
[qsp]
address = "compilerhost:5020"     # the compiler, not the gateway
login = "agenticq"                # in the compiler's -U file and the policy's gateways.csv
password = "env:QSP_PASS"

[core]
users = "~/.agenticq/users.txt"   # q's -U format: every policy user who will use agenticq,
                                  # the edge's login, any admins

[auth]
users_file = "~/.agenticq/users.txt"   # or header/proxies (SSO) or oidc_issuer/oidc_audience

[agent]
guidance = "agents/guidance/mydata.md"
```

- **The users file** needs every person by the name the policy knows them. Each also needs a
  password with `users_file`. With SSO or OIDC people never type it, but the core still needs the
  name.
- **Write a guidance file** for your data: its terms of art, conventions and traps. It's what the
  agent knows about your business beyond the schema. [agents/guidance/ticker.md](../agents/guidance/ticker.md)
  is the ticker estate's. Column descriptions in the policy's `schema.csv` matter as much: the
  agent reads them in every brief.

Then:

```bash
export QSP_PASS=... EDGE_PASS=... OPENAI_API_KEY=...
.venv/bin/agenticq doctor     # q, di.qsp, the users file, qsp's answer, every policy user, the model keys
.venv/bin/agenticq up         # agenticq's q process and its edge
```

Open `http://localhost:8080/` and sign in.

## 7. Connect people and agents

| client | how |
|---|---|
| **Browser** | `https://HOST/`: sign in, then chat. Answers come with reports, charts drawn from receipted rows, and a receipt inspector |
| **Claude Code** | `claude mcp add --transport http agenticq https://HOST/mcp`, plus the sign-in below. Optionally copy agenticq's skill and analyst subagent: `cp -r agents/.claude/skills/agenticq ~/.claude/skills/` |
| **IDE agents** (Cursor, Copilot, Codex) | the same MCP address, and [agents/AGENTS.md](../agents/AGENTS.md) in the project for the ground rules |
| **Your own app** | `POST /api/agent` with a question, or `POST /api/<call>` (`open`, `brief`, `query`, `check`) to bring your own agent |
| **q** | `` (`.agenticq;call;args) `` over IPC to agenticq's core as a policy user, or straight to the compiler with `.qsp.execasr` (step 5) |

An MCP client is bound to a person by the credential it sends. No tool takes a user argument.

- **With `users_file`,** each person adds their own login as a header:
  ```bash
  claude mcp add --transport http agenticq https://HOST/mcp \
    --header "Authorization: Basic $(printf 'alice:PASSWORD' | base64)"
  ```
  The password is stored in plain text in Claude Code's config, so use this only over HTTPS and
  for small teams.
- **With OIDC,** the client finds the edge's OAuth metadata at
  `/.well-known/oauth-protected-resource` and signs the person in through your identity provider.
  No password is stored. Claude Code normally registers itself with the identity provider
  automatically. Many corporate providers turn that off, and Claude Code then fails with a
  "Dynamic Client Registration rejected" error. Test this with your provider before rolling it out.

## 8. Before you call it production

- [ ] The gateway authenticates its clients, and the RDBs, the HDB and the other processes accept only the gateway.
- [ ] The compiler's login at the gateway is in the connector's `-agents`, with a strong password.
- [ ] agenticq's login is in `gateways.csv`, scoped to a group, with a strong password in the compiler's `-U` file.
- [ ] Plan keys: one per executor class, outside git, each copied only to that class's gateways.
- [ ] Receipt keys set (`receiptkeys`), held by the compiler only.
- [ ] `-T` and `-w` on every process that evaluates queries; `maxrows`, `maxpartitions` and `requirepartition` in the policy.
- [ ] The audit log is written to durable storage (`-audit`) and shipped where compliance can read it.
- [ ] The edge is behind TLS, with SSO or OIDC, and `session_key` set.
- [ ] The policy's tests run in CI.

[examples/production](../examples/production/README.md) has systemd units, a Caddy proxy with
oauth2-proxy, and Prometheus config. [docs/operations.md](operations.md) covers running agenticq.

## When something's wrong

| you see | it means |
|---|---|
| `not found when the query ran: <table>` | the query ran in the compiler, which holds no data: send `.qsp.execasr`, not `.qsp.execas` |
| `.qsp.api estate` shows no dates for a source | the compiler can't ask it: the connector isn't loaded, doesn't answer `planasync`, or `-exec` points at the wrong gateway |
| `exec: unknown plan key` | the gateway's `-plankeys` directory doesn't hold the key the compiler signed with |
| `exec: bad signature` | the plan changed in transit, or the keys differ between the compiler and the gateway |
| `exec: plan expired` | the clocks of the compiler's host and the gateway's host disagree, or the gateway was too busy to pick the plan up |
| `exec: plan names a process this gateway does not route to` | a catalogue `source` isn't one of the gateway's process names |
| `exec: qsp may send only signed plans` | working as intended: the compiler's login sent something other than a plan |
| `users.outofscope` | agenticq's login named someone outside its `gateways.csv` group |
| `unknown or not-permitted column: .z.D` | queries can't call system functions: put the date in the query as a literal |
