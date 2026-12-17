"""The model gateway: the agent's model requests, sent on with the key kept here.

The agent (agenticq.agent) builds every request, in OpenAI's chat format, naming a model from the
models file; no client sends a model a prompt of its own, and the key never leaves this process.
Every request has one deadline for the whole exchange - connect, send, wait, read - enforced by
asyncio, so a provider that hangs fails one request after --model-timeout and nothing else waits on
it. A request that could not connect, or got 429/502/503, is retried with backoff (a 429's
Retry-After, if it gives one), within the same deadline - but not a 429 that says the account has
no credits, which no retry can change.

The models come from the models file (agenticq/models.py: the shipped one, or --models), e.g.
  {"use": {"chat": "gpt-6.2-sol"},
   "models": {"gpt-6.2-sol": {"url": "https://api.openai.com/v1/responses", "key": "env:OPENAI_API_KEY"},
              "z-ai/glm-5.3-flashx": {"url": "https://openrouter.ai/api/v1/chat/completions",
                                      "key": "env:OPENROUTER_API_KEY", "body": {"provider": {"sort": "price"}}}}}
"body" holds fields added to every request to that model, never its model, messages or tools.

An endpoint ending /responses ("api": "responses", the default for OpenAI's own models) is OpenAI's
Responses API, which takes a reasoning effort with tools where chat completions won't: the request
is translated to it and the reply back, so the agent keeps one format. Reasoning is carried from one
tool call to the next without OpenAI storing anything (store false, the reasoning items returned
encrypted and sent back), as "reasoning_items" on the assistant's message.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections import defaultdict, deque

import httpx

from .. import models as modelsfile
from .config import Config
from .metrics import METRICS
from .qconn import QPool

log = logging.getLogger("agenticq.edge.models")

RETRY = {429, 502, 503}


def no_credit(r: httpx.Response) -> bool:
    """a 429 that is the account's quota, not a rate: OpenAI's insufficient_quota"""
    try:
        e = r.json().get("error") or {}
    except Exception:
        return False
    return "insufficient_quota" in (str(e.get("code")), str(e.get("type")))


def wait_for(r: httpx.Response, delay: float) -> float:
    """how long to wait before retrying r: its Retry-After, within reason, else the backoff"""
    try:
        return min(max(float(r.headers.get("retry-after", "")), 0.0), 20.0)
    except ValueError:
        return delay


class ModelError(Exception):
    """a request this proxy will not send: no such model, no key, a limit reached"""


def is_responses(d: dict) -> bool:
    return d.get("api") == "responses" or str(d.get("url", "")).rstrip("/").endswith("/responses")


def to_responses(body: dict) -> dict:
    """a chat-completions body as a Responses request: the system message as instructions, each
    message, tool call and tool result an input item, the reasoning effort as reasoning"""
    out: dict = {"model": body["model"], "store": False, "include": ["reasoning.encrypted_content"]}
    items: list = []
    for m in body.get("messages") or []:
        role, content = m.get("role"), m.get("content")
        if role == "system":
            out["instructions"] = (out.get("instructions", "") + "\n\n" + str(content or "")).strip()
        elif role == "user":
            items.append({"role": "user", "content": str(content or "")})
        elif role == "assistant":
            items += [i for i in m.get("reasoning_items") or [] if isinstance(i, dict)]
            if content:
                items.append({"role": "assistant", "content": str(content)})
            for tc in m.get("tool_calls") or []:
                f = tc.get("function") or {}
                items.append({"type": "function_call", "call_id": tc.get("id"), "name": f.get("name"),
                              "arguments": f.get("arguments") or "{}"})
        elif role == "tool":
            items.append({"type": "function_call_output", "call_id": m.get("tool_call_id"), "output": str(content or "")})
    out["input"] = items
    if body.get("tools"):
        out["tools"] = [{"type": "function", "name": t["function"]["name"], "description": t["function"].get("description", ""),
                         "parameters": t["function"].get("parameters") or {"type": "object", "properties": {}}}
                        for t in body["tools"] if t.get("type") == "function"]
    if body.get("reasoning_effort"):
        out["reasoning"] = {"effort": body["reasoning_effort"]}
    for k, v in body.items():
        if k not in ("model", "messages", "tools", "reasoning_effort", "stream", "stream_options"):
            out.setdefault(k, v)
    return out


def from_responses(text: str) -> str:
    """a Responses reply as a chat-completions one: the text, the function calls as tool calls,
    the reasoning items kept for the next call, the usage in chat-completions' names"""
    r = json.loads(text)
    content, calls, reasoning = [], [], []
    for it in r.get("output") or []:
        t = it.get("type")
        if t == "message":
            content += [c.get("text", "") for c in it.get("content") or [] if c.get("type") in ("output_text", "text")]
        elif t == "function_call":
            calls.append({"id": it.get("call_id"), "type": "function",
                          "function": {"name": it.get("name"), "arguments": it.get("arguments") or "{}"}})
        elif t == "reasoning":
            reasoning.append(it)
    u = r.get("usage") or {}
    msg: dict = {"role": "assistant", "content": "".join(content) or None}
    if calls:
        msg["tool_calls"] = calls
    if reasoning:
        msg["reasoning_items"] = reasoning
    return json.dumps({"id": r.get("id"), "model": r.get("model"), "choices": [{"message": msg}],
                       "usage": {"prompt_tokens": u.get("input_tokens") or 0, "completion_tokens": u.get("output_tokens") or 0,
                                 "prompt_tokens_details": {"cached_tokens": (u.get("input_tokens_details") or {}).get("cached_tokens") or 0},
                                 "completion_tokens_details": {"reasoning_tokens": (u.get("output_tokens_details") or {}).get("reasoning_tokens") or 0}}})


