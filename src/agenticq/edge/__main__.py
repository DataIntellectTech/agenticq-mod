"""agenticq's edge: HTTP, MCP, sign-in, the agent and the model gateway, in front of agenticq's q process

  agenticq edge -c agenticq.toml                       from the config file (README.md)
  EDGE_PASS=PASSWORD agenticq edge --q localhost:8090 --port 8080 --users-file users.txt
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

import uvicorn

from . import __version__
from .app import build
from .config import Config, parse
from .qconn import QPool, QRefused, QUnavailable


def preflight(c: Config) -> str:
    """nothing if agenticq answers the edge login, else what is wrong and how to put it right"""
    async def go():
        p = QPool(c.q_host, c.q_port, c.q_login, c.password, 1)
        try:
            await p.json("health", c.q_login, timeout=10)
        finally:
            await p.close()
    try:
        asyncio.run(go())
        return ""
    except QUnavailable as e:
        m = str(e)
        if "Authentication" in m:
            return (f"agenticq at {c.q_host}:{c.q_port} refused the login {c.q_login}. Its -U file needs a line "
                    f"{c.q_login}:PASSWORD, it needs -edge {c.q_login}, and the edge needs that password in "
                    f"{c.q_pass[4:] if c.q_pass.startswith('env:') else '--q-pass'}")
        if "refused" in m.lower() or "connect" in m.lower():
            return f"cannot reach agenticq at {c.q_host}:{c.q_port}: start it (agenticq core, or di/agenticq/bin/serve.q -port {c.q_port} ... -edge {c.q_login}), or give --q HOST:PORT"
        return m
    except QRefused as e:
        if "not an edge login" in str(e):
            return f"agenticq does not take {c.q_login} as an edge login: start it with -edge {c.q_login}"
        return f"agenticq refused the edge: {e}"


def main(argv: list[str] | None = None) -> None:
    c = parse(argv)
    logging.basicConfig(level=c.log_level.upper(), stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    why = preflight(c)
    if why:
        print(f"agenticq edge: {why}", file=sys.stderr)
        sys.exit(1)
    app = build(c)
    proxy = app.app.state.proxy
    print(f"\n  agenticq edge {__version__}   {c.scheme}://{'localhost' if not c.public else c.host}:{c.port}/")
    print(f"  agenticq      {c.q_host}:{c.q_port} (IPC, as {c.q_login})")
    print(f"  users         {', '.join(c.auth_modes())}")
    print(f"  access        {'public' if c.public else 'this machine only'}")
    print(f"  models        {' '.join(proxy.names()) or 'none - give --models, or set OPENAI_API_KEY'}"
          f"{f'   (default {proxy.default}; from {proxy.registry.path})' if proxy.models else ''}")
    rs = {r: c.roles.get(r) or proxy.use(r) for r in ("presenter", "critic") if c.roles.get(r) or proxy.use(r)}
    roles = " ".join(f"{r}={m}" for r, m in sorted(rs.items()))
    print(f"  agent         {'reviewed' if c.review else 'no review'}{' · ' + roles if roles else ''}")
    for r, m in sorted(rs.items()):
        if proxy.models and m not in proxy.models:
            print(f"  WARNING       the {r}'s model {m} is not offered, so it uses the chat's")
    if c.voice:
        print(f"  voice         {c.voice_call} with {c.voice_backend} (calls) · {c.voice_tts} (read out) · {c.voice_stt} (the mic)")
    for n, v in proxy.missing_keys():
        print(f"  WARNING       no key for {n}: {v} is not set")
    print(f"  MCP           {c.scheme}://localhost:{c.port}/mcp\n", flush=True)
    uvicorn.run(app, host=c.host, port=c.port, log_level=c.log_level, proxy_headers=False,
                server_header=False, ws_max_size=16 * 1024 * 1024,
                ssl_certfile=c.tls_cert and str(Path(c.tls_cert).expanduser()) or None,
                ssl_keyfile=c.tls_key and str(Path(c.tls_key).expanduser()) or None)


if __name__ == "__main__":
    main()
