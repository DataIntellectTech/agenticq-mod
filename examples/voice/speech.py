"""Speech: OpenAI's text-to-speech and transcription.

Speaking: each line the narrator makes is sent for synthesis the moment it is made, and its audio is
kept, so by the time a page or a phone asks for it the audio is ready or arriving. Synthesis takes
about a second to its first byte; a listener should not wait that on top of agenticq. Audio streams
as it comes, so a long answer starts playing before it is all made.

Listening: what a person said is transcribed with context - the domain's vocabulary and the
conversation so far - as the transcriber's prompt, so "Brackenford", "Priority Services Register" and
"Storm Corin" come back spelt right. Then a small model reads the transcript against that same
context and says which words were misheard: "what effects did the audience have" was "the outage".
It only proposes changes; they are applied here, and only ones that look like mishearings - a word or
short phrase heard, present in the transcript, not a common word, not dropping a number, not only
dropping or adding words, and sounding like what it is changed to ("audience" and "outage" do;
"effects" and "impacts" do not: that is a rewording). The question is never reworded, and anything that goes wrong leaves the transcript as it was.

A line's audio is known by KEY, a keyed hash of the voice, the tone and the text: it cannot be guessed,
and the text is never in a URL. Audio is kept in memory, the most recent few hundred lines, and
dropped after an hour.

Tones: how a line is said, as gpt-4o-mini-tts's instructions - "" for an answer read out beside the
chat, "call" for a conversation, which is quicker and livelier.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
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

INSTRUCTIONS = ("Speak as a capable colleague reading out a finding, in a clear British voice. A brisk, natural pace, "
                "warm but businesslike. Say figures and names clearly.")

CALL = ("You're on a call with a colleague, talking through their data: a quick, lively, conversational pace, like "
        "someone sharp who enjoys this - warm, a little dry humour in the tone, never sing-song or salesy. Keep it "
        "moving; don't pause between sentences longer than a person would. Say figures and names clearly.")

TONES = {"": INSTRUCTIONS, "call": CALL}


@dataclass
class Clip:
    text: str
    voice: str
    tone: str = ""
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
                 voice: str = "marin", tones: dict[str, str] | None = None, speed: float = 1.0,
                 stt_model: str = "gpt-transcribe",
                 prompt: str = "", fix_model: str = "gpt-5.4-mini", org: str = "", vocabulary: list[str] | None = None,
                 http: httpx.AsyncClient | None = None, keep: int = 400, ttl: float = 3600):
        self.key, self.url = key, url.rstrip("/")
        self.tts_model, self.voice, self.speed = tts_model, voice, max(0.25, min(4.0, speed))
        self.tones = {**TONES, **(tones or {})}
        self.stt_model, self.prompt = stt_model, prompt
        self.fix_model, self.org, self.vocabulary = fix_model, org, vocabulary or []
        self.http = http or httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10))
        self.secret = secrets.token_bytes(32)
        self.clips: OrderedDict[str, Clip] = OrderedDict()
        self.keep, self.ttl = keep, ttl

    @property
    def enabled(self) -> bool:
        return bool(self.key)

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.key}"}

    # ---------------------------------------------------------------- speaking
    def clip_key(self, text: str, voice: str, tone: str = "") -> str:
        return hmac.new(self.secret, f"{voice}\0{tone}\0{text}".encode(), hashlib.sha256).hexdigest()[:32]

    def prepare(self, text: str, voice: str = "", tone: str = "") -> str:
        """start making text's audio, if it is not made or being made; its key"""
        voice = voice if voice in VOICES else self.voice
        tone = tone if tone in self.tones else ""
        k = self.clip_key(text, voice, tone)
        c = self.clips.get(k)
        if c and not c.failed:
            self.clips.move_to_end(k)
            return k
        c = Clip(text=text, voice=voice, tone=tone)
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
                "instructions": self.tones[c.tone]}
        if self.speed != 1.0:
            body["speed"] = self.speed
        try:
            async with self.http.stream("POST", f"{self.url}/v1/audio/speech", json=body, headers=self._auth()) as r:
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
            ev = c.changed
            if i >= len(c.chunks) and not c.done:
                await ev.wait()

    # ---------------------------------------------------------------- listening
    async def transcribe(self, audio: bytes, filename: str, mime: str, context: list[str] | None = None) -> str:
        data = {"model": self.stt_model, "language": "en"}
        said = (" Earlier in this conversation: " + " ".join(context))[-600:] if context else ""
        prompt = (self.prompt[:1000] + said).strip()
        if prompt:
            data["prompt"] = prompt
        r = await self.http.post(f"{self.url}/v1/audio/transcriptions", headers=self._auth(), data=data,
                                 files={"file": (filename, audio, mime)}, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"transcription {r.status_code}: {r.text[:200]}")
        return str(r.json().get("text") or "").strip()

    async def correct(self, heard: str, context: list[str] | None = None, timeout: float = 6) -> tuple[str, list[dict]]:
        """heard, with its misheard words put right from context - or as it was, if anything goes wrong"""
        if not heard.strip() or not self.fix_model:
            return heard, []
        msgs = [{"role": "system", "content": FIX.format(org=self.org or "an organisation", words=", ".join(self.vocabulary))},
                {"role": "user", "content": ("Conversation so far:\n" + "\n".join("- " + c for c in context) + "\n\n"
                                             if context else "") + "Heard: " + heard}]
        try:
            r = await self.http.post(f"{self.url}/v1/chat/completions", headers=self._auth(), timeout=timeout, json={
                "model": self.fix_model, "messages": msgs, "reasoning_effort": "none",
                "response_format": {"type": "json_object"}})
            r.raise_for_status()
            changes = json.loads(r.json()["choices"][0]["message"]["content"]).get("changes")
        except Exception as e:
            log.warning("correcting a transcript failed, kept as heard: %s", e)
            return heard, []
        return apply_changes(heard, changes)


