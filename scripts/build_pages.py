#!/usr/bin/env python3
"""Build the static site for GitHub Pages: python scripts/build_pages.py OUT_DIR [--api URL]

Copies only the allow-listed public frontend files (core/public_assets.py) plus config.js, marks the
page as the public build, adds a Content-Security-Policy that lets it talk only to the configured API,
and refuses to finish if anything that looks like a secret ended up in the output."""
import argparse, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
from public_assets import PUBLIC  # noqa: E402

SECRET = re.compile(r"AIza[0-9A-Za-z_\-]{30,}|gsk_[0-9A-Za-z]{20,}|sk-or-[0-9A-Za-z\-]{20,}|\bhf_[A-Za-z0-9]{30,}|\bgh[pousr]_[0-9A-Za-z]{30,}|BEGIN [A-Z ]*PRIVATE KEY|\"type\"\s*:\s*\"service_account\"|tvly-[0-9A-Za-z\-]{10,}")


def api_base(text):
    """'' means not live: apiBase is null/empty, the page makes no API calls and CSP allows only 'self'."""
    m = re.search(r"apiBase\s*:\s*(null|\"([^\"]*)\")", text)
    if not m:
        sys.exit("config.js must set apiBase to null (not live) or an origin like https://aqua-ai.onrender.com")
    value = (m.group(2) or "").rstrip("/")
    if value and not re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d+)?", value):
        sys.exit("config.js apiBase must be null or a bare origin like https://aqua-ai.onrender.com")
    return value


def build(out, api=None):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    config = (ROOT / "config.js").read_text()
    if api is not None:  # "" forces the not-live build
        config = re.sub(r"apiBase\s*:\s*(null|\"[^\"]*\")", 'apiBase: ' + (json.dumps(api) if api else 'null'), config)
    base = api_base(config)
    for name in PUBLIC:
        src = ROOT / name
        dst = out / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    (out / "config.js").write_text(config)
    html = (out / "index.html").read_text()
    csp = ("default-src 'self'; img-src 'self' data: blob:; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
           "connect-src 'self'%s; object-src 'none'; base-uri 'none'; form-action 'none'" % (" " + base if base else ""))
    html = html.replace("<html ", '<html data-local="1" data-public="1" ', 1)
    html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="%s"><meta name="referrer" content="no-referrer">' % csp, 1)
    if '<script src="core-connection.js"></script>' not in html:
        sys.exit("index.html no longer loads core-connection.js; update build_pages.py")
    html = html.replace('<script src="core-connection.js"></script>', '<script src="config.js"></script><script src="core-connection.js"></script>', 1)
    (out / "index.html").write_text(html)
    (out / ".nojekyll").write_text("")
    for f in out.rglob("*"):
        if f.is_file() and f.suffix in (".js", ".mjs", ".html", ".css", ".json", ".svg") and SECRET.search(f.read_text(errors="ignore")):
            sys.exit("Refusing to publish: something that looks like a secret is in " + str(f.relative_to(out)))
    print("Built %d files into %s (API: %s)" % (sum(1 for f in out.rglob("*") if f.is_file()), out, base or "not set -> site shows 'Aqua isn't live yet'"))
    return base


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--api", help="override apiBase for a local test build")
    a = p.parse_args()
    build(a.out, a.api)
