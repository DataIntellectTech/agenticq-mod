"""The voice line against a fake agenticq edge: no q, no model. Run from the repository:

    .venv/bin/python -m pytest -q examples/voice
"""

from __future__ import annotations

import asyncio
import base64
import json
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parent))
import voice as V  # noqa: E402
from narrator import Line, Narrator, Vocab, check_line, clip, describe_query, lead_of, speakable, spoken_check  # noqa: E402

HERE = Path(__file__).parent
VOCAB = Vocab.load(HERE / "vocab" / "gridops.json")


# ------------------------------------------------------------------ the narrator, alone

class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def test_acknowledges_at_once():
    n = Narrator(VOCAB, clock=Clock())
    assert n.start("how many off?") == [Line("ack", "On it.", "how many off?")]


def test_progress_is_spaced_and_the_latest_waits():
    c = Clock()
    n = Narrator(VOCAB, clock=c, gap=4, heartbeat=12)
    n.start()
    c.t = 1
    assert n.feed("tool_call", {"id": "1", "name": "brief", "args": {}}) == []       # too soon after "On it"
    c.t = 2
    assert n.feed("tool_call", {"id": "2", "name": "query",
                                "args": {"query": "select from interruptions where date=2026.11.14"}}) == []
    c.t = 4.5
    said = n.tick()
    # the query is more telling than the brief, and replaced it
    assert [ln.say for ln in said] == ["Looking at customer interruptions for 14 November."]
    assert n.tick() == []


def test_a_setback_beats_progress_and_nothing_is_said_twice():
    c = Clock()
    n = Narrator(VOCAB, clock=c, gap=4)
    n.start()
    c.t = 1
    n.feed("tool_call", {"id": "1", "name": "query", "args": {"query": "select from psr"}})
    n.feed("tool_result", {"id": "1", "name": "query", "ok": True, "refused": True})
    n.feed("tool_call", {"id": "2", "name": "brief", "args": {}})                     # lower: does not replace it
    c.t = 5
    assert [ln.say for ln in n.tick()] == ["That query wasn't allowed as written, so I'm reworking it."]
    c.t = 10
    said = n.feed("tool_call", {"id": "3", "name": "query", "args": {"query": "select from psr"}})
    assert [ln.say for ln in said] == ["Looking at the Priority Services Register."]     # due: said at once
    c.t = 15
    assert n.feed("tool_call", {"id": "4", "name": "query", "args": {"query": "select from psr"}}) == []


def test_the_first_words_come_while_agenticq_reads_the_policy():
    c = Clock()
    n = Narrator(VOCAB, clock=c, gap=4)
    n.start()
    c.t = 4
    assert [ln.say for ln in n.feed("status", "Analysing question & policy…")] == ["Checking what you're cleared to see."]
    c.t = 9
    assert n.feed("tool_call", {"id": "1", "name": "brief", "args": {}}) == []        # said already


def test_retries_are_not_a_litany():
    c = Clock()
    n = Narrator(VOCAB, clock=c, gap=1)
    n.start()
    said = []
    for i in range(6):
        c.t += 2
        said += n.feed("tool_result", {"id": str(i), "name": "query", "ok": False, "refused": True})
    assert [ln.say for ln in said] == ["That query wasn't allowed as written, so I'm reworking it.", "Still reworking the query."]


def test_the_check_is_of_what_was_said():
    a = ("The longest was on feeder 3 from Brackenford Wychwood primary. It lasted 18 hours 51 minutes, and 474 "
         "customers were on it.\n\n| BRK_P2_F03 | 9 |")
    pos = {t: a.index(t) for t in ("3 from", "18 hours", "51 minutes", "474")}
    nums = [{"pos": pos["3 from"], "text": "3", "verdict": "unsupported"},
            {"pos": pos["18 hours"], "text": "18", "verdict": "matched"},
            {"pos": pos["51 minutes"], "text": "51", "verdict": "matched"},
            {"pos": pos["474"], "text": "474", "verdict": "derived"},
            {"pos": a.index("9 |"), "text": "9", "verdict": "unsupported"}]       # on screen only
    check = {"numbers": nums, "summary": {"numbers": 5, "matched": 2, "derived": 1}}
    assert spoken_check(a, lead_of(a), check, VOCAB) == ("I couldn't trace feeder 3 to the data; the rest of what I "
                                                          "said traces. Check it on screen.")
    nums[0]["verdict"] = "matched"
    assert spoken_check(a, lead_of(a), check, VOCAB) == "The figures I gave trace to the data."
    for x in nums[1:4]:
        x["verdict"] = "unsupported"
    nums[0]["verdict"] = "unsupported"
    assert spoken_check(a, lead_of(a), check, VOCAB).startswith("I couldn't trace feeder 3, 18 hours and 51 minutes to")
    s = "In XB2 4, 160 homes were off."
    two = {"numbers": [{"pos": 6, "text": "4", "verdict": "unsupported"}, {"pos": 9, "text": "160", "verdict": "matched"}]}
    assert spoken_check(s, s, two, VOCAB) == "That figure traces to the data."      # the sector's 4 is no figure


