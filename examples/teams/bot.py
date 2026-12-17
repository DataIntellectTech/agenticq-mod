#!/usr/bin/env python3
"""Microsoft Teams bot for agenticq, built on the Microsoft 365 Agents SDK.

Receives messages from Microsoft Teams (or the local Microsoft 365 Agents Playground) on
POST /api/messages, forwards each question to agenticq's POST /api/agent SSE endpoint as the
asking user, keeps the typing indicator alive while tools run, and replies with an Adaptive Card
showing the answer, signed receipts, and number-check summary.

See examples/teams/README.md for setup, identity mapping, and local testing.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, AsyncIterator

import httpx
from dotenv import load_dotenv

# Load examples/teams/.env (and cwd .env if present) before reading os.environ settings.
load_dotenv(Path(__file__).with_name(".env"))
load_dotenv()

log = logging.getLogger("agenticq.teams")

# ------------------------------------------------------------------ configuration

AGENTICQ_URL = os.environ.get("AGENTICQ_URL", "http://localhost:8080").rstrip("/")
AGENTICQ_AUTH_MODE = os.environ.get("AGENTICQ_AUTH_MODE", "basic").lower()  # basic | header | oidc
AGENTICQ_AUTH_HEADER = os.environ.get("AGENTICQ_AUTH_HEADER", "X-Forwarded-User")
AGENTICQ_USER = os.environ.get("AGENTICQ_USER", "")
AGENTICQ_PASSWORD = os.environ.get("AGENTICQ_PASSWORD", "")
AGENTICQ_TOKEN = os.environ.get("AGENTICQ_TOKEN", "")
AGENTICQ_MODEL = os.environ.get("AGENTICQ_MODEL", "")
AGENTICQ_TIMEOUT = float(os.environ.get("AGENTICQ_TIMEOUT", "300"))
TEAMS_USER_MAP_PATH = os.environ.get("TEAMS_USER_MAP", "")
TEAMS_ALLOW_GROUP_CHATS = os.environ.get("TEAMS_ALLOW_GROUP_CHATS", "").lower() in ("1", "true", "yes")
TEAMS_PLAIN_TEXT = os.environ.get("TEAMS_PLAIN_TEXT", "").lower() in ("1", "true", "yes")
BOT_HOST = os.environ.get("HOST", "0.0.0.0")
BOT_PORT = int(os.environ.get("PORT", "3978"))

HELP_TEXT = (
    "Ask any question about your data in plain English. "
    "Follow-up questions continue the same agenticq session.\n\n"
    "Commands:\n"
    "- `/new` — start a fresh conversation session\n"
    "- `/whoami` — show your mapped agenticq user and current session\n"
    "- `/help` — show this message"
)


# ------------------------------------------------------------------ pure helpers


def load_user_map(path: str) -> dict[str, str]:
    """Load an optional JSON mapping of Teams aad_object_id / email / name -> qsp policy user."""
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        log.warning("TEAMS_USER_MAP file not found: %s", path)
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("TEAMS_USER_MAP must be a JSON object mapping Teams identity -> policy user")
    return {str(k).lower(): str(v) for k, v in data.items()}


def resolve_policy_user(
    *,
    aad_object_id: str | None = None,
    email: str | None = None,
    name: str | None = None,
    user_map: dict[str, str] | None = None,
    default_user: str = "",
) -> str:
    """Resolve a Teams sender to an agenticq/qsp policy username.

    Checks TEAMS_USER_MAP by Entra AAD Object ID first, then email/UPN, then display name.
    Falls back to the email's local part (or default_user in local dev).
    """
    umap = user_map or {}
    for candidate in (aad_object_id, email, name):
        if candidate and candidate.lower() in umap:
            return umap[candidate.lower()]
    if email and "@" in email:
        return email.split("@", 1)[0]
    return default_user


def strip_bot_mention(text: str, bot_name: str = "") -> str:
    """Remove leading <at>BotName</at> Teams mention tags from channel/group messages."""
    cleaned = re.sub(r"<at>.*?</at>", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    if bot_name and cleaned.lower().startswith(f"@{bot_name.lower()}"):
        cleaned = cleaned[len(bot_name) + 1 :].strip()
    return cleaned


def build_agenticq_headers(
    policy_user: str,
    *,
    auth_mode: str = AGENTICQ_AUTH_MODE,
    auth_header: str = AGENTICQ_AUTH_HEADER,
    password: str = AGENTICQ_PASSWORD,
    bearer_token: str = AGENTICQ_TOKEN,
) -> dict[str, str]:
    """Build HTTP headers to authenticate a request to agenticq edge."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    if auth_mode == "header":
        if not policy_user:
            raise ValueError("Cannot authenticate with header mode: no policy user resolved")
        headers[auth_header] = policy_user
    elif auth_mode == "oidc":
        if not bearer_token:
            raise ValueError("Cannot authenticate with oidc mode: no bearer token available")
        headers["Authorization"] = f"Bearer {bearer_token}"
    elif auth_mode == "basic":
        if not policy_user:
            raise ValueError("Cannot authenticate with basic mode: set AGENTICQ_USER or TEAMS_USER_MAP")
        cred = base64.b64encode(f"{policy_user}:{password}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {cred}"
    else:
        raise ValueError(f"Unknown AGENTICQ_AUTH_MODE: {auth_mode!r} (expected basic, header, or oidc)")
    return headers


async def iter_sse_events(lines: AsyncIterator[str]) -> AsyncIterator[tuple[str, Any]]:
    """Parse server-sent events from an async line iterator into (event, json_data) pairs."""
    ev = ""
    data: list[str] = []
    async for raw in lines:
        line = raw.rstrip("\r\n")
        if line.startswith("event: "):
            ev = line[7:]
        elif line.startswith("data: "):
            data.append(line[6:])
        elif not line and ev:
            yield ev, json.loads("\n".join(data))
            ev, data = "", []


def build_answer_card(result: dict[str, Any], policy_user: str) -> dict[str, Any]:
    """Build a Microsoft Teams Adaptive Card (v1.5) for an agenticq answer and its receipts."""
    answer = (result.get("answer") or "(no answer)").strip()
    receipts: list[str] = result.get("receipts") or []
    check = (result.get("check") or {}).get("summary") or {}
    session = result.get("session") or ""
    turns = result.get("turns")
    seconds = result.get("seconds")

    body: list[dict[str, Any]] = [
        {
            "type": "TextBlock",
            "text": answer,
            "wrap": True,
        }
    ]

    facts: list[dict[str, str]] = []
    if check.get("numbers"):
        traced = int(check.get("matched", 0)) + int(check.get("derived", 0))
        facts.append({"title": "Verified", "value": f"{traced}/{check['numbers']} numbers traced to receipts"})
    if receipts:
        shown = ", ".join(receipts[:6]) + (f" (+{len(receipts) - 6} more)" if len(receipts) > 6 else "")
        facts.append({"title": "Receipts", "value": shown})
    if policy_user:
        facts.append({"title": "User", "value": policy_user})
    if session:
        facts.append({"title": "Session", "value": session})
    if turns is not None and seconds is not None:
        facts.append({"title": "Runtime", "value": f"{turns} model calls · {seconds} s"})

    if facts:
        body.append(
            {
                "type": "FactSet",
                "separator": True,
                "spacing": "Medium",
                "facts": facts,
            }
        )

    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.5",
        "msteams": {"width": "Full"},
        "body": body,
    }