def vocabulary_prompt(org: str, hints: list[str]) -> str:
    """what a transcriber should expect to hear: the organisation, its places and its words"""
    words = ", ".join(dict.fromkeys(h for h in hints if h))
    return (f"{org}. " if org else "") + (f"Words you may hear: {words}." if words else "")


# ------------------------------------------------------------------ correcting what was heard

FIX = ("You fix speech-recognition errors in a question someone spoke to a data assistant at {org}. Speech recognisers "
       "swap words for others that sound alike: 'audience' for 'outage', 'Brackenfort' for 'Brackenford'. Using the "
       "vocabulary and the conversation so far, list only words that are clearly misheard: a word or short phrase that "
       "sounds like a vocabulary word or something said earlier, and makes no sense where it is. Never reword the "
       "question, never fix grammar or capitals, never change a word that makes sense as it is, and never replace a "
       "follow-up question with an earlier one. Most questions need no change. Reply as JSON: "
       "{{\"changes\": [{{\"heard\": the exact words as heard, \"meant\": what was said}}]}}.\n\nVocabulary: {words}")

# words a mishearing fix never rests on: changing "off" or "did" rewrites a question, it doesn't mend it
COMMON = set("""a an the and or but if of to in on at by for with from as is are was were be been being do does did done
have has had it its this that these those there here what which who whom whose when where why how off up down out over
under again then than so not no yes i me my we our you your he him his she her they them their can could would should
will may might must all any some each more most much many few one two first last just only also very""".split())

_NUM = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|hundred|thousand|"
                  r"first|second|third|fourth|fifth|[a-z]+teenth|[a-z]+tieth)\b", re.I)


# a word's sound, roughly: its consonants by how they are made, as Soundex groups them, repeats once
_SOUNDS = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"), **dict.fromkeys("dt", "3"), "l": "4",
           **dict.fromkeys("mn", "5"), "r": "6", **{d: d for d in "0123456789"}}


def _letters(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _sound(s: str) -> str:
    out: list[str] = []
    for ch in _letters(s):
        c = _SOUNDS.get(ch, "")
        if c and (not out or out[-1] != c):
            out.append(c)
    return "".join(out)


def sounds_alike(heard: str, meant: str) -> bool:
    """whether meant could have been heard as heard: the words that differ spelt much the same, or made of
    the same sounds - a mishearing, not a rewording"""
    from difflib import SequenceMatcher
    h, m = heard.lower().split(), meant.lower().split()
    while h and m and h[0] == m[0]:
        h, m = h[1:], m[1:]
    while h and m and h[-1] == m[-1]:
        h, m = h[:-1], m[:-1]
    a, b = " ".join(h), " ".join(m)
    if not a or not b:
        return False
    if SequenceMatcher(None, _letters(a), _letters(b)).ratio() >= 0.6:
        return True
    # the same sounds, starting the same way: "effects" and "impacts" share an ending, not a word
    sa, sb = _sound(a), _sound(b)
    return bool(sa and sb) and sa[0] == sb[0] and SequenceMatcher(None, sa, sb).ratio() >= 0.8


def apply_changes(heard: str, changes: list) -> tuple[str, list[dict]]:
    """a transcript with the changes that look like mishearings made, and those changes"""
    out, kept = heard, []
    for c in changes if isinstance(changes, list) else []:
        if not isinstance(c, dict):
            continue
        h, m = str(c.get("heard") or "").strip(), str(c.get("meant") or "").strip()
        if not h or not m or h.lower() == m.lower():
            continue
        hw, mw = h.lower().split(), m.lower().split()
        if len(hw) > 4 or len(mw) > 5:
            continue                                          # a rewrite, not a word misheard
        if all(w.strip("'") in COMMON for w in re.findall(r"[a-z']+", h.lower())):
            continue                                          # "off", "did the": common words are no mishearing
        if set(mw) < set(hw) or (len(mw) < len(hw) and all(w in hw for w in mw)):
            continue                                          # only dropping words
        if len(mw) > len(hw) and all(w in mw for w in hw):
            continue                                          # only adding words: "customers" -> "customers interrupted"
        if len(_NUM.findall(h)) > len(_NUM.findall(m)):
            continue                                          # never lose a number
        if not sounds_alike(h, m):
            continue                                          # "effects" -> "impact" is a rewording
        pat = re.compile(r"(?<!\w)" + re.escape(h) + r"(?!\w)", re.I)
        if not pat.search(out):
            continue                                          # not what was heard
        out = pat.sub(lambda _: m, out, count=1)
        kept.append({"heard": h, "meant": m})
    return out, kept
