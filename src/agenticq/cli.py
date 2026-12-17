"""agenticq: one command, one config file, for both of agenticq's processes.

  agenticq up      [-c agenticq.toml]   the q process and the edge together; stops both on Ctrl-C
  agenticq core    [-c agenticq.toml]   the q process alone (di/agenticq/bin/serve.q)
  agenticq edge    [-c agenticq.toml] [--flag ...]   the edge alone; flags after the file override it
  agenticq doctor  [-c agenticq.toml]   check every connection, login and key the config names
  agenticq test                         the q tests and the edge's
  agenticq eval    --mode single|convo --input FILE --outdir DIR   questions asked of the agent, for scoring
  agenticq cert    HOST [HOST ...] [--dir DIR]   a private CA and a certificate for the edge's https

The config file is TOML (agenticq.example.toml lists every setting). A secret is never written in
it: "env:VAR" names the environment variable that holds it. -c defaults to $AGENTICQ_CONFIG, then
./agenticq.toml.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

from . import __version__, paths


# ------------------------------------------------------------------ the config file

def config_path(path: str | None) -> Path:
    return Path(path or os.environ.get("AGENTICQ_CONFIG") or "agenticq.toml").expanduser()


# a relative path in the config file is relative to the file's own directory
BASE = Path.cwd()


def load(path: str | None) -> dict[str, Any]:
    global BASE
    p = config_path(path)
    if not p.exists():
        if path:
            sys.exit(f"agenticq: no config file {p}")
        return {}
    BASE = p.resolve().parent
    with open(p, "rb") as f:
        c = tomllib.load(f)
    known = {"qsp", "core", "edge", "auth", "models", "agent", "voice"}
    if bad := set(c) - known:
        sys.exit(f"agenticq: {p}: unknown section {', '.join(sorted(bad))} - the sections are {', '.join(sorted(known))}")
    return c


def secret(v: str) -> str:
    return os.environ.get(v[4:], "") if isinstance(v, str) and v.startswith("env:") else v


def expand(v: str) -> str:
    """a path from the config file: ~ expanded, and a relative one taken from the file's directory"""
    if not v:
        return v
    p = Path(v).expanduser()
    return str(p if p.is_absolute() else (BASE / p))


def section(c: dict, name: str) -> dict:
    return c.get(name) or {}


def core_args(c: dict) -> list[str]:
    """the config as serve.q's command line"""
    q, k = section(c, "qsp"), section(c, "core")
    a = ["-port", str(k.get("port", 8090)), "-qsp", q.get("address", "localhost:5100"),
         "-login", q.get("login", "agenticq"), "-pass", q.get("password", "env:QSP_PASS")]
    if not k.get("users"):
        sys.exit("agenticq: [core] users is required: q's logins, user:password lines - the policy's users, the edge's, admins'")
    a += ["-U", expand(k["users"])]
    e = section(c, "edge")
    a += ["-edge", e.get("login", "edge")]
    if k.get("store"):
        a += ["-store", expand(k["store"])]
    if k.get("retention_days"):
        a += ["-retention", str(int(k["retention_days"]))]
    if k.get("workspace"):
        a += ["-workspace", expand(k["workspace"])]
    if k.get("admins"):
        a += ["-admins", *k["admins"]]
    if k.get("autofix"):
        a.append("-autofix")
    if k.get("public"):
        a.append("-public")
    return a


