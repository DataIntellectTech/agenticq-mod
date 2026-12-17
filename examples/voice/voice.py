#!/usr/bin/env python3
"""agenticq by voice: a radio page in the browser and a phone line, for people whose hands are busy.

A question is a job. POST it and the answer to the POST is immediate - a job id and an
acknowledgement to say - while agenticq works in the background. The job's narration (what agenticq
is doing, a heartbeat when it is quiet, then the answer made speakable) is read back as it is made:
as server-sent events (resumable: Last-Event-ID or ?after=), or by long-polling the job as JSON.
Nothing waits on a socket the caller holds, so a phone call can end and the answer still arrive -
by text message, or in Teams.

    browser   GET /                 the radio page: push to talk, hears progress and the answer
              POST /api/ask         {question, session?} -> {job, lines}
              GET  /api/jobs/ID     ?after=N&wait=S -> the job, and its lines after N
              GET  /api/jobs/ID/events                  the same, as server-sent events
              POST /api/jobs/ID/cancel | /send          stop it | send the answer to me
              GET  /api/inbox       my recent questions and their answers
    phone     POST /twilio/voice    Twilio's webhook for a call: caller id, then a PIN, then talk

Every question runs in agenticq as the person asking, so qsp applies their policy: the voice line
holds no data and decides nothing about who sees what. Run it beside examples/run.sh gridops:

    examples/voice/run.sh                          or: .venv/bin/python examples/voice/voice.py

See examples/voice/README.md.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator
from xml.sax.saxutils import escape, quoteattr

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parent))
from narrator import Line, Narrator, Vocab, lead_of, speakable  # noqa: E402
from speech import VOICES, Speech, vocabulary_prompt  # noqa: E402

log = logging.getLogger("agenticq.voice")
HERE = Path(__file__).parent


# ------------------------------------------------------------------ settings

def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _flag(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    agenticq_url: str = "http://localhost:8083"
    auth_mode: str = "basic"          # basic: the asker's own password, passed through. header: this
                                      # service is agenticq's trusted proxy and names the user
    auth_header: str = "X-Forwarded-User"
    phone_password: str = ""          # basic mode only: the password a phone caller's user has in
                                      # agenticq (examples/run.sh gives everyone "demo")
    model: str = ""
    people: str = ""                  # people.json: who may phone in, their PIN hash, where answers go
    vocab: str = ""                   # vocab/*.json: how this domain's words are said
    public_url: str = ""              # https://... as Twilio and text messages reach this service
    twilio_sid: str = ""
    twilio_token: str = ""
    twilio_number: str = ""
    twilio_api: str = "https://api.twilio.com"
    twilio_insecure: bool = False     # accept unsigned Twilio requests: a local test only
    openai_key: str = ""              # speech: OpenAI's text-to-speech and transcription. Without a
                                      # key the page falls back to the browser's own, and the phone to Polly
    openai_url: str = "https://api.openai.com"
    tts_model: str = "gpt-4o-mini-tts"
    voice: str = "marin"              # the default voice; a person may pick another on the page
    stt_model: str = "gpt-transcribe"
    fix_model: str = "gpt-5.4-mini"   # reads a transcript against the conversation, for misheard words
    phone_voice: str = "Polly.Amy-Neural"   # Twilio's own voice, when there is no key
    tts_lang: str = "en-GB"
    phone_speech_model: str = "phone_call"  # Twilio's recogniser for <Gather>
    gap: float = 4.0                  # seconds between progress lines, at least
    heartbeat: float = 12.0           # seconds of quiet before a heartbeat, on the page
    phone_heartbeat: float = 8.0      # ...and on a call, where silence sounds like a dropped line
    long_wait: float = 40.0           # seconds before offering to send the answer instead
    poll_wait: float = 8.0            # how long one phone poll waits for a line (Twilio allows 15)
    tick: float = 0.5
    job_ttl: float = 4 * 3600
    max_running: int = 2              # a user's questions in flight at once
    text_on_hangup: bool = True       # a caller who hangs up mid-question gets the answer by text
    session_hours: float = 12

    @classmethod
    def from_env(cls) -> "Settings":
        vocab = _env("VOICE_VOCAB", str(HERE / "vocab" / "gridops.json"))
        return cls(
            agenticq_url=_env("AGENTICQ_URL", "http://localhost:8083").rstrip("/"),
            auth_mode=_env("AGENTICQ_AUTH_MODE", "basic").lower(),
            auth_header=_env("AGENTICQ_AUTH_HEADER", "X-Forwarded-User"),
            phone_password=_env("AGENTICQ_PASSWORD"),
            model=_env("AGENTICQ_MODEL"),
            people=_env("VOICE_PEOPLE", str(HERE / "people.json") if (HERE / "people.json").exists() else ""),
            vocab=vocab if Path(vocab).exists() else "",
            public_url=_env("VOICE_PUBLIC_URL").rstrip("/"),
            twilio_sid=_env("TWILIO_ACCOUNT_SID"),
            twilio_token=_env("TWILIO_AUTH_TOKEN"),
            twilio_number=_env("TWILIO_NUMBER"),
            twilio_insecure=_flag("VOICE_TWILIO_INSECURE"),
            openai_key=_env("VOICE_OPENAI_KEY", _env("OPENAI_API_KEY")),
            openai_url=_env("VOICE_OPENAI_URL", "https://api.openai.com").rstrip("/"),
            tts_model=_env("VOICE_TTS_MODEL", "gpt-4o-mini-tts"),
            voice=_env("VOICE_VOICE", "marin"),
            stt_model=_env("VOICE_STT_MODEL", "gpt-transcribe"),
            fix_model=_env("VOICE_FIX_MODEL", "gpt-5.4-mini"),
            phone_voice=_env("VOICE_PHONE_VOICE", "Polly.Amy-Neural"),
            tts_lang=_env("VOICE_TTS_LANG", "en-GB"),
            phone_speech_model=_env("VOICE_PHONE_SPEECH_MODEL", "phone_call"),
            text_on_hangup=_flag("VOICE_TEXT_ON_HANGUP", True),
        )


# ------------------------------------------------------------------ people: phones, PINs, where answers go

def hash_pin(pin: str, salt: bytes | None = None, rounds: int = 200_000) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, rounds)
    return f"pbkdf2${rounds}${salt.hex()}${h.hex()}"


def check_pin(pin: str, stored: str) -> bool:
    try:
        _, rounds, salt, want = stored.split("$")
        h = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), int(rounds))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(h.hex(), want)


def normalise_phone(n: str) -> str:
    n = re.sub(r"[^\d+]", "", n or "")
    return "+44" + n[1:] if n.startswith("0") else n


@dataclass
class Person:
    user: str
    phone: str = ""
    pin: str = ""            # pbkdf2 hash: python voice.py hash-pin 1234
    sms: bool = False        # text answers to the phone
    webhook: str = ""        # a Teams Workflows (or other) webhook only this person reads
    webhook_kind: str = "teams"


class People:
    def __init__(self, path: str = ""):
        self.by_user: dict[str, Person] = {}
        self.by_phone: dict[str, Person] = {}
        if path:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
            for user, p in d.items():
                if user.startswith("_") or not isinstance(p, dict):
                    continue
                person = Person(user=user, phone=normalise_phone(p.get("phone", "")), pin=p.get("pin", ""),
                                sms=bool(p.get("sms")), webhook=p.get("webhook", ""),
                                webhook_kind=p.get("webhook_kind", "teams"))
                self.by_user[user] = person
                if person.phone:
                    self.by_phone[person.phone] = person

    def get(self, user: str) -> Person:
        return self.by_user.get(user) or Person(user=user)


# ------------------------------------------------------------------ agenticq

class AgenticqError(Exception):
    pass


async def sse_events(lines: AsyncIterator[str]) -> AsyncIterator[tuple[str, Any]]:
    ev, data = "", []
    async for raw in lines:
        line = raw.rstrip("\r\n")
        if line.startswith("event:"):
            ev = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip())
        elif not line and ev:
            try:
                yield ev, json.loads("\n".join(data))
            except ValueError:
                yield ev, "\n".join(data)
            ev, data = "", []


class Agenticq:
    """agenticq's edge, asked as the person: POST /api/agent, its events as they come"""

    def __init__(self, s: Settings, http: httpx.AsyncClient | None = None):
        self.s = s
        self.http = http or httpx.AsyncClient(timeout=httpx.Timeout(600, connect=10))

    def headers(self, user: str, password: str) -> dict[str, str]:
        h = {"Accept": "text/event-stream", "Content-Type": "application/json"}
        if self.s.auth_mode == "header":
            h[self.s.auth_header] = user
        else:
            h["Authorization"] = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
        return h

    async def signin(self, user: str, password: str) -> bool:
        """whether agenticq takes this user and password: its /info, asked as them"""
        h = {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}
        try:
            r = await self.http.get(f"{self.s.agenticq_url}/info", headers=h, timeout=15)
        except httpx.HTTPError as e:
            raise AgenticqError(f"agenticq unavailable: {e}") from e
        return r.status_code == 200 and bool(r.json().get("ok"))

    async def ask(self, user: str, password: str, question: str, session: str | None
                  ) -> AsyncIterator[tuple[str, Any]]:
        body = {"question": question, "session": session, "report": False, "client": "voice",
                "style": "spoken", "model": self.s.model}
        try:
            async with self.http.stream("POST", f"{self.s.agenticq_url}/api/agent", json=body,
                                        headers=self.headers(user, password)) as r:
                if r.status_code >= 400:
                    raise AgenticqError(f"agenticq {r.status_code}: {(await r.aread()).decode(errors='replace')[:200]}")
                async for ev in sse_events(r.aiter_lines()):
                    yield ev
        except httpx.HTTPError as e:
            raise AgenticqError(f"agenticq unavailable: {e}") from e


