"""Settings, from the command line. A secret is never given on the command line or in a file:
`env:VAR` names the environment variable that holds it, as agenticq's q side does."""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass, field
from pathlib import Path

from .. import models, paths

SHIPPED = models.read(models.SHIPPED)["use"]   # the shipped models file's choice of model for each job

DEFAULT_UI = paths.ui()


def secret(v: str) -> str:
    """the value `env:VAR` names, or v itself"""
    return os.environ.get(v[4:], "") if v.startswith("env:") else v


@dataclass
class Config:
    # agenticq, over IPC
    q_host: str = "localhost"
    q_port: int = 8090
    q_login: str = "edge"
    q_pass: str = "env:EDGE_PASS"
    pool: int = 16                 # IPC connections, one request in flight on each
    call_timeout: float = 600.0    # s a call may take; agenticq's qsp calls time out sooner
    # this server
    host: str = "127.0.0.1"
    port: int = 8080
    public: bool = False           # answer other machines, not only this one
    hosts: list[str] = field(default_factory=list)   # Host names besides localhost
    ui: Path = DEFAULT_UI
    docs: str = ""                 # a built docs site (docs/site/build.py), served at /docs/ to anyone who can reach the edge
    base_url: str = ""             # the public URL, for MCP's OAuth metadata
    tls_cert: str = ""             # serve https: a PEM certificate (chain), and its key
    tls_key: str = ""
    # who a request is from: one of these
    user: str = ""                 # one user for every request (a person on their own machine)
    auth_header: str = ""          # a header an SSO proxy sets to the user
    proxies: list[str] = field(default_factory=list)  # ...and the proxy's addresses
    users_file: str = ""           # basic auth: user:password lines (password plain, or its md5)
    oidc_issuer: str = ""          # OIDC bearer tokens, for MCP clients and APIs
    oidc_audience: str = ""
    oidc_user_claim: str = "preferred_username"
    oidc_jwks_url: str = ""        # default: the issuer's discovery document says
    session_key: str = ""          # signs browsers' sign-in cookies: env:VAR, the same on every edge; none - made at start
    session_hours: float = 12.0    # how long a sign-in lasts
    # the model gateway
    models: str = ""               # the models file (agenticq/models.py); "" for the shipped one
    model_timeout: float = 120.0   # s, the whole request: connect, send, wait, read
    model_retries: int = 2         # retries of a request that could not connect, or got 429/502/503
    model_rpm: int = 120           # model requests one user may make a minute
    model_tokens: int = 0          # model tokens one user may use in a day; 0 for no limit
    model_stuck: int = 2           # requests in a row with no answer before /healthz says down
    # the agent
    guidance: str = ""             # a markdown file: what the agent should know of this data
    max_steps: int = 20            # model calls with tools in one turn, before the agent must sum up
    reasoning: str = "low"         # a reasoning model's effort when the client doesn't choose: off, low, medium, high
    review: bool = False           # a reviewer checks each answer and flags what the reader must know
    revision_rounds: int = 0       # times the reviewer may send an answer back (measured: it hurts with like models)
    roles: dict = field(default_factory=dict)   # role -> model: critic, presenter; default the models file's, else the chat's
    # voice: speech in and out on the chat (edge/voice.py) - audio and the words said go to voice_url
    voice: bool = False
    voice_key: str = "env:OPENAI_API_KEY"
    voice_url: str = "https://api.openai.com"
    voice_tts: str = SHIPPED["speech"]
    voice_voice: str = "marin"
    voice_speed: float = 1.0       # an answer read out (Speak); a call's voice sets its own pace
    voice_effort: str = "low"      # the call's backend: its reasoning effort
    vision_users: str = ""
    vision_model: str = ""
    vision_url: str = ""
    vision_key: str = ""
    voice_stt: str = SHIPPED["transcribe"]
    voice_call: str = SHIPPED["call"]          # the call's voice: GPT-Live
    voice_backend: str = SHIPPED["call_backend"]   # the Responses model the call's voice delegates its tools to
    log_level: str = "info"

    def guidance_text(self) -> str:
        return Path(self.guidance).expanduser().read_text() if self.guidance else ""

    @property
    def password(self) -> str:
        return secret(self.q_pass)

    def session_secret(self) -> str:
        return secret(self.session_key) if self.session_key else ""

    @property
    def scheme(self) -> str:
        return "https" if self.tls_cert else "http"

    def auth_modes(self) -> list[str]:
        return [m for m, on in (("user", self.user), ("header", self.auth_header),
                                ("oidc", self.oidc_issuer), ("basic", self.users_file)) if on]