def edge_args(c: dict) -> list[str]:
    """the config as the edge's command line"""
    k, e, au, m = section(c, "core"), section(c, "edge"), section(c, "auth"), section(c, "models")
    a = ["--q", f"{e.get('core_host', 'localhost')}:{k.get('port', 8090)}", "--q-login", e.get("login", "edge"),
         "--q-pass", e.get("password", "env:EDGE_PASS"), "--port", str(e.get("port", 8080))]
    if e.get("public"):
        a.append("--public")
    if e.get("hosts"):
        a += ["--hosts", *e["hosts"]]
    if e.get("base_url"):
        a += ["--base-url", e["base_url"]]
    if e.get("ui"):
        a += ["--ui", expand(e["ui"])]
    if e.get("docs"):
        a += ["--docs", expand(e["docs"])]
    if e.get("tls_cert"):
        a += ["--tls-cert", expand(e["tls_cert"]), "--tls-key", expand(e.get("tls_key", ""))]
    for key, flag in (("user", "--user"), ("header", "--auth-header"), ("oidc_issuer", "--oidc-issuer"),
                      ("oidc_audience", "--oidc-audience"), ("oidc_user_claim", "--oidc-user-claim"),
                      ("oidc_jwks_url", "--oidc-jwks-url")):
        if au.get(key):
            a += [flag, au[key]]
    if au.get("users_file"):
        a += ["--users-file", expand(au["users_file"])]
    if au.get("proxies"):
        a += ["--proxies", *au["proxies"]]
    if au.get("session_key"):
        a += ["--session-key", au["session_key"]]
    if au.get("session_hours"):
        a += ["--session-hours", str(au["session_hours"])]
    if m.get("file"):
        a += ["--models", expand(m["file"])]
    for key, flag in (("timeout", "--model-timeout"), ("retries", "--model-retries"), ("rpm", "--model-rpm"),
                      ("tokens_per_day", "--model-tokens"), ("stuck", "--model-stuck")):
        if key in m:
            a += [flag, str(m[key])]
    ag = section(c, "agent")
    if ag.get("guidance"):
        a += ["--guidance", expand(ag["guidance"])]
    if ag.get("max_steps"):
        a += ["--max-steps", str(int(ag["max_steps"]))]
    if ag.get("review"):
        a.append("--review")
    if ag.get("reasoning"):
        a += ["--reasoning", str(ag["reasoning"])]
    if "revision_rounds" in ag:
        a += ["--revision-rounds", str(int(ag["revision_rounds"]))]
    for role, m in (ag.get("roles") or {}).items():
        a += ["--role", f"{role}={m}"]
    v = section(c, "voice")
    if voice_on(v):
        a.append("--voice")
        for key, flag in (("key", "--voice-key"), ("url", "--voice-url"), ("tts_model", "--voice-tts"),
                          ("realtime_model", "--voice-realtime"), ("voice", "--voice-voice"), ("speed", "--voice-speed"),
                          ("stt_model", "--voice-stt"), ("effort", "--voice-effort"),
                          ("eagerness", "--voice-eagerness"), ("noise", "--voice-noise"),
                          ("vision_users", "--vision-users"), ("vision_model", "--vision-model"),
                          ("vision_url", "--vision-url"), ("vision_key", "--vision-key")):
            if key in v:
                a += [flag, str(v[key])]
    if e.get("log_level"):
        a += ["--log-level", e["log_level"]]
    return a


def voice_on(v: dict) -> bool:
    """[voice] enabled: true, false, or "auto" - on when its key (OPENAI_API_KEY by default) is set"""
    en = v.get("enabled", False)
    if isinstance(en, str) and en.strip().lower() == "auto":
        k = str(v.get("key", "env:OPENAI_API_KEY"))
        return bool(os.environ.get(k[4:]) if k.startswith("env:") else k)
    return bool(en)


def q_binary(c: dict) -> str:
    q = section(c, "core").get("q", "q")
    if not shutil.which(q):
        sys.exit(f"agenticq: no q binary {q!r} on PATH - install KDB-X, or set [core] q")
    return q


def core_command(c: dict) -> list[str]:
    return [q_binary(c), str(paths.module() / "bin" / "serve.q"), *core_args(c), "-q"]


# ------------------------------------------------------------------ the commands

def cmd_core(c: dict, extra: list[str]) -> None:
    cmd = core_command(c) + extra
    os.execvp(cmd[0], cmd)


def cmd_edge(c: dict, extra: list[str]) -> None:
    from .edge.__main__ import main as edge_main
    edge_main(edge_args(c) + extra)


def listening(host: str, port: int) -> bool:
    try:
        socket.create_connection((host, port), 1).close()
        return True
    except OSError:
        return False


