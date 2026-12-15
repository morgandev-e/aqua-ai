"""Aqua Core on a Hugging Face Space (Docker, port 7860). Run: python core/serve_space.py

Differences from the private local launcher (serve.py), and nothing else:
  * binds 0.0.0.0 and accepts the Space's public host name (SPACE_HOST, set by Hugging Face)
  * the access lock stays ON: the unlock code comes from the AQUA_ADMIN_CODE secret and is never printed
  * runs are saved in Firestore (when FIREBASE_SERVICE_ACCOUNT_JSON is set) because the Space disk is temporary
  * adds /healthz (no data) and lets huggingface.co embed the page; every other security header is unchanged
"""

import argparse
import os
import signal
import sys
import threading
from pathlib import Path

from providers import configured
from runtime import Store
from serve import Handler, server

FRAME_ANCESTORS = "'self' https://huggingface.co https://*.huggingface.co"


class SpaceHandler(Handler):
    def do_GET(self):
        if self.path == "/healthz":
            return self.reply(200, b'{"ok":true}')
        return super().do_GET()

    def send_header(self, name, value):
        if name == "X-Frame-Options":
            return  # frame-ancestors below is the modern, stricter equivalent
        if name == "Content-Security-Policy":
            value = value.replace("frame-ancestors 'none'", "frame-ancestors " + FRAME_ANCESTORS)
        super().send_header(name, value)

    def end_headers(self):
        super().send_header("Strict-Transport-Security", "max-age=31536000")
        super().end_headers()


def make_store(env=os.environ, client=None, log=print):
    """Firestore when the service-account secret is present, otherwise the local SQLite store."""
    if client is not None or env.get("FIREBASE_SERVICE_ACCOUNT_JSON"):
        from firestore_store import COLLECTION, FirestoreStore, make_client

        return FirestoreStore(client or make_client(env), env.get("AQUA_FIRESTORE_COLLECTION", COLLECTION), log=log)
    folder = Path.home() / ".aqua-core"
    folder.mkdir(mode=0o700, exist_ok=True)
    return Store(folder / "runs.db")


def build(args, env=os.environ, store=None):
    code = env.get("AQUA_ADMIN_CODE", "")
    if len(code) < 24:
        sys.exit("AQUA_ADMIN_CODE secret is missing or too short: refusing to start without the access lock.")
    host = env.get("SPACE_HOST") or env.get("AQUA_PUBLIC_HOST")
    if not host:
        sys.exit("SPACE_HOST is not set (Hugging Face sets it); set AQUA_PUBLIC_HOST for other hosts.")
    store = store or make_store(env)
    http = server(
        None, args.port, args.model, args.web, configured(args.provider),
        store=store, bind=args.bind, token=code, host=host, origin=("http://" if host.startswith(("127.0.0.1", "localhost")) else "https://") + host, handler=SpaceHandler,
    )
    return http, store


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--web", action="store_true")
    parser.add_argument("--provider", action="append", default=[], metavar="NAME,MODEL,CAPS")
    parser.add_argument("--model")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    os.umask(0o077)
    http, store = build(args)
    # Names and counts only. The admin code and keys are never printed.
    print(
        "Aqua Core ready on %s:%d for %s | store=%s | runs loaded=%d | providers=%d"
        % (args.bind, http.server_port, http.host, getattr(store, "backend", "sqlite"), store.count(), len(http.runtime.adapters)),
        flush=True,
    )
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=http.shutdown, daemon=True).start())
    try:
        http.serve_forever()
    finally:
        flush = getattr(store, "flush", None)
        if flush:
            flush()
        http.server_close()