def parse(argv: list[str] | None = None) -> Config:
    p = argparse.ArgumentParser(prog="agenticq edge", description=__doc__)
    a = p.add_argument
    a("--q", default="localhost:8090", help="agenticq's q process, HOST:PORT")
    a("--q-login", default="edge", help="the edge login agenticq knows (its -edge)")
    a("--q-pass", default="env:EDGE_PASS", help="its password: env:VAR")
    a("--pool", type=int, default=16)
    a("--call-timeout", type=float, default=600.0)
    a("--port", type=int, default=8080)
    a("--public", action="store_true", help="listen on every interface and answer other machines")
    a("--hosts", nargs="*", default=[], help="host names requests may name, besides localhost")
    a("--ui", default=str(DEFAULT_UI))
    a("--docs", default="", help="a built docs site to serve at /docs/, without sign-in (docs/site/build.py)")
    a("--base-url", default="", help="this server's public URL, e.g. https://agenticq.example.com")
    a("--tls-cert", default="", help="serve https with this PEM certificate (agenticq cert makes one)")
    a("--tls-key", default="", help="...and its private key")
    a("--user", default="", help="one user for every request (this machine only)")
    a("--auth-header", default="", help="the header an SSO proxy sets to the user")
    a("--proxies", nargs="*", default=[], help="...and the proxy's addresses, if not this machine")
    a("--users-file", default="", help="basic auth: user:password lines, the password plain or md5")
    a("--oidc-issuer", default="")
    a("--oidc-audience", default="")
    a("--oidc-user-claim", default="preferred_username")
    a("--oidc-jwks-url", default="")
    a("--session-key", default="", help="signs browsers' sign-in cookies: env:VAR, the same on every edge (default: made at start)")
    a("--session-hours", type=float, default=12.0, help="how long a browser's sign-in lasts")
    a("--models", default="", help="the models file: the models offered, and which does each job (default: agenticq's own)")
    a("--model-timeout", type=float, default=120.0)
    a("--model-retries", type=int, default=2)
    a("--model-rpm", type=int, default=120)
    a("--model-tokens", type=int, default=0)
    a("--model-stuck", type=int, default=2)
    a("--guidance", default="", help="a markdown file: what the agent should know of this data, for its system prompt")
    a("--max-steps", type=int, default=20, help="model calls with tools in one turn, before the agent must sum up")
    a("--reasoning", default="low", choices=["off", "low", "medium", "high"],
      help="a reasoning model's effort when the client doesn't choose")
    a("--review", action="store_true", help="a reviewer checks each answer and flags what the reader must know")
    a("--revision-rounds", type=int, default=0, help="times the reviewer may send an answer back")
    a("--role", action="append", default=[], metavar="ROLE=MODEL",
      help="the model the critic or the presenter uses; default: the models file's, else the chat's")
    a("--voice", action="store_true", help="speech in and out on the chat: audio and its words go to --voice-url")
    a("--voice-key", default="env:OPENAI_API_KEY", help="the speech provider's key: env:VAR")
    a("--voice-url", default="https://api.openai.com")
    a("--voice-tts", default="", help="the text-to-speech model, for answers read out (default: the models file's speech)")
    a("--voice-call", default="", help="the call's voice: a GPT-Live model (default: the models file's call)")
    a("--voice-backend", default="", help="the Responses model the call's voice hands its tools to (default: the models file's call_backend)")
    a("--voice-voice", default="marin", help="the voice: marin, cedar, alloy, ash, ballad, coral, echo, sage, shimmer, verse")
    a("--voice-effort", choices=["none", "minimal", "low", "medium", "high", "xhigh"], default="low",
      help="the call's backend: its reasoning effort")
    for opt in ("users", "model", "url", "key"):
        a("--vision-" + opt, default="")
    a("--voice-speed", type=float, default=1.0, help="how fast an answer is read out, 0.25 to 1.5")
    a("--voice-stt", default="", help="the transcription model (default: the models file's transcribe)")
    a("--log-level", default="info")
    o = p.parse_args(argv)
    try:
        use = models.load(o.models).use
    except (OSError, ValueError) as e:
        p.error(f"the models file {o.models}: {e}")
    o.voice_tts, o.voice_stt = o.voice_tts or use.get("speech", ""), o.voice_stt or use.get("transcribe", "")
    o.voice_call, o.voice_backend = o.voice_call or use.get("call", ""), o.voice_backend or use.get("call_backend", "")
    qh, _, qp = o.q.rpartition(":")
    c = Config(q_host=qh or "localhost", q_port=int(qp), q_login=o.q_login, q_pass=o.q_pass,
               pool=o.pool, call_timeout=o.call_timeout, port=o.port, public=o.public,
               host="0.0.0.0" if o.public else "127.0.0.1", hosts=[h.lower() for h in o.hosts],
               ui=Path(o.ui), docs=o.docs, base_url=o.base_url.rstrip("/"), tls_cert=o.tls_cert, tls_key=o.tls_key, user=o.user,
               auth_header=o.auth_header, proxies=o.proxies, users_file=o.users_file,
               oidc_issuer=o.oidc_issuer.rstrip("/"), oidc_audience=o.oidc_audience,
               oidc_user_claim=o.oidc_user_claim, oidc_jwks_url=o.oidc_jwks_url, session_key=o.session_key,
               session_hours=o.session_hours, models=o.models,
               model_timeout=o.model_timeout, model_retries=o.model_retries, model_rpm=o.model_rpm,
               model_tokens=o.model_tokens, model_stuck=o.model_stuck, guidance=o.guidance, max_steps=o.max_steps,
               review=o.review, reasoning=o.reasoning, roles=dict(r.split("=", 1) for r in o.role if "=" in r),
               revision_rounds=o.revision_rounds, voice=o.voice, voice_key=o.voice_key,
               voice_url=o.voice_url.rstrip("/"), voice_tts=o.voice_tts, voice_voice=o.voice_voice,
               voice_effort=o.voice_effort,
               vision_users=o.vision_users, vision_model=o.vision_model, vision_url=o.vision_url.rstrip("/"),
               vision_key=o.vision_key, voice_speed=o.voice_speed, voice_stt=o.voice_stt, voice_call=o.voice_call,
               voice_backend=o.voice_backend,
               log_level=o.log_level)
    check(c, p.error)
    return c