def cmd_up(c: dict, extra: list[str]) -> None:
    import secrets
    import tempfile
    ticker = section(c, "core").get("ticker")
    if not ticker:
        return run_stack(c, extra, core_command(c), {}, None)
    # Give the relay a one-use login in a private copy of -U, never in the browser users file.
    with tempfile.TemporaryDirectory(prefix="agq-pulse-") as tmp:
        command = core_command(c)
        at = command.index("-U") + 1
        users = Path(tmp) / "users"
        user = "pulse" + secrets.token_hex(8)
        secret = secrets.token_hex(24)
        users.write_bytes(Path(command[at]).read_bytes().rstrip() + f"\n{user}:{secret}\n".encode())
        users.chmod(0o600)
        command[at] = str(users)
        relay = {"AGENTICQ_TICKER": ticker, "AGENTICQ_PULSE_USER": user,
                 "AGENTICQ_PULSE_SECRET": secret}
        run_stack(c, extra, command, {"AGENTICQ_PULSE_USER": user}, relay)


def run_stack(c, extra, command, env, relay):
    port = int(section(c, "core").get("port", 8090))
    if listening("localhost", port):
        sys.exit(f"agenticq: port {port} is taken - is agenticq already running? ([core] port)")
    core = subprocess.Popen(command, stdin=subprocess.DEVNULL, env={**os.environ, **env})
    t = time.time() + 60
    while not listening("localhost", port):
        if core.poll() is not None:
            sys.exit(f"agenticq: the q process stopped (exit {core.returncode}): see what it printed above")
        if time.time() > t:
            core.terminate()
            sys.exit(f"agenticq: the q process did not listen on {port} within a minute")
        time.sleep(0.3)

    subscriber = None

    def stop(*_):
        if subscriber is not None and subscriber.poll() is None:
            subscriber.terminate()
            try:
                subscriber.wait(5)
            except subprocess.TimeoutExpired:
                subscriber.kill()
        if core.poll() is None:
            core.terminate()
            try:
                core.wait(10)
            except subprocess.TimeoutExpired:
                core.kill()
    signal.signal(signal.SIGTERM, lambda *_: (stop(), sys.exit(0)))
    try:
        if relay:
            relay["AGENTICQ_CORE"] = f"localhost:{port}"
            safe = {k: os.environ[k] for k in ("PATH", "HOME", "QHOME", "QLIC", "KX_LICENSE_B64", "LD_LIBRARY_PATH")
                    if k in os.environ}
            subscriber = subprocess.Popen([command[0], str(paths.module() / "bin" / "pulse.q"), "-q"],
                                          env={**safe, **relay}, stdin=subprocess.DEVNULL)
        cmd_edge(c, extra)
    finally:
        stop()


