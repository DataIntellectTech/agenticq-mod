"""Speech for the chat: an answer read out (text-to-speech), and a question said into the mic
(transcription). The call is not here: it is a realtime voice model (call.py).

Speaking: a line is sent for synthesis the moment it is known, and its audio kept, so by the time the
page asks for it the audio is ready or arriving; it streams as it comes. A line's audio is known by
KEY, a keyed hash of the voice and the text: it cannot be guessed, and the text is never in a URL.
Audio is kept in memory, the most recent few hundred lines, for an hour.

Listening: what was said is transcribed with the conversation so far as the transcriber's prompt, so
a follow-up's names come back as they were spelt before. Nothing else is done to it: the agent is
told the question was spoken, and reads a misheard word by its sound and the data's own names.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import AsyncIterator

import httpx

log = logging.getLogger("agenticq.voice.speech")

# gpt-4o-mini-tts's voices; marin and cedar are the most natural
VOICES = ["marin", "cedar", "alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer", "verse"]

INSTRUCTIONS = ("A sharp, warm colleague telling you what they found: a brisk, natural pace, plain and friendly, "
                "never sing-song. Say figures and names clearly.")


@dataclass
class Clip:
    text: str
    voice: str
    chunks: list[bytes] = field(default_factory=list)
    done: bool = False
    failed: str = ""
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None
    made: float = field(default_factory=time.time)

    def wake(self) -> None:
        ev, self.changed = self.changed, asyncio.Event()
        ev.set()


class Speech:
    def __init__(self, key: str, *, url: str = "https://api.openai.com", tts_model: str = "gpt-4o-mini-tts",
                 voice: str = "marin", speed: float = 1.0, stt_model: str = "gpt-transcribe",
                 http: httpx.AsyncClient | None = None, keep: int = 400, ttl: float = 3600):
        self.key, self.url = key, url.rstrip("/")
        self.tts_model, self.voice, self.speed = tts_model, voice, max(0.25, min(4.0, speed))
        self.stt_model = stt_model
        self.http = http or httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10))
        self.secret = secrets.token_bytes(32)
        self.clips: OrderedDict[str, Clip] = OrderedDict()
        self.keep, self.ttl = keep, ttl

    def auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.key}"}

    # ---------------------------------------------------------------- speaking
    def clip_key(self, text: str, voice: str) -> str:
        return hmac.new(self.secret, f"{voice}\0{text}".encode(), hashlib.sha256).hexdigest()[:32]

    def prepare(self, text: str, voice: str = "") -> str:
        """start making text's audio, if it is not made or being made; its key"""
        voice = voice if voice in VOICES else self.voice
        k = self.clip_key(text, voice)
        c = self.clips.get(k)
        if c and not c.failed:
            self.clips.move_to_end(k)
            return k
        c = Clip(text=text, voice=voice)
        self.clips[k] = c
        c.task = asyncio.create_task(self._make(c))
        self._trim()
        return k

    def _trim(self) -> None:
        old = time.time() - self.ttl
        while self.clips and (len(self.clips) > self.keep or next(iter(self.clips.values())).made < old):
            _, c = self.clips.popitem(last=False)
            if c.task and not c.done:
                c.task.cancel()

    async def _make(self, c: Clip) -> None:
        body = {"model": self.tts_model, "voice": c.voice, "input": c.text, "response_format": "mp3",
                "instructions": INSTRUCTIONS}
        if self.speed != 1.0:
            body["speed"] = self.speed
        try:
            async with self.http.stream("POST", f"{self.url}/v1/audio/speech", json=body, headers=self.auth()) as r:
                if r.status_code >= 400:
                    raise RuntimeError(f"text-to-speech {r.status_code}: {(await r.aread())[:200]!r}")
                async for ch in r.aiter_bytes():
                    c.chunks.append(ch)
                    c.wake()
        except asyncio.CancelledError:
            c.failed = "dropped"
            raise
        except Exception as e:
            c.failed = str(e)
            log.warning("speech failed: %s", e)
        finally:
            c.done = True
            c.wake()

    def known(self, k: str) -> bool:
        return k in self.clips

    async def stream(self, k: str) -> AsyncIterator[bytes]:
        """a clip's audio as it is made"""
        c = self.clips.get(k)
        if not c:
            return
        i = 0
        while True:
            while i < len(c.chunks):
                yield c.chunks[i]
                i += 1
            if c.done:
                return
            await c.changed.wait()

    # ---------------------------------------------------------------- listening
    async def transcribe(self, audio: bytes, filename: str, mime: str, context: list[str] | None = None) -> str:
        data = {"model": self.stt_model, "language": "en"}
        if context:
            data["prompt"] = ("Earlier in this conversation: " + " ".join(context))[-800:]
        r = await self.http.post(f"{self.url}/v1/audio/transcriptions", headers=self.auth(), data=data,
                                 files={"file": (filename, audio, mime)}, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"transcription {r.status_code}: {r.text[:200]}")
        return str(r.json().get("text") or "").strip()
