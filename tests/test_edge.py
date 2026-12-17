"""The edge against a real agenticq: a qsp server on qsp's equities example, agenticq's q process
pointed at it, the edge in a third, a fake model provider in this one. Needs KDB-X's q on PATH and
di.qsp (QSPROOT, or qsp-mod beside this repository).

    .venv/bin/python -m pytest -q tests        or: agenticq test
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from agenticq import paths

REPO = paths.home()
QSP = paths.qsp_home()
pytestmark = pytest.mark.skipif(shutil.which("q") is None or QSP is None, reason="needs KDB-X's q, and di.qsp")


def free() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait(url: str, secs: float = 30) -> None:
    t = time.time() + secs
    while time.time() < t:
        try:
            httpx.get(url, timeout=1)
            return
        except httpx.HTTPError:
            time.sleep(0.2)
    raise RuntimeError(f"{url} did not come up")


# ------------------------------------------------------------------ a fake model provider
REVIEWS: list = []


def role_of(msgs: list) -> str:
    first = str((msgs[0] if msgs else {}).get("content", "")).split("\n", 1)[0]
    return first.replace("# Role:", "").strip() if first.startswith("# Role:") else ""


def reviewer_or_presenter(model: str, msgs: list) -> dict | None:
    """the critic and the presenter, played; None for the agent's own calls"""
    role = role_of(msgs)
    say = lambda x: {"role": "assistant", "content": json.dumps(x)}
    if role == "critic":
        REVIEWS.append(str(msgs[0]["content"]))
        if model == "fussy" and "This is the final review" not in msgs[0]["content"]:
            return say({"verdict": "revise", "issues": [{"severity": "high", "problem": "the count is not broken down",
                                                          "instruction": "say how many trades there were per name"}]})
        return say({"verdict": "pass", "issues": []})
    if role == "presenter":
        p = json.loads(msgs[1]["content"])
        r = p["results"][0]
        if model == "fussy":            # a page that can't be drawn, twice: the plain page instead
            return say({"body": [{"figure": {"id": "f1", "kind": "pie", "receiptId": "nope"}}]})
        return say({"headline": "Trades on 2026.10.09", "dek": "every name",
                    "body": [{"answer": 1, "as": "lead"},
                             {"figure": {"id": "f1", "place": "column", "kind": "table", "title": "The count",
                                         "receiptId": r["receiptId"], "columns": [c["name"] for c in r["columns"]]}}]})
    return None


calls = {"n": 0, "flaky": 0, "broke": 0}
RESPONSES: list = []         # the Responses requests the fake provider was sent


async def responses(request: Request):
    """OpenAI's Responses API, played: a query with its reasoning, then the answer once the result is back"""
    body = await request.json()
    usage = {"input_tokens": 9, "output_tokens": 4, "input_tokens_details": {"cached_tokens": 2},
             "output_tokens_details": {"reasoning_tokens": 3}}
    if str(body.get("instructions", "")).startswith("# Role:"):       # the critic or the presenter
        played = reviewer_or_presenter(body["model"], [{"content": body["instructions"]}, {"content": body["input"][-1]["content"]}])
        return JSONResponse({"id": "rr", "model": body["model"], "usage": usage, "output": [
            {"type": "message", "content": [{"type": "output_text", "text": played["content"]}]}]})
    RESPONSES.append(body)
    outs = [i for i in body["input"] if i.get("type") == "function_call_output"]
    if not outs:
        q = "select n:count sym from trades where date=2026.10.09"
        return JSONResponse({"id": "r1", "model": body["model"], "usage": usage, "output": [
            {"type": "reasoning", "id": "rs_1", "encrypted_content": "opaque", "summary": []},
            {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "query", "arguments": json.dumps({"query": q})}]})
    n = json.loads(outs[-1]["output"])["result"][0]["n"]
    return JSONResponse({"id": "r2", "model": body["model"], "usage": usage, "output": [
        {"type": "message", "content": [{"type": "output_text", "text": f"There were {n} trades on 2026.10.09."}]}]})
BODIES: dict = {}            # the last request body each model was sent
SPEECH: dict = {"tts": [], "stt": [], "calls": []}   # what the speech provider was sent


async def tts(request: Request):
    """OpenAI's text-to-speech, played: the line's own words back as its 'audio'"""
    from starlette.responses import Response
    body = await request.json()
    SPEECH["tts"].append(body)
    assert request.headers["authorization"] == "Bearer test-key"
    return Response(b"MP3:" + body["input"].encode(), media_type="audio/mpeg")


async def stt(request: Request):
    form = await request.form()
    SPEECH["stt"].append({k: form[k] for k in form if k != "file"} | {"bytes": len(await form["file"].read())})
    return JSONResponse({"text": "how many trades did the audience make on that day"})


async def live_session(request: Request):
    """OpenAI's GPT-Live session creation over WebRTC, played: the offer and the session recorded, an answer back"""
    body = await request.json()
    assert request.headers["authorization"] == "Bearer test-key"
    SPEECH["calls"].append({"sdp": body["transport"]["sdp"], "transport": body["transport"]["type"], "session": body["session"]})
    return JSONResponse({"session": {"id": "live_123", **body["session"]}, "transport": {"type": "webrtc", "sdp": "v=0\r\no=answer\r\n"}},
                        status_code=201)



async def chat(request: Request):
    body = await request.json()
    calls["n"] += 1
    m = body["model"]
    role = role_of(body.get("messages") or [])
    BODIES[m + (":" + role if role else "")] = body          # the agent's own calls apart from the reviewer's
    if m == "hang":
        await asyncio.sleep(60)
    if m == "broke":
        calls["broke"] += 1
        return JSONResponse({"error": {"message": "You have no credits remaining.", "type": "insufficient_quota",
                                       "code": "insufficient_quota"}}, status_code=429)
    if m == "flaky" and calls["flaky"] < 1:
        calls["flaky"] += 1
        return JSONResponse({"error": {"message": "busy"}}, status_code=503)
    assert request.headers["authorization"] == "Bearer test-key"
    usage = {"prompt_tokens": 7, "completion_tokens": 3}
    msgs = body.get("messages") or []
    if m == "refused":
        # a query the user may not run, then an answer: the refusal is an answer, not a failure
        if not [x for x in msgs if x.get("role") == "tool"]:
            tc = [{"id": "r1", "type": "function", "function": {"name": "query",
                   "arguments": json.dumps({"query": "select account from trades where date=2026.10.09"})}}]
            return JSONResponse({"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": tc}}], "usage": usage})
        return JSONResponse({"choices": [{"message": {"role": "assistant", "content": "That column is not one you can see."}}], "usage": usage})
    played = reviewer_or_presenter(m, msgs)
    if played:
        return JSONResponse({"choices": [{"message": played}], "usage": usage})
    if m == "gate":
        # a stray where (qsp fixes its form, and the fix runs), then a column that isn't there (refused at the
        # dry run: nothing runs), then the answer
        tools = [x for x in msgs if x.get("role") == "tool"]
        qs = ["select n:count sym from select sym,f:size from trades where date=2026.10.09 where f>0",
              "select n:count sym by sym from trades where date=2026.10.09, nosuch>0"]
        if len(tools) < len(qs):
            tc = [{"id": f"g{len(tools)}", "type": "function", "function": {"name": "query", "arguments": json.dumps({"query": qs[len(tools)]})}}]
            return JSONResponse({"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": tc}}], "usage": usage})
        n = json.loads(tools[0]["content"])["result"][0]["n"]
        return JSONResponse({"choices": [{"message": {"role": "assistant", "content": f"There were {n} trades of size above zero."}}], "usage": usage})
    if m in ("agent", "fussy"):
        tools = [x for x in msgs if x.get("role") == "tool"]
        if not tools or msgs[-1].get("role") == "user":
            q = "select n:count sym from trades where date=2026.10.09"
            tc = [{"id": f"c{calls['n']}", "type": "function", "function": {"name": "query", "arguments": json.dumps({"query": q})}}]
            return JSONResponse({"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": tc}}], "usage": usage})
        n = json.loads(tools[-1]["content"])["result"][0]["n"]
        return JSONResponse({"choices": [{"message": {"role": "assistant", "content": f"There were {n} trades on 2026.10.09."}}],
                             "usage": usage})
    # the model's body fields reach the provider, never its model
    return JSONResponse({"choices": [{"message": {"role": "assistant", "content": "hi " + json.dumps(body.get("provider"))}}],
                         "usage": usage})


