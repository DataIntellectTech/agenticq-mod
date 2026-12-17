"""Who a request is from, and whether it may be answered at all.

Every request is checked, in this order, as agenticq's q side checks its own:
  - the caller: this machine only, unless --public
  - Host: localhost or one of --hosts (DNS rebinding), unless --public with no --hosts
  - Origin: absent (not a browser page) or this server's own
then the user is, by the one way configured:
  - bound      --user: every request is that user (this machine only)
  - header     --auth-header: the SSO proxy's header, taken only from the proxy
  - oidc       a Bearer token from --oidc-issuer for --oidc-audience: the user is its claim
  - users      --users-file: user:password lines, the password plain or its md5. A
               browser signs in on the sign-in page and holds a signed session cookie; a program
               sends basic auth
The user is never a request's argument. agenticq trusts the edge login to name it.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import time
import urllib.request

import jwt

from .config import Config

log = logging.getLogger("agenticq.edge.auth")

LOCALS = {"localhost", "127.0.0.1", "[::1]", "::1"}


class Refused(Exception):
    def __init__(self, status: int, message: str, headers: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.headers = status, message, headers or {}


def loopback(addr: str | None) -> bool:
    if not addr:
        return False
    try:
        return ipaddress.ip_address(addr).is_loopback
    except ValueError:
        return False


class Users:
    """a users file, reread when it changes"""

    def __init__(self, path: str):
        self.path, self.mtime, self.users = path, 0.0, {}

    def get(self) -> dict[str, str]:
        m = os.stat(self.path).st_mtime
        if m != self.mtime:
            u = {}
            for line in open(self.path):
                line = line.strip()
                if line and not line.startswith("#") and ":" in line:
                    k, _, v = line.partition(":")
                    u[k] = v
            self.users, self.mtime = u, m
        return self.users

    def check(self, user: str, password: str) -> bool:
        want = self.get().get(user)
        if want is None:
            hmac.compare_digest(password, password)  # the same work for a name that is not there
            return False
        if len(want) == 32 and all(c in "0123456789abcdef" for c in want.lower()):
            return hmac.compare_digest(hashlib.md5(password.encode()).hexdigest(), want.lower())
        return hmac.compare_digest(password.encode(), want.encode())


class Oidc:
    """bearer tokens from one issuer, for one audience, checked against the issuer's keys"""

    def __init__(self, c: Config):
        self.issuer, self.audience, self.claim = c.oidc_issuer, c.oidc_audience, c.oidc_user_claim
        self._jwks_url = c.oidc_jwks_url
        self._client: jwt.PyJWKClient | None = None

    def _jwks(self) -> jwt.PyJWKClient:
        if self._client is None:
            url = self._jwks_url
            if not url:
                with urllib.request.urlopen(self.issuer + "/.well-known/openid-configuration", timeout=10) as r:
                    url = json.load(r)["jwks_uri"]
            self._client = jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)
        return self._client

    def _verify(self, token: str) -> str:
        key = self._jwks().get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=["RS256", "RS384", "RS512", "ES256", "ES384", "PS256"],
                            audience=self.audience, issuer=self.issuer,
                            options={"require": ["exp", "iss", "aud"]})
        u = claims.get(self.claim)
        if not u or not isinstance(u, str):
            raise jwt.InvalidTokenError(f"the token has no {self.claim} claim")
        return u

    async def user(self, token: str) -> str:
        return await asyncio.to_thread(self._verify, token)