def cmd_doctor(c: dict, extra: list[str], cfg_path: str | None = None) -> None:
    from .edge.qconn import Conn
    import pykx as kx

    ok = True

    def say(good: bool, what: str, fix: str = "") -> None:
        nonlocal ok
        ok &= good
        print(f"  {'ok  ' if good else 'FAIL'}  {what}" + ("" if good or not fix else f"\n        {fix}"))

    print(f"agenticq {__version__} at {paths.home()}")
    cp = config_path(cfg_path)
    say(cp.exists(), f"config file {cp.resolve() if cp.exists() else cp}",
        "no such file: cp agenticq.example.toml agenticq.toml, or give -c FILE (or AGENTICQ_CONFIG)")
    say(bool(shutil.which(section(c, "core").get("q", "q"))), "q (KDB-X) is on PATH", "install KDB-X, or set [core] q")
    say(paths.qsp_home() is not None, f"di.qsp found ({paths.qsp_home()})", "set QSPROOT to the repository holding di/qsp")
    k, q, e = section(c, "core"), section(c, "qsp"), section(c, "edge")
    uf = Path(expand(k.get("users", ""))) if k.get("users") else None
    logins = {}
    if uf and uf.exists():
        names = [l.split(":", 1)[0] for l in uf.read_text().split() if ":" in l]
        logins = dict(l.split(":", 1) for l in uf.read_text().split() if ":" in l)
        dup = sorted({n for n in names if names.count(n) > 1})
        say(not dup, f"{uf} names each login once",
            f"q will not start with it (users not unique): {', '.join(dup)} more than once - "
            f"awk -F: '!seen[$1]++' {uf} > {uf}.new && mv {uf}.new {uf}")
        odd = [l for l in uf.read_text().splitlines() if l.strip() and (l.lstrip().startswith("#") or ":" not in l)]
        say(not odd, f"{uf} has only user:password lines",
            f"q's -U has no comments: it reads every line as a login, so {odd[0][:40]!r} can log in. Remove it" if odd else "")
        say(uf.stat().st_mode & 0o077 == 0, f"{uf} is readable by its owner only", f"chmod 600 {uf}")
        say(e.get("login", "edge") in logins, f"the edge login {e.get('login', 'edge')} is in {uf}",
            f"add a line {e.get('login', 'edge')}:PASSWORD, and put the password in {e.get('password', 'env:EDGE_PASS')[4:]}")
    elif uf:
        say(False, f"the users file {uf} exists", "create it: user:password lines - the policy's users, the edge's login, admins' (chmod 600)")
    else:
        say(False, "[core] users names the users file", "set it in the config: user:password lines - the policy's users, the edge's login, admins'")
    for what, v in (("[qsp] password", q.get("password", "env:QSP_PASS")), ("[edge] password", e.get("password", "env:EDGE_PASS"))):
        if isinstance(v, str) and v.startswith("env:"):
            say(bool(os.environ.get(v[4:])), f"{what}: {v[4:]} is set", f"export {v[4:]}=... (its line's password in the users file)")

    async def ask(addr: str, login: str, pw: str, msg) -> Any:
        h, _, p = addr.rpartition(":")
        conn = await asyncio.wait_for(Conn.open(h or "localhost", int(p), login, pw), 5)
        try:
            return await asyncio.wait_for(conn.request(msg), 10)
        finally:
            conn.close()

    qa, ql, qp = q.get("address", "localhost:5100"), q.get("login", "agenticq"), secret(q.get("password", "env:QSP_PASS"))
    try:
        v = asyncio.run(ask(qa, ql, qp, kx.toq([kx.SymbolAtom(".qsp.api"), kx.SymbolAtom("version")])))
        say(True, f"qsp at {qa} answers {ql}: version {v.decode() if isinstance(v, bytes) else v}")
        us = asyncio.run(ask(qa, ql, qp, kx.toq([kx.SymbolAtom(".qsp.api"), kx.SymbolAtom("users")])))
        users = set(us.get("users", [])) if isinstance(us, dict) else set()
        say(bool(users), f"{ql} is a gateway login of qsp's policy", "serve the policy with -gateway " + ql)
        if logins:
            # a note, not a failure: giving agenticq to some of the policy's users is a choice
            missing = sorted(u for u in users if u not in logins and u != ql)
            if missing:
                print(f"  note  {len(missing)} of the policy's users cannot log in to agenticq (no line in {uf}): "
                      f"{', '.join(missing[:8])}{' ...' if len(missing) > 8 else ''}")
            else:
                say(True, "every user of the policy can log in to agenticq")
    except Exception as ex:  # refused, unreachable
        pv = q.get("password", "env:QSP_PASS")
        if "Authentication" in str(ex):
            fix = (f"qsp refused the login {ql}: the -U file qsp was started with needs a line {ql}:PASSWORD, with that "
                   f"password in {pv[4:] if pv.startswith('env:') else '[qsp] password'} - start qsp with -U {uf or 'the users file'}, "
                   f"or add the line to its file; and its policy needs the gateway (-gateway {ql})")
        elif "refused" in str(ex).lower() or "connect" in str(ex).lower():
            fix = f"nothing answers at {qa}: start qsp (q ../qsp-mod/di/qsp/bin/serve.q -p PORT -U FILE ... -gateway {ql}), or set [qsp] address"
        else:
            fix = f"{ex}"
        say(False, f"qsp at {qa} answers {ql}", fix)
    cport = int(k.get("port", 8090))
    if listening("localhost", cport):
        try:
            r = asyncio.run(ask(f"localhost:{cport}", e.get("login", "edge"), secret(e.get("password", "env:EDGE_PASS")),
                                kx.toq([kx.SymbolAtom(".agenticq.edge"), kx.SymbolAtom("health"), kx.SymbolAtom(e.get("login", "edge")),
                                        kx.CharVector("{}")])))
            say(True, f"agenticq on {cport} answers the edge login: {r.decode() if isinstance(r, bytes) else r}")
        except Exception as ex:
            say(False, f"agenticq on {cport} answers the edge login", str(ex))
    else:
        print(f"  --    agenticq is not running on {cport} (agenticq up)")
    from . import models as modelsfile
    m = section(c, "models")
    mf = expand(m["file"]) if m.get("file") else ""
    try:
        reg = modelsfile.load(mf)
    except Exception as ex:
        reg = None
        say(False, f"the models file {mf} reads", str(ex))
    if reg and not mf:
        say(bool(os.environ.get("OPENAI_API_KEY")), f"models: agenticq's own ({reg.path}) - OPENAI_API_KEY is set",
            "set OPENAI_API_KEY, or give [models] file")
    if reg and reg.models:
        keys = {d.get("key", "") for d in reg.models.values()}
        for key in sorted(k for k in keys if k.startswith("env:")):
            say(bool(os.environ.get(key[4:])), f"models: their key {key} is set")
        print(f"  --    the chat's model: {reg.default}; offered: {', '.join(reg.models)}")
        say(not reg.use.get("chat") or reg.use["chat"] in reg.models, f"the models file's chat model {reg.use.get('chat')} is offered",
            f"add it to {reg.path}, or change \"use\": {{\"chat\": ...}}")
        roles = {r: reg.use[r] for r in ("presenter", "critic") if reg.use.get(r)}
        roles.update(section(c, "agent").get("roles") or {})   # [agent.roles] wins
        for r, n in roles.items():
            say(n in reg.models, f"the {r}'s model {n} is offered", f"add {n} to {reg.path}, or change the {r}'s model")
    v = section(c, "voice")
    if v.get("enabled") not in (None, False):
        if voice_on(v):
            print(f"  ok    voice: the chat can talk ({v.get('key', 'env:OPENAI_API_KEY')} is set)")
        elif str(v.get("enabled")).lower() == "auto":
            print(f"  --    voice is off: it turns on when {str(v.get('key', 'env:OPENAI_API_KEY'))[4:] or 'its key'} is set")
        else:
            say(False, "voice: its key is set", f"set {v.get('key', 'env:OPENAI_API_KEY')}, or [voice] enabled = \"auto\"")
    if e.get("tls_cert"):
        crt, key = Path(expand(e["tls_cert"])), Path(expand(e.get("tls_key", "")))
        say(crt.is_file() and key.is_file(), f"https: {crt} and its key {key}", "agenticq cert HOST... makes both; set [edge] tls_cert and tls_key")
        if crt.is_file() and shutil.which("openssl"):
            r = subprocess.run(["openssl", "x509", "-in", str(crt), "-noout", "-checkend", str(14 * 86400)], capture_output=True)
            say(r.returncode == 0, "https: the certificate lasts another two weeks", f"renew it: agenticq cert HOST... (the same --dir keeps the CA)")
        if key.is_file():
            say(key.stat().st_mode & 0o077 == 0, f"https: {key} is private (chmod 600)", f"chmod 600 {key}")
    sys.exit(0 if ok else 1)