def noanswer(timeout: float, why: str) -> tuple[int, str]:
    """a 504 in the provider's error format, so the chat shows it as the model's error"""
    msg = f"the model did not answer {why} - try again; if it keeps happening, check the provider"
    if why == "in time":
        msg = f"the model did not answer within {timeout:.0f} s - try again; if it keeps happening, check the provider"
    return 504, json.dumps({"error": {"message": msg, "type": "timeout"}})


class ModelProxy:
    def __init__(self, c: Config, q: QPool):
        self.c, self.q = c, q
        self.registry = modelsfile.load(c.models)
        self.models = self.registry.models
        self.recent: dict[str, deque] = defaultdict(deque)
        self.fails = 0             # requests in a row with no answer
        self.last = 0.0            # when one last got an answer
        self.http = httpx.AsyncClient(timeout=httpx.Timeout(c.model_timeout, connect=10.0),
                                      limits=httpx.Limits(max_connections=200, max_keepalive_connections=50))

    def names(self) -> list[str]:
        """the models offered, in the file's order"""
        return list(self.models)

    @property
    def default(self) -> str:
        return self.registry.default

    def use(self, job: str) -> str:
        """the model the file names for a job - presenter, critic, voice, ... - or """""
        return self.registry.use.get(job, "")

    def reasons(self, name: str) -> bool | None:
        """whether the file says the model takes a reasoning effort; None if it doesn't say"""
        r = (self.models.get(name) or {}).get("reasoning")
        return None if r is None else bool(r)

    def missing_keys(self) -> list[tuple[str, str]]:
        """models whose key variable is empty: every request to them would fail"""
        out = []
        for n, d in self.models.items():
            k = d.get("key", "")
            if k.startswith("env:") and not os.environ.get(k[4:]):
                out.append((n, k[4:]))
        return out

    def _model(self, name: str) -> tuple[dict, str]:
        if name not in self.models:
            raise ModelError(f"no model {name} - this server offers {', '.join(self.names()) or 'none'}")
        d = self.models[name]
        k = d.get("key", "")
        if k.startswith("env:"):
            v = os.environ.get(k[4:], "")
            if not v:
                raise ModelError(f"no key for {name}: {k[4:]} is not set in the edge's environment - start it with it set")
            k = v
        return d, k

    async def _limits(self, user: str) -> None:
        t = self.recent[user]
        now = time.monotonic()
        while t and t[0] < now - 60:
            t.popleft()
        if len(t) >= self.c.model_rpm:
            raise ModelError(f"rate limit: {len(t)} model requests in the last minute")
        if self.c.model_tokens:
            spent = await self.q.json("spent", user)
            if spent >= self.c.model_tokens:
                raise ModelError(f"token budget: {spent} model tokens in the last day")
        t.append(now)

    def healthy(self) -> bool:
        return self.fails < self.c.model_stuck

    def health(self) -> dict:
        return {"ok": self.healthy(), "failsinarow": self.fails,
                "lastanswer": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.last)) if self.last else None}

    async def chat(self, user: str, session: str | None, body: dict) -> tuple[int, str]:
        """send body for user to its model: (status, the provider's body)"""
        name = str(body.get("model", ""))
        d, key = self._model(name)
        await self._limits(user)
        extra = {k: v for k, v in (d.get("body") or {}).items() if k not in ("model", "messages", "tools")}
        b = {k: v for k, v in body.items() if k not in ("stream_options", "_qsp_user")} | extra
        b["stream"] = False
        responses = is_responses(d)
        if responses:
            b = to_responses(b)
        h = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
        t0 = time.monotonic()
        try:
            status, text = await asyncio.wait_for(self._send(d["url"], h, b), self.c.model_timeout)
        except asyncio.TimeoutError:
            status, text = noanswer(self.c.model_timeout, "in time")
            self.fails += 1
        except httpx.HTTPError as e:
            status, text = noanswer(self.c.model_timeout, f"({type(e).__name__}: {e})")
            self.fails += 1
        else:
            self.fails, self.last = 0, time.time()
        ms = int((time.monotonic() - t0) * 1000)
        if responses and status == 200:
            try:
                text = from_responses(text)
            except Exception as e:
                status, text = 502, json.dumps({"error": {"message": f"agenticq: an answer from the Responses API it could not read: {e}"}})
        usage = {}
        if status == 200:
            try:
                usage = json.loads(text).get("usage") or {}
            except Exception:
                pass
        ti, to = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        METRICS.inc("agenticq_model_requests_total", model=name, status=str(status))
        METRICS.inc("agenticq_model_tokens_total", ti, model=name, kind="in")
        METRICS.inc("agenticq_model_tokens_total", to, model=name, kind="out")
        log.info(json.dumps({"event": "model", "user": user, "session": session, "model": name,
                             "status": status, "ms": ms, "tokens": ti + to}))
        try:
            await self.q.json("usage", user, {"session": session, "model": name, "tokensin": ti, "tokensout": to, "ms": ms}, timeout=10)
        except Exception as e:
            log.warning("usage not recorded: %s", e)
        return status, text

    async def _send(self, url: str, headers: dict, body: dict) -> tuple[int, str]:
        delay = 1.0
        for attempt in range(self.c.model_retries + 1):
            pause = delay
            try:
                r = await self.http.post(url, headers=headers, json=body)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                if attempt == self.c.model_retries:
                    raise
            else:
                if r.status_code not in RETRY or attempt == self.c.model_retries or no_credit(r):
                    return r.status_code, r.text
                if r.status_code == 429:
                    pause = wait_for(r, delay)
            await asyncio.sleep(pause)
            delay *= 2
        raise AssertionError("unreachable")

    async def close(self) -> None:
        await self.http.aclose()