def test_speakable_tidies_what_a_voice_trips_on():
    assert speakable("16.310 MVA against 18.000 MVA on feeder BRK_P2_F03", VOCAB) == \
        "16.31 M V A against 18 M V A on feeder 3 from Brackenford primary 2"
    assert speakable("102 Orchard Close, XB2 8LY, in sector XB2 8", VOCAB) == \
        "102 Orchard Close, X B 2 8 L Y, in sector X B 2 8"


def test_heartbeats_then_one_offer_to_send_it():
    c = Clock()
    n = Narrator(VOCAB, clock=c, gap=4, heartbeat=10, long_wait=30, handoff="say 'text it to me'.")
    n.start()
    out = []
    for t in range(1, 80):
        c.t = t
        out += n.tick()
    says = [ln.say for ln in out]
    assert all(ln.kind == "heartbeat" for ln in out) and len(out) == 7
    assert sum("taking a while" in s for s in says) == 1
    assert says[0] == "Still working on it."


def test_intermediate_figures_are_never_said():
    c = Clock()
    n = Narrator(VOCAB, clock=c, gap=0)
    n.start()
    c.t = 1
    said = n.feed("tool_result", {"id": "1", "name": "query", "ok": True, "refused": False,
                                  "data": {"rows": [{"ci": 9133}], "count": 1}})
    assert said == []
    said = n.feed("text", {"content": "So far 9,133 customers", "final": False})
    assert said == []


def test_the_answer_said_and_checked():
    n = Narrator(VOCAB, clock=Clock())
    n.start()
    answer = ("Storm Corin interrupted 5,852 customers in ASHMERE on 2026.11.14; the longest, on BRK_P2_F03, "
              "lasted 18.9 hours.\n\n| depot | customers |\n|---|---|\n| ASHMERE | 5,852 |\n\nReceipts: r1, r2.")
    out = n.finish({"answer": answer, "check": {"summary": {"numbers": 3, "matched": 2, "derived": 1}}})
    assert out[0].kind == "answer" and out[0].detail == answer
    assert out[0].say.startswith("Storm Corin interrupted 5852 customers in Ashmere on 14 November; the longest, "
                                 "on feeder 3 from Brackenford primary 2, lasted 18.9 hours.")
    assert "|" not in out[0].say and "r1" not in out[0].say
    assert out[0].say.endswith("The details are on your screen.")
    assert (out[1].kind, out[1].say) == ("check", "Every figure in that traces to the data.")


def test_check_lines():
    assert check_line({"summary": {"numbers": 1, "matched": 1}}) == "That figure traces to the data."
    assert check_line({"summary": {"numbers": 4, "matched": 2}}).startswith("2 of the 4 figures")
    assert check_line({"summary": {"numbers": 0}}) == "" and check_line(None) == ""


def test_speakable_ids_dates_and_units():
    s = speakable("INC_20261114_0027 left 9900010016494 on BRK_P2_F03_S007 off from 2026.11.14D08:41:00 "
                  "to 2026.11.15D03:32:00; CAL_P1 hit 21.2 MVA (118% of firm). Sector XB2 4. "
                  "Use `customers_off_at`. Over 2026.09.01 to 2026.11.30.", VOCAB)
    assert s == ("incident 27 of 14 November left the supply point ending 6 4 9 4 on substation 7 on feeder 3 from "
                 "Brackenford primary 2 off from 8:41 on 14 November to 3:32 on 15 November; Calderwick primary 1 "
                 "hit 21.2 M V A (118 percent of firm). Sector X B 2 4. Use customers off at. Over 1 September to "
                 "30 November.")


def test_a_timespan_is_said_as_a_duration():
    assert speakable("It lasted 0D18:51:00, and the next 0D15:47:00.000000000.") == \
        "It lasted 18 hours 51 minutes, and the next 15 hours 47 minutes."
    assert speakable("1D02:01:00 in all") == "1 day 2 hours 1 minute in all"


def test_an_id_already_said_is_not_said_again():
    assert speakable("The longest was on feeder 3 from Brackenford Wychwood primary, BRK_P2_F03. It lasted 18 hours.", VOCAB) == \
        "The longest was on feeder 3 from Brackenford Wychwood primary. It lasted 18 hours."
    assert speakable("Feeder 3 from Wychwood (BRK_P2_F03) tripped; BRK_P2_F04 did not.", VOCAB) == \
        "Feeder 3 from Wychwood tripped; feeder 4 from Brackenford primary 2 did not."


