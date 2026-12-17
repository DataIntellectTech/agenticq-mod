"""the models file: the shipped one, an older flat file, and a file with its own use"""

import json

from agenticq import models
from agenticq.agent.llm import REASONS
from agenticq.edge import config


def test_shipped(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    m = models.load()
    assert m.default == m.use["chat"] == next(iter(m.models))         # the chat's model is listed first
    for n, d in m.models.items():
        assert d["key"] == "env:OPENAI_API_KEY" and d["url"].endswith("/responses") and models.Models(m.models).price(n)
    assert m.use["presenter"] in m.models and {"voice", "speech", "transcribe"} <= set(m.use)
    monkeypatch.delenv("OPENAI_API_KEY")
    assert models.load().models == {} and models.load().use == m.use  # no key: no model offered, the voice still named


def test_older_flat_file(tmp_path):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"b": {"url": "u"}, "a": {"url": "u", "price": [1, 0.1, 2]}}))
    m = models.load(str(f))
    assert list(m.models) == ["b", "a"] and m.default == "b" and m.price("a") == (1.0, 0.1, 2.0)
    assert m.use["voice"] == models.read(models.SHIPPED)["use"]["voice"]


def test_file_with_use(tmp_path):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"use": {"chat": "a", "voice": "gpt-live-1.1"}, "models": {"b": {"url": "u"}, "a": {"url": "u"}}}))
    m = models.load(str(f))
    assert m.default == "a" and m.use["voice"] == "gpt-live-1.1" and m.use["speech"]   # laid over the shipped "use"
    c = config.parse(["--models", str(f), "--q-pass", "x", "--user", "u"])
    assert c.voice_realtime == "gpt-live-1.1"
    c = config.parse(["--models", str(f), "--q-pass", "x", "--user", "u", "--voice-realtime", "gpt-realtime-2.1"])
    assert c.voice_realtime == "gpt-realtime-2.1"                     # [voice] realtime_model wins
    f.write_text(json.dumps({"use": {"chat": "z"}, "models": {"b": {"url": "u"}}}))
    assert models.load(str(f)).default == "b"                         # a chat model not offered: the first
    f.write_text(json.dumps({"models": {"b": {"key": "k"}}}))
    try:
        models.load(str(f))
        raise AssertionError("a model with no url was read")
    except ValueError as e:
        assert "no url" in str(e)


def test_reasoning_guess_covers_later_models():
    assert all(REASONS.match(n) for n in ("gpt-5.4", "gpt-6.2-sol", "openai/gpt-6-luna", "o3"))
    assert not any(REASONS.match(n) for n in ("gpt-4o", "z-ai/glm-5.3-flashx", "gpt-realtime-2.1"))
