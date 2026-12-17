"""The models file: every model name agenticq uses, in one place.

agenticq ships one, models.json beside this module; [models] file (the edge's --models) replaces it:

  {"use":    {"chat": "gpt-6.2-sol", "presenter": "gpt-5.6-luna", "critic": "...",
              "call": "gpt-live-1.1", "call_backend": "gpt-6.2-sol",
              "speech": "gpt-4o-mini-tts", "transcribe": "gpt-transcribe"},
   "models": {"gpt-6.2-sol": {"url": "https://api.openai.com/v1/responses", "key": "env:OPENAI_API_KEY",
                              "reasoning": true, "price": [2.0, 0.1, 10.0], "body": {...}}}}

"models" are the ones the agent may call, offered in this order. Each names its endpoint (chat
completions, or OpenAI's Responses API), its key (env:VAR), whether it takes a reasoning effort
("reasoning"; left out, guessed from the name), its list price per million tokens (input, cached
input, output: for a cost when the provider reports none) and "body", fields added to every request.

"use" says which model does which job: "chat", the chat's default (else the first model);
"presenter" and "critic", the roles (else the chat's); "call", the call's GPT-Live voice, and
"call_backend", the Responses model it hands the call's tools to; "speech" and "transcribe", the
text-to-speech of an answer read out and the mic's transcription. The call's and speech's models go
to [voice] url with [voice] key. A file's "use" is laid over the shipped one, so a file of models
alone keeps the shipped call. A role or voice model set in the config ([agent.roles], [voice]) wins
over both.

A file that is only {"name": {...}, ...} - the older format - is read as its "models".
The shipped models need OPENAI_API_KEY: without it, and without a file, no model is offered.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

SHIPPED = Path(__file__).with_name("models.json")


@dataclass
class Models:
    models: dict[str, dict] = field(default_factory=dict)
    use: dict[str, str] = field(default_factory=dict)
    path: str = ""

    @property
    def default(self) -> str:
        """the chat's model: "use" chat if offered, else the first"""
        c = self.use.get("chat", "")
        return c if c in self.models else next(iter(self.models), "")

    def price(self, name: str) -> tuple[float, float, float] | None:
        p = (self.models.get(name) or {}).get("price")
        return (float(p[0]), float(p[1]), float(p[2])) if isinstance(p, list) and len(p) == 3 else None


def read(path: str | Path) -> dict:
    """a models file as {"use": {...}, "models": {...}}, whichever format it is in"""
    raw = json.loads(Path(path).expanduser().read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: not a JSON object")
    if isinstance(raw.get("models"), dict) and all(isinstance(v, dict) for v in raw["models"].values()) \
            and "url" not in raw["models"]:
        out = {"use": dict(raw.get("use") or {}), "models": raw["models"]}
    else:
        out = {"use": {}, "models": raw}
    for n, d in out["models"].items():
        if not isinstance(d, dict) or not d.get("url"):
            raise ValueError(f"{path}: model {n} has no url")
    return out


def load(path: str = "") -> Models:
    shipped = read(SHIPPED)
    if not path:
        ms = shipped["models"] if os.environ.get("OPENAI_API_KEY") else {}
        return Models({str(k): dict(v) for k, v in ms.items()}, dict(shipped["use"]), str(SHIPPED))
    f = read(path)
    return Models({str(k): dict(v) for k, v in f["models"].items()}, {**shipped["use"], **f["use"]}, str(path))
