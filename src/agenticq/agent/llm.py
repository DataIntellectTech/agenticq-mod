"""Model calls for a turn: one place that sends a chat to the model gateway, counts usage, and - for
the pipeline's roles - asks for JSON and repairs a reply that isn't.

Every call of a turn goes through one LLM, so a turn's usage (tokens, billed cost, calls) is one
total whatever the roles did, and the client is told it as it grows.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Awaitable, Callable

from ..edge.models import ModelError, ModelProxy

log = logging.getLogger("agenticq.agent")
Emit = Callable[[str, Any], Awaitable[None]]

# models that think before they answer, and take a reasoning effort - when the models file doesn't say
REASONS = re.compile(r"^([a-z-]+/)?(o1|o3|o4|gpt-([5-9]|[1-9][0-9]))", re.I)
# (model, with tools) a provider refused an effort for: not sent again - OpenAI's chat completions
# takes no reasoning effort with function tools for gpt-5.4, and each refusal costs a round trip
REFUSED_EFFORT: set[tuple[str, bool]] = set()


class AgentError(Exception):
    """a turn that could not run: no model, a model or agenticq refusal"""


def parse_json(text: str) -> Any:
    """the JSON object in a model's reply: the whole reply, or the outermost {...} in it (a model may
    wrap it in a fence or a sentence)"""
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except ValueError:
        pass
    i = t.find("{")
    if i < 0:
        raise ValueError("no JSON object in the reply")
    # the first whole object: a model may add a sentence, or a second copy, after it
    return json.JSONDecoder().raw_decode(t[i:])[0]


class LLM:
    def __init__(self, models: ModelProxy, user: str, session: str | None, emit: Emit, reasoning: str | None = None):
        self.models, self.user, self.session, self.emit, self.reasoning = models, user, session, emit, reasoning
        self.usage = {"prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0,
                      "billed": 0.0, "billedcalls": 0, "calls": 0}
        self.used_model = ""
        self.by_role: dict[str, int] = {}
        self.last: Any = None

    async def chat(self, model: str, system: str, messages: list[dict], tools: list[dict] | None = None,
                   role: str = "", reasoning: str | None = None) -> dict:
        """one model call: {content, tool_calls}. reasoning, if given, in place of the turn's"""
        body: dict[str, Any] = {"model": model, "messages": [{"role": "system", "content": system}, *messages]}
        if tools:
            body["tools"] = tools
        r = reasoning or self.reasoning
        if (model, bool(tools)) in REFUSED_EFFORT:
            r = None
        thinks = self.models.reasons(model)
        thinks = bool(REASONS.match(model)) if thinks is None else thinks
        if r and r != "off" and thinks:
            body["reasoning_effort"] = r
        elif r == "off" and thinks and re.match(r"^(openai/)?gpt-", model, re.I):
            body["reasoning_effort"] = "none"
        retried = False
        while True:
            try:
                status, text = await self.models.chat(self.user, self.session, body)
            except ModelError as e:
                raise AgentError(str(e)) from e
            # a model or provider that won't take the effort - or not with tools - is asked again without it
            if status == 400 and not retried and "reasoning_effort" in body and "reason" in text.lower():
                retried = True
                REFUSED_EFFORT.add((model, bool(tools)))
                body.pop("reasoning_effort", None)
                continue
            break
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = None
        if status != 200 or not isinstance(parsed, dict):
            m = (parsed or {}).get("error", {}).get("message") if isinstance(parsed, dict) else text[:300]
            raise AgentError(f"model HTTP {status}{': ' + m if m else ''}")
        u = parsed.get("usage") or {}
        us = self.usage
        us["prompt_tokens"] += u.get("prompt_tokens") or 0
        us["cached_tokens"] += (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        us["completion_tokens"] += u.get("completion_tokens") or 0
        us["reasoning_tokens"] += (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        if isinstance(u.get("cost"), (int, float)):      # what a router such as OpenRouter billed
            us["billed"] += u["cost"]
            us["billedcalls"] += 1
        us["calls"] += 1
        if role:
            self.by_role[role] = self.by_role.get(role, 0) + 1
        self.used_model = parsed.get("model") or self.used_model or model
        await self.emit("usage", us)
        msg = (parsed.get("choices") or [{}])[0].get("message") or {}
        return {"content": msg.get("content") or "", "tool_calls": msg.get("tool_calls") or [],
                "reasoning_items": msg.get("reasoning_items") or []}

    async def json(self, model: str, system: str, messages: list[dict], role: str,
                   check: Callable[[Any], list[str]] | None = None, repairs: int = 1,
                   reasoning: str | None = None) -> Any:
        """a role's reply as JSON: parsed, and checked by check (a list of what is wrong, empty when
        right). A reply that won't parse or doesn't pass is sent back with what is wrong, repairs
        times; then AgentError. The last reply that parsed is kept in self.last, for a caller that
        can mend it"""
        msgs = list(messages)
        self.last = None
        for attempt in range(repairs + 1):
            reply = await self.chat(model, system, msgs, role=role, reasoning=reasoning)
            raw = reply["content"]
            try:
                out = parse_json(raw)
                self.last = out
                errs = check(out) if check else []
            except ValueError as e:
                out, errs = None, [f"the reply is not valid JSON: {e}"]
            if not errs:
                return out
            log.info(json.dumps({"event": "repair", "role": role, "model": model, "attempt": attempt + 1, "why": errs[:6]}))
            if attempt == repairs:
                raise AgentError(f"the {role} did not give a usable answer: {'; '.join(errs[:5])}")
            msgs = [*msgs, {"role": "assistant", "content": raw},
                    {"role": "user", "content": "That reply can't be used:\n- " + "\n- ".join(errs[:12]) +
                     "\nReply again with the corrected JSON only."}]
        raise AgentError(f"the {role} did not answer")
