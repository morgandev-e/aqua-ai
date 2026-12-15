"""Run with python core/serve.py. Private, local single-user pilot only."""

import argparse
import json
import mimetypes
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from providers import configured
from runtime import LocalModel, RunLimitError, Runtime, Store, storage
from skills import plan

from catalog import ROOT

# Never serve a file just because someone saved it beside the launcher.
from public_assets import PUBLIC
ASSETS = {"/" + name: ROOT / name for name in PUBLIC if (ROOT / name).resolve() == ROOT / name}


class Handler(BaseHTTPRequestHandler):
    timeout = 12

    def log_message(self, *args):
        pass

    def reply(self, status, data=b"", mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get("Host") == self.server.host

    def do_GET(self):
        if not self.allowed():
            return self.reply(403)
        file = ASSETS.get("/index.html" if self.path == "/" else self.path)
        if not file or file.resolve() != file:
            return self.reply(404)
        data = file.read_bytes()
        if file.name == "index.html":
            data = data.replace(b"<html ", b'<html data-local="1" ')
        self.reply(200, data, mimetypes.guess_type(file.name)[0] or "application/octet-stream")

    def do_POST(self):
        if (
            not self.allowed()
            or self.path != "/core"
            or self.headers.get("Origin") != self.server.origin
            or not secrets.compare_digest(
                self.headers.get("Authorization", "").encode(),
                ("Bearer " + self.server.token).encode(),
            )
        ):
            return self.reply(403)
        rt = self.server.runtime
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 40000:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError
            key = data.get("id")
            op = data["op"]
            if op not in ("start", "list", "health", "activity", "preview", "vault_preview", "vault_save", "vault_list", "vault_delete") and (
                not isinstance(key, str) or len(key) != 32
            ):
                raise ValueError
            if op in ("vault_preview", "vault_save", "vault_list", "vault_delete"):
                with rt.lock:
                    vault = rt.store.vault
                    if op == "vault_preview":
                        result = vault.preview(data["note"])
                    elif op == "vault_save":
                        result = vault.save(data["ticket"], data.get("approve"))
                    elif op == "vault_list":
                        result = vault.list(data.get("query", ""), data.get("includeExpired") is True)
                    else:
                        result = vault.remove(data["id"], data["revision"], data.get("approve"))
            elif op in ("start", "preview"):
                request, mode = data["request"], data["mode"]
                if (
                    mode not in ("Surge", "Deep", "Aqua")
                    or not isinstance(request, str)
                    or not 0 < len(request.strip()) <= 8000
                ):
                    raise ValueError
                if op == "preview":
                    result = rt.preview(request, mode, data.get("external") is True)
                else:
                    ticket = data.get("ticket")
                    if ticket and (
                        not isinstance(ticket, str) or data.get("approveNetwork") is not True
                    ):
                        raise ValueError
                    if (
                        plan(request.strip(), mode)[0] in ("answer", "coding")
                        and not ticket
                        and (data.get("approveModel") is not True or not rt.model.engine)
                    ):
                        raise ValueError
                    result = rt.start(
                        request, mode, ticket=ticket, temporary=data.get("temporary") is True
                    )
            elif op == "source_preview":
                result = rt.source_preview(key)
            elif op == "source_approve":
                result = rt.source_approve(key,data["ticket"],data["choices"],data["metadata"],data.get("approve"))
            elif op == "resume":
                result = rt.start("", resume=key)
            elif op == "cancel":
                result = rt.cancel(key)
            elif op == "delete":
                result = rt.remove(key)
            elif op == "health":
                result = rt.health()
            elif op == "activity":
                result = rt.activity.since(data.get("since", 0), data.get("limit", 500))
                result["active"] = len(rt.active)
            elif op == "list":
                result = rt.snapshot()
            elif op == "get":
                result = rt.snapshot(key)
            else:
                raise ValueError
        except RunLimitError as error:
            # a full store is never silent: the UI shows this exact, key-free message
            return self.reply(409, json.dumps({"error": str(error), "code": "run_limit", "storage": storage(rt.store.count())}).encode())
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
            return self.reply(400)
        self.reply(200, json.dumps(result).encode())


KEY_NAMES = ("GEMINI", "GROQ", "OPENROUTER", "TAVILY", "FINNHUB", "ALPHAVANTAGE", "ODDS")


def map_keys(env=os.environ):
    """Use Morgan's <NAME>_API_KEY variables as Aqua's AQUA_<NAME>_KEY, in this process only.
    Values are never printed, logged or written; returns the names that are available."""
    for name in KEY_NAMES:
        if not env.get("AQUA_" + name + "_KEY") and env.get(name + "_API_KEY"):
            env["AQUA_" + name + "_KEY"] = env[name + "_API_KEY"]
    return [n for n in KEY_NAMES if env.get("AQUA_" + n + "_KEY")]


def server(path, port, model=None, web=False, adapters=(), fallback=False, retry=False, *, store=None, bind="127.0.0.1", token=None, host=None, origin=None, handler=Handler):
    """Defaults are the private local pilot. serve_space.py passes its own store, bind address, public host and admin code."""
    http = ThreadingHTTPServer((bind, port), handler)
    http.host = host or "127.0.0.1:" + str(http.server_port)
    http.origin = origin or "http://" + http.host
    http.token = token or secrets.token_urlsafe(32)
    http.runtime = Runtime(store or Store(path), LocalModel(model), web=web, adapters=adapters, fallback=fallback, retry=retry)
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--web", action="store_true")
    parser.add_argument("--provider", action="append", default=[], metavar="NAME,MODEL,CAPS")
    parser.add_argument("--model")
    parser.add_argument("--port", type=int, default=3741)
    parser.add_argument("--fallback", action="store_true", help="offer the other configured providers as approved fallbacks")
    parser.add_argument("--retry", action="store_true", help="offer up to 2 approved retries on rate limits / 5xx / timeouts")
    args = parser.parse_args()
    print("Keys available:", ", ".join(map_keys()) or "none", flush=True)
    os.umask(0o077)
    folder = Path.home() / ".aqua-core"
    folder.mkdir(mode=0o700, exist_ok=True)
    http = server(folder / "runs.db", args.port, args.model, args.web, configured(args.provider), args.fallback, args.retry)
    print(
        "Open http://" + http.host + "/ and unlock with this temporary code:",
        http.token,
        flush=True,
    )
    http.serve_forever()