@pytest.fixture(scope="module")
def stack():
    tmp = Path(tempfile.mkdtemp(prefix="agq-edge-"))
    (tmp / "users.txt").write_text("quant1:pw1\nllm1:pw2\nedge:edgepw\npulse:pulsepw\nagq:agqpw\n")
    os.chmod(tmp / "users.txt", 0o600)
    mp = free()
    prov = uvicorn.Server(uvicorn.Config(Starlette(routes=[Route("/v1/chat", chat, methods=["POST"]),
                                                           Route("/v1/audio/speech", tts, methods=["POST"]),
                                                           Route("/v1/audio/transcriptions", stt, methods=["POST"]),
                                                           Route("/v1/live/sessions", live_session, methods=["POST"]),
                                                           Route("/v1/responses", responses, methods=["POST"])]),
                                         host="127.0.0.1", port=mp, log_level="warning"))
    threading.Thread(target=prov.run, daemon=True).start()
    url = f"http://127.0.0.1:{mp}/v1/chat"
    models = {n: {"url": url, "key": "env:TEST_MODEL_KEY"} for n in ("ok", "hang", "flaky", "broke", "agent", "refused", "gate", "fussy", "gpt-5-fake")}
    models["ok"]["body"] = {"provider": {"sort": "price"}, "model": "never-this"}
    models["gpt-5-resp"] = {"url": f"http://127.0.0.1:{mp}/v1/responses", "key": "env:TEST_MODEL_KEY"}
    # the file says which take a reasoning effort, whatever their names suggest
    models["thinker"] = {"url": url, "key": "env:TEST_MODEL_KEY", "reasoning": True}
    models["gpt-6-plain"] = {"url": url, "key": "env:TEST_MODEL_KEY", "reasoning": False}
    (tmp / "models.json").write_text(json.dumps({"use": {"chat": "agent", "call_backend": "agent"}, "models": models}))
    sp, qp, ep = free(), free(), free()

    def up(port: int) -> None:
        t = time.time() + 60
        while time.time() < t:
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                return
            except OSError:
                time.sleep(0.3)

    # qsp, serving its equities example, with agenticq's gateway login
    sproc = subprocess.Popen(["q", str(QSP / "di/qsp/bin/serve.q"), "-p", str(sp), "-U", str(tmp / "users.txt"),
                              "-example", "-gateway", "agq"],
                             cwd=QSP, stdout=open(tmp / "qsp.log", "w"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    up(sp)
    qproc = subprocess.Popen(["q", str(REPO / "di/agenticq/bin/serve.q"), "-port", str(qp), "-qsp", f"localhost:{sp}",
                              "-login", "agq", "-pass", "env:AGQ_PASS", "-U", str(tmp / "users.txt"), "-edge", "edge",
                              "-store", str(tmp / "store")],
                             cwd=REPO, env=dict(os.environ, AGQ_PASS="agqpw", AGENTICQ_PULSE_USER="pulse"), stdout=open(tmp / "q.log", "w"),
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    up(qp)
    env = dict(os.environ, AGENTICQ_DESK_DIR=str(tmp / "boards"), EDGE_PASS="edgepw", TEST_MODEL_KEY="test-key")
    (tmp / "docs").mkdir()
    (tmp / "docs/index.html").write_text("<!doctype html><title>the docs</title>")
    eproc = subprocess.Popen([sys.executable, "-m", "agenticq.edge", "--q", f"localhost:{qp}", "--port", str(ep),
                              "--users-file", str(tmp / "users.txt"), "--models", str(tmp / "models.json"),
                              "--model-timeout", "3", "--model-stuck", "2", "--log-level", "warning", "--model-rpm", "10000",
                              "--review", "--revision-rounds", "1", "--docs", str(tmp / "docs"),
                              "--voice", "--voice-key", "env:TEST_MODEL_KEY", "--voice-url", f"http://127.0.0.1:{mp}"],
                             cwd=REPO, env=env, stdout=open(tmp / "edge.log", "w"), stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL)
    base = f"http://localhost:{ep}"
    try:
        wait(base + "/healthz")
        yield {"base": base, "ep": ep, "qp": qp, "tmp": tmp}
    finally:
        for p in (eproc, qproc, sproc):
            p.terminate()
        prov.should_exit = True
        for p in (eproc, qproc, sproc):
            p.wait(10)
        shutil.rmtree(tmp, ignore_errors=True)


Q1 = ("quant1", "pw1")


def basic(u, p):
    return "Basic " + base64.b64encode(f"{u}:{p}".encode()).decode()


# ------------------------------------------------------------------ HTTP
def test_health_needs_no_login(stack):
    r = httpx.get(stack["base"] + "/healthz")
    assert r.status_code == 200, r.text
    h = r.json()
    assert h["ok"] and h["qsp"] == "0.4.0" and h["model"]["ok"]
    assert r.headers["x-frame-options"] == "DENY"


def test_login_required(stack):
    r = httpx.get(stack["base"] + "/info")
    # no Basic challenge: a browser would answer it with its own pop-up, in place of the sign-in page
    assert r.status_code == 401 and "www-authenticate" not in r.headers
    assert httpx.get(stack["base"] + "/info", auth=("quant1", "wrong")).status_code == 401
    assert httpx.get(stack["base"] + "/info", auth=("nobody", "x")).status_code == 401
    # a person opening the chat, not signed in, is sent to the sign-in page
    r = httpx.get(stack["base"] + "/", headers={"Accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/signin"


def test_info(stack):
    r = httpx.get(stack["base"] + "/info", auth=Q1).json()
    assert r["ok"] and r["data"]["user"] == "quant1"
    # the models file's order, and its chat model the default
    assert r["data"]["models"] == ["ok", "hang", "flaky", "broke", "agent", "refused", "gate", "fussy", "gpt-5-fake",
                                   "gpt-5-resp", "thinker", "gpt-6-plain"]
    assert r["data"]["model"] == "agent"
    assert len(r["data"]["tools"]) == 17 and r["data"]["signout"]


def test_cross_origin_and_host_refused(stack):
    b = stack["base"]
    assert httpx.get(b + "/info", auth=Q1, headers={"Origin": "https://evil.example"}).status_code == 403
    assert httpx.get(b + "/info", auth=Q1, headers={"Host": "evil.example"}).status_code == 403
    assert httpx.get(b + "/info", auth=Q1, headers={"Origin": f"http://localhost:{stack['ep']}"}).status_code == 200


def test_ui_served(stack):
    r = httpx.get(stack["base"] + "/", auth=Q1)
    assert r.status_code == 200 and "<html" in r.text.lower()
    assert "content-security-policy" in r.headers


def test_docs_served_without_signin(stack):
    b = stack["base"]
    r = httpx.get(b + "/docs/", headers={"Accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 200 and "the docs" in r.text
    assert "default-src 'self'" in r.headers["content-security-policy"]
    r = httpx.get(b + "/docs", follow_redirects=False)
    assert r.status_code == 308 and r.headers["location"] == "/docs/"
    assert httpx.get(b + "/docs/nothing.json").status_code == 404
    # the chat and the api still need a sign-in, and the docs are no way round it
    assert httpx.get(b + "/info").status_code == 401
    assert httpx.get(b + "/docs/../info").status_code in (401, 404)


def test_docs_open_only_when_served():
    from agenticq.edge.app import isopen
    assert isopen("/docs/", True) and isopen("/docs/data.json", True) and isopen("/docs", True)
    assert not isopen("/docs/", False) and not isopen("/docsx", True) and not isopen("/info", True)


def test_api_query_and_refusal(stack):
    b = stack["base"]
    s = httpx.post(b + "/api/open", auth=Q1, json={"client": "test"}).json()["data"]
    r = httpx.post(b + "/api/brief", auth=Q1, json={"session": s}).json()
    assert r["ok"] and "tables" in json.dumps(r["data"])
    r = httpx.post(b + "/api/query", auth=Q1, json={"session": s, "query": "select from secret"}).json()
    assert r["ok"] and r["data"]["status"] == "refused" and r["data"]["code"] == "tables.unknown"
    # another user's session is refused
    r = httpx.post(b + "/api/brief", auth=("llm1", "pw2"), json={"session": s}).json()
    assert not r["ok"] and "of yours" in r["error"]
    # the old form: {"call", "args"}
    r = httpx.post(b + "/api", auth=Q1, json={"call": "primer", "args": {}}).json()
    assert r["ok"] and "q" in r["data"]


def test_results_keep_every_digit(stack):
    """a float goes to the edge, and on to the model, as the value qsp signed: at q's default precision
    (7 digits) 38502812.37 would go as 38502810, a figure no receipt holds, and the check would flag it"""
    b = stack["base"]
    s = httpx.post(b + "/api/open", auth=Q1, json={"client": "test"}).json()["data"]
    q = "select n:count sym, x:38502812.37 + 0f * count sym, y:0.1 + 0f * count sym from trades where date=2026.10.07"
    r = httpx.post(b + "/api/query", auth=Q1, json={"session": s, "query": q}).json()
    assert r["ok"] and r["data"]["status"] == "ok", r
    row = r["data"]["result"][0]
    assert row["x"] == 38502812.37 and row["y"] == 0.1, row


def signin(b, user, pw):
    return httpx.post(b + "/signin", data={"user": user, "password": pw}, follow_redirects=False)


def test_signin_page_and_session(stack):
    b = stack["base"]
    page = httpx.get(b + "/signin")
    assert page.status_code == 200 and "<form" in page.text and "{{" not in page.text
    for asset in ("/style.css", "/signin.js", "/fonts/inter-var.woff2", "/di-logo.svg", "/favicon.svg"):   # what the page draws with
        assert httpx.get(b + asset).status_code == 200, asset
    bad = signin(b, "quant1", "wrong")
    assert bad.status_code == 401 and "don&#x27;t match" in bad.text and 'value="quant1"' in bad.text
    ok = signin(b, "quant1", "pw1")
    assert ok.status_code == 303 and ok.headers["location"] == "/"
    sc = ok.headers["set-cookie"].lower()
    assert "agq_session=" in sc and "httponly" in sc and "samesite=lax" in sc
    jar = {"agq_session": ok.cookies["agq_session"]}
    r = httpx.get(b + "/info", cookies=jar).json()
    assert r["ok"] and r["data"]["user"] == "quant1" and r["data"]["signout"]
    assert httpx.get(b + "/signin", cookies=jar, follow_redirects=False).headers["location"] == "/"
    # a cookie altered by hand names no one
    forged = jar["agq_session"].replace(jar["agq_session"].split(".")[0], "eyJ1IjoibGxtMSIsImUiOjk5OTk5OTk5OTl9")
    assert httpx.get(b + "/info", cookies={"agq_session": forged}).status_code == 401
    # signing out drops the cookie and goes back to the sign-in page
    out = httpx.get(b + "/signout?u=quant1", cookies=jar, follow_redirects=False)
    assert out.status_code == 303 and out.headers["location"] == "/signin?out=1"
    assert 'agq_session=""' in out.headers["set-cookie"] or "max-age=0" in out.headers["set-cookie"].lower()
    assert "Signed out." in httpx.get(b + "/signin?out=1").text


def test_signin_from_another_site_refused(stack):
    r = httpx.post(stack["base"] + "/signin", data={"user": "quant1", "password": "pw1"},
                   headers={"Origin": "https://evil.example"}, follow_redirects=False)
    assert r.status_code == 403


def test_signin_as_a_browser_does(stack):
    # a browser posts the form with the page's Origin - unless the referrer policy is no-referrer,
    # when it sends Origin: null, which the edge (rightly) refuses
    b = stack["base"]
    page = httpx.get(b + "/signin")
    assert page.headers["referrer-policy"] == "same-origin"
    r = httpx.post(b + "/signin", data={"user": "quant1", "password": "pw1"},
                   headers={"Origin": b, "Referer": b + "/signin"}, follow_redirects=False)
    assert r.status_code == 303 and "agq_session" in r.cookies
    r = httpx.post(b + "/signin", data={"user": "quant1", "password": "pw1"},
                   headers={"Origin": "null"}, follow_redirects=False)
    assert r.status_code == 403


def test_tls(stack):
    # agenticq cert's CA and certificate, served by a second edge: https and a Secure cookie
    from agenticq.cli import cmd_cert
    d = stack["tmp"] / "tls"
    cmd_cert({}, ["localhost", "127.0.0.1", "--dir", str(d)])
    assert oct((d / "server.key").stat().st_mode & 0o777) == "0o600"
    port = free()
    env = dict(os.environ, AGENTICQ_DESK_DIR=str(d / "boards"), EDGE_PASS="edgepw")
    p = subprocess.Popen([sys.executable, "-m", "agenticq.edge", "--q", f"localhost:{stack['qp']}", "--port", str(port),
                          "--users-file", str(stack["tmp"] / "users.txt"), "--tls-cert", str(d / "server.crt"),
                          "--tls-key", str(d / "server.key"), "--log-level", "warning"],
                         cwd=REPO, env=env, stdout=open(stack["tmp"] / "edge-tls.log", "w"), stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL)
    try:
        import ssl
        base, ca = f"https://localhost:{port}", ssl.create_default_context(cafile=str(d / "ca.crt"))
        t = time.time() + 30
        while True:
            try:
                assert httpx.get(base + "/healthz", verify=ca, timeout=2).json()["ok"]
                break
            except (httpx.HTTPError, AssertionError):
                if time.time() > t:
                    raise
                time.sleep(0.3)
        with pytest.raises(httpx.ConnectError):        # not trusted without the CA
            httpx.get(base + "/healthz", timeout=2)
        r = httpx.post(base + "/signin", data={"user": "quant1", "password": "pw1"}, verify=ca,
                       headers={"Origin": base}, follow_redirects=False)
        assert r.status_code == 303
        cookie = r.headers["set-cookie"].lower()
        assert "secure" in cookie and "httponly" in cookie
        assert "strict-transport-security" not in r.headers   # a self-signed certificate must stay click-through
    finally:
        p.terminate()
        p.wait(10)


def test_tls_needs_both():
    r = subprocess.run([sys.executable, "-m", "agenticq.edge", "--users-file", "x", "--tls-cert", "x.crt"],
                       capture_output=True, text=True, env=dict(os.environ, EDGE_PASS="x"))
    assert r.returncode == 2 and "go together" in r.stderr


def test_signin_throttled(stack):
    # ten wrong passwords for one name in five minutes: that name waits, from that address; others don't
    b = stack["base"]
    for _ in range(10):
        signin(b, "llm1", "wrong")
    assert signin(b, "llm1", "pw2").status_code == 429
    assert signin(b, "quant1", "pw1").status_code == 303


def test_signout_basic_auth(stack):
    # a program, or a browser with its own basic-auth login: the 401 that makes it forget the login
    b = stack["base"]
    assert httpx.get(b + "/signout?u=quant1", auth=Q1, follow_redirects=False).status_code == 401
    assert httpx.get(b + "/signout?u=quant1", auth=("llm1", "pw2"), follow_redirects=False).status_code == 303


# ------------------------------------------------------------------ websocket, the agent and the model gateway
async def ws_session(stack, msgs, cancel_after=None):
    """send msgs on one websocket; collect each request's final answer, and the events before it"""
    import websockets
    url = f"ws://localhost:{stack['ep']}/"
    async with websockets.connect(url, additional_headers={"Authorization": basic(*Q1)}) as ws:
        for m in msgs:
            await ws.send(json.dumps(m))
        if cancel_after:
            await asyncio.sleep(cancel_after[1])
            await ws.send(json.dumps({"op": "cancel", "target": cancel_after[0]}))
        out, events = {}, {}
        while len(out) < len(msgs):
            m = json.loads(await ws.recv())
            if "event" in m:
                events.setdefault(m["id"], []).append((m["event"], m["data"]))
                continue
            out[m["id"]] = (time.monotonic(), m)
        for k, v in events.items():
            out[k][1]["events"] = v
        return out


def agent(model, **kw):
    return {"op": "agent", "question": "how many trades on 2026.10.09?", "model": model, **kw}


def test_websocket_api_and_agent(stack):
    out = asyncio.run(ws_session(stack, [
        {"id": 1, "op": "api", "call": "open", "args": {"client": "browser"}},
        {"id": 2, **agent("ok")},
        {"id": 3, **agent("nope")},
    ]))
    assert out[1][1]["ok"]
    a = out[2][1]
    assert a["ok"] and a["data"]["answer"] == 'hi {"sort": "price"}'    # the model's body fields, not its model
    evs = [e for e, _ in a["events"]]
    assert evs[0] == "session" and "answer" in evs and "usage" in evs
    assert not out[3][1]["ok"] and "no model nope" in out[3][1]["error"]


def test_agent_answers_with_receipts(stack):
    r = httpx.post(stack["base"] + "/api/agent", auth=Q1, timeout=60,
                   json={"question": "how many trades on 2026.10.09?", "model": "agent", "report": False}).json()
    assert r["ok"], r
    d = r["data"]
    assert d["tools"] == ["query"] and len(d["receipts"]) == 1 and d["refused"] == 0
    assert d["answer"].startswith("There were ") and d["report"] is None
    assert d["check"]["summary"]["matched"] >= 1 and d["check"]["summary"]["unsupported"] == 0
    # the conversation is kept, question first: a follow-up reads it back
    s = d["session"]
    ms = httpx.post(stack["base"] + "/api/messages", auth=Q1, json={"session": s}).json()["data"]
    assert [m["role"] for m in ms] == ["user", "assistant", "tool", "assistant"]
    assert ms[0]["content"] == "how many trades on 2026.10.09?"
    r2 = httpx.post(stack["base"] + "/api/agent", auth=Q1, timeout=60,
                    json={"question": "and again?", "model": "agent", "report": False, "session": s}).json()
    assert r2["ok"] and r2["data"]["session"] == s
    ms = httpx.post(stack["base"] + "/api/messages", auth=Q1, json={"session": s}).json()["data"]
    assert [m["role"] for m in ms].count("user") == 2


def test_agent_report_and_events(stack):
    with httpx.stream("POST", stack["base"] + "/api/agent", auth=Q1, timeout=60, headers={"Accept": "text/event-stream"},
                      json={"question": "how many trades on 2026.10.09?", "model": "agent"}) as r:
        evs = [l[7:] for l in r.iter_lines() if l.startswith("event: ")]
    for e in ("session", "tool_call", "tool_result", "answer", "check", "done"):
        assert e in evs, evs
    assert evs[-1] == "done"
    d = httpx.post(stack["base"] + "/api/agent", auth=Q1, timeout=60,
                   json={"question": "how many trades on 2026.10.09?", "model": "agent"}).json()["data"]
    assert d["report"]["version"] == 3


def test_agent_cancel(stack):
    t0 = time.monotonic()
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("hang")}], cancel_after=(1, 0.5)))
    assert not out[1][1]["ok"] and out[1][1]["error"] == "Stopped."
    assert time.monotonic() - t0 < 2.5


def test_hung_model_fails_alone(stack):
    """a provider that never answers fails its own turn at the deadline; other requests are answered"""
    t0 = time.monotonic()
    out = asyncio.run(ws_session(stack, [
        {"id": 1, **agent("hang")},
        {"id": 2, "op": "api", "call": "primer", "args": {}},
        {"id": 3, **agent("ok")},
    ]))
    th, hung = out[1]
    assert not hung["ok"] and "model HTTP 504" in hung["error"] and "did not answer within 3 s" in hung["error"]
    assert 2.5 < th - t0 < 7
    assert out[2][0] - t0 < 2 and out[3][1]["ok"] and out[3][0] - t0 < 3      # not held up by the hung turn


def test_retry_on_503(stack):
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("flaky")}]))
    assert out[1][1]["ok"], out[1][1]


