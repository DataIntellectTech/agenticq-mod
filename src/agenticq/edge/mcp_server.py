"""MCP: agenticq's tools, served with the official SDK's streamable HTTP transport.

The tools are agenticq's own definitions (`tools` from the q side), so the browser chat and every
MCP client get the same list. A tool call is agenticq's call of that name, made as the signed-in
user in an agenticq session of theirs: one per MCP session, opened on first use and closed when the
client ends the session (DELETE). A client without MCP sessions (the stateless protocol versions)
gets one agenticq session per user, as agenticq's own MCP endpoint did.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import mcp.types as t
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from . import __version__
from .qconn import QPool, QRefused, QUnavailable

log = logging.getLogger("agenticq.edge.mcp")


def as_text(x: Any) -> str:
    return x if isinstance(x, str) else json.dumps(x)


def tool_result(r: dict) -> t.CallToolResult:
    """agenticq's answer as MCP tool content: JSON text, an error when refused"""
    if not r.get("ok"):
        return t.CallToolResult(content=[t.TextContent(type="text", text=as_text(r.get("error")))], is_error=True)
    d = r.get("data")
    bad = isinstance(d, dict) and "status" in d and d["status"] != "ok"
    return t.CallToolResult(content=[t.TextContent(type="text", text=as_text(d))], is_error=bad)


def failed(m: str) -> t.CallToolResult:
    return t.CallToolResult(content=[t.TextContent(type="text", text=m)], is_error=True)


class AgenticqMCP:
    def __init__(self, q: QPool):
        self.q = q
        self.tools: list[t.Tool] = []
        self.sessions: dict[str, tuple[str, str]] = {}   # MCP session -> (user, agenticq session)
        self.peruser: dict[str, str] = {}                # user -> agenticq session, without MCP sessions
        self._opening = asyncio.Lock()
        self.server = Server("agenticq", version=__version__, on_list_tools=self.list_tools,
                             on_call_tool=self.call_tool)
        self.manager = StreamableHTTPSessionManager(app=self.server, json_response=False)

    async def load(self) -> None:
        """the tools and the primer, from agenticq"""
        defs = await self.q.json("tools", self.q.login)
        self.tools = [t.Tool(name=d["name"], description=d["description"], input_schema=d["inputSchema"]) for d in defs]
        self.server.instructions = await self.q.json("primer", self.q.login)

    async def list_tools(self, ctx, params) -> t.ListToolsResult:
        return t.ListToolsResult(tools=self.tools)

    async def _session(self, user: str, sid: str | None, client: str) -> str:
        async with self._opening:
            if sid and sid in self.sessions:
                u, s = self.sessions[sid]
                if u != user:
                    raise PermissionError(f"MCP session {sid} is not yours")
                return s
            if not sid and user in self.peruser:
                return self.peruser[user]
            r = await self.q.call(user, "open", {"client": "mcp", "model": client})
            if not r.get("ok"):
                raise QRefused(as_text(r.get("error")))
            s = r["data"]
            if sid:
                self.sessions[sid] = (user, s)
            else:
                self.peruser[user] = s
            return s

    async def call_tool(self, ctx, params: t.CallToolRequestParams) -> t.CallToolResult:
        req = ctx.request
        user = req.scope.get("agq.user") if req is not None else None
        if not user:
            return failed("agenticq: no signed-in user on this request")
        name = params.name
        if name not in {x.name for x in self.tools}:
            return failed(f"unknown tool: {name}")
        sid = req.headers.get("mcp-session-id")
        cp = ctx.session.client_params if ctx.session else None
        client = cp.client_info.name if cp is not None and getattr(cp, "client_info", None) else ""
        try:
            s = await self._session(user, sid, client)
            # only the arguments the tool's schema names: agenticq makes a symbol of every key it parses
            props = next((set((t.input_schema or {}).get("properties") or {}) for t in self.tools if t.name == name), set())
            args = {k: v for k, v in (params.arguments or {}).items() if k in props}
            return tool_result(await self.q.call(user, name, args, s))
        except PermissionError as e:
            return failed(str(e))
        except QRefused as e:
            return failed(f"agenticq refused: {e}")
        except QUnavailable as e:
            log.error("tool %s for %s: %s", name, user, e)
            return failed(f"agenticq is unavailable: {e}")

    async def ended(self, user: str, sid: str) -> None:
        """the client ended MCP session sid: close its agenticq session"""
        x = self.sessions.get(sid)
        if not x or x[0] != user:
            return
        del self.sessions[sid]
        try:
            await self.q.call(user, "close", {}, x[1])
        except Exception as e:
            log.warning("closing session %s: %s", x[1], e)

    async def asgi(self, scope, receive, send) -> None:
        """the /mcp endpoint, behind the edge's guard: it has set scope['agq.user']"""
        if scope.get("method") == "DELETE":
            sid = dict(scope["headers"]).get(b"mcp-session-id", b"").decode()
            if sid:
                await self.ended(scope.get("agq.user", ""), sid)
        await self.manager.handle_request(scope, receive, send)