def format_plain_answer(result: dict[str, Any], policy_user: str) -> str:
    """Plain-Markdown fallback when TEAMS_PLAIN_TEXT=1."""
    parts = [(result.get("answer") or "(no answer)").strip()]
    receipts: list[str] = result.get("receipts") or []
    check = (result.get("check") or {}).get("summary") or {}
    footer: list[str] = []
    if check.get("numbers"):
        traced = int(check.get("matched", 0)) + int(check.get("derived", 0))
        footer.append(f"{traced}/{check['numbers']} numbers traced")
    if receipts:
        footer.append("receipts: " + ", ".join(receipts))
    if policy_user:
        footer.append(f"user: {policy_user}")
    if result.get("session"):
        footer.append(f"session: {result['session']}")
    if footer:
        parts.append("_" + " · ".join(footer) + "_")
    return "\n\n".join(parts)


# ------------------------------------------------------------------ agenticq HTTP client


class AgenticqClient:
    """Async client for agenticq's POST /api/agent endpoint (SSE)."""

    def __init__(self, base_url: str = AGENTICQ_URL, timeout: float = AGENTICQ_TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.http = httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10.0))

    async def close(self) -> None:
        await self.http.aclose()

    async def ask(
        self,
        question: str,
        *,
        policy_user: str,
        session: str | None = None,
        bearer_token: str = AGENTICQ_TOKEN,
        on_status=None,
    ) -> dict[str, Any]:
        headers = build_agenticq_headers(policy_user, bearer_token=bearer_token)
        payload = {
            "question": question,
            "session": session,
            "model": AGENTICQ_MODEL,
            "report": False,
            "client": "teams-bot",
        }
        async with self.http.stream("POST", f"{self.base_url}/api/agent", json=payload, headers=headers) as resp:
            if resp.status_code >= 400:
                detail = (await resp.aread()).decode("utf-8", "replace")[:300]
                raise RuntimeError(f"agenticq HTTP {resp.status_code}: {detail}")
            async for ev, data in iter_sse_events(resp.aiter_lines()):
                if ev in ("status", "tool_call") and on_status is not None:
                    await on_status(ev, data)
                elif ev == "done":
                    if not data.get("ok"):
                        raise RuntimeError(str(data.get("error") or "agenticq returned an error"))
                    return data["data"]
        raise RuntimeError("agenticq stream ended without a done event")