def test_health_after_stuck_model(stack):
    # two hung requests in a row (model-stuck 2): /healthz says the gateway is down; an answer revives it
    asyncio.run(ws_session(stack, [{"id": 1, **agent("hang")}, {"id": 2, **agent("hang")}]))
    r = httpx.get(stack["base"] + "/healthz")
    assert r.status_code == 503 and r.json()["model"]["failsinarow"] >= 2
    asyncio.run(ws_session(stack, [{"id": 1, **agent("ok")}]))
    assert httpx.get(stack["base"] + "/healthz").status_code == 200


def test_no_raw_model_access(stack):
    """the browser gets the agent, never the model keys: there is no op to send a model a prompt of its own"""
    out = asyncio.run(ws_session(stack, [{"id": 1, "op": "chat", "body": {"model": "ok", "messages": []}}]))
    assert not out[1][1]["ok"]


def test_usage_recorded(stack):
    r = httpx.post(stack["base"] + "/api/sessions", auth=Q1, json={}).json()
    assert r["ok"]
    # the tokens the fake provider reported reached agenticq's store
    import pykx as kx  # noqa: F401  (the edge's own client, to read spent as the edge does)
    from agenticq.edge.qconn import QPool
    qp = stack["qp"]

    async def spent():
        p = QPool("localhost", qp, "edge", "edgepw", 1)
        v = await p.json("spent", "quant1")
        await p.close()
        return v
    assert asyncio.run(spent()) >= 10