def test_lead_and_clip():
    assert lead_of("## Heading\n\n| a |\n|---|\n\nThe lead.\n\nMore.") == "The lead."
    text, cut = clip(" ".join(["word."] * 100), 10)
    assert cut and len(text.split()) <= 10


def test_describe_query_skips_script_steps():
    q = "r1:select from interruptions where date within 2026.11.14 2026.11.15; r2:select from psr; r1 ij r2"
    assert describe_query(q, VOCAB) == ("Looking at customer interruptions and the Priority Services Register "
                                        "from 14 November to 15 November.")


def test_intents():
    assert V.intent("cancel") == "cancel" and V.intent("Never mind.") == "cancel"
    assert V.intent("text it to me") == "send" and V.intent("send it") == "send"
    assert V.intent("Can you repeat that?") == "repeat"
    assert V.intent("no thanks, bye") == "end"
    assert V.intent("how many customers are off in Brackenford") == "ask"
    assert V.intent("stop the generator at Doreen's") == "ask"


def test_pins():
    h = V.hash_pin("4821")
    assert V.check_pin("4821", h) and not V.check_pin("4822", h) and not V.check_pin("4821", "junk")
    assert V.normalise_phone("07700 900417") == "+447700900417"


# ------------------------------------------------------------------ a fake agenticq edge

SEEN: dict[str, list] = {"asks": [], "cancelled": [], "sms": [], "hooks": [], "tts": [], "stt": [], "fix": []}
HEARD = {"text": "How many customers were off in Brackenford?", "changes": [], "fail": False}
PASSWORDS = {"crew_brk": "demo", "ctrl_eng": "demo"}
ANSWER = ("Storm Corin left 3,133 Brackenford customers off on 2026.11.14; the worst was on BRK_P2_F03.\n\n"
          "| depot | customers |\n|---|---|\n| BRACKENFORD | 3,133 |\n\nReceipts: r1.")


def basic_user(request: Request) -> str:
    a = request.headers.get("authorization", "")
    if not a.startswith("Basic "):
        return ""
    u, _, p = base64.b64decode(a[6:]).decode().partition(":")
    return u if PASSWORDS.get(u) == p else ""


async def info(request: Request):
    u = basic_user(request)
    return JSONResponse({"ok": True, "data": {"user": u}}) if u else JSONResponse({"ok": False}, status_code=401)


async def agent(request: Request):
    u = basic_user(request)
    if not u:
        return JSONResponse({"ok": False, "error": "sign in to agenticq"}, status_code=401)
    body = await request.json()
    SEEN["asks"].append({"user": u, **body})
    q = body["question"]

    def ev(name, data):
        return f"event: {name}\ndata: {json.dumps(data)}\n\n"

    async def stream():
        try:
            yield ev("session", "S1")
            yield ev("status", "Analysing question & policy…")
            yield ev("tool_call", {"id": "1", "name": "brief", "args": {}})
            yield ev("tool_result", {"id": "1", "name": "brief", "ok": True, "refused": False, "data": {}})
            if "hang" in q:
                await asyncio.sleep(60)
            if "slow" in q:
                await asyncio.sleep(1.5)
            yield ev("tool_call", {"id": "2", "name": "query", "args": {"query": "select from psr where medDep"}})
            if "refuse" in q:
                yield ev("tool_result", {"id": "2", "name": "query", "ok": True, "refused": True, "data": {}})
            yield ev("tool_call", {"id": "3", "name": "query",
                                   "args": {"query": "select ci:sum customersInterrupted by depot from incidents where date=2026.11.14"}})
            await asyncio.sleep(0.3)
            yield ev("tool_result", {"id": "3", "name": "query", "ok": True, "refused": False, "data": {"rows": [{"ci": 1}]}})
            if "broken" in q:
                yield ev("done", {"ok": False, "error": "model provider: 500"})
                return
            yield ev("tool_call", {"id": "4", "name": "check", "args": {}})
            yield ev("answer", {"answer": ANSWER})
            yield ev("check", {"summary": {"numbers": 2, "matched": 2}})
            yield ev("done", {"ok": True, "data": {"answer": ANSWER, "session": "S1", "receipts": ["r1"],
                                                   "check": {"summary": {"numbers": 2, "matched": 2}}, "seconds": 1.2}})
        except asyncio.CancelledError:
            SEEN["cancelled"].append(q)
            raise
    return StreamingResponse(stream(), media_type="text/event-stream")


