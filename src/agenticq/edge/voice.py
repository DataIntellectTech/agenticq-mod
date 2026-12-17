"""The chat out loud, with --voice. Three ways in, all the chat's own turns:

  the mic        POST /api/voice/transcribe?session=S: what was said, transcribed with the
                 conversation as context; the page sends it as the question, marked heard, and the
                 agent is told a word may be misheard (style "heard")
  Speak          a turn with voice: "answer": the agent leads with a short spoken answer (style
                 "spoken"), and that lead is said - a speak event with its audio, made as soon as the
                 lead is written
  the call       POST /api/voice/call: the page's WebRTC offer, answered by a GPT-Live session
                 (voice/call.py): the voice, and the backend model it hands the call's tools to. The
                 edge creates the session with its own key and both prompts, built from this
                 person's brief; the audio goes between the browser and OpenAI

  GET /api/voice/tts/KEY.mp3   a spoken line's audio, streamed as it is made
  GET /api/voice/sample?voice=V  a line in voice V, to hear it before picking it

Audio and the words said go to OpenAI (--voice-url): the same provider as the agent's model, when
that is OpenAI. Voice is off unless --voice is given.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Awaitable, Callable

from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from ..voice import call as C
from ..voice.speech import Speech
from .config import Config, secret
from .visual import VisualReview

log = logging.getLogger("agenticq.edge.voice")

MIME = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/mpeg": "mp3", "audio/wav": "wav",
        "audio/x-wav": "wav", "audio/mp3": "mp3", "audio/m4a": "m4a", "audio/x-m4a": "m4a"}

Emit = Callable[[str, Any], Awaitable[None]]


def lead_of(answer: str) -> str:
    """what to say of an answer: its first paragraph of prose - the spoken lead the agent was asked for"""
    for para in re.split(r"\n\s*\n", answer.strip()):
        p = para.strip()
        if p and not p.startswith(("|", "```", "#")):
            return p
    return answer.strip()


def plain(s: str) -> str:
    """markdown, links and receipt marks out: what a voice would trip on"""
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[[A-Za-z]?\d+[A-Za-z0-9,\s-]*\]", "", s)
    s = re.sub(r"[*#>`]+|(?<!\w)_+|_+(?!\w)", "", s)
    return re.sub(r"\s+", " ", s).strip()


class Voice:
    def __init__(self, c: Config, q, guidance: str = "", http=None):
        self.c, self.q, self.guidance = c, q, guidance
        self.visual = VisualReview(c)
        self.key = secret(c.voice_key) if c.voice else ""
        self.speech = Speech(self.key, url=c.voice_url, tts_model=c.voice_tts, voice=c.voice_voice,
                             speed=c.voice_speed, stt_model=c.voice_stt, http=http) if self.key else None

    @property
    def on(self) -> bool:
        return self.speech is not None

    async def inspect(self, request: Request) -> Response:
        """a picture of a chart on a call, sent with the person's consent, reviewed for layout by the
        configured vision model (overlap, clipping, legibility - never the data's values); only for the
        logins in [voice] vision_users, and never stored"""
        return await self.visual.handle(request, self.speech.http if self.speech else None)

    def info(self, user="") -> dict | None:
        """what the page needs to offer voice: None when it is off"""
        if not self.speech:
            return None
        return {"voices": C.VOICES, "notes": C.VOICE_NOTES, "genders": C.VOICE_GENDER, "voice": self.c.voice_voice, "speed": self.c.voice_speed,
                "call": True, "effort": self.c.voice_effort, **self.visual.options(user)}

    @staticmethod
    def wants(d: dict) -> bool:
        return d.get("voice") == "answer"

    # ---------------------------------------------------------------- an answer, read out
    async def turn(self, go: Callable[[Emit], Awaitable[dict]], emit: Emit, voice: str = "", review: bool = False) -> dict:
        """go(emit) runs the agent; its events pass through, and its spoken lead is said as soon as it is
        written - when the answer is final, with a reviewer that may change it"""
        said = False

        async def on(ev: str, data: Any) -> None:
            nonlocal said
            await emit(ev, data)
            if said or not isinstance(data, dict):
                return
            final = (ev == "text" and data.get("final") and not review) or ev == "answer"
            text = str((data.get("content") if ev == "text" else data.get("answer")) or "") if final else ""
            if text.strip():
                said = True
                say = plain(lead_of(text))
                k = self.speech.prepare(say, voice)
                await emit("speak", {"kind": "answer", "say": say, "audio": f"/api/voice/tts/{k}.mp3"})

        return await go(on)

    # ---------------------------------------------------------------- what was said
    async def context(self, user: str, session: str | None) -> list[str]:
        """the conversation so far, for hearing what comes next: the last few questions"""
        if not session:
            return []
        try:
            r = await self.q.call(user, "messages", {"session": session})
        except Exception:
            return []
        msgs = r.get("data") if isinstance(r, dict) and r.get("ok") else None
        asked = [m["content"] for m in msgs or [] if isinstance(m, dict) and m.get("role") == "user"
                 and isinstance(m.get("content"), str)]
        return [a[:200] for a in asked[-3:]]

    # ---------------------------------------------------------------- routes
    def routes(self) -> list[Route]:
        return [Route("/api/voice/visual", self.inspect, methods=["POST"]),
                Route("/api/voice/transcribe", self.transcribe, methods=["POST"]),
                Route("/api/voice/tts/{key}.mp3", self.tts),
                Route("/api/voice/sample", self.sample),
                Route("/api/voice/call", self.call, methods=["POST"])]

    @staticmethod
    def refused(status: int, why: str) -> JSONResponse:
        return JSONResponse({"ok": False, "error": why}, status_code=status)

    async def transcribe(self, request: Request) -> Response:
        """the mic beside the box: its audio as text, transcribed with the conversation so far (?session=)
        as context, so the data's own names are heard as names"""
        if not self.speech:
            return self.refused(404, "voice is off on this server")
        audio = await request.body()
        if len(audio) < 200:
            return JSONResponse({"ok": True, "data": {"text": ""}})
        if len(audio) > 20_000_000:
            return self.refused(413, "too long: say it in under a few minutes")
        mime = request.headers.get("content-type", "audio/webm").split(";")[0].strip().lower()
        ext = MIME.get(mime)
        if not ext:
            return self.refused(415, f"audio as {mime} is not understood")
        ctx = await self.context(request.scope["agq.user"], request.query_params.get("session") or None)
        try:
            text = await self.speech.transcribe(audio, f"speech.{ext}", mime, ctx)
        except Exception as e:
            log.warning("transcription failed: %s", e)
            return self.refused(502, "couldn't transcribe that - try again")
        return JSONResponse({"ok": True, "data": {"text": text}})

    async def tts(self, request: Request) -> Response:
        """an answer read out (Speak): the audio of a speak event, by the key it carried, for an hour"""
        k = request.path_params["key"]
        if not self.speech or not re.fullmatch(r"[0-9a-f]{32}", k) or not self.speech.known(k):
            return Response(status_code=404)
        # kept for the hour the clip is: a replay plays from the browser's cache
        return StreamingResponse(self.speech.stream(k), media_type="audio/mpeg",
                                 headers={"cache-control": "private, max-age=3600"})

    async def sample(self, request: Request) -> Response:
        """a voice, heard before it is picked: a line in it, made by the text-to-speech model (the call's own
        realtime voice of the same name sounds much the same)"""
        v = request.query_params.get("voice", "")
        if not self.speech or v not in C.VOICES:
            return self.refused(404, "no such voice")
        k = self.speech.prepare(f"Hi, I'm {v.capitalize()}. Ask me anything about your data - I'll keep it quick.", v)
        return JSONResponse({"ok": True, "data": {"audio": f"/api/voice/tts/{k}.mp3"}})

    async def call(self, request: Request) -> Response:
        """the page's WebRTC offer -> a GPT-Live session's answer, for a call as this person:
        {sdp, voice, effort, session, resume} in, {sdp, id} out. session: their chat's, for the brief;
        resume: what was said so far, when the voice changes"""
        if not self.speech:
            return self.refused(404, "voice is off on this server")
        try:
            body = await request.json()
            sdp, resume = body.get("sdp"), body.get("resume") or ""
            if not isinstance(sdp, str) or not isinstance(resume, str):
                raise ValueError
        except (ValueError, AttributeError):
            return self.refused(400, "not a WebRTC offer")
        if not sdp.startswith("v=0") or len(sdp) > 100_000 or len(resume) > 20_000:
            return self.refused(400, "not a WebRTC offer")
        u = request.scope["agq.user"]
        brief = None
        try:
            # the person's own brief - what they may see - read in their chat's session, or a new one
            sid = str(body.get("session") or "") or (await self.q.call(u, "open", {"client": "voice"})).get("data")
            r = await self.q.call(u, "brief", {"session": sid})
            brief = r.get("data") if isinstance(r, dict) and r.get("ok") else None
        except Exception as e:
            log.warning("the brief for a call: %s", e)
        effort = body.get("effort") if body.get("effort") in C.EFFORTS else self.c.voice_effort
        sess = C.session(u, brief, self.guidance, model=self.c.voice_call, backend=self.c.voice_backend,
                         voice=str(body.get("voice") or self.c.voice_voice), effort=effort, resume=resume)
        try:
            r = await self.speech.http.post(f"{self.c.voice_url}/v1/live/sessions", headers=self.speech.auth(),
                                            json={"session": sess, "transport": {"type": "webrtc", "sdp": sdp}}, timeout=20)
        except Exception as e:
            log.warning("live session failed: %s", e)
            return self.refused(502, "couldn't reach the voice service")
        try:
            got = r.json() if r.status_code < 400 else {}
            answer, live = got["transport"]["sdp"], got["session"]["id"]
        except (ValueError, KeyError, TypeError):
            log.warning("live session refused %s: %s", r.status_code, r.text[:300])
            return self.refused(502, f"the voice service refused the call ({r.status_code})")
        log.info("call for %s: %s (%s, backend %s)", u, live, self.c.voice_call, self.c.voice_backend)
        return JSONResponse({"ok": True, "data": {"sdp": answer, "id": live}})