# ------------------------------------------------------------------ Teams bot server


def create_app():
    """Wire up the Microsoft 365 Agents SDK AgentApplication and aiohttp web server."""
    from aiohttp import web
    from microsoft_agents.activity import Activity, ActivityTypes, Attachment, load_configuration_from_env
    from microsoft_agents.authentication.msal import MsalConnectionManager
    from microsoft_agents.hosting.aiohttp import (
        CloudAdapter,
        jwt_authorization_middleware,
        start_agent_process,
    )
    from microsoft_agents.hosting.core import (
        AgentApplication,
        AgentAuthConfiguration,
        MemoryStorage,
        TurnContext,
        TurnState,
    )

    sdk_config = load_configuration_from_env(os.environ)
    if sdk_config.get("CONNECTIONS"):
        connection_manager = MsalConnectionManager(**sdk_config)
        auth_config = connection_manager.get_default_connection().config
        log.info("Azure Bot authentication enabled (CONNECTIONS configured)")
    else:
        auth_config = AgentAuthConfiguration(anonymous_allowed=True)
        connection_manager = MsalConnectionManager(
            connections_configurations={"SERVICE_CONNECTION": auth_config}
        )
        log.warning(
            "No Azure Bot CONNECTIONS configured; running in local anonymous mode "
            "(for Microsoft 365 Agents Playground only)"
        )

    adapter = CloudAdapter(connection_manager=connection_manager)

    storage = MemoryStorage()
    agent_app = AgentApplication[TurnState](
        storage=storage,
        adapter=adapter,
        connection_manager=connection_manager,
    )

    client = AgenticqClient()
    user_map = load_user_map(TEAMS_USER_MAP_PATH)
    # In-memory map of (conversation_id, user_id) -> agenticq session ID.
    # For multi-replica production deployments, back this with Redis or Cosmos DB.
    sessions: dict[tuple[str, str], str] = {}

    def sender_key(context: TurnContext) -> tuple[str, str]:
        conv_id = getattr(context.activity.conversation, "id", "") or ""
        user_id = getattr(context.activity.from_property, "id", "") or ""
        return (conv_id, user_id)

    def resolve_sender(context: TurnContext) -> str:
        fp = context.activity.from_property
        aad_id = getattr(fp, "aad_object_id", None) if fp else None
        name = getattr(fp, "name", None) if fp else None
        # Note: in Teams, email/UPN is not always populated directly on from_property;
        # use TEAMS_USER_MAP keyed by aad_object_id, or fetch via Teams roster / Entra SSO.
        email = getattr(fp, "email", None) if fp else None
        return resolve_policy_user(
            aad_object_id=aad_id,
            email=email,
            name=name,
            user_map=user_map,
            default_user=AGENTICQ_USER,
        )

    @agent_app.conversation_update("membersAdded")
    async def on_members_added(context: TurnContext, state: TurnState):
        bot_id = getattr(context.activity.recipient, "id", None)
        for member in context.activity.members_added or []:
            if getattr(member, "id", None) != bot_id:
                await context.send_activity(
                    "Hi! I'm connected to **agenticq** — ask a question about your kdb+ data "
                    "and every query will run under your qsp policy.\n\n" + HELP_TEXT
                )

    @agent_app.activity("message")
    async def on_message(context: TurnContext, state: TurnState):
        conv_type = (getattr(context.activity.conversation, "conversation_type", "") or "").lower()
        if conv_type in ("groupchat", "channel") and not TEAMS_ALLOW_GROUP_CHATS:
            await context.send_activity(
                "For data governance, this bot only answers in **1:1 personal chats** so results "
                "from your qsp policy aren't shared with people in another role. "
                "Message me directly to ask your question."
            )
            return

        bot_name = getattr(context.activity.recipient, "name", "") or ""
        text = strip_bot_mention(context.activity.text or "", bot_name)
        if not text:
            return

        key = sender_key(context)
        policy_user = resolve_sender(context)
        cmd = text.lower()

        if cmd in ("/help", "help"):
            await context.send_activity(HELP_TEXT)
            return
        if cmd in ("/new", "/reset", "new", "reset"):
            sessions.pop(key, None)
            await context.send_activity("Started a new agenticq session. Ask your next question.")
            return
        if cmd in ("/whoami", "whoami"):
            sid = sessions.get(key) or "(none yet)"
            await context.send_activity(
                f"Policy user: `{policy_user or '(unmapped)'}` · Auth mode: `{AGENTICQ_AUTH_MODE}` · Session: `{sid}`"
            )
            return

        if not policy_user and AGENTICQ_AUTH_MODE != "oidc":
            await context.send_activity(
                "I couldn't map your Teams account to an agenticq user. "
                "Add your Entra ID Object ID to `TEAMS_USER_MAP` (or set `AGENTICQ_USER` for local testing)."
            )
            return

        # Keep the Teams typing indicator alive while agenticq plans, queries, and verifies.
        stop_typing = asyncio.Event()

        async def keep_typing() -> None:
            while not stop_typing.is_set():
                try:
                    await context.send_activity(Activity(type=ActivityTypes.typing))
                except Exception:
                    return
                try:
                    await asyncio.wait_for(stop_typing.wait(), timeout=4.0)
                except asyncio.TimeoutError:
                    continue

        typing_task = asyncio.create_task(keep_typing())
        try:
            result = await client.ask(
                text,
                policy_user=policy_user,
                session=sessions.get(key),
            )
        except Exception as exc:
            log.exception("agenticq request failed")
            await context.send_activity(f"Sorry, agenticq couldn't complete that request: `{exc}`")
            return
        finally:
            stop_typing.set()
            await typing_task

        if result.get("session"):
            sessions[key] = result["session"]

        if TEAMS_PLAIN_TEXT:
            await context.send_activity(format_plain_answer(result, policy_user))
        else:
            card = build_answer_card(result, policy_user)
            reply = Activity(
                type=ActivityTypes.message,
                attachments=[
                    Attachment(
                        content_type="application/vnd.microsoft.card.adaptive",
                        content=card,
                    )
                ],
            )
            await context.send_activity(reply)

    async def messages(req: web.Request) -> web.Response:
        return await start_agent_process(req, req.app["agent_app"], req.app["adapter"])

    async def healthz(_req: web.Request) -> web.Response:
        return web.json_response({"ok": True, "agenticq_url": AGENTICQ_URL, "auth_mode": AGENTICQ_AUTH_MODE})

    async def on_cleanup(_app: web.Application) -> None:
        await client.close()

    @web.middleware
    async def auth_middleware(req: web.Request, handler):
        if req.path == "/healthz":
            return await handler(req)
        return await jwt_authorization_middleware(req, handler)

    # jwt_authorization_middleware verifies incoming Azure Bot Service tokens in production,
    # and allows anonymous local calls when running against the Microsoft 365 Agents Playground.
    app = web.Application(middlewares=[auth_middleware])
    app["agent_configuration"] = auth_config
    app["agent_app"] = agent_app
    app["adapter"] = adapter
    app.router.add_post("/api/messages", messages)
    app.router.add_get("/healthz", healthz)
    app.on_cleanup.append(on_cleanup)
    return app


def main() -> None:
    from aiohttp import web

    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    app = create_app()
    log.info("Starting agenticq Teams bot on http://%s:%d/api/messages", BOT_HOST, BOT_PORT)
    web.run_app(app, host=BOT_HOST, port=BOT_PORT)


if __name__ == "__main__":
    main()