class Sessions:
    """a browser's sign-in, as a cookie: the user and when it expires, signed with HMAC-SHA256.

    The key is [auth] session_key (env:VAR) - the same on every edge behind one name - or, without
    one, made at start, so a restart signs everyone out. The user must still be in the users file
    for the cookie to count, so removing a line signs that person out at once."""

    COOKIE = "agq_session"

    def __init__(self, key: bytes, hours: float):
        self.key, self.life = key, int(hours * 3600)

    @staticmethod
    def _b64(b: bytes) -> str:
        return base64.urlsafe_b64encode(b).decode().rstrip("=")

    @staticmethod
    def _unb64(s: str) -> bytes:
        return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

    def issue(self, user: str) -> str:
        body = self._b64(json.dumps({"u": user, "e": int(time.time()) + self.life}).encode())
        return body + "." + self._b64(hmac.new(self.key, body.encode(), hashlib.sha256).digest())

    def user(self, cookie: str) -> str:
        """the user a cookie names, or "" when it is not one this edge signed, or has expired"""
        body, _, sig = cookie.partition(".")
        if not body or not sig:
            return ""
        want = self._b64(hmac.new(self.key, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, want):
            return ""
        try:
            d = json.loads(self._unb64(body))
        except Exception:
            return ""
        return d.get("u", "") if isinstance(d, dict) and d.get("e", 0) > time.time() else ""


def cookies(headers: dict[str, str]) -> dict[str, str]:
    out = {}
    for part in headers.get("cookie", "").split(";"):
        k, _, v = part.strip().partition("=")
        if k:
            out[k] = v
    return out


class Authenticator:
    def __init__(self, c: Config):
        self.c = c
        self.users = Users(c.users_file) if c.users_file else None
        self.oidc = Oidc(c) if c.oidc_issuer else None
        # the sign-in page and its cookie: for people with a users file, when nothing else names them
        self.sessions = None
        if self.users and not (c.user or c.auth_header):
            key = c.session_secret().encode() if c.session_secret() else os.urandom(32)
            self.sessions = Sessions(hashlib.sha256(key).digest(), c.session_hours)
        self.failures: dict[tuple[str, str], list[float]] = {}

    # ------------------------------------------------------------- signing in
    def throttled(self, client: str | None, user: str) -> bool:
        """10 refused sign-ins for one name from one address in 5 minutes, or 50 from the address:
        a guesser waits, and one person cannot lock out everyone behind the same proxy"""
        now = time.time()
        for k in ((client or "", user), (client or "", "")):
            self.failures[k] = [t for t in self.failures.get(k, []) if t > now - 300]
        return len(self.failures[(client or "", user)]) >= 10 or len(self.failures[(client or "", "")]) >= 50

    async def signin(self, user: str, password: str, client: str | None) -> str:
        """a session cookie's value for user, or "" when the password is wrong"""
        if self.sessions and user and await asyncio.to_thread(self.users.check, user, password):
            return self.sessions.issue(user)
        for k in ((client or "", user), (client or "", "")):
            self.failures.setdefault(k, []).append(time.time())
        log.warning("sign-in refused: %s from %s", user, client)
        return ""

    def session_user(self, headers: dict[str, str]) -> str:
        if not self.sessions:
            return ""
        u = self.sessions.user(cookies(headers).get(Sessions.COOKIE, ""))
        return u if u and u in self.users.get() else ""

    # ------------------------------------------------------------- the request
    def guard(self, headers: dict[str, str], client: str | None, scheme: str) -> None:
        """refuse a request from another machine, for another host, or from another site's page"""
        c = self.c
        if not (c.public or loopback(client)):
            raise Refused(403, "agenticq answers this machine only")
        host = headers.get("host", "").lower()
        name = host[: host.index("]") + 1] if host.startswith("[") else host.split(":")[0]
        if not ((c.public and not c.hosts) or name in LOCALS or name in c.hosts):
            raise Refused(403, "not a host this server answers for")
        origin = headers.get("origin", "")
        if origin and origin not in (f"http://{host}", f"https://{host}"):
            raise Refused(403, "cross-origin request refused")

    def challenge(self) -> dict:
        # never a Basic challenge: a browser would answer it with its own pop-up, in place of the
        # sign-in page. A program sends its Authorization header unasked
        if self.oidc:
            meta = (self.c.base_url or "") + "/.well-known/oauth-protected-resource"
            return {"WWW-Authenticate": f'Bearer resource_metadata="{meta}"'}
        return {}

    async def user(self, headers: dict[str, str], client: str | None) -> str:
        """the user a request is from, or Refused"""
        c = self.c
        if c.user:
            return c.user
        if c.auth_header:
            if not (loopback(client) or client in c.proxies):
                raise Refused(403, "only the SSO proxy may name the user")
            u = headers.get(c.auth_header.lower(), "")
            if u:
                return u
        u = self.session_user(headers)
        if u:
            return u
        a = headers.get("authorization", "")
        if self.oidc and a.lower().startswith("bearer "):
            try:
                return await self.oidc.user(a[7:].strip())
            except Exception as e:
                log.warning("token refused: %s", e)
                raise Refused(401, "the token was refused", self.challenge()) from e
        if self.users and a.lower().startswith("basic "):
            try:
                u, _, p = base64.b64decode(a[6:]).decode().partition(":")
            except Exception:
                u, p = "", ""
            if u and await asyncio.to_thread(self.users.check, u, p):
                return u
            log.warning("login refused: %s from %s", u, client)
        raise Refused(401, "sign in to agenticq", self.challenge())

    def basic_user(self, headers: dict[str, str]) -> str:
        """the name a basic-auth header gives, unchecked: for /signout"""
        a = headers.get("authorization", "")
        if not a.lower().startswith("basic "):
            return ""
        try:
            return base64.b64decode(a[6:]).decode().partition(":")[0]
        except Exception:
            return ""
