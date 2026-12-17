# Microsoft Teams bot

A Microsoft Teams bot that puts `agenticq` in Teams chat, built with the
[Microsoft 365 Agents SDK for Python](https://github.com/microsoft/Agents-for-python) (the
successor to the legacy Bot Framework SDK). Every question in Teams is forwarded to `agenticq`'s
`POST /api/agent` endpoint as the asking user, so `qsp` enforces that person's policy and returns
signed receipts in an Adaptive Card.

```
  Microsoft Teams (1:1 chat)
         │  HTTPS (Bot Service activity + Entra JWT)
         ▼
  examples/teams/bot.py (:3978/api/messages)
         │  POST /api/agent (SSE) · X-Forwarded-User / OIDC Bearer / Basic
         ▼
  agenticq edge (:8080) ──IPC──▶ agenticq core (:8090) ──IPC──▶ qsp (:5100) ──▶ kdb+ data
```

## What is involved

Connecting a Teams bot to `agenticq` has four moving parts:

1. **The bot service (`bot.py`)** — An `aiohttp` server using `microsoft-agents-hosting-aiohttp`
   and `microsoft-agents-hosting-core`. It exposes `POST /api/messages` (verified by
   `jwt_authorization_middleware`), maps the Teams sender to an `agenticq`/`qsp` user, keeps the
   typing indicator alive while `agenticq` plans and queries over SSE, remembers each user's
   `agenticq` `session` ID for follow-up turns, and replies with an Adaptive Card containing the
   answer, receipt IDs, and number-check count.
2. **Azure Bot registration (for real Teams)** — An **Azure Bot** resource backed by a **Microsoft
   Entra ID App Registration** (Single-Tenant recommended) with the **Microsoft Teams** channel
   enabled. Its Messaging Endpoint points at `https://<your-bot-host>/api/messages`, and its
   `CLIENTID`, `CLIENTSECRET`, and `TENANTID` go into `.env`.