# ------------------------------------------------------------------ MCP, with the official client
async def mcp_run(stack, user, fn):
    import httpx2
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    async with httpx2.AsyncClient(auth=user, timeout=30) as hc:
        async with streamable_http_client(stack["base"] + "/mcp", http_client=hc) as streams:
            async with ClientSession(streams[0], streams[1]) as s:
                init = await s.initialize()
                return await fn(s, init)


def test_mcp_tools_and_calls(stack):
    async def fn(s, init):
        tools = await s.list_tools()
        names = {t.name for t in tools.tools}
        brief = await s.call_tool("brief", {})
        refused = await s.call_tool("query", {"query": "select from secret"})
        unknown = await s.call_tool("nosuch", {})
        return init, names, brief, refused, unknown
    init, names, brief, refused, unknown = asyncio.run(mcp_run(stack, Q1, fn))
    assert "qsp" in (init.instructions or "")
    assert {"brief", "query", "check", "plan", "dryrun"} <= names and len(names) == 17    # MCP clients may dry-run
    assert not brief.is_error and "tables" in brief.content[0].text
    assert refused.is_error and "tables.unknown" in refused.content[0].text
    assert unknown.is_error


def test_mcp_needs_login(stack):
    r = httpx.post(stack["base"] + "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r.status_code == 401


# ------------------------------------------------------------------ the IPC entry point itself
def test_edge_op_refused_to_other_logins(stack):
    """only an edges login may name the user: a policy user cannot speak for another"""
    from agenticq.edge.qconn import QPool, QRefused
    qp = stack["qp"]

    async def go():
        p = QPool("localhost", qp, "quant1", "pw1", 1)
        try:
            await p.json("info", "llm1")
        finally:
            await p.close()
    with pytest.raises(QRefused, match="not an edge login"):
        asyncio.run(go())


def test_edge_payload_must_be_a_string(stack):
    """a payload sent as a symbol would be interned for good: refused"""
    import pykx as kx
    qp = stack["qp"]

    async def go():
        c = await kx.AsyncQConnection("localhost", qp, username="edge", password="edgepw", no_ctx=True)
        try:
            await c(kx.SymbolAtom(".agenticq.edge"), kx.SymbolAtom("info"), kx.SymbolAtom("quant1"), kx.SymbolAtom("{}"))
        finally:
            await c.close()
    with pytest.raises(kx.exceptions.QError, match="JSON string"):
        asyncio.run(go())


def test_no_credit_is_not_retried(stack):
    """a 429 that says the account has no credits fails at once: no retry can change it"""
    calls["broke"] = 0
    t0 = time.monotonic()
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("broke")}]))
    r = out[1][1]
    assert not r["ok"] and "429" in r["error"] and "no credits" in r["error"]
    assert calls["broke"] == 1 and time.monotonic() - t0 < 2