def check(c: Config, fail) -> None:
    modes = c.auth_modes()
    if not modes:
        fail("nothing would check who a request is from: give --user, --auth-header, --oidc-issuer or --users-file")
    if c.user and len(modes) > 1:
        fail("--user binds every request to one user: give no other way of signing in with it")
    if c.user and c.public:
        fail("--user with --public would make anyone who reaches the port that user")
    if c.oidc_issuer and not c.oidc_audience:
        fail("--oidc-issuer needs --oidc-audience: a token for another service must not pass")
    if c.guidance and not Path(c.guidance).expanduser().is_file():
        fail(f"--guidance {c.guidance}: no such file")
    if c.docs and not (Path(c.docs).expanduser() / "index.html").is_file():
        fail(f"--docs {c.docs}: no index.html there - build it with docs/site/build.py")
    bad = set(c.roles) - {"critic", "presenter"}
    if bad:
        fail(f"--role {', '.join(sorted(bad))}: the roles are critic and presenter")
    if c.revision_rounds < 0:
        fail("--revision-rounds is 0 or more")
    if c.max_steps < 1:
        fail("--max-steps must be at least 1")
    if bool(c.tls_cert) != bool(c.tls_key):
        fail("--tls-cert and --tls-key go together")
    for f in (c.tls_cert, c.tls_key):
        if f and not Path(f).expanduser().is_file():
            fail(f"{f}: no such file")
    if c.session_key and not c.session_secret():
        fail(f"--session-key {c.session_key}: {c.session_key[4:]} is empty")
    if c.voice:
        from ..voice.call import VOICES
        if not secret(c.voice_key):
            fail(f"--voice needs a key: {c.voice_key[4:] if c.voice_key.startswith('env:') else '--voice-key'} is empty")
        if c.voice_voice not in VOICES:
            fail(f"--voice-voice {c.voice_voice}: the voices are {', '.join(VOICES)}")
        if not 0.25 <= c.voice_speed <= 1.5:
            fail("--voice-speed is between 0.25 and 1.5")
    if not c.password:
        fail(f"no password for the edge login {c.q_login}: {c.q_pass[4:] if c.q_pass.startswith('env:') else '--q-pass'} is empty")
