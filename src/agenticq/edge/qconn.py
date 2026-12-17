"""agenticq over kdb IPC: a pool of connections, one request in flight on each.

agenticq answers an edge `call` by deferred response (-30!): it parks the request, serves other
handles while qsp and the executor work, and answers when the result is in. A kdb handle carries
no request ids, so two requests in flight on one handle could be answered out of order: each
connection carries one at a time, and the pool opens more, up to its size, as requests overlap.
A request that times out closes its connection - its answer may still come - and agenticq's .z.pc
forgets it.

The sockets are asyncio streams: a request that waits on agenticq waits in the event loop, using
no CPU. PyKX's own AsyncQConnection polls in a loop while it waits (await asyncio.sleep(0)), so
each request in flight kept a core busy. PyKX is used to encode the request and decode the
answer only, unlicensed: the edge's hosts need no kdb licence.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import struct
from typing import Any

os.environ.setdefault("PYKX_UNLICENSED", "true")
os.environ.setdefault("PYKX_SUPPRESS_WARNINGS", "true")
import pykx as kx  # noqa: E402

log = logging.getLogger("agenticq.edge.q")

CAPABILITY = 3          # kdb IPC protocol version: what a q client sends


class QUnavailable(Exception):
    """agenticq could not be reached, or did not answer in time"""


class QRefused(Exception):
    """agenticq signalled: a request it will not take"""


class Conn:
    """one kdb IPC connection on asyncio streams"""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.r, self.w = reader, writer

    @classmethod
    async def open(cls, host: str, port: int, login: str, password: str) -> "Conn":
        r, w = await asyncio.open_connection(host, port)
        w.write(f"{login}:{password}".encode() + bytes([CAPABILITY, 0]))
        await w.drain()
        cap = await r.read(1)
        if not cap:        # q closes a login it refuses
            w.close()
            raise PermissionError("Authentication error")
        return cls(r, w)

    async def request(self, msg) -> Any:
        """a sync request: send msg, read its answer, as Python. q's error is QRefused"""
        self.w.write(bytes(kx.serialize(msg, mode=CAPABILITY, wait=1)))
        await self.w.drain()
        while True:
            h = await self.r.readexactly(8)
            n = struct.unpack("<i" if h[0] == 1 else ">i", h[4:8])[0]
            body = await self.r.readexactly(n - 8)
            if h[1] == 2:      # a response; an async message from agenticq is not one
                break
        try:
            return kx.deserialize(h + body).py()
        except kx.exceptions.QError as e:
            raise QRefused(str(e)) from e

    def close(self) -> None:
        try:
            self.w.close()
        except Exception:
            pass


class QPool:
    def __init__(self, host: str, port: int, login: str, password: str, size: int = 16,
                 timeout: float = 600.0):
        self.host, self.port, self.login, self._password = host, port, login, password
        self.size, self.timeout = size, timeout
        self._idle: asyncio.Queue = asyncio.Queue()
        self._slots = asyncio.Semaphore(size)   # requests in flight, one per connection
        self.failures = 0          # requests in a row that could not reach agenticq

    async def _connect(self) -> Conn:
        try:
            return await asyncio.wait_for(Conn.open(self.host, self.port, self.login, self._password), 10)
        except Exception as e:  # refused, wrong password, timed out
            raise QUnavailable(f"cannot connect to agenticq at {self.host}:{self.port} as {self.login}: {e}") from e

    async def monitor_stream(self, user: str):
        """Dedicated IPC socket. No waiting request occupies a slot in the query pool."""
        conn = await self._connect()
        try:
            msg = kx.toq([kx.SymbolAtom(".agenticq.edge"), kx.SymbolAtom("subscribe"),
                          kx.SymbolAtom(user), kx.CharVector("{}")])
            yield json.loads(await asyncio.wait_for(conn.request(msg), 10))
            while True:
                header = await conn.r.readexactly(8)
                length = struct.unpack("<i" if header[0] == 1 else ">i", header[4:8])[0]
                if header[1] != 0 or not 8 <= length <= 16_777_216:
                    raise QUnavailable("invalid monitor frame")
                payload = await conn.r.readexactly(length - 8)
                yield json.loads(kx.deserialize(header + payload).py())
        finally:
            conn.close()

    async def send(self, op: str, user: str, payload: dict | None = None, timeout: float | None = None) -> Any:
        """(`.agenticq.edge;op;user;payload) -> what agenticq answers, as Python"""
        msg = kx.toq([kx.SymbolAtom(".agenticq.edge"), kx.SymbolAtom(op), kx.SymbolAtom(user),
                      kx.CharVector(json.dumps(payload or {}))])
        async with self._slots:
            # a connection that waited in the pool may have been closed meanwhile - agenticq
            # restarted, or the network dropped it: found closed, it is dropped and the request
            # sent once more, on a new one
            for attempt in (0, 1):
                pooled = False
                try:
                    c = self._idle.get_nowait()
                    pooled = True
                except asyncio.QueueEmpty:
                    try:
                        c = await self._connect()
                    except QUnavailable:
                        self.failures += 1
                        raise
                ok = False
                try:
                    r = await asyncio.wait_for(c.request(msg), timeout or self.timeout)
                    ok = True
                    self.failures = 0
                    return r
                except QRefused:
                    ok = True          # q answered, with an error: the connection is sound
                    raise
                except asyncio.TimeoutError as e:
                    self.failures += 1
                    raise QUnavailable(f"agenticq did not answer {op} within {timeout or self.timeout:.0f} s") from e
                except Exception as e:  # the connection dropped
                    if pooled and attempt == 0:
                        log.info("a pooled connection to agenticq was closed (%s): redialling", e)
                        continue
                    self.failures += 1
                    raise QUnavailable(f"lost the connection to agenticq: {e}") from e
                finally:
                    if ok:
                        self._idle.put_nowait(c)
                    else:
                        c.close()
            raise AssertionError("unreachable")

    async def json(self, op: str, user: str, payload: dict | None = None, timeout: float | None = None) -> Any:
        r = await self.send(op, user, payload, timeout)
        return json.loads(r.decode() if isinstance(r, bytes) else r)

    async def call(self, user: str, call: str, args: dict | None = None, session: str | None = None) -> dict:
        """one of agenticq's calls (query, brief, plan ...) as user: {ok, data | error}"""
        p: dict[str, Any] = {"call": call, "args": args or {}}
        if session:
            p["session"] = session
        return await self.json("call", user, p)

    async def close(self) -> None:
        while not self._idle.empty():
            self._idle.get_nowait().close()
