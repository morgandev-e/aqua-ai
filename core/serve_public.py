"""Aqua Core's public API ("her brain") for Render's free plan. Run: python core/serve_public.py

The web page is served separately from GitHub Pages; this server only answers the API:
  POST /unlock   {code}          -> a signed session token (admin code or a friend's guest code)
  POST /core     {op, ...}       -> the same commands as the local launcher, with the token
  GET  /healthz                  -> {"ok": true} (no data)

Security that stays ON (the link is public):
  * the access lock: AQUA_ADMIN_CODE (env only, never printed) or a per-friend guest code
  * 10 failed unlocks from one client IP within 15 minutes locks that IP for 15 minutes
  * rate limits per IP, per session, and on model runs (guests have a shared daily budget)
  * CORS only for the GitHub Pages origin; bearer tokens, no cookies (works on iPhone Safari)
  * guests see and control only their own runs; vault, activity journal and guest admin are admin-only
  * the client IP comes from Cloudflare's CF-Connecting-IP / the edge's X-Forwarded-For entry on Render
"""

import argparse
import json
import os
import signal
import sys
import threading
import time

from access import GuestBook, Limiter, Lockout, Sessions, client_ip
from providers import configured
from runtime import RunLimitError, storage
from serve import Handler, dispatch, map_keys, server
from serve_space import make_store

DEFAULT_ORIGIN = "https://morgandev-e.github.io"
GUEST_OPS = {"start", "preview", "get", "list", "cancel", "resume", "delete", "health", "source_preview", "source_approve"}
RUN_OPS = {"get", "cancel", "resume", "delete", "source_preview", "source_approve"}
LIMITS = {
    "ip": (240, 60),            # any request, per client IP per minute
    "unlock_ip": (20, 60),      # unlock attempts per IP per minute (lockout handles guessing)
    "session": (120, 60),       # API calls per session per minute
    "start_guest": (30, 3600),  # model runs per guest per hour
    "start_admin": (300, 3600),
}


def env_int(env, name, default):
    try:
        return int(env.get(name, default))
    except ValueError:
        return default