def test_pool_redials_after_agenticq_restarts(tmp_path):
    """a pooled connection agenticq closed (a restart) is dropped and the request sent on a new one"""
    from agenticq.edge.qconn import QPool
    port = free()
    (tmp_path / "echo.q").write_text('.z.pg:{[x] "pong ",string x 1};\n')

    def start():
        p = subprocess.Popen(["q", str(tmp_path / "echo.q"), "-p", str(port)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t = time.time() + 10
        while time.time() < t:
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                return p
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("q did not start")

    async def go():
        pool = QPool("localhost", port, "edge", "x", 2)
        first = await pool.send("health", "u")
        restart()
        second = await pool.send("health", "u")
        await pool.close()
        return first, second

    procs = [start()]

    def restart():
        procs[0].terminate()
        procs[0].wait(5)
        procs[0] = start()
    try:
        first, second = asyncio.run(go())
    finally:
        procs[0].terminate()
    assert first == second == b"pong health"


def test_waiting_on_agenticq_uses_no_cpu(tmp_path):
    """a request agenticq answers late waits in the event loop: PyKX's own client spun a core"""
    from agenticq.edge.qconn import QPool
    port = free()
    (tmp_path / "late.q").write_text(
        "pend:();\n.z.pg:{[x] w:.z.w; -30!(::); pend,:enlist (w;.z.p+0D00:00:02)};\n"
        ".z.ts:{d:pend where .z.p>pend[;1]; pend::pend where not .z.p>pend[;1]; {-30!(x 0;0b;\"late\")} each d};\n\\t 20\n")
    p = subprocess.Popen(["q", str(tmp_path / "late.q"), "-p", str(port)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        t = time.time() + 10
        while time.time() < t:
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                break
            except OSError:
                time.sleep(0.1)

        async def go():
            pool = QPool("localhost", port, "edge", "x", 4)
            c0, t0 = time.process_time(), time.monotonic()
            rs = await asyncio.gather(*[pool.send("health", "u") for _ in range(3)])
            used, took = time.process_time() - c0, time.monotonic() - t0
            await pool.close()
            return rs, used, took
        rs, used, took = asyncio.run(go())
    finally:
        p.terminate()
    assert rs == [b"late"] * 3
    assert 1.8 < took < 4 and used < 0.5, (took, used)


# ------------------------------------------------------------------ the eval, against the agent
def test_eval_records_what_the_scorers_read(stack, tmp_path):
    """agenticq eval asks the server's agent, as an edge taking the user from a header, and writes the
    records qsp-mod's scorers read"""
    from agenticq.eval import main as eval_main
    ep = free()
    env = dict(os.environ, AGENTICQ_DESK_DIR=str(tmp_path / "boards"), EDGE_PASS="edgepw", TEST_MODEL_KEY="test-key")
    proc = subprocess.Popen([sys.executable, "-m", "agenticq.edge", "--q", f"localhost:{stack['qp']}", "--port", str(ep),
                             "--auth-header", "X-Eval-User", "--models", str(stack["tmp"] / "models.json"),
                             "--log-level", "warning"], cwd=REPO, env=env, stdout=open(tmp_path / "edge.log", "w"),
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    try:
        wait(f"http://localhost:{ep}/healthz")
        qs = [{"id": "q1", "persona": "quant1", "question": "how many trades on 2026.10.09?"}]
        cv = [{"id": "c1", "persona": "quant1", "turns": [{"turn": 1, "question": "how many trades on 2026.10.09?"},
                                                         {"turn": 2, "question": "and again?"}]}]
        (tmp_path / "q.json").write_text(json.dumps(qs))
        (tmp_path / "c.json").write_text(json.dumps(cv))
        for mode, f in (("single", "q.json"), ("convo", "c.json")):
            with pytest.raises(SystemExit):
                eval_main(["--url", f"http://localhost:{ep}", "--mode", mode, "--input", str(tmp_path / f),
                           "--outdir", str(tmp_path / mode), "--model", "agent"])
        r = json.loads((tmp_path / "single" / "q1.json").read_text())
        assert r["exit"] == 0 and r["answer"].startswith("There were ") and r["receipts"] == 1
        assert r["tools"] == ["query"] and r["check"]["matched"] >= 1 and r["turns"] == 2
        assert r["gate"]["dryruns"] == 1 and r["review"] == "pass"
        c = json.loads((tmp_path / "convo" / "c1.json").read_text())
        assert [t["turn"] for t in c["turns"]] == [1, 2] and all(t["reply"] for t in c["turns"])
    finally:
        proc.terminate()
        proc.wait(10)


def test_client_calls_are_cut_to_their_arguments(stack):
    """a client cannot keep the conversation for the agent, call what is not a call, or send keys a call does not take"""
    b = stack["base"]
    assert "not a call a client makes" in httpx.post(b + "/api/savemessages", auth=Q1, json={"messages": []}).json()["error"]
    assert "unknown call" in httpx.post(b + "/api/nosuch", auth=Q1, json={}).json()["error"]
    s = httpx.post(b + "/api/open", auth=Q1, json={"client": "t", "zz_never_a_key": 1}).json()["data"]
    r = httpx.post(b + "/api/query", auth=Q1, json={"session": s, "query": "select n:count sym from trades where date=2026.10.09",
                                                     "zz_other_never": 2}).json()
    assert r["ok"] and r["data"]["status"] == "ok"


def test_metrics(stack):
    httpx.post(stack["base"] + "/api/sessions", auth=Q1, json={})
    m = httpx.get(stack["base"] + "/metrics").text
    assert 'agenticq_calls_total{call="sessions",ok="true"}' in m
    assert "agenticq_model_requests_total" in m and "agenticq_agent_turns_total" in m


def test_agent_refusal_is_an_answer(stack):
    """a refused query reaches the page as the refusal it is - its status, reason, code and fixes - not as a failed call"""
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("refused", report=False)}]))
    r = out[1][1]
    assert r["ok"] and r["data"]["refused"] == 1
    res = [d for e, d in r["events"] if e == "tool_result" and d["name"] == "query"][0]
    assert res["ok"] and res["refused"] and isinstance(res["data"], dict)
    assert res["data"]["status"] == "refused" and res["data"]["kind"] == "permission" and res["data"]["reason"]


# ------------------------------------------------------------------ the gate, the review, the page
def ask(stack, model, question="how many trades on 2026.10.09?", **kw):
    return httpx.post(stack["base"] + "/api/agent", auth=Q1, timeout=120,
                      json={"question": question, "model": model, **kw}).json()


def test_every_query_is_dry_run_first(stack):
    r = ask(stack, "gate", report=False)
    assert r["ok"], r
    d = r["data"]
    g = d["gate"]
    # a stray where: refused at the dry run, qsp's fix dry-run and run - no model call for it
    assert g["autofixes"] == 1 and g["refused"] == 2
    first = json.loads(d["calls"][0]["result"])
    assert first["status"] == "ok" and first["applied"][0]["code"] == "nesting.stray"
    # a column that isn't there: refused at the dry run, and nothing ran - the model is told so
    second = json.loads(d["calls"][1]["result"])
    assert second["status"] == "refused" and second["code"] == "columns.unknown" and "nothing ran" in second["checked"]
    assert [s["code"] for s in second["steps"]] == ["columns.unknown"]
    # two queries asked, one run: the refused one never reached qsp's evaluator
    assert g["runs"] == 1 and len(d["receipts"]) == 1
    # the query behind the answer is the one that ran - qsp's fix applied - not the one the model sent
    assert d["query"] == first["applied"][0]["to"] and d["query"] != d["queries"][0]
    assert d["turns"] == 3 + d["roles"].get("critic", 0)       # the agent's three calls, and the review


def test_review_sends_an_answer_back_once(stack):
    REVIEWS.clear()
    r = ask(stack, "fussy", report=False)
    assert r["ok"], r
    d = r["data"]
    # revise, then the agent answers again in the same conversation, then a final review that may only pass or flag
    assert d["roles"]["critic"] == 2 and d["review"]["verdict"] == "pass"
    assert "This is the final review" not in REVIEWS[0] and "This is the final review" in REVIEWS[1]
    assert d["roles"]["agent"] >= 4 and "Reviewer's note" not in d["answer"]
    # what the reviewer is given: the query as qsp ran it, and the number check
    assert "select n:count sym from trades where date=2026.10.09" in REVIEWS[0] and '"numbers"' in REVIEWS[0]


def test_page_and_its_fallback(stack):
    d = ask(stack, "agent")["data"]
    rep = d["report"]
    assert rep["version"] == 3 and rep["headline"] == "Trades on 2026.10.09" and not d["report_fallback"]
    # the analyst's first block, word for word, set as the lead; then the figure, numbered
    assert rep["body"][0]["as"] == "lead" and d["answer"].startswith(rep["body"][0]["md"])
    fig = rep["body"][1]["figure"]
    assert fig["n"] == 1 and fig["place"] == "column" and fig["receiptId"] in d["receipts"]
    # a page that can't be drawn: repaired once, then the plain page from the answer and the results
    d = ask(stack, "fussy")["data"]
    assert d["report_fallback"] and d["roles"]["presenter"] == 2 and d["report"]["version"] == 3
    assert "answer" in d["report"]["body"][0]      # the answer's words, first


def test_stage_events(stack):
    with httpx.stream("POST", stack["base"] + "/api/agent", auth=Q1, timeout=120, headers={"Accept": "text/event-stream"},
                      json={"question": "how many trades on 2026.10.09?", "model": "agent"}) as r:
        evs, ev = [], None
        for l in r.iter_lines():
            if l.startswith("event: "):
                ev = l[7:]
            elif l.startswith("data: ") and ev:
                evs.append((ev, json.loads(l[6:])))
    stages = [(d["stage"], d["status"]) for e, d in evs if e == "stage"]
    assert stages == [("work", "running"), ("work", "done"), ("review", "running"), ("review", "done"),
                      ("report", "running"), ("report", "done")], stages
    calls = [d["name"] for e, d in evs if e == "tool_call"]
    assert calls.index("dryrun") < calls.index("query") or calls[:2] == ["query", "dryrun"]
    assert [e for e, _ in evs][-1] == "done"


def test_templates_are_strict():
    from agenticq.agent import templates as T
    assert T.render("max {{limits.maxrows}} rows for {{user}}", {"limits": {"maxrows": 5}, "user": "a"}) == "max 5 rows for a"
    with pytest.raises(T.TemplateError):
        T.render("{{limits.nosuch}}", {"limits": {}})
    # every role's template names only what the agent gives it
    from agenticq.agent import review as RV
    base = RV.ctx("u", "q?", "")
    extra = {"results", "refused", "answer", "check", "round_rules", "charts"}
    for role in RV.ROLES:
        for f in T.fields(T.load(role)):
            assert f.split(".")[0] in base or f in extra, (role, f)


def test_report_v2_validation():
    from agenticq.agent import report_schema as RS
    res = {"r1": {"columns": ["sym", "n"], "types": "sj", "result": [{"sym": "A", "n": 1}, {"sym": "B", "n": 2}]}}
    claims = {"c1": {"text": "2 trades"}}
    ok = {"title": "t", "sections": [{"rows": [{"blocks": [{"type": "lead", "span": 12, "text": "B had [[c1]]."}]},
                                               {"blocks": [{"type": "text", "span": 4, "md": "x"},
                                                           {"type": "chart", "span": 8, "kind": "hbar", "receiptId": "r1", "x": "sym", "y": "n", "title": "B leads"}]}]}]}
    assert RS.validate(ok, res, claims) == []
    bad = {"sections": [{"rows": [{"blocks": [
        {"type": "chart", "span": 8, "kind": "pie", "receiptId": "r1", "x": "sym", "y": ["n"]},
        {"type": "chart", "span": 8, "kind": "bar", "receiptId": "zz", "x": "sym", "y": ["n"]},
        {"type": "chart", "span": 4, "kind": "bar", "receiptId": "r1", "x": "sym", "y": ["sym"]},
        {"type": "lead", "text": "it was 1,234.5 and [[c9]]"},
        {"type": "table", "receiptId": "r1"}]}]}]}
    e = " | ".join(RS.validate(bad, res, claims))
    for want in ("kind 'pie'", "receiptId 'zz'", "not numeric", "[[c9]] is not a claim", "1,234.5", "add up to",
                 "every table needs a title"):
        assert want in e, (want, e)
    page = RS.normalise(ok)
    assert page["version"] == 2 and page["sections"][0]["rows"][1]["blocks"][1]["y"] == ["n"]
    assert "B had 2 trades." in RS.text_of(page, claims)


def test_agent_is_given_both_primers_and_a_reasoning_effort(stack):
    # the system prompt carries agenticq's method and qsp's primer on writing q it accepts
    assert ask(stack, "agent", report=False)["ok"]
    system = BODIES["agent"]["messages"][0]["content"]
    assert "# Answering through agenticq" in system and "# q under qsp: a working primer" in system
    assert "reasoning_effort" not in BODIES["agent"]          # not a reasoning model
    # a reasoning model thinks at the server's default effort, or the one the chat picks; off is none
    assert ask(stack, "gpt-5-fake", report=False)["ok"]
    assert BODIES["gpt-5-fake"]["reasoning_effort"] == "low"
    ask(stack, "gpt-5-fake", report=False, reasoning="off")
    assert BODIES["gpt-5-fake"]["reasoning_effort"] == "none"
    ask(stack, "gpt-5-fake", report=False, reasoning="high")
    assert BODIES["gpt-5-fake"]["reasoning_effort"] == "high"
    # the models file's "reasoning" decides over the name
    assert ask(stack, "thinker", report=False)["ok"] and BODIES["thinker"]["reasoning_effort"] == "low"
    assert ask(stack, "gpt-6-plain", report=False)["ok"] and "reasoning_effort" not in BODIES["gpt-6-plain"]


def test_responses_api(stack):
    # an endpoint ending /responses is OpenAI's Responses API: the agent's request translated, the reply back
    RESPONSES.clear()
    d = ask(stack, "gpt-5-resp", report=False)["data"]
    assert d["answer"].startswith("There were ") and len(d["receipts"]) == 1
    first, second = RESPONSES[0], RESPONSES[1]
    assert "# Answering through agenticq" in first["instructions"] and first["input"][-1] == {"role": "user", "content": "how many trades on 2026.10.09?"}
    assert first["reasoning"] == {"effort": "low"} and first["store"] is False and "reasoning.encrypted_content" in first["include"]
    assert {t["name"] for t in first["tools"]} >= {"query", "terms", "plan"} and "messages" not in first
    # the reasoning goes back with the call it led to, and the call's result after it
    kinds = [i.get("type") or i.get("role") for i in second["input"]]
    assert kinds[-3:] == ["reasoning", "function_call", "function_call_output"]
    assert second["input"][-3]["encrypted_content"] == "opaque" and second["input"][-1]["call_id"] == "call_1"
    # usage in chat-completions' names, reasoning tokens counted
    assert d["usage"]["reasoning_tokens"] >= 6 and d["usage"]["cached_tokens"] >= 4      # the agent's two calls, and the review's


def test_responses_translation():
    from agenticq.edge.models import from_responses, to_responses
    b = to_responses({"model": "m", "reasoning_effort": "high", "provider": {"x": 1},
                      "messages": [{"role": "system", "content": "S"}, {"role": "user", "content": "Q"},
                                   {"role": "assistant", "content": "thinking aloud", "tool_calls": [
                                       {"id": "c1", "type": "function", "function": {"name": "query", "arguments": "{}"}}]},
                                   {"role": "tool", "tool_call_id": "c1", "content": "R"}]})
    assert b["instructions"] == "S" and b["reasoning"] == {"effort": "high"} and b["provider"] == {"x": 1}
    assert [i.get("type") or i["role"] for i in b["input"]] == ["user", "assistant", "function_call", "function_call_output"]
    out = json.loads(from_responses(json.dumps({"output": [{"type": "message", "content": [{"type": "output_text", "text": "A"}]}],
                                                "usage": {"input_tokens": 5, "output_tokens": 2}})))
    assert out["choices"][0]["message"]["content"] == "A" and out["usage"]["prompt_tokens"] == 5


def test_the_query_behind_the_answer():
    # the query whose result the answer's figures trace to - not a look-up made after it
    from agenticq.agent.loop import Turn
    t = Turn.__new__(Turn)
    t.ran, t.ran_by = ["q1", "q2", "q3"], {"r1": "q1", "r2": "q2", "r3": "q3"}
    chk = {"numbers": [{"verdict": "matched", "receipt": "r2"}, {"verdict": "derived", "receipt": "r2"},
                       {"verdict": "matched", "receipt": "r3"}, {"verdict": "unsupported", "receipt": None}]}
    assert t.behind(chk) == "q2"
    assert t.behind({"numbers": [{"verdict": "matched", "receipt": "r1"}, {"verdict": "matched", "receipt": "r3"}]}) == "q3"
    assert t.behind(None) == "q3" and t.behind({"error": "x"}) == "q3"


def test_the_record_keeps_the_facts_of_a_long_result():
    # a long rewritten query and receipt must not push the row count out of the record
    from agenticq.agent.loop import summary
    data = {"status": "ok", "rewritten": "select " + "x" * 6000, "receipt": {"id": "r1", "sig": "s" * 3000},
            "columns": ["a"], "rows": 52, "result": [{"a": i} for i in range(100)]}
    s = summary(data)
    assert len(s) <= 4000 and '"rows":52' in s and '"receipt":{"id":"r1"}' in s


# ------------------------------------------------------------------ voice


def test_voice_offered(stack):
    d = httpx.get(stack["base"] + "/info", auth=Q1).json()["data"]
    assert d["voice"]["voice"] == "marin" and "cedar" in d["voice"]["voices"] and d["voice"]["call"]
    assert set(d["voice"]["notes"]) == set(d["voice"]["voices"])
    assert d["voice"]["genders"]["marin"] == "female" and set(d["voice"]["genders"]) == set(d["voice"]["voices"])


def test_a_voice_heard_before_it_is_picked(stack):
    r = httpx.get(stack["base"] + "/api/voice/sample", params={"voice": "cedar"}, auth=Q1).json()
    a = httpx.get(stack["base"] + r["data"]["audio"], auth=Q1)
    assert a.status_code == 200 and b"Cedar" in a.content
    assert [b for b in SPEECH["tts"] if "Cedar" in b["input"]][-1]["voice"] == "cedar"
    assert httpx.get(stack["base"] + "/api/voice/sample", params={"voice": "robot"}, auth=Q1).status_code == 404


def test_a_call_is_a_live_voice_in_front_of_a_backend_with_the_tools(stack):
    offer = "v=0\r\no=- 1 2 IN IP4 127.0.0.1\r\n"
    r = httpx.post(stack["base"] + "/api/voice/call", auth=Q1, json={"sdp": offer, "voice": "cedar"})
    assert r.status_code == 200 and r.json()["data"] == {"sdp": "v=0\r\no=answer\r\n", "id": "live_123"}
    sent = SPEECH["calls"][-1]
    assert sent["sdp"] == offer and sent["transport"] == "webrtc"
    ss = sent["session"]
    # the voice: GPT-Live, from the shipped models file; the backend: the file's call_backend
    assert ss["model"] == "gpt-live-1.1" and ss["audio"] == {"output": {"voice": "cedar"}}
    assert not {"type", "tools", "turn_detection", "reasoning"} & set(ss)
    back = ss["delegation"]["responses"]
    assert ss["delegation"]["type"] == "responses" and back["model"] == "agent"
    assert back["parallel_tool_calls"] is False and back["reasoning"] == {"effort": "low"}
    # it greets them: its opening is a developer message, not something they said
    assert ss["input"][0]["role"] == "developer" and "Greet quant1" in ss["input"][0]["content"][0]["text"]
    names = [t["name"] for t in back["tools"]]
    assert names == ["inspect_workspace", "remember_context", "add_indicator", "remove_indicator", "add_pane", "annotate_chart",
                     "edit_layout", "spotlight", "compare_instrument", "inspect_visual", "ask_data", "stop_asking", "show_view",
                     "compose_board", "write_text", "investigate", "change_view", "view_action", "present", "tour", "live_view",
                     "workspace_files", "screen", "desk", "end_call"]
    assert all(t["type"] == "function" for t in back["tools"])
    tool = {t["name"]: t["parameters"] for t in back["tools"]}
    assert tool["edit_layout"]["properties"]["columns"]["maximum"] == 4
    assert "text" in tool["compose_board"]["properties"]["items"]["items"]["properties"]["kind"]["enum"]
    assert tool["write_text"]["required"] == ["text"]
    assert "wide" in tool["edit_layout"]["properties"]["size"]["enum"]
    assert "right" in tool["edit_layout"]["properties"]["dock"]["enum"]
    # a briefing: asked for as one question, then walked view by view, each with its point
    assert tool["ask_data"]["properties"]["briefing"]["type"] == "boolean"
    step = tool["present"]["properties"]["steps"]["items"]
    assert step["required"] == ["result", "kind", "point"] and "kind" in step["properties"]
    assert tool["present"]["properties"]["steps"]["maxItems"] == 4
    assert set(tool["tour"]["properties"]["action"]["enum"]) == {"resume", "next", "back", "goto", "pause", "stop"}
    # a live view: what to watch for is a level or a move, worked out by the page - not by the voice
    assert {"column", "key", "above", "below", "move_pct", "and_column", "and_above", "and_below", "z_score"} == set(tool["live_view"]["properties"]["watch"]["properties"])
    kinds = tool["show_view"]["properties"]["kind"]["enum"]
    assert {"line", "bar", "hbar", "donut", "table", "kpis"} <= set(kinds)
    assert tool["show_view"]["properties"]["place"]["enum"] == ["add", "replace"] and "place" in tool["show_view"]["required"]
    # the voice's prompt: how it talks and when it delegates - in GPT-Live's own sections
    live = ss["instructions"]
    for section in ("Backchannel policy:", "Interruption policy:", "Delegation policy:", "Backend tools:",
                    "Delegate to the backend when:", "Do not delegate when:"):
        assert section in live
    assert "[idle]" in live and "[present]" in live and "Skip scripted confirmations" in live
    # the backend's: the procedures, with the tools
    assert "# Briefings" in back["instructions"] and "# Live views" in back["instructions"] and "add_indicator" in back["instructions"]
    # both know who it's talking to and what they can see - from their own brief
    for text in (live, back["instructions"]):
        assert "on a call with quant1" in text and "trades" in text
    # the reasoning effort the page asks for; a voice switch carries on from what was said
    r = httpx.post(stack["base"] + "/api/voice/call", auth=Q1, json={"sdp": offer, "effort": "medium", "resume": "They: hello"})
    assert r.status_code == 200
    ss = SPEECH["calls"][-1]["session"]
    assert ss["delegation"]["responses"]["reasoning"]["effort"] == "medium"
    assert ss["input"][0]["content"][0]["text"].startswith("[voice changed]") and "They: hello" in ss["input"][0]["content"][0]["text"]
    assert ss["audio"]["output"]["voice"] == "marin"
    r = httpx.post(stack["base"] + "/api/voice/call", auth=Q1, json={"sdp": offer, "effort": "extreme"})
    assert SPEECH["calls"][-1]["session"]["delegation"]["responses"]["reasoning"]["effort"] == "low"
    assert httpx.post(stack["base"] + "/api/voice/visual", auth=Q1, json={"consent": True}).status_code == 403
    # not signed in, or not an offer: no call
    assert httpx.post(stack["base"] + "/api/voice/call", json={"sdp": offer}).status_code == 401
    assert httpx.post(stack["base"] + "/api/voice/call", auth=Q1, json={"sdp": "hello"}).status_code == 400
    assert httpx.post(stack["base"] + "/api/voice/call", auth=Q1, content="v=0 not json").status_code == 400


def test_an_answer_read_out(stack):
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("agent", voice="answer", report=False)}]))
    r = out[1][1]
    said = [d for e, d in r["events"] if e == "speak"]
    assert [d["kind"] for d in said] == ["answer"] and said[0]["say"].startswith("There were ")
    assert re.fullmatch(r"/api/voice/tts/[0-9a-f]{32}\.mp3", said[0]["audio"])
    assert "will be spoken" in BODIES["agent"]["messages"][0]["content"]
    # the audio, behind the sign-in: the line's own words, from the provider
    assert httpx.get(stack["base"] + said[0]["audio"]).status_code == 401
    a = httpx.get(stack["base"] + said[0]["audio"], auth=Q1)
    assert a.status_code == 200 and a.headers["content-type"] == "audio/mpeg" and a.content == b"MP3:" + said[0]["say"].encode()
    sent = [b for b in SPEECH["tts"] if b["input"] == said[0]["say"]][-1]
    assert sent["voice"] == "marin" and sent["model"] == "gpt-4o-mini-tts" and sent.get("speed", 1.0) == 1.0