def cmd_test(c: dict, extra: list[str]) -> None:
    q = q_binary(c)
    r1 = subprocess.call([q, str(paths.module() / "bin" / "test.q"), "-q"])
    r2 = subprocess.call([sys.executable, "-m", "pytest", "-q", str(paths.home() / "tests"), *extra])
    print(f"\nq tests: {'passed' if r1 == 0 else 'FAILED'}   edge tests: {'passed' if r2 == 0 else 'FAILED'}")
    sys.exit(0 if r1 == 0 and r2 == 0 else 1)


def cmd_eval(c: dict, extra: list[str]) -> None:
    from .eval import main as eval_main
    e = section(c, "edge")
    url = [] if any(x.startswith("--url") for x in extra) else ["--url", f"{'https' if e.get('tls_cert') else 'http'}://localhost:{e.get('port', 8080)}"]
    hdr = section(c, "auth").get("header")
    mf = section(c, "models").get("file")
    eval_main(url + (["--header", hdr] if hdr and "--header" not in extra else [])
              + (["--models", expand(mf)] if mf and "--models" not in extra else []) + extra)


def cmd_cert(c: dict, extra: list[str]) -> None:
    """a private certificate authority, made once and limited to the hosts first given, and a
    certificate for the edge signed by it: [edge] tls_cert and tls_key. Browsers warn until they trust
    ca.crt; whoever imports it trusts it for those hosts only. Needs openssl"""
    import ipaddress
    p = argparse.ArgumentParser(prog="agenticq cert", description=cmd_cert.__doc__)
    p.add_argument("hosts", nargs="+", help="the names (and addresses) people will use, e.g. homer.example.com homer")
    p.add_argument("--dir", default="~/.agenticq/tls", help="where to write ca.crt, server.crt, server.key")
    p.add_argument("--days", type=int, default=397, help="how long the certificate lasts")
    o = p.parse_args(extra)
    if not shutil.which("openssl"):
        sys.exit("agenticq cert: needs openssl")
    d = Path(o.dir).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    d.chmod(0o700)

    def name(h: str, constraint: bool = False) -> str:
        try:
            ip = ipaddress.ip_address(h)
            return f"IP:{ip}/{'255.255.255.255' if ip.version == 4 else 'ffff:' * 7 + 'ffff'}" if constraint else f"IP:{ip}"
        except ValueError:
            return f"DNS:{h}"

    def run(*args: str) -> None:
        r = subprocess.run(["openssl", *args], cwd=d, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"agenticq cert: openssl {args[0]} failed: {r.stderr.strip()}")

    ca, cakey, key, crt = d / "ca.crt", d / "ca.key", d / "server.key", d / "server.crt"
    if not ca.exists():
        permitted = ",".join(f"permitted;{name(h, True)}" for h in o.hosts)
        run("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-keyout", cakey.name,
            "-out", ca.name, "-days", "3650", "-subj", f"/CN=agenticq private CA ({o.hosts[0]})",
            "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign",
            "-addext", f"nameConstraints=critical,{permitted}")
        cakey.chmod(0o600)
    ext = d / "server.ext"
    ext.write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
                   "extendedKeyUsage=serverAuth\nsubjectAltName=" + ",".join(name(h) for h in o.hosts) + "\n")
    run("req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-keyout", key.name,
        "-out", "server.csr", "-subj", f"/CN={o.hosts[0]}")
    key.chmod(0o600)
    run("x509", "-req", "-in", "server.csr", "-CA", ca.name, "-CAkey", cakey.name, "-CAcreateserial",
        "-days", str(o.days), "-sha256", "-extfile", ext.name, "-out", crt.name)
    run("verify", "-CAfile", ca.name, crt.name)
    (d / "server.csr").unlink()
    ext.unlink()
    print(f"""  {crt}   for {', '.join(o.hosts)}, {o.days} days
  {key}
  {ca}       give this to people whose browsers should trust it (for these hosts only)

  [edge]
  tls_cert = "{crt}"
  tls_key = "{key}"
  base_url = "https://{o.hosts[0]}:PORT"
""")


COMMANDS = {"up": cmd_up, "core": cmd_core, "edge": cmd_edge, "doctor": cmd_doctor, "test": cmd_test, "eval": cmd_eval, "cert": cmd_cert}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="agenticq", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=sorted(COMMANDS))
    p.add_argument("-c", "--config", help="the config file (default $AGENTICQ_CONFIG, then ./agenticq.toml)")
    p.add_argument("--version", action="version", version=f"agenticq {__version__}")
    argv = sys.argv[1:] if argv is None else argv
    # a command's own --help is its own: the edge's flags, the eval's
    if argv and argv[0] == "cert":
        cmd_cert({}, argv[1:])
        return
    if len(argv) > 1 and argv[0] in ("edge", "eval") and ("-h" in argv or "--help" in argv) and "-c" not in argv:
        COMMANDS[argv[0]]({}, argv[1:])
        return
    a, extra = p.parse_known_args(argv)
    if a.command == "doctor":
        cmd_doctor(load(a.config), extra, a.config)
        return
    COMMANDS[a.command](load(a.config), extra)


if __name__ == "__main__":
    main()