# ------------------------------------------------------------------ jobs

ENDED = ("done", "failed", "cancelled")


@dataclass
class Job:
    id: str
    user: str
    question: str
    channel: str                      # web | phone
    session: str | None = None
    state: str = "running"
    lines: list[dict] = field(default_factory=list)
    result: dict | None = None
    error: str = ""
    created: float = field(default_factory=time.time)
    t0: float = field(default_factory=time.monotonic)
    ended: float = 0.0
    notify: list[str] = field(default_factory=list)     # where the answer goes when it comes: sms, webhook
    delivered: list[str] = field(default_factory=list)
    password: str = field(default="", repr=False)       # held while the job runs, basic mode only
    voice: str = ""                                     # the voice its lines are said in
    speech: Speech | None = field(default=None, repr=False)
    task: asyncio.Task | None = field(default=None, repr=False)
    changed: asyncio.Event = field(default_factory=asyncio.Event, repr=False)

    def add(self, lines: list[Line]) -> None:
        for ln in lines:
            d = {"seq": len(self.lines) + 1, "t": round(time.monotonic() - self.t0, 2), **ln.as_dict()}
            if self.speech and self.speech.enabled and ln.say:
                # made now, so it is ready by the time a page or a phone asks for it
                d["audio"] = f"/tts/{self.speech.prepare(ln.say, self.voice)}.mp3"
            self.lines.append(d)
        if lines:
            self.wake()

    def wake(self) -> None:
        ev, self.changed = self.changed, asyncio.Event()
        ev.set()

    def after(self, seq: int) -> list[dict]:
        return self.lines[seq:] if seq >= 0 else self.lines

    async def wait(self, seq: int, timeout: float) -> list[dict]:
        """the lines after seq, waiting up to timeout for one when there are none yet"""
        if len(self.lines) <= seq and self.state not in ENDED:
            try:
                await asyncio.wait_for(self.changed.wait(), timeout)
            except asyncio.TimeoutError:
                pass
        return self.after(seq)

    @property
    def answer_line(self) -> dict | None:
        return next((ln for ln in reversed(self.lines) if ln["kind"] == "answer"), None)

    def view(self, seq: int = 0) -> dict:
        r = self.result or {}
        firsts = [ln["t"] for ln in self.lines if ln["kind"] in ("progress", "heartbeat")]
        return {
            "id": self.id, "question": self.question, "state": self.state, "session": self.session,
            "channel": self.channel, "created": self.created,
            "lines": self.after(seq), "seq": len(self.lines),
            "answer": r.get("answer") if self.state == "done" else None,
            "receipts": r.get("receipts") or [], "check": (r.get("check") or {}).get("summary") if isinstance(r.get("check"), dict) else None,
            "error": self.error, "notify": self.notify, "delivered": self.delivered,
            "timing": {"first_progress": firsts[0] if firsts else None,
                       "answer": next((ln["t"] for ln in self.lines if ln["kind"] in ("answer", "error")), None),
                       "agenticq_seconds": r.get("seconds")},
        }