async def sms(request: Request):
    SEEN["sms"].append(dict(await request.form()))
    return JSONResponse({"sid": "SM1"}, status_code=201)


async def speak(request: Request):
    body = await request.json()
    SEEN["tts"].append(body)

    async def audio():
        for i in range(3):              # it streams, as OpenAI's does
            yield f"MP3[{body['voice']}:{body['input']}:{i}]".encode()
            await asyncio.sleep(0.05)
    return StreamingResponse(audio(), media_type="audio/mpeg")


async def hear(request: Request):
    form = await request.form()
    f = form["file"]
    SEEN["stt"].append({"model": form["model"], "prompt": form.get("prompt"), "name": f.filename,
                        "bytes": len(await f.read())})
    return JSONResponse({"text": HEARD["text"]})


async def fix(request: Request):
    body = await request.json()
    SEEN["fix"].append(body)
    if HEARD["fail"]:
        return JSONResponse({"error": "overloaded"}, status_code=503)
    return JSONResponse({"choices": [{"message": {"content": json.dumps({"changes": HEARD["changes"]})}}]})


async def hook(request: Request):
    SEEN["hooks"].append(await request.json())
    return JSONResponse({}, status_code=202)


def free() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def fake():
    app = Starlette(routes=[Route("/info", info), Route("/api/agent", agent, methods=["POST"]),
                            Route("/2010-04-01/Accounts/{sid}/Messages.json", sms, methods=["POST"]),
                            Route("/hook", hook, methods=["POST"]),
                            Route("/v1/audio/speech", speak, methods=["POST"]),
                            Route("/v1/audio/transcriptions", hear, methods=["POST"]),
                            Route("/v1/chat/completions", fix, methods=["POST"])])
    port = free()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    t = time.time() + 10
    while not server.started and time.time() < t:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True


@pytest.fixture()
def settings(fake, tmp_path):
    for k in SEEN:
        SEEN[k].clear()
    HEARD.update(text="How many customers were off in Brackenford?", changes=[], fail=False)
    people = {
        "crew_brk": {"phone": "07700 900123", "pin": V.hash_pin("4821"), "sms": True},
        "ctrl_eng": {"webhook": f"{fake}/hook", "webhook_kind": "teams"},
    }
    (tmp_path / "people.json").write_text(json.dumps(people))
    return V.Settings(agenticq_url=fake, people=str(tmp_path / "people.json"), vocab=str(HERE / "vocab" / "gridops.json"),
                      public_url="https://voice.example", twilio_sid="AC1", twilio_token="tok", twilio_number="+15550001",
                      twilio_api=fake, twilio_insecure=True, phone_password="demo",
                      gap=0.2, heartbeat=0.5, phone_heartbeat=0.5, long_wait=1.0, tick=0.05, poll_wait=0.5)


def run(coro):
    return asyncio.run(coro)


async def client_for(s: V.Settings) -> httpx.AsyncClient:
    app = V.create_app(s)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://voice")


async def signed_in(c: httpx.AsyncClient, user: str = "crew_brk") -> None:
    r = await c.post("/signin", json={"user": user, "password": "demo"}, headers={"X-Voice": "1"})
    assert r.status_code == 200, r.text


async def until_done(c: httpx.AsyncClient, job: str, secs: float = 15) -> dict:
    t = time.time() + secs
    seq, lines = 0, []
    while time.time() < t:
        d = (await c.get(f"/api/jobs/{job}", params={"after": seq, "wait": 2})).json()
        lines += d["lines"]
        seq = d["seq"]
        if d["state"] != "running":
            d["all"] = lines
            return d
    raise AssertionError("the job did not finish")


# ------------------------------------------------------------------ the browser's way in

def test_signin_goes_through_agenticq(settings):
    async def go():
        async with await client_for(settings) as c:
            r = await c.post("/signin", json={"user": "crew_brk", "password": "wrong"}, headers={"X-Voice": "1"})
            assert r.status_code == 401
            assert (await c.get("/api/me")).status_code == 401
            r = await c.post("/signin", json={"user": "crew_brk", "password": "demo"})
            assert r.status_code == 403                  # not from the page
            await signed_in(c)
            assert (await c.get("/api/me")).json()["user"] == "crew_brk"
    run(go())