3. **HTTPS endpoint** — Microsoft Bot Service only delivers activities over HTTPS. Locally, use
   [Dev Tunnels](https://learn.microsoft.com/en-us/azure/developer/dev-tunnels/overview) or
   `ngrok http 3978`; in production, run `bot.py` behind a TLS reverse proxy or in Azure App Service
   / Container Apps.
4. **Teams app package (`appPackage/manifest.json`)** — A zip containing `manifest.json` (Teams
   schema `v1.19`) plus two PNG icons (`color.png` 192×192 and `outline.png` 32×32). Upload it in
   Teams via **Apps → Manage your apps → Upload a custom app** (or publish to your org's app catalog
   in the Teams Admin Center).

## Governance and identity

> **qsp decides and attests. agenticq advises and composes.** The bot never touches kdb+ directly
> and never sees data outside the asking user's `qsp` policy.

### Mapping Teams users to `qsp` users

Choose how the bot authenticates each request to `agenticq edge`:

| mode (`AGENTICQ_AUTH_MODE`) | `agenticq.toml` `[auth]` | when to use |
|---|---|---|
| `basic` | `users_file` (default in `examples/run.sh`) | Local development against `examples/run.sh equities` with the Agents Playground |
| `header` | `header = "X-Forwarded-User"`, `proxies = ["127.0.0.1"]` | Internal deployment where `bot.py` runs on the same host (or a trusted proxy IP) as `agenticq edge`. `bot.py` verifies Microsoft's Bot Service JWT, resolves the sender's Entra `aad_object_id` via `TEAMS_USER_MAP` (see `user_map.example.json`), and sends `X-Forwarded-User` |
| `oidc` | `oidc_issuer`, `oidc_audience`, `oidc_user_claim` | Highest assurance: configure an OAuth Connection (Teams Bot SSO) on the Azure Bot so Teams issues a user-delegated Entra ID JWT for `agenticq`, and pass it as `Authorization: Bearer <token>` |

### Why group chats and channels are disabled by default

In a 1:1 personal chat, only the asking user sees the reply. In a shared channel or group chat, if
a privileged user (e.g. `quant1`) asks a question, everyone in the channel—including people with
narrower `qsp` policies—would see the bot's reply.

Accordingly, `appPackage/manifest.json` declares `"scopes": ["personal"]` only, and `bot.py`
refuses `groupChat` and `channel` conversations unless you explicitly set
`TEAMS_ALLOW_GROUP_CHATS=1`.

## 1. Try it locally (no Azure account needed)

You can test the full bot loop locally using `examples/run.sh equities` and the
[Microsoft 365 Agents Playground](https://github.com/microsoft/Agents-Playground).

```bash
# Terminal 1: start qsp + agenticq on the equities example (http://localhost:8080)
examples/run.sh equities

# Terminal 2: install the bot dependencies in a venv and start the bot
uv venv -p 3.12 .venv-teams
uv pip install -p .venv-teams/bin/python -r examples/teams/requirements.txt
cp examples/teams/.env.example examples/teams/.env
.venv-teams/bin/python examples/teams/bot.py

# Terminal 3: launch the local Microsoft 365 Agents Playground against the bot
npx -y @microsoft/m365agentsplayground -e http://127.0.0.1:3978/api/messages -c msteams
```

Ask `"What was NVDA's VWAP on 2026.10.08?"`, then follow up with `"and AAPL's?"`. You will see the
typing indicator while `agenticq` runs, followed by an Adaptive Card with the answer, verified
number count, signed receipt IDs, and session ID.

### Bot commands

- `/new` (or `/reset`) — start a fresh `agenticq` session
- `/whoami` — display your mapped `qsp` policy user, auth mode, and current session ID
- `/help` — show usage instructions

## 2. Connect to real Microsoft Teams

1. **Create an Azure Bot:**
   - In the Azure Portal, create an **Azure Bot** resource (Single-Tenant, with a new or existing
     Microsoft Entra ID App Registration).
   - Under **Configuration → Manage Password**, create a client secret.
   - Under **Channels**, add **Microsoft Teams**.
2. **Expose the bot over HTTPS:**
   - For development: `ngrok http 3978` (or `devtunnel host -p 3978 --allow-anonymous`).
   - Set the Azure Bot's **Messaging endpoint** to `https://<your-host>/api/messages`.
3. **Configure `.env` and `agenticq.toml`:**
   - Set `CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID`, `...CLIENTSECRET`, and
     `...TENANTID` in `examples/teams/.env`.
   - Set `AGENTICQ_AUTH_MODE=header`, point `TEAMS_USER_MAP` at your Entra Object ID → `qsp` user
     mapping file, and configure `agenticq` with `[auth] header = "X-Forwarded-User"` and
     `proxies = ["127.0.0.1"]` (see `examples/teams/agenticq.toml`).
4. **Package and sideload into Teams:**
   - Replace `{{TEAMS_APP_ID}}`, `{{BOT_APP_ID}}`, and `{{BOT_DOMAIN}}` in
     `examples/teams/appPackage/manifest.json`.
   - Add `color.png` (192×192) and `outline.png` (32×32) beside `manifest.json`, zip the three
     files, and upload the zip in Microsoft Teams (**Apps → Manage your apps → Upload a custom
     app**).

## Files

| file | purpose |
|---|---|
| `bot.py` | Microsoft 365 Agents SDK (`aiohttp`) bot forwarding questions to `POST /api/agent` over SSE and rendering Adaptive Cards |
| `requirements.txt` | Python packages (`microsoft-agents-*`, `httpx`, `python-dotenv`) |
| `agenticq.toml` | Example `agenticq` config trusting `X-Forwarded-User` from the local bot (or Entra OIDC tokens) |
| `.env.example` | Environment template for both local Playground testing and Azure Bot credentials |
| `user_map.example.json` | Example Entra ID Object ID / email → `qsp` policy username mapping |
| `appPackage/manifest.json` | Teams app manifest (`v1.19`) scoped to `personal` 1:1 chat with `/new`, `/whoami`, `/help` commands |