class Voice:
    """the jobs, and what runs them"""

    def __init__(self, s: Settings, agenticq: Agenticq, people: People, vocab: Vocab,
                 http: httpx.AsyncClient | None = None, speech: Speech | None = None):
        self.s, self.agq, self.people, self.vocab, self.speech = s, agenticq, people, vocab, speech
        self.http = http or agenticq.http
        self.jobs: dict[str, Job] = {}

    def narrator(self, channel: str) -> Narrator:
        handoff = ("say 'text it to me' and I'll send it when it's ready." if channel == "phone"
                   else "you can leave this page; the answer will be in your inbox.")
        more = ("Say 'text it to me' for the full answer." if channel == "phone"
                else "The details are on your screen.")
        beat = self.s.phone_heartbeat if channel == "phone" else self.s.heartbeat
        return Narrator(self.vocab, gap=self.s.gap, heartbeat=beat, long_wait=self.s.long_wait,
                        handoff=handoff, more=more)

    def context(self, user: str, session: str | None, n: int = 3) -> list[str]:
        """what this person asked and was told lately in this conversation - or, with none named, in the
        last quarter hour: what a listener's next words are likely about"""
        since = time.time() - 900
        mine = [j for j in self.jobs.values() if j.user == user and
                ((session and j.session == session) or (not session and j.created > since))]
        out = []
        for j in sorted(mine, key=lambda j: j.created)[-n:]:
            out.append(f"Asked: {j.question}")
            if j.answer_line:
                out.append(f"Told: {j.answer_line['say'][:300]}")
        return out

    def running(self, user: str) -> int:
        return sum(1 for j in self.jobs.values() if j.user == user and j.state == "running")

    def start(self, user: str, question: str, *, session: str | None, channel: str, password: str = "",
              voice: str = "") -> Job:
        self.purge()
        job = Job(id=uuid.uuid4().hex[:12], user=user, question=question, channel=channel, session=session,
                  password=password, voice=voice if voice in VOICES else self.s.voice, speech=self.speech)
        narr = self.narrator(channel)
        job.add(narr.start(question))
        self.jobs[job.id] = job
        job.task = asyncio.create_task(self.run(job, narr))
        return job

    async def run(self, job: Job, narr: Narrator) -> None:
        async def ticker() -> None:
            while True:
                await asyncio.sleep(self.s.tick)
                job.add(narr.tick())
        tick = asyncio.create_task(ticker())
        try:
            got = False
            async for ev, data in self.agq.ask(job.user, job.password, job.question, job.session):
                if ev == "session":
                    job.session = str(data)
                elif ev == "done":
                    got = True
                    if isinstance(data, dict) and data.get("ok"):
                        job.result = data.get("data") or {}
                        job.session = job.result.get("session") or job.session
                        job.state = "done"
                        job.add(narr.finish(job.result))
                    else:
                        job.error = str((data or {}).get("error") if isinstance(data, dict) else data)
                        job.state = "failed"
                        job.add(narr.failed(job.error))
                    break
                else:
                    job.add(narr.feed(ev, data))
            if not got:
                job.error, job.state = "agenticq's stream ended without an answer", "failed"
                job.add(narr.failed(job.error))
        except asyncio.CancelledError:
            job.state = "cancelled"
            job.add([Line("info", "Cancelled.")])
        except AgenticqError as e:
            job.error, job.state = str(e), "failed"
            job.add(narr.failed(job.error))
        except Exception as e:  # never leave a listener waiting
            log.exception("job %s", job.id)
            job.error, job.state = f"voice: {e}", "failed"
            job.add(narr.failed(job.error))
        finally:
            tick.cancel()
            job.ended = time.time()
            job.password = ""
            job.wake()
        if job.notify and job.state in ("done", "failed"):
            await self.deliver(job)

    def cancel(self, job: Job) -> None:
        if job.task and job.state == "running":
            job.task.cancel()       # closes the stream: agenticq's edge stops the turn

    def purge(self) -> None:
        old = time.time() - self.s.job_ttl
        for k in [k for k, j in self.jobs.items() if j.state in ENDED and j.ended and j.ended < old]:
            del self.jobs[k]

    # ---------------------------------------------------------------- sending the answer
    def targets(self, user: str, phone: str = "") -> list[str]:
        """where this person's answers may go: their own phone by text, their own webhook"""
        p = self.people.get(user)
        out = []
        if self.s.twilio_sid and self.s.twilio_number and (phone or (p.sms and p.phone)):
            out.append("sms:" + (phone or p.phone))
        if p.webhook:
            out.append("webhook")
        return out

    async def send_when_done(self, job: Job, targets: list[str]) -> None:
        for t in targets:
            if t not in job.notify:
                job.notify.append(t)
        if job.state in ("done", "failed"):
            await self.deliver(job)

    async def deliver(self, job: Job) -> None:
        for t in list(job.notify):
            if t in job.delivered:
                continue
            try:
                if t.startswith("sms:"):
                    await self.sms(t[4:], self.message(job, short=True))
                elif t == "webhook":
                    await self.webhook(job)
                job.delivered.append(t)
            except Exception as e:
                log.warning("job %s: sending to %s failed: %s", job.id, t.split(":")[0], e)

    def link(self, job: Job) -> str:
        return f"{self.s.public_url}/#job={job.id}" if self.s.public_url else ""

    def message(self, job: Job, short: bool) -> str:
        if job.state != "done":
            return f"Your question \"{job.question[:80]}\" didn't get an answer: {job.error[:120]}"
        a = str((job.result or {}).get("answer") or "")
        body = re.sub(r"[*`#]", "", lead_of(a) if short else a)
        link = self.link(job)
        c = next((ln["say"] for ln in job.lines if ln["kind"] == "check"), "")
        out = body[:1200] + (f"\n\n{c}" if c else "") + (f"\n\nFull answer: {link}" if link else "")
        return out

    async def sms(self, to: str, text: str) -> None:
        url = f"{self.s.twilio_api}/2010-04-01/Accounts/{self.s.twilio_sid}/Messages.json"
        r = await self.http.post(url, data={"From": self.s.twilio_number, "To": to, "Body": text[:1500]},
                                 auth=(self.s.twilio_sid, self.s.twilio_token), timeout=20)
        r.raise_for_status()

    async def webhook(self, job: Job) -> None:
        p = self.people.get(job.user)
        if p.webhook_kind == "teams":
            body: dict = {"type": "message", "attachments": [{
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": answer_card(job, self.link(job))}]}
        else:
            r = job.result or {}
            body = {"user": job.user, "question": job.question, "state": job.state, "answer": r.get("answer"),
                    "receipts": r.get("receipts") or [], "check": job.view()["check"], "link": self.link(job),
                    "error": job.error}
        r = await self.http.post(p.webhook, json=body, timeout=20)
        r.raise_for_status()


def answer_card(job: Job, link: str) -> dict:
    r = job.result or {}
    check = next((ln["say"] for ln in job.lines if ln["kind"] == "check"), "")
    facts = [{"title": "Asked by voice", "value": job.user}]
    if r.get("receipts"):
        facts.append({"title": "Receipts", "value": ", ".join(r["receipts"][:8])})
    if check:
        facts.append({"title": "Checked", "value": check})
    body: list[dict] = [
        {"type": "TextBlock", "text": job.question, "weight": "Bolder", "wrap": True},
        {"type": "TextBlock", "text": r.get("answer") or job.error or "(no answer)", "wrap": True},
        {"type": "FactSet", "facts": facts, "separator": True},
    ]
    card = {"$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard",
            "version": "1.5", "msteams": {"width": "Full"}, "body": body}
    if link:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Open", "url": link}]
    return card


# ------------------------------------------------------------------ Twilio

def twilio_signature(token: str, url: str, params: dict[str, str]) -> str:
    s = url + "".join(k + params[k] for k in sorted(params))
    return base64.b64encode(hmac.new(token.encode(), s.encode(), hashlib.sha1).digest()).decode()


class TwiML:
    def __init__(self, s: Settings, hints: list[str], speech: Speech | None = None):
        self.s, self.hints, self.speech = s, ",".join(hints)[:900], speech

    def say(self, text: str) -> str:
        """the same voice as the page's, played from our audio when we make it; Twilio's own otherwise"""
        if self.speech and self.speech.enabled and self.s.public_url:
            return f"<Play>{escape(self.s.public_url)}/tts/{self.speech.prepare(text)}.mp3</Play>"
        return f"<Say voice={quoteattr(self.s.phone_voice)} language={quoteattr(self.s.tts_lang)}>{escape(text)}</Say>"

    def line(self, ln: dict) -> str:
        """a job's line: its audio is being made already"""
        if ln.get("audio") and self.s.public_url:
            return f"<Play>{escape(self.s.public_url)}{escape(ln['audio'])}</Play>"
        return self.say(ln["say"])

    def gather(self, action: str, inner: str = "", *, speech: bool = True, digits: int = 0, timeout: int = 5) -> str:
        a = {"action": action, "method": "POST", "timeout": str(timeout), "actionOnEmptyResult": "false"}
        if speech:
            a.update(input="speech", speechTimeout="auto", language=self.s.tts_lang,
                     speechModel=self.s.phone_speech_model)
            if self.s.phone_speech_model == "phone_call":
                a["enhanced"] = "true"
            if self.hints:
                a["hints"] = self.hints
        else:
            a.update(input="dtmf", finishOnKey="#")
            if digits:
                a["numDigits"] = str(digits)
        attrs = " ".join(f"{k}={quoteattr(v)}" for k, v in a.items())
        return f"<Gather {attrs}>{inner}</Gather>"

    @staticmethod
    def redirect(url: str) -> str:
        return f'<Redirect method="POST">{escape(url)}</Redirect>'

    @staticmethod
    def response(*verbs: str) -> Response:
        return Response('<?xml version="1.0" encoding="UTF-8"?><Response>' + "".join(verbs) + "</Response>",
                        media_type="application/xml")


def intent(text: str) -> str:
    """what a caller means, when it is not a question: cancel, send, repeat, end, new - or ask"""
    t = re.sub(r"[^a-z' ]", "", (text or "").lower()).strip()
    if not t:
        return "none"
    if re.fullmatch(r"(please )?(cancel|stop|never mind|nevermind|forget it|abort)( it| that)?( please)?", t):
        return "cancel"
    if re.search(r"\b(text|send|message)\b.*\b(me|it|that)\b|^text it$|^send it$", t):
        return "send"
    if re.fullmatch(r"(can you )?(repeat|say (that|it) again|pardon|what did you say|come again)( that)?( please)?", t):
        return "repeat"
    if re.fullmatch(r"(no )?(thanks|thank you|that's all|thats all|goodbye|bye|cheers|no that's it|nothing else|no)( thanks| thank you| bye)*", t):
        return "end"
    if re.fullmatch(r"(start again|new question|new conversation|start over)", t):
        return "new"
    return "ask"


@dataclass
class Call:
    sid: str
    phone: str
    user: str = ""
    tries: int = 0
    authed: bool = False
    session: str | None = None
    job: str = ""
    said: int = 0
    started: float = field(default_factory=time.time)


# ------------------------------------------------------------------ the web app

COOKIE = "agq_voice"


def create_app(s: Settings | None = None, *, http: httpx.AsyncClient | None = None) -> Starlette:
    s = s or Settings.from_env()
    vocab = Vocab.load(s.vocab)
    people = People(s.people)
    agq = Agenticq(s, http)
    speech = Speech(s.openai_key, url=s.openai_url, tts_model=s.tts_model, voice=s.voice, stt_model=s.stt_model,
                    prompt=vocabulary_prompt(vocab.org, vocab.vocabulary()), fix_model=s.fix_model, org=vocab.org,
                    vocabulary=vocab.vocabulary(), http=http) if s.openai_key else None
    v = Voice(s, agq, people, vocab, speech=speech)
    tw = TwiML(s, vocab.hints, speech)
    sessions: dict[str, tuple[str, str, float]] = {}       # cookie -> (user, password, expiry)
    calls: dict[str, Call] = {}

    # ---------------------------------------------------------------- who is asking
    def web_user(request: Request) -> tuple[str, str] | None:
        tok = request.cookies.get(COOKIE, "")
        got = sessions.get(tok)
        if not got or got[2] < time.time():
            sessions.pop(tok, None)
            return None
        return got[0], got[1]

    def refused(status: int, msg: str) -> JSONResponse:
        return JSONResponse({"ok": False, "error": msg}, status_code=status)

    def from_page(request: Request) -> bool:
        """a POST from the page itself: it sends X-Voice, which another site's page cannot send
        without a CORS preflight this service never answers"""
        return request.headers.get("x-voice") == "1"

    def own_job(request: Request, me: tuple[str, str]) -> Job | None:
        j = v.jobs.get(request.path_params["id"])
        return j if j and j.user == me[0] else None

    # ---------------------------------------------------------------- the page and signing in
    async def page(request: Request) -> Response:
        return FileResponse(HERE / "static" / "radio.html", headers={"Cache-Control": "no-store"})

    async def healthz(request: Request) -> Response:
        return JSONResponse({"ok": True, "jobs": len(v.jobs), "running": sum(j.state == "running" for j in v.jobs.values())})

    async def signin(request: Request) -> Response:
        if not from_page(request):
            return refused(403, "sign in from the page")
        try:
            d = await request.json()
        except ValueError:
            d = {}
        user, password = str(d.get("user") or "").strip(), str(d.get("password") or "")
        try:
            ok = bool(user) and await agq.signin(user, password)
        except AgenticqError as e:
            return refused(503, str(e))
        if not ok:
            await asyncio.sleep(0.5)
            return refused(401, "agenticq did not accept that name and password")
        tok = secrets.token_urlsafe(32)
        sessions[tok] = (user, password if s.auth_mode == "basic" else "", time.time() + s.session_hours * 3600)
        r = JSONResponse({"ok": True, "user": user})
        r.set_cookie(COOKIE, tok, httponly=True, samesite="strict", secure=s.public_url.startswith("https"),
                     max_age=int(s.session_hours * 3600))
        return r

    async def signout(request: Request) -> Response:
        sessions.pop(request.cookies.get(COOKIE, ""), None)
        r = JSONResponse({"ok": True})
        r.delete_cookie(COOKIE)
        return r

    async def me(request: Request) -> Response:
        u = web_user(request)
        if not u:
            return refused(401, "sign in")
        on = bool(speech)
        return JSONResponse({"ok": True, "user": u[0], "send": bool(v.targets(u[0])), "hints": vocab.hints,
                             "org": vocab.org, "speech": {"tts": "openai" if on else "browser",
                                                          "stt": "openai" if on else "browser",
                                                          "voices": VOICES if on else [], "voice": s.voice}})

    # ---------------------------------------------------------------- speech
    async def tts(request: Request) -> Response:
        """a line's audio, as it is made: the key is unguessable, so a phone provider may fetch it"""
        k = request.path_params["key"]
        if not speech or not speech.known(k):
            return Response(status_code=404)
        return StreamingResponse(speech.stream(k), media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})

    async def sample(request: Request) -> Response:
        """how a voice sounds, for the page's voice picker"""
        if not web_user(request):
            return refused(401, "sign in")
        if not speech:
            return refused(404, "no voices here: the browser's own is used")
        voice = request.query_params.get("voice", "")
        if voice not in VOICES:
            return refused(400, "no such voice")
        return JSONResponse({"ok": True, "audio": f"/tts/{speech.prepare('This is how I sound. Ask me anything about the network.', voice)}.mp3"})

    async def transcribe(request: Request) -> Response:
        u = web_user(request)
        if not u:
            return refused(401, "sign in")
        if not from_page(request):
            return refused(403, "from the page")
        if not speech:
            return refused(404, "no transcription here: the browser's own recogniser is used")
        audio = await request.body()
        if not audio:
            return refused(400, "no audio")
        if len(audio) > 10_000_000:
            return refused(413, "too long: hold the button for one question at a time")
        mime = request.headers.get("content-type", "audio/webm").split(";")[0]
        ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/mpeg": "mp3", "audio/wav": "wav"}.get(mime, "webm")
        ctx = v.context(u[0], request.query_params.get("session") or None)
        try:
            heard = await speech.transcribe(audio, f"speech.{ext}", mime, ctx)
        except Exception as e:
            log.warning("transcription failed: %s", e)
            return refused(502, "couldn't transcribe that: try again")
        text, changes = await speech.correct(heard, ctx)
        return JSONResponse({"ok": True, "text": text, "heard": heard, "changes": changes})

    # ---------------------------------------------------------------- jobs, from the page
    async def ask(request: Request) -> Response:
        u = web_user(request)
        if not u:
            return refused(401, "sign in")
        if not from_page(request):
            return refused(403, "ask from the page")
        try:
            d = await request.json()
        except ValueError:
            d = {}
        q = str(d.get("question") or "").strip()
        if not q:
            return refused(400, "no question")
        if v.running(u[0]) >= s.max_running:
            return refused(429, "you already have questions running; wait for one or cancel it")
        job = v.start(u[0], q[:2000], session=str(d["session"]) if d.get("session") else None, channel="web",
                      password=u[1], voice=str(d.get("voice") or ""))
        return JSONResponse({"ok": True, "job": job.id, **job.view()})

    async def get_job(request: Request) -> Response:
        u = web_user(request)
        if not u:
            return refused(401, "sign in")
        j = own_job(request, u)
        if not j:
            return refused(404, "no such question")
        after = int(request.query_params.get("after") or 0)
        wait = min(float(request.query_params.get("wait") or 0), 25.0)
        if wait:
            await j.wait(after, wait)
        return JSONResponse({"ok": True, **j.view(after)})

    async def events(request: Request) -> Response:
        u = web_user(request)
        if not u:
            return refused(401, "sign in")
        j = own_job(request, u)
        if not j:
            return refused(404, "no such question")
        seq = int(request.headers.get("last-event-id") or request.query_params.get("after") or 0)

        async def stream():
            nonlocal seq
            yield "retry: 2000\n\n"
            while True:
                lines = await j.wait(seq, 15)
                for ln in lines:
                    seq = ln["seq"]
                    yield f"id: {seq}\nevent: line\ndata: {json.dumps(ln)}\n\n"
                if j.state in ENDED and seq >= len(j.lines):
                    yield f"event: end\ndata: {json.dumps(j.view(seq))}\n\n"
                    return
                if not lines:
                    yield ": still here\n\n"
        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    async def cancel(request: Request) -> Response:
        u = web_user(request)
        if not u or not from_page(request):
            return refused(401 if not u else 403, "sign in")
        j = own_job(request, u)
        if not j:
            return refused(404, "no such question")
        v.cancel(j)
        return JSONResponse({"ok": True, "state": j.state})

    async def send(request: Request) -> Response:
        u = web_user(request)
        if not u or not from_page(request):
            return refused(401 if not u else 403, "sign in")
        j = own_job(request, u)
        if not j:
            return refused(404, "no such question")
        t = v.targets(u[0])
        if not t:
            return refused(400, "nowhere to send it: add a phone or a webhook for you in people.json")
        await v.send_when_done(j, t)
        return JSONResponse({"ok": True, "notify": j.notify, "delivered": j.delivered, "state": j.state})

    async def inbox(request: Request) -> Response:
        u = web_user(request)
        if not u:
            return refused(401, "sign in")
        mine = sorted((j for j in v.jobs.values() if j.user == u[0]), key=lambda j: -j.created)[:30]
        return JSONResponse({"ok": True, "jobs": [{
            "id": j.id, "question": j.question, "state": j.state, "created": j.created, "channel": j.channel,
            "say": (j.answer_line or {}).get("say", "")} for j in mine]})

    # ---------------------------------------------------------------- the phone line
    async def twilio_form(request: Request) -> dict[str, str] | None:
        form = {k: str(x) for k, x in (await request.form()).items()}
        if s.twilio_insecure:
            return form
        if not s.twilio_token or not s.public_url:
            log.warning("a Twilio request, but TWILIO_AUTH_TOKEN or VOICE_PUBLIC_URL is not set: refused")
            return None
        url = s.public_url + request.url.path + (f"?{request.url.query}" if request.url.query else "")
        want = twilio_signature(s.twilio_token, url, form)
        if not hmac.compare_digest(want, request.headers.get("x-twilio-signature", "")):
            log.warning("a Twilio request with a bad signature: refused")
            return None
        return form

    def call_of(form: dict[str, str]) -> Call | None:
        c = calls.get(form.get("CallSid", ""))
        return c if c and c.authed else None

    def bye(text: str = "Goodbye.") -> Response:
        return tw.response(tw.say(text), "<Hangup/>")

    def listen(prompt: str) -> Response:
        return tw.response(tw.gather("/twilio/ask", tw.say(prompt), timeout=6),
                           tw.say("I didn't catch anything. Goodbye."), "<Hangup/>")

    async def tw_voice(request: Request) -> Response:
        form = await twilio_form(request)
        if form is None:
            return Response(status_code=403)
        for k in [k for k, c in calls.items() if c.started < time.time() - 4 * 3600]:
            del calls[k]
        phone = normalise_phone(form.get("From", ""))
        person = people.by_phone.get(phone)
        if not person or not person.pin:
            log.info("a call from an unregistered number")
            return bye("This number isn't registered for the data line. Goodbye.")
        calls[form.get("CallSid", "")] = Call(sid=form.get("CallSid", ""), phone=phone, user=person.user)
        return tw.response(tw.gather("/twilio/pin", tw.say("Data line. Enter your PIN, then press hash."),
                                     speech=False, timeout=8),
                           tw.say("I didn't get a PIN. Goodbye."), "<Hangup/>")

    async def tw_pin(request: Request) -> Response:
        form = await twilio_form(request)
        if form is None:
            return Response(status_code=403)
        c = calls.get(form.get("CallSid", ""))
        if not c:
            return bye()
        person = people.by_phone.get(c.phone)
        if person and check_pin(form.get("Digits", ""), person.pin):
            c.authed = True
            log.info("call %s signed in as %s", c.sid[-6:], c.user)
            return listen("Go ahead.")
        c.tries += 1
        if c.tries >= 3:
            calls.pop(c.sid, None)
            return bye("That PIN isn't right. Goodbye.")
        return tw.response(tw.gather("/twilio/pin", tw.say("That PIN isn't right. Try again, then press hash."),
                                     speech=False, timeout=8), "<Hangup/>")

    async def tw_ask(request: Request) -> Response:
        form = await twilio_form(request)
        if form is None:
            return Response(status_code=403)
        c = call_of(form)
        if not c:
            return bye()
        said = form.get("SpeechResult", "").strip()
        it = intent(said)
        last = v.jobs.get(c.job)
        if it == "none":
            return listen("Sorry, I didn't catch that. Go ahead.")
        if it == "end":
            return bye()
        if it == "new":
            c.session = None
            return listen("Starting afresh. Go ahead.")
        if it == "repeat" and last and last.answer_line:
            return tw.response(tw.line(last.answer_line),
                               tw.gather("/twilio/ask", tw.say("Anything else?"), timeout=6), "<Hangup/>")
        if it == "send" and last:
            return await phone_send(c, last)
        if it == "cancel":
            if last:
                v.cancel(last)
            return listen("Cancelled. Anything else?")
        if v.running(c.user) >= s.max_running:
            return listen("You've already got questions running. Ask again in a moment.")
        if speech:
            # Twilio's recogniser has no idea what this call is about; the corrector does
            said, changes = await speech.correct(said, v.context(c.user, c.session))
            if changes:
                log.info("call %s: heard %s", c.sid[-6:], ", ".join(f"{x['heard']} as {x['meant']}" for x in changes))
        job = v.start(c.user, said, session=c.session, channel="phone",
                      password=s.phone_password if s.auth_mode == "basic" else "")
        c.job, c.said = job.id, len(job.lines)         # the acknowledgement is said here
        log.info("call %s asked job %s", c.sid[-6:], job.id)
        return tw.response(tw.line(job.lines[0]) if job.lines else tw.say("On it."), tw.redirect("/twilio/progress"))

    async def phone_send(c: Call, job: Job) -> Response:
        t = v.targets(c.user, phone=c.phone)
        if not t:
            return listen("I can't send messages from this line yet. Anything else?")
        await v.send_when_done(job, t)
        if job.state == "running":
            return bye("I'll text you the answer when it's ready. Goodbye.")
        return listen("Sent. Anything else?")

    async def tw_progress(request: Request) -> Response:
        form = await twilio_form(request)
        if form is None:
            return Response(status_code=403)
        c = call_of(form)
        job = v.jobs.get(c.job) if c else None
        if not c or not job:
            return bye()
        lines = await job.wait(c.said, s.poll_wait)
        c.said = len(job.lines) if job.state in ENDED else (lines[-1]["seq"] if lines else c.said)
        says = [tw.line(ln) for ln in lines if ln["kind"] != "ack"]
        if job.state in ENDED:
            c.session = job.session or c.session
            return tw.response(*says, tw.gather("/twilio/ask", tw.say("Anything else?"), timeout=6),
                               tw.say("Goodbye."), "<Hangup/>")
        # while it works the caller may speak: "cancel", "text it to me"
        return tw.response(tw.gather("/twilio/interject", "".join(says), timeout=1 if says else 2),
                           tw.redirect("/twilio/progress"))

    async def tw_interject(request: Request) -> Response:
        form = await twilio_form(request)
        if form is None:
            return Response(status_code=403)
        c = call_of(form)
        job = v.jobs.get(c.job) if c else None
        if not c or not job:
            return bye()
        it = intent(form.get("SpeechResult", ""))
        if it == "cancel":
            v.cancel(job)
            return listen("Cancelled. Anything else?")
        if it == "send":
            return await phone_send(c, job)
        if it == "end":
            if job.state == "running" and s.text_on_hangup and v.targets(c.user, phone=c.phone):
                await v.send_when_done(job, v.targets(c.user, phone=c.phone))
                return bye("I'll text you the answer. Goodbye.")
            return bye()
        return tw.response(tw.say("Still on your last question."), tw.redirect("/twilio/progress"))

    async def tw_status(request: Request) -> Response:
        """the call ended: a question still running is sent by text, if the caller can get texts"""
        form = await twilio_form(request)
        if form is None:
            return Response(status_code=403)
        c = calls.pop(form.get("CallSid", ""), None)
        if c and form.get("CallStatus") in ("completed", "canceled", "failed", "no-answer", "busy"):
            job = v.jobs.get(c.job)
            if job and job.state == "running" and s.text_on_hangup:
                t = v.targets(c.user, phone=c.phone)
                if t:
                    await v.send_when_done(job, t)
        return Response(status_code=204)

    routes = [
        Route("/", page), Route("/healthz", healthz),
        Route("/signin", signin, methods=["POST"]), Route("/signout", signout, methods=["POST"]),
        Route("/api/me", me), Route("/api/ask", ask, methods=["POST"]), Route("/api/inbox", inbox),
        Route("/api/transcribe", transcribe, methods=["POST"]), Route("/api/voice-sample", sample), Route("/tts/{key:str}.mp3", tts),
        Route("/api/jobs/{id}", get_job), Route("/api/jobs/{id}/events", events),
        Route("/api/jobs/{id}/cancel", cancel, methods=["POST"]), Route("/api/jobs/{id}/send", send, methods=["POST"]),
        Route("/twilio/voice", tw_voice, methods=["POST"]), Route("/twilio/pin", tw_pin, methods=["POST"]),
        Route("/twilio/ask", tw_ask, methods=["POST"]), Route("/twilio/progress", tw_progress, methods=["POST"]),
        Route("/twilio/interject", tw_interject, methods=["POST"]), Route("/twilio/status", tw_status, methods=["POST"]),
    ]
    async def warm() -> None:
        # what every call and question begins or ends with: made once, at start, so the first is instant
        if speech:
            for t in ("On it.", "Go ahead.", "Anything else?", "Goodbye.", "Data line. Enter your PIN, then press hash.",
                      "Checking what you're cleared to see.", "Reading the results.", "Still working on it."):
                speech.prepare(t)

    @contextlib.asynccontextmanager
    async def lifespan(app):
        await warm()
        yield

    app = Starlette(routes=routes, lifespan=lifespan)
    app.state.voice, app.state.calls, app.state.sessions = v, calls, sessions
    return app


def main(argv: list[str]) -> None:
    if argv[1:2] == ["hash-pin"]:
        if len(argv) != 3 or not argv[2].isdigit() or not 4 <= len(argv[2]) <= 8:
            sys.exit("usage: voice.py hash-pin DIGITS   (4 to 8 digits)")
        print(hash_pin(argv[2]))
        return
    import uvicorn
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    host = _env("VOICE_HOST", "127.0.0.1")
    port = int(_env("VOICE_PORT", "8095"))
    log.info("agenticq voice on http://%s:%d, asking %s", host, port, _env("AGENTICQ_URL", "http://localhost:8083"))
    uvicorn.run(create_app(), host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main(sys.argv)