def test_a_question_is_acknowledged_at_once_and_narrated(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            t = time.monotonic()
            r = await c.post("/api/ask", json={"question": "how bad was the storm"}, headers={"X-Voice": "1"})
            assert time.monotonic() - t < 0.5
            d = r.json()
            assert d["state"] == "running" and d["lines"][0]["kind"] == "ack"
            done = await until_done(c, d["job"])
            kinds = [ln["kind"] for ln in done["all"]]
            says = [ln["say"] for ln in done["all"]]
            assert done["state"] == "done" and done["session"] == "S1"
            assert "Looking at incidents for 14 November." in says or "Looking at the Priority Services Register." in says
            assert kinds[-2:] == ["answer", "check"]
            ans = done["all"][-2]
            assert ans["say"].startswith("Storm Corin left 3133 Brackenford customers off on 14 November; the worst "
                                         "was on feeder 3 from Brackenford primary 2.")
            assert ans["detail"] == ANSWER and done["answer"] == ANSWER
            assert done["all"][-1]["say"] == "Every figure in that traces to the data."
            asked = SEEN["asks"][-1]
            assert asked["user"] == "crew_brk" and asked["style"] == "spoken" and asked["client"] == "voice"
            assert asked["report"] is False
            # the follow-up continues the session
            r = await c.post("/api/ask", json={"question": "and Ashmere?", "session": "S1"}, headers={"X-Voice": "1"})
            await until_done(c, r.json()["job"])
            assert SEEN["asks"][-1]["session"] == "S1"
    run(go())


def test_events_stream_and_resume(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            job = (await c.post("/api/ask", json={"question": "storm"}, headers={"X-Voice": "1"})).json()["job"]
            r = await c.get(f"/api/jobs/{job}/events")                 # the whole stream, to its end
            body = r.text
            assert "event: line" in body and "event: end" in body
            ids = [int(x.split(": ")[1]) for x in body.splitlines() if x.startswith("id: ")]
            assert ids == list(range(1, len(ids) + 1))
            r = await c.get(f"/api/jobs/{job}/events", headers={"Last-Event-ID": "2"})   # a reconnect
            again = [int(x.split(": ")[1]) for x in r.text.splitlines() if x.startswith("id: ")]
            assert again == ids[2:]
    run(go())


def test_slow_questions_get_heartbeats_and_setbacks_are_said(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            job = (await c.post("/api/ask", json={"question": "slow refuse"}, headers={"X-Voice": "1"})).json()["job"]
            done = await until_done(c, job)
            says = [ln["say"] for ln in done["all"]]
            assert any(ln["kind"] == "heartbeat" for ln in done["all"])
            assert "That query wasn't allowed as written, so I'm reworking it." in says
            assert done["timing"]["first_progress"] is not None and done["timing"]["first_progress"] < 1.5
    run(go())


def test_a_failure_is_said_plainly(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            job = (await c.post("/api/ask", json={"question": "broken"}, headers={"X-Voice": "1"})).json()["job"]
            done = await until_done(c, job)
            assert done["state"] == "failed" and done["all"][-1]["kind"] == "error"
            assert "500" not in done["all"][-1]["say"]
    run(go())


def test_cancel_stops_agenticq(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            job = (await c.post("/api/ask", json={"question": "hang"}, headers={"X-Voice": "1"})).json()["job"]
            await asyncio.sleep(0.5)
            assert (await c.post(f"/api/jobs/{job}/cancel")).status_code == 403
            r = await c.post(f"/api/jobs/{job}/cancel", headers={"X-Voice": "1"})
            assert r.status_code == 200
            done = await until_done(c, job)
            assert done["state"] == "cancelled" and done["all"][-1]["say"] == "Cancelled."
            for _ in range(40):
                if SEEN["cancelled"]:
                    break
                await asyncio.sleep(0.05)
            assert SEEN["cancelled"] == ["hang"]
    run(go())


def test_jobs_are_their_askers_alone(settings):
    async def go():
        app = V.create_app(settings)
        t = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=t, base_url="https://voice") as a, \
                httpx.AsyncClient(transport=t, base_url="https://voice") as b:
            await signed_in(a, "crew_brk")
            await signed_in(b, "ctrl_eng")
            job = (await a.post("/api/ask", json={"question": "storm"}, headers={"X-Voice": "1"})).json()["job"]
            assert (await b.get(f"/api/jobs/{job}")).status_code == 404
            assert (await b.get(f"/api/jobs/{job}/events")).status_code == 404
            assert (await b.post(f"/api/jobs/{job}/cancel", headers={"X-Voice": "1"})).status_code == 404
            assert (await b.get("/api/inbox")).json()["jobs"] == []
            await until_done(a, job)
            assert [j["id"] for j in (await a.get("/api/inbox")).json()["jobs"]] == [job]
    run(go())


def test_too_many_at_once(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            for _ in range(2):
                assert (await c.post("/api/ask", json={"question": "hang"}, headers={"X-Voice": "1"})).status_code == 200
            assert (await c.post("/api/ask", json={"question": "hang"}, headers={"X-Voice": "1"})).status_code == 429
    run(go())


def test_send_it_to_my_teams(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c, "ctrl_eng")
            job = (await c.post("/api/ask", json={"question": "slow"}, headers={"X-Voice": "1"})).json()["job"]
            r = await c.post(f"/api/jobs/{job}/send", headers={"X-Voice": "1"})
            assert r.json()["notify"] == ["webhook"] and r.json()["state"] == "running"
            await until_done(c, job)
            for _ in range(40):
                if SEEN["hooks"]:
                    break
                await asyncio.sleep(0.05)
            card = SEEN["hooks"][0]["attachments"][0]["content"]
            assert card["type"] == "AdaptiveCard" and card["body"][1]["text"] == ANSWER
            assert card["actions"][0]["url"] == f"https://voice.example/#job={job}"
    run(go())


# ------------------------------------------------------------------ the phone line

CALL = {"CallSid": "CA1", "From": "+447700900123", "To": "+15550001"}


async def phone(c: httpx.AsyncClient, path: str, **form) -> str:
    r = await c.post(path, data={**CALL, **form})
    assert r.status_code == 200, r.text
    return r.text


def test_a_call(settings):
    async def go():
        async with await client_for(settings) as c:
            x = await c.post("/twilio/voice", data={**CALL, "From": "+447700900999"})
            assert "isn't registered" in x.text and "<Hangup/>" in x.text
            x = await phone(c, "/twilio/voice")
            assert 'input="dtmf"' in x and "PIN" in x
            assert "isn't right" in await phone(c, "/twilio/pin", Digits="1111")
            x = await phone(c, "/twilio/ask", SpeechResult="storm")       # not signed in yet
            assert "<Hangup/>" in x
            x = await phone(c, "/twilio/pin", Digits="4821")
            assert 'input="speech"' in x and 'action="/twilio/ask"' in x and "Brackenford" in x   # hints
            x = await phone(c, "/twilio/ask", SpeechResult="how bad was the storm")
            assert "On it." in x and "/twilio/progress" in x
            said = []
            for _ in range(40):
                x = await phone(c, "/twilio/progress")
                said.append(x)
                if "Anything else?" in x:
                    break
            whole = "".join(said)
            assert "Storm Corin left 3133 Brackenford customers off on 14 November" in whole
            assert "Say 'text it to me' for the full answer." in whole
            assert "|" not in whole and "Every figure in that traces to the data." in whole
            assert 'action="/twilio/interject"' in said[0]                # the caller may speak while it works
            x = await phone(c, "/twilio/ask", SpeechResult="say that again")
            assert "Storm Corin left" in x
            assert SEEN["asks"][-1]["user"] == "crew_brk"
            x = await phone(c, "/twilio/ask", SpeechResult="and what about Ashmere")
            for _ in range(40):
                if "Anything else?" in await phone(c, "/twilio/progress"):
                    break
            assert SEEN["asks"][-1]["session"] == "S1"                    # the call is one conversation
            assert "Goodbye" in await phone(c, "/twilio/ask", SpeechResult="no thanks bye")
    run(go())


def test_text_it_to_me_mid_question(settings):
    async def go():
        async with await client_for(settings) as c:
            await phone(c, "/twilio/voice")
            await phone(c, "/twilio/pin", Digits="4821")
            await phone(c, "/twilio/ask", SpeechResult="slow one please")
            x = await phone(c, "/twilio/interject", SpeechResult="just text it to me")
            assert "text you the answer" in x and "<Hangup/>" in x
            for _ in range(80):
                if SEEN["sms"]:
                    break
                await asyncio.sleep(0.05)
            m = SEEN["sms"][0]
            assert m["To"] == "+447700900123" and m["From"] == "+15550001"
            assert m["Body"].startswith("Storm Corin left 3,133 Brackenford customers off on 2026.11.14")
            assert "|" not in m["Body"] and "https://voice.example/#job=" in m["Body"]
    run(go())


def test_hanging_up_still_gets_the_answer(settings):
    async def go():
        async with await client_for(settings) as c:
            await phone(c, "/twilio/voice")
            await phone(c, "/twilio/pin", Digits="4821")
            await phone(c, "/twilio/ask", SpeechResult="slow")
            r = await c.post("/twilio/status", data={**CALL, "CallStatus": "completed"})
            assert r.status_code == 204
            for _ in range(80):
                if SEEN["sms"]:
                    break
                await asyncio.sleep(0.05)
            assert SEEN["sms"] and SEEN["sms"][0]["To"] == "+447700900123"
    run(go())


def test_twilio_requests_must_be_signed(settings):
    settings.twilio_insecure = False

    async def go():
        async with await client_for(settings) as c:
            assert (await c.post("/twilio/voice", data=CALL)).status_code == 403
            sig = V.twilio_signature("tok", "https://voice.example/twilio/voice", CALL)
            r = await c.post("/twilio/voice", data=CALL, headers={"X-Twilio-Signature": sig})
            assert r.status_code == 200 and "PIN" in r.text
            bad = V.twilio_signature("tok", "https://voice.example/twilio/voice", {**CALL, "From": "+1"})
            assert (await c.post("/twilio/voice", data=CALL, headers={"X-Twilio-Signature": bad})).status_code == 403
    run(go())


def test_three_wrong_pins_end_the_call(settings):
    async def go():
        async with await client_for(settings) as c:
            await phone(c, "/twilio/voice")
            for _ in range(2):
                assert "Try again" in await phone(c, "/twilio/pin", Digits="0000")
            x = await phone(c, "/twilio/pin", Digits="0000")
            assert "<Hangup/>" in x and "Try again" not in x
            assert "<Hangup/>" in await phone(c, "/twilio/pin", Digits="4821")   # the call is gone
    run(go())


# ------------------------------------------------------------------ speech: OpenAI's voices and transcription

@pytest.fixture()
def spoken(settings, fake):
    settings.openai_key, settings.openai_url = "sk-test", fake
    return settings


def test_lines_come_with_their_audio_made_ahead(spoken):
    async def go():
        async with await client_for(spoken) as c:
            await signed_in(c)
            me = (await c.get("/api/me")).json()
            assert me["speech"]["tts"] == "openai" and "marin" in me["speech"]["voices"]
            d = (await c.post("/api/ask", json={"question": "storm", "voice": "cedar"}, headers={"X-Voice": "1"})).json()
            ack = d["lines"][0]
            assert ack["audio"].startswith("/tts/") and ack["audio"].endswith(".mp3")
            done = await until_done(c, d["job"])
            assert all(ln.get("audio") for ln in done["all"])
            ans = done["all"][-2]
            r = await c.get(ans["audio"])
            assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
            assert r.content == b"".join(f"MP3[cedar:{ans['say']}:{i}]".encode() for i in range(3))
            assert {"cedar"} == {x["voice"] for x in SEEN["tts"] if x["input"] == ans["say"]}
            assert SEEN["tts"][0]["model"] == "gpt-4o-mini-tts" and SEEN["tts"][0]["instructions"]
            # the same line again is not made twice
            n = len(SEEN["tts"])
            assert (await c.get(ans["audio"])).status_code == 200 and len(SEEN["tts"]) == n
            assert (await c.get("/tts/" + "0" * 32 + ".mp3")).status_code == 404
            smp = (await c.get("/api/voice-sample", params={"voice": "coral"})).json()
            assert (await c.get(smp["audio"])).content.startswith(b"MP3[coral:This is how I sound.")
            assert (await c.get("/api/voice-sample", params={"voice": "robot"})).status_code == 400
    run(go())


def test_what_was_said_is_transcribed_with_the_vocabulary(spoken):
    async def go():
        async with await client_for(spoken) as c:
            assert (await c.post("/api/transcribe", content=b"x", headers={"X-Voice": "1"})).status_code == 401
            await signed_in(c)
            assert (await c.post("/api/transcribe", content=b"x" * 100)).status_code == 403
            r = await c.post("/api/transcribe", content=b"x" * 100,
                             headers={"X-Voice": "1", "Content-Type": "audio/webm;codecs=opus"})
            assert r.json() == {"ok": True, "text": "How many customers were off in Brackenford?",
                                "heard": "How many customers were off in Brackenford?", "changes": []}
            got = SEEN["stt"][-1]
            assert got["model"] == "gpt-transcribe" and got["name"] == "speech.webm" and got["bytes"] == 100
            assert "Marchland Power Networks" in got["prompt"] and "Brackenford" in got["prompt"]
    run(go())


def test_a_call_hears_the_same_voice(spoken):
    async def go():
        async with await client_for(spoken) as c:
            x = await phone(c, "/twilio/voice")
            assert "<Play>https://voice.example/tts/" in x and "<Say" not in x
            await phone(c, "/twilio/pin", Digits="4821")
            x = await phone(c, "/twilio/ask", SpeechResult="storm")
            url = x.split("<Play>")[1].split("</Play>")[0]
            assert (await c.get(url.replace("https://voice.example", ""))).content.startswith(b"MP3[marin:On it.:0]")
    run(go())


def test_without_a_key_the_browser_and_twilio_speak(settings):
    async def go():
        async with await client_for(settings) as c:
            await signed_in(c)
            assert (await c.get("/api/me")).json()["speech"]["tts"] == "browser"
            d = (await c.post("/api/ask", json={"question": "storm"}, headers={"X-Voice": "1"})).json()
            assert "audio" not in d["lines"][0]
            assert (await c.post("/api/transcribe", content=b"x", headers={"X-Voice": "1"})).status_code == 404
            assert "<Say" in await phone(c, "/twilio/voice")
    run(go())


def test_a_misheard_word_is_put_right_from_the_conversation(spoken):
    async def go():
        async with await client_for(spoken) as c:
            await signed_in(c)
            d = (await c.post("/api/ask", json={"question": "Which feeder had the longest outage in the storm?"},
                              headers={"X-Voice": "1"})).json()
            done = await until_done(c, d["job"])
            HEARD.update(text="what effects did the audience have on the rest of the system",
                         changes=[{"heard": "the audience", "meant": "the outage"}])
            r = (await c.post("/api/transcribe", params={"session": done["session"]}, content=b"x" * 100,
                              headers={"X-Voice": "1", "Content-Type": "audio/webm"})).json()
            assert r["text"] == "what effects did the outage have on the rest of the system"
            assert r["heard"] == "what effects did the audience have on the rest of the system"
            assert r["changes"] == [{"heard": "the audience", "meant": "the outage"}]
            # the transcriber and the corrector were both told what this conversation is about
            assert "Asked: Which feeder had the longest outage in the storm?" in SEEN["stt"][-1]["prompt"]
            assert "Told: Storm Corin left" in SEEN["stt"][-1]["prompt"]
            sent = SEEN["fix"][-1]
            assert sent["model"] == "gpt-5.4-mini" and "Brackenford" in sent["messages"][0]["content"]
            assert "outage" in sent["messages"][0]["content"]                       # the glossary
            assert "longest outage in the storm" in sent["messages"][1]["content"]
            # a corrector that is down never costs the question
            HEARD["fail"] = True
            r = (await c.post("/api/transcribe", content=b"x" * 100, headers={"X-Voice": "1", "Content-Type": "audio/webm"})).json()
            assert r["text"] == r["heard"] and r["changes"] == []
    run(go())


def test_a_caller_is_corrected_too(spoken):
    async def go():
        async with await client_for(spoken) as c:
            await phone(c, "/twilio/voice")
            await phone(c, "/twilio/pin", Digits="4821")
            HEARD["changes"] = [{"heard": "storm karen", "meant": "Storm Corin"}]
            await phone(c, "/twilio/ask", SpeechResult="which feeders tripped in storm karen")
            for _ in range(40):
                if SEEN["asks"]:
                    break
                await asyncio.sleep(0.05)
            assert SEEN["asks"][-1]["question"] == "which feeders tripped in Storm Corin"
    run(go())


def test_corrections_are_mishearings_not_rewrites():
    from speech import apply_changes
    q = "what was the firm capacity of calder meadows on the 25th"
    assert apply_changes(q, [{"heard": "the 25th", "meant": "the"}]) == (q, [])                   # drops a number
    assert apply_changes(q, [{"heard": "on the 25th", "meant": "on"}]) == (q, [])                 # only deletes
    assert apply_changes("how many were off at noon", [{"heard": "off", "meant": "outage"}])[1] == []   # a common word
    assert apply_changes("has anyone got to her yet", [{"heard": "has anyone got to her yet",
                                                        "meant": "Is Doreen Prothero on the feeder that's off?"}])[1] == []
    assert apply_changes(q, [{"heard": "calder meadow", "meant": "x"}])[1] == []                  # not what was heard
    assert apply_changes("show me the sea m l by depot", [{"heard": "sea m l", "meant": "CML"}]) == \
        ("show me the CML by depot", [{"heard": "sea m l", "meant": "CML"}])
    assert apply_changes("was brackenfort off", [{"heard": "brackenfort", "meant": "Brackenford"}, "junk", {"heard": 1}])[0] == \
        "was Brackenford off"
    assert apply_changes("x", None) == ("x", [])
    assert apply_changes("and how many customers", [{"heard": "customers", "meant": "customers interrupted"}])[1] == []
    # a rewording is not a mishearing: what replaces a word must sound like it
    q = "what effects did the outage have on the rest of the system"
    assert apply_changes(q, [{"heard": "effects", "meant": "impact"}]) == (q, [])
    assert apply_changes(q, [{"heard": "effects", "meant": "impacts"}]) == (q, [])
    assert apply_changes("anything yesterday", [{"heard": "yesterday", "meant": "the fourteenth"}])[1] == []
    for h, m in [("the audience", "the outage"), ("storm karen", "Storm Corin"), ("dorian", "Doreen"), ("fenside rice", "Fenside Rise")]:
        assert apply_changes(f"x {h} y", [{"heard": h, "meant": m}])[0] == f"x {m} y", (h, m)