class PublicHandler(Handler):
    timeout = 30

    # --- plumbing -------------------------------------------------------------------------
    def ip(self):
        return client_ip(self.headers, self.client_address[0], self.server.proxy_mode)

    def cors_ok(self):
        return self.headers.get("Origin") in self.server.origins

    def end_headers(self):
        origin = self.headers.get("Origin") if self.headers else None
        if origin and origin in self.server.origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Expose-Headers", "Retry-After")
        if self.server.https:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        super().end_headers()

    def deny(self, status, message="", retry=0):
        self.retry_after = retry
        body = json.dumps({"error": message}).encode() if message else b""
        return self.reply(status, body)

    def send_header(self, name, value):
        super().send_header(name, value)
        if name == "Content-Length" and getattr(self, "retry_after", 0):
            super().send_header("Retry-After", str(self.retry_after))

    def host_ok(self):
        return not self.server.public_host or self.headers.get("Host") == self.server.public_host

    def limited(self, key, name):
        ok, retry = self.server.limiter.allow(key, *self.server.limits[name])
        return None if ok else retry

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 40000:
            raise ValueError
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError
        return data

    # --- HTTP verbs -----------------------------------------------------------------------
    def do_OPTIONS(self):
        if not self.host_ok() or not self.cors_ok() or self.path not in ("/core", "/unlock"):
            return self.reply(403)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path == "/healthz":
            return self.reply(200, b'{"ok":true}')
        if self.path == "/":
            return self.reply(200, json.dumps({"service": "aqua-core", "ui": self.server.ui_url}).encode())
        return self.reply(404)

    def do_POST(self):
        self.retry_after = 0
        ip = self.ip()
        if not self.host_ok() or not self.cors_ok():
            return self.reply(403)
        retry = self.limited("ip:" + ip, "ip")
        if retry:
            return self.deny(429, "Too many requests. Wait a minute.", retry)
        if self.path == "/unlock":
            return self.unlock(ip)
        if self.path == "/core":
            return self.core(ip)
        return self.reply(404)

    # --- unlock ---------------------------------------------------------------------------
    def unlock(self, ip):
        srv = self.server
        wait = srv.lockout.blocked(ip)
        if wait:
            return self.deny(429, "Too many wrong codes. Unlocking is paused for %d minutes." % max(1, (wait + 59) // 60), wait)
        retry = self.limited("unlock:" + ip, "unlock_ip")
        if retry:
            return self.deny(429, "Too many attempts. Wait a minute.", retry)
        try:
            code = self.body().get("code")
        except (ValueError, KeyError, TypeError, RecursionError):
            return self.reply(400)
        if not isinstance(code, str) or not 0 < len(code) <= 200:
            return self.reply(400)
        role, gid = None, ""
        if srv.admin_check(code):
            role = "admin"
        else:
            gid = srv.guests.check(code)
            role = "guest" if gid else None
        if not role:
            locked = srv.lockout.fail(ip)
            if locked:
                return self.deny(429, "Too many wrong codes. Unlocking is paused for 15 minutes.", srv.lockout.duration)
            return self.deny(403, "That code didn't work.")
        srv.lockout.succeed(ip)
        token, exp = srv.sessions.issue(role, gid)
        if gid:
            srv.guests.touch(gid)
        label = "Morgan (admin)" if role == "admin" else srv.guests.label(gid)
        self.reply(200, json.dumps({"token": token, "role": role, "label": label, "expires": exp}).encode())

    # --- API ------------------------------------------------------------------------------
    def session(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None
        s = self.server.sessions.verify(auth[7:])
        if not s or (s["r"] == "guest" and not self.server.guests.active(s.get("g", ""))):
            return None
        return s

    def core(self, ip):
        srv = self.server
        s = self.session()
        if not s:
            return self.reply(403)
        who = s["r"] + ":" + (s.get("g") or "admin")
        retry = self.limited("session:" + who, "session")
        if retry:
            return self.deny(429, "Too many requests. Wait a minute.", retry)
        rt = srv.runtime
        op = None
        try:
            data = self.body()
            op = data["op"]
            if s["r"] == "admin" and op in ("guest_issue", "guest_list", "guest_revoke"):
                if op == "guest_issue":
                    result = srv.guests.issue(data.get("label"))
                elif op == "guest_revoke":
                    result = srv.guests.revoke(data.get("guest"))
                else:
                    result = srv.guests.listing()
                return self.reply(200, json.dumps(result).encode())
            guest = s["r"] == "guest"
            gid = s.get("g", "")
            if guest:
                if op not in GUEST_OPS:
                    return self.reply(403)
                if op in RUN_OPS and not srv.guests.owns(gid, data.get("id")):
                    return self.reply(403)
            if op in ("start", "resume"):
                retry = self.limited("start:" + who, "start_guest" if guest else "start_admin")
                if not retry and guest:
                    ok, retry = srv.limiter.allow("start:all-guests", srv.guest_daily, 86400)
                if retry:
                    return self.deny(429, "Run limit reached for now. Try again later.", retry)
            result = dispatch(rt, data)
            if guest:
                srv.guests.touch(gid)
                if op == "start" and isinstance(result, str):
                    srv.guests.own(gid, result)
                elif op == "list":
                    mine = srv.guests.runs(gid)
                    result = [r for r in result if r.get("id") in mine]
            if op == "health":
                result["access"] = {"role": s["r"], "label": "Morgan (admin)" if not guest else srv.guests.label(gid)}
                if guest:
                    result["storage"] = None
        except RunLimitError as error:
            return self.reply(409, json.dumps({"error": str(error), "code": "run_limit", "storage": storage(rt.store.count())}).encode())
        except ValueError as error:
            msg = str(error)
            return self.reply(400, json.dumps({"error": msg}).encode() if msg and len(msg) < 120 and op in ("guest_issue", "guest_revoke") else b"")
        except (KeyError, TypeError, RecursionError, OverflowError):
            return self.reply(400)
        self.reply(200, json.dumps(result).encode())


def build(args, env=os.environ, store=None, guests=None, clock=None):
    code = env.get("AQUA_ADMIN_CODE", "")
    if len(code) < 24:
        sys.exit("AQUA_ADMIN_CODE is missing or shorter than 24 characters: refusing to start without the access lock.")
    origins = {o.strip().rstrip("/") for o in env.get("AQUA_ALLOWED_ORIGIN", DEFAULT_ORIGIN).split(",") if o.strip()}
    if "*" in origins:
        sys.exit("AQUA_ALLOWED_ORIGIN must list exact origins, not '*'.")
    store = store or make_store(env)
    if guests is None:
        if env.get("FIREBASE_SERVICE_ACCOUNT_JSON") and getattr(store, "client", None) is not None:
            guests = GuestBook(collection=store.client.collection(env.get("AQUA_GUEST_COLLECTION", "aqua_guests")))
        else:
            from pathlib import Path
            folder = Path.home() / ".aqua-core"
            folder.mkdir(mode=0o700, exist_ok=True)
            guests = GuestBook(path=folder / "guests.json")
    public_host = env.get("AQUA_PUBLIC_HOST") or env.get("RENDER_EXTERNAL_HOSTNAME") or ""
    http = server(None, args.port, args.model, args.web, configured(args.provider), args.fallback, args.retry,
                  store=store, bind=args.bind, token=code, host=public_host or None, origin=sorted(origins)[0], handler=PublicHandler)
    http.public_host = public_host
    http.origins = origins
    http.https = bool(env.get("RENDER") or env.get("AQUA_HTTPS"))
    http.proxy_mode = env.get("AQUA_TRUST_PROXY", "render" if env.get("RENDER") else "none")
    http.ui_url = env.get("AQUA_UI_URL", "https://morgandev-e.github.io/aqua-ai/")
    http.sessions = Sessions(code)
    http.admin_check = lambda given: __import__("hmac").compare_digest(given.strip().encode(), code.encode())
    http.guests = guests
    http.limiter = Limiter()
    http.lockout = Lockout()
    http.limits = dict(LIMITS)
    http.guest_daily = env_int(env, "AQUA_GUEST_DAILY_RUNS", 150)
    return http, store


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--web", action="store_true")
    parser.add_argument("--provider", action="append", default=[], metavar="NAME,MODEL,CAPS")
    parser.add_argument("--model")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "10000")))
    parser.add_argument("--fallback", action="store_true")
    parser.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    print("Keys available:", ", ".join(map_keys()) or "none", flush=True)
    http, store = build(args)
    # Names and counts only. Codes, tokens and keys are never printed.
    print("Aqua Core API on %s:%d | origins=%s | proxy=%s | store=%s | guests=%s (%d) | runs=%d | providers=%d"
          % (args.bind, http.server_port, ",".join(sorted(http.origins)), http.proxy_mode, getattr(store, "backend", "sqlite"),
             http.guests.backend, len(http.guests.guests), store.count(), len(http.runtime.adapters)), flush=True)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=http.shutdown, daemon=True).start())
    try:
        http.serve_forever()
    finally:
        flush = getattr(store, "flush", None)
        if flush:
            flush()
        http.server_close()
