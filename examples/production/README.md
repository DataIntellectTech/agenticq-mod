# Running agenticq for real

The examples run everything on one machine with demo passwords. This is the layout for a team:
the data stays where it is, qsp is the only thing that touches it, agenticq holds no data, and
people sign in through your identity provider.

```
 people ──HTTPS──▶ proxy (TLS, SSO) ──▶ agenticq edge ──IPC──▶ agenticq core ──IPC──▶ qsp ──▶ your data
 MCP clients ─────HTTPS + OIDC token──┘   :8080              :8090                  :5100
 Prometheus ──▶ /metrics (from the edge's host)
```

| host | runs | holds |
|---|---|---|
| data host | qsp (`qsp.service`): `bin/serve.q` on the HDB, or in front of your gateway (`-gw`), or a compiler with executors for an estate | the policy, receipt keys, the audit log |
| agenticq host | `agenticq up` (`deploy/systemd/agenticq.service`), behind the proxy | sessions and chats (the store), users' workspaces, model keys |

## 1. qsp, on the data host

```bash
sudo cp examples/production/qsp.service /etc/systemd/system/    # edit the paths and options first
sudo systemctl enable --now qsp
```

- **The policy** is a directory under version control, checked in CI with qsp's `bin/policy.q -test`.
- **agenticq's login** is a gateway of the policy (`-gateway agenticq`, or `gateways.csv`), scoped to
  the group of people agents act for (`gateways.csv` `users`), with a strong password in qsp's `-U`
  file.
- **Receipt keys:** add `receiptkeys` to the policy's `config.csv` so receipts are signed
  (`qsp.newreceiptkey` makes one).
- **Limits:** `-T` and `-w` on whatever evaluates queries; `maxrows`, `maxpartitions` and
  `requirepartition` in the policy.
- **Data elsewhere:** `-gw HOST:PORT` evaluates every policed query at your gateway (add `-cache DIR`
  to keep results); an estate across RDBs and HDBs is a compiler with executors (qsp's
  `docs/estate.md`). agenticq is the same either way.

## 2. agenticq, on its host

```bash
sudo useradd -r -d /opt/agenticq agenticq
sudo git clone <this repository> /opt/agenticq && cd /opt/agenticq
sudo uv venv -p 3.12 .venv && sudo uv pip install -p .venv/bin/python .
sudo install -d -m 700 -o agenticq /etc/agenticq /var/lib/agenticq
sudo cp examples/production/agenticq.toml /etc/agenticq/          # edit: addresses, names, paths
sudo install -m 600 -o agenticq /dev/null /etc/agenticq/secrets.env  # QSP_PASS, EDGE_PASS, AGENTICQ_SESSION_KEY, model keys
sudo cp deploy/systemd/agenticq.service /etc/systemd/system/
sudo -u agenticq env $(cat /etc/agenticq/secrets.env) .venv/bin/agenticq doctor -c /etc/agenticq/agenticq.toml
sudo systemctl enable --now agenticq
```

- **The core's users file** (`[core] users`) needs a line for each person who will use agenticq
  (their name as the policy knows it - the proxy's header or the token's claim), the edge's login,
  and any admins. With SSO, people never type these passwords: the core needs the names, and the
  edge's line needs a real secret.
- **Models:** a models file (`[models] file`) names each model, its endpoint and the environment
  variable holding its key. Set `tokens_per_day` to cap spend per person.
- **A second agenticq host** for resilience needs its own store, sticky routing by user, and the
  same `session_key`.

## 3. Sign-in and TLS

Choose one, in `[auth]`:

| how people sign in | set | in front |
|---|---|---|
| Your SSO, for the browser | `header = "X-Forwarded-User"`, `proxies = ["<the proxy's address>"]` | a proxy that authenticates and sets the header: `Caddyfile` here, with oauth2-proxy |
| OIDC tokens, for MCP clients and programs | `oidc_issuer`, `oidc_audience` | any TLS proxy; MCP clients get the OAuth metadata at `/.well-known/oauth-protected-resource` |
| The sign-in page | `users_file`, with real passwords | any TLS proxy; set `session_key` |

Behind a proxy, set `[edge] public = true`, `hosts = ["agenticq.example.com"]` and
`base_url = "https://agenticq.example.com"`. The edge still refuses a request naming another host,
or coming from another site's page.

## 4. Watching it

- `GET /healthz`: the core, qsp as last heard from (within 30 s), and the model gateway; 503 when not
  ok. Point the load balancer's health check at it.
- `GET /metrics` from the edge's host: calls, agent turns, model requests by status, tokens
  (`prometheus.yml` here).
- Logs: one JSON line per call from the core and the edge (`journalctl -u agenticq`), and qsp's audit
  log of every decision. The core's admin calls give candidate terms, probe alerts and metrics per
  model, client or user.

## Files

| file | for |
|---|---|
| `agenticq.toml` | agenticq behind an SSO proxy, pointed at qsp on another host |
| `qsp.service` | qsp as a systemd service on the data host |
| `Caddyfile` | TLS, and oauth2-proxy in front of the edge setting `X-Forwarded-User` |
| `prometheus.yml` | scraping the edge's metrics |