def test_no_voice_asked_none_said(stack):
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("agent", report=False)}]))
    assert not [e for e, _ in out[1][1]["events"] if e == "speak"]
    sys_prompt = BODIES["agent"]["messages"][0]["content"]
    assert "will be spoken" not in sys_prompt and "This question was spoken" not in sys_prompt


def test_a_spoken_question_is_read_for_mishearings(stack):
    """no word list, no corrector: the agent is told the question was heard, and reads it by the data"""
    out = asyncio.run(ws_session(stack, [{"id": 1, **agent("agent", heard=True, report=False)}]))
    assert out[1][1]["ok"]
    assert "This question was spoken" in BODIES["agent"]["messages"][0]["content"]


def test_transcribed_with_the_conversation(stack):
    r = httpx.post(stack["base"] + "/api/agent", auth=Q1, timeout=60,
                   json={"question": "how many trades on 2026.10.09?", "model": "agent", "report": False}).json()
    s = r["data"]["session"]
    t = httpx.post(stack["base"] + "/api/voice/transcribe", params={"session": s}, auth=Q1, content=b"x" * 4000,
                   headers={"Content-Type": "audio/wav"}).json()
    assert t["ok"] and t["data"] == {"text": "how many trades did the audience make on that day"}
    sent = SPEECH["stt"][-1]
    assert sent["model"] == "gpt-transcribe" and sent["bytes"] == 4000
    assert sent["prompt"] == "Earlier in this conversation: how many trades on 2026.10.09?"


def test_transcribe_refuses_what_it_cannot_hear(stack):
    assert httpx.post(stack["base"] + "/api/voice/transcribe", content=b"x" * 4000,
                      headers={"Content-Type": "audio/webm"}).status_code == 401
    r = httpx.post(stack["base"] + "/api/voice/transcribe", auth=Q1, content=b"x" * 4000, headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    r = httpx.post(stack["base"] + "/api/voice/transcribe", auth=Q1, content=b"x", headers={"Content-Type": "audio/webm"}).json()
    assert r["ok"] and r["data"]["text"] == ""
    assert httpx.get(stack["base"] + "/api/voice/tts/" + "0" * 32 + ".mp3", auth=Q1).status_code == 404


def test_the_page_may_check_what_the_voice_said(stack):
    """the call's conductor checks the figures the voice said against the turn's receipts"""
    r = httpx.post(stack["base"] + "/api/agent", auth=Q1, timeout=60,
                   json={"question": "how many trades on 2026.10.09?", "model": "agent", "report": False}).json()["data"]
    n = r["answer"].split()[2]
    s = r["session"]
    good = httpx.post(stack["base"] + "/api/check", auth=Q1, json={"answer": f"There were {n} trades.", "receipts": r["receipts"], "session": s}).json()
    assert good["ok"] and [x["verdict"] for x in good["data"]["numbers"]] == ["matched"], good
    bad = httpx.post(stack["base"] + "/api/check", auth=Q1, json={"answer": "There were 987654 trades.", "receipts": r["receipts"], "session": s}).json()
    assert bad["data"]["numbers"][0]["verdict"] not in ("matched", "derived")


def test_voice_needs_its_key():
    from agenticq.edge import config
    errs = []
    config.check(config.Config(voice=True, voice_key="env:NO_SUCH_KEY_HERE", q_pass="x", user="u"), errs.append)
    assert any("--voice needs a key" in e for e in errs)
    errs.clear()
    config.check(config.Config(voice=True, voice_key="k", voice_voice="robot", q_pass="x", user="u"), errs.append)
    assert any("the voices are" in e for e in errs)


def test_voice_auto_is_on_with_its_key(monkeypatch):
    """the examples' [voice] enabled = "auto": the chat talks when OPENAI_API_KEY is set, and runs without it"""
    from agenticq.cli import edge_args, voice_on
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    assert voice_on({"enabled": "auto"}) and "--voice" in edge_args({"voice": {"enabled": "auto"}})
    monkeypatch.delenv("OPENAI_API_KEY")
    assert not voice_on({"enabled": "auto"}) and "--voice" not in edge_args({"voice": {"enabled": "auto"}})
    assert voice_on({"enabled": True}) and not voice_on({"enabled": False}) and not voice_on({})


def test_the_examples_are_laid_out_alike():
    """every data example: the same sections in the same order, its logins, store and workspaces under
    ~/.agenticq/examples/NAME, one logins file for qsp and sign-in, the port pattern, and its layout"""
    import tomllib
    from pathlib import Path
    ex = Path(__file__).resolve().parent.parent / "examples"
    names = ["equities", "windfleet", "ticker", "gridops", "largeequities"]
    for i, n in enumerate(names):
        assert (ex / n / "README.md").is_file()
        text = (ex / n / "agenticq.toml").read_text()
        c = tomllib.loads(text)
        assert list(c) == ["qsp", "core", "edge", "auth", "agent", "voice", "models"], n
        home = f"~/.agenticq/examples/{n}/"
        assert c["core"]["users"] == c["auth"]["users_file"] == home + "users.txt", n
        assert c["core"]["store"] == home + "store" and c["core"]["workspace"] == home + "workspaces", n
        assert (c["edge"]["port"], c["core"]["port"]) == (8080 + i, 8090 + i), n
        assert c["voice"] == {"enabled": "auto"} and "file" not in c["models"], n
        assert f"examples/run.sh {n}" in text and f"examples/run.sh {n}" in (ex / n / "README.md").read_text(), n
    run = (ex / "run.sh").read_text()
    assert all(f"  {n})" in run for n in names)
    # each shows a way to put qsp and agenticq together: its README says how, and run.sh prints it
    for n in names:
        assert "## How it's put together" in (ex / n / "README.md").read_text(), n
        case = run.split(f"\n  {n})", 1)[1].split(";;", 1)[0]
        assert "LAYOUT=" in case, n


def test_voice_candle_source_and_desk(stack):
    from agenticq.agent.report_schema import CHARTS
    from agenticq.voice.call import VIEW
    for chart in CHARTS.values():
        assert set(chart["fields"]).issubset(VIEW)
    with httpx.Client(base_url=stack["base"], auth=Q1) as c:
        s = c.post("/api/open", json={"client": "test"}).json()["data"]
        q = ("select open:first price,high:max price,low:min price,close:last price,volume:sum size,vwap:size wavg price "
             "by bucket:5 xbar time.minute from trades where date=2026.10.09,sym=`AAPL")
        d = c.post("/api/query", json={"session": s, "query": q}).json()["data"]
        assert d["status"] == "ok" and d["rows"] >= 2, str(d)[:500]
        assert set(d["columns"]) == {"bucket", "open", "high", "low", "close", "volume", "vwap"}
        receipt = c.post("/api/receipt", json={"session": s, "id": d["receipt"]["id"]}).json()
        assert receipt["data"]["receipt"]["query"] == q
        assert c.post("/api/desk", json={"action": "inbox"}).json() == {"jobs": []}

def test_server_monitors(stack):
    query = "select n:count sym from trades where date=2026.10.09"
    with httpx.Client(base_url=stack["base"], auth=Q1) as c:
        def cmd(action, **kw):
            r = c.post("/api/monitor", json=dict(action=action, **kw))
            assert r.status_code == 200, r.text
            return r.json()
        try:
            ids = [cmd("start", query=query, column="n", above=0, every=1)["id"] for _ in range(12)]
            assert c.post("/api/monitor", json=dict(action="start", query=query, column="n")).status_code == 400
            assert len(cmd("list")["monitors"]) == 12
            time.sleep(2.4)
            data = cmd("list")
            assert len(data["events"]) == 12, str(data)[:800]
            assert cmd("pause", id=ids[0])["monitors"][0]["paused"]
            cmd("modify", id=ids[0], every=3600, cooldown=0)
            assert not cmd("resume", id=ids[0])["monitors"][0]["paused"]
            assert c.post("/api/monitor", auth=("llm1", "pw2"), json=dict(action="cancel", id=ids[0])).status_code == 400
        finally:
            assert not cmd("cancel", id="all")["monitors"]


def test_monitor_push(stack):
    import websockets

    async def run():
        url = stack["base"].replace("http:", "ws:") + "/"
        async with httpx.AsyncClient(base_url=stack["base"], auth=Q1) as c:
            async with websockets.connect(url, additional_headers={"Authorization": basic(*Q1)}) as ws:
                await ws.send(json.dumps({"op": "monitors"}))
                assert "monitors" in json.loads(await asyncio.wait_for(ws.recv(), 5))["data"]
                query = "select n:count sym from trades where date=2026.10.09"
                r = await c.post("/api/monitor", json=dict(action="start", query=query, column="n", above=0, every=1))
                mid = r.json()["id"]
                for _ in range(4):
                    frame = json.loads(await asyncio.wait_for(ws.recv(), 5))["data"]
                    if "monitor" in frame:
                        assert frame["monitor"]["id"] == mid
                        assert frame["data"]["receipt"]["id"] == frame["event"]["receipt"]
                        break
                else:
                    pytest.fail("missing push")
            r = await c.post("/api/monitor", json=dict(action="list"))
            assert r.json()["monitors"][0]["id"] == mid
            await c.post("/api/monitor", json=dict(action="cancel", id=mid))
    asyncio.run(run())


def test_ticker_pulse(stack, tmp_path):
    port = free()
    tp = tmp_path / "tick.q"
    tp.write_text('.u.sub:{[t;s] subscriber::.z.w;};\n'
                  '.z.ts:{if[`subscriber in key `.;neg[subscriber] (`upd;`trades;1)]};\nsystem"t 250";\n')
    procs = []
    with httpx.Client(base_url=stack["base"], auth=Q1) as c:
        def snapshot():
            return c.post("/api/monitor", json={"action": "list"}).json()["monitors"][0]
        try:
            r = c.post("/api/monitor", json=dict(action="start", query="select n:count sym from trades where date=2026.10.09",
                                                 column="n", above=0, stream=True, every=1))
            mid = r.json()["id"]
            time.sleep(1.5)
            first = snapshot()["at"]
            time.sleep(1.3)
            assert first and first == snapshot()["at"]
            procs.append(subprocess.Popen(["q", str(tp), "-p", str(port), "-q"], stdin=subprocess.DEVNULL))
            env = dict(os.environ, AGENTICQ_TICKER=f"localhost:{port}", AGENTICQ_CORE=f"localhost:{stack['qp']}",
                       AGENTICQ_PULSE_USER="pulse", AGENTICQ_PULSE_SECRET="pulsepw")
            procs.append(subprocess.Popen(["q", str(REPO/"di/agenticq/bin/pulse.q"), "-q"], env=env, stdin=subprocess.DEVNULL))
            for _ in range(16):
                time.sleep(.3)
                if snapshot()["at"] != first:
                    return
            pytest.fail(str(snapshot()))
        finally:
            for p in procs:
                p.terminate()
                p.wait(5)
            c.post("/api/monitor", json=dict(action="cancel", id=mid))


def test_findings_run_under_session_owner(stack):
    with httpx.Client(base_url=stack["base"], auth=Q1, timeout=20) as c:
        sid = c.post("/api/open", json={}).json()["data"]
        query = "select n:count sym by bucket:5 xbar time.minute from trades where date=2026.10.09"
        t = c.post("/api/query", json=dict(session=sid, query=query)).json()["data"]
        r = dict(action="save", session=sid, receipt=t["receipt"]["id"], recipe=dict(metric="n", method="sum"), chart=True)
        response = c.post("/api/findings", json=r)
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["observed"]["a"] > 0 and data["rows"] == t["rows"]
        assert data["receipt"] != r["receipt"]
        assert data["chart"]["result"] == t["result"]
        fid = data["finding"]["id"]
        try:
            assert c.post("/api/findings", json=dict(action="run", id=fid, scenario={"change":-100})).json()["scenario"]["a"] == 0
            assert c.post("/api/findings", json=dict(action="watch", id=fid, minutes=10)).json()["watch"] == 600
            review = c.post("/api/findings", json=dict(action="counter", id=fid))
            assert review.status_code == 200, review.text
            assert review.json()["counter"]["receipts"]
            assert review.json()["finding"]["reviews"][-1]["session"] == review.json()["counter"]["session"]
            assert c.post("/api/findings", json=dict(action="details", id=fid), auth=("llm1", "pw2")).status_code == 400
            assert c.post("/api/findings", json=dict(action="run", id="f"*24)).status_code == 400
            assert c.post("/api/evidence", json=dict(query=query)).json()["ok"] is False
        finally:
            c.post("/api/findings", json=dict(action="delete", id=fid))
