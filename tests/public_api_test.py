"""Public (Render) launcher: unlock with admin or per-friend guest codes, signed sessions, lockout,
rate limits, proxy-aware client IPs, CORS for the Pages origin only, guest isolation, guest persistence.
Local stores and fake Firestore only; no model or network calls."""
import argparse, json, secrets, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from access import GuestBook, Limiter, Lockout, Sessions, client_ip, digest, normalize
from runtime import Store
import serve_public

ORIGIN = "https://pages.example"


class Doc:
    def __init__(self, docs, key): self.docs, self.id = docs, key
    def set(self, data): self.docs[self.id] = json.loads(json.dumps(data))
    def to_dict(self): return dict(self.docs[self.id])


class Collection:
    def __init__(self): self.docs = {}
    def document(self, key): return Doc(self.docs, key)
    def stream(self): return [Doc(self.docs, k) for k in list(self.docs)]


def args(**kw):
    return argparse.Namespace(web=False, provider=[], model=None, bind="127.0.0.1", port=0, fallback=False, retry=False, **kw)


class Server:
    def __init__(self, env=None, guests=None):
        self.code = secrets.token_urlsafe(24)
        self.tmp = tempfile.TemporaryDirectory()
        e = {"AQUA_ADMIN_CODE": self.code, "AQUA_ALLOWED_ORIGIN": ORIGIN, "AQUA_TRUST_PROXY": "hops:1"}
        e.update(env or {})
        self.http, _ = serve_public.build(args(), env=e, store=Store(Path(self.tmp.name) / "runs.db"), guests=guests if guests is not None else GuestBook())
        self.url = "http://127.0.0.1:%d" % self.http.server_port
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown(); self.http.server_close(); self.tmp.cleanup()

    def request(self, path, body=None, token=None, origin=ORIGIN, ip="198.51.100.7", method=None):
        headers = {"Content-Type": "application/json", "X-Forwarded-For": ip}
        if origin: headers["Origin"] = origin
        if token: headers["Authorization"] = "Bearer " + token
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data, headers=headers, method=method or ("POST" if data is not None else "GET"))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read(); return r.status, dict(r.headers), json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raw = e.read(); return e.code, dict(e.headers), json.loads(raw) if raw else None

    def unlock(self, code, **kw):
        return self.request("/unlock", {"code": code}, **kw)

    def core(self, token, op, **extra):
        return self.request("/core", dict(extra, op=op), token=token)


def wait(srv, token, key):
    for _ in range(500):
        s, _, run = srv.core(token, "get", id=key)
        if s != 200 or run["state"] != "running": return s, run
        time.sleep(.02)
    raise AssertionError("timeout")


class UnitTests(unittest.TestCase):
    def test_client_ip_modes(self):
        h = {"X-Forwarded-For": "6.6.6.6, 1.1.1.1, 172.70.1.1, 10.0.0.5"}
        self.assertEqual(client_ip(h, "10.9.9.9", "none"), "10.9.9.9")
        self.assertEqual(client_ip(h, "10.9.9.9", "render"), "1.1.1.1")  # spoofed left-most entry ignored
        self.assertEqual(client_ip(dict(h, **{"CF-Connecting-IP": "2.2.2.2"}), "10.9.9.9", "render"), "2.2.2.2")
        self.assertEqual(client_ip({"CF-Connecting-IP": "not-an-ip", "X-Forwarded-For": "x"}, "10.9.9.9", "render"), "10.9.9.9")
        self.assertEqual(client_ip(h, "10.9.9.9", "hops:1"), "10.0.0.5")
        self.assertEqual(client_ip({}, "10.9.9.9", "hops:2"), "10.9.9.9")

    def test_lockout_and_limiter(self):
        now = [0.0]
        lock = Lockout(clock=lambda: now[0])
        for i in range(9): self.assertFalse(lock.fail("a"))
        self.assertTrue(lock.fail("a"))
        self.assertGreater(lock.blocked("a"), 0); self.assertEqual(lock.blocked("b"), 0)
        now[0] += 15 * 60 + 1
        self.assertEqual(lock.blocked("a"), 0)
        lim = Limiter(clock=lambda: now[0])
        self.assertTrue(lim.allow("k", 2, 60)[0]); self.assertTrue(lim.allow("k", 2, 60)[0])
        ok, retry = lim.allow("k", 2, 60); self.assertFalse(ok); self.assertGreater(retry, 0)
        now[0] += 61; self.assertTrue(lim.allow("k", 2, 60)[0])

    def test_sessions_sign_expire_and_rotate(self):
        now = [1000.0]
        s = Sessions("a" * 30, clock=lambda: now[0])
        tok, exp = s.issue("guest", "g1")
        self.assertEqual(s.verify(tok)["g"], "g1")
        payload, sig = tok.split(".")
        self.assertIsNone(s.verify(payload + "." + sig[:-2] + ("AA" if sig[-2:] != "AA" else "BB")))
        self.assertIsNone(Sessions("b" * 30, clock=lambda: now[0]).verify(tok))  # admin code rotated
        now[0] = exp + 1
        self.assertIsNone(s.verify(tok))
        self.assertIsNone(s.verify("garbage")); self.assertIsNone(s.verify(None))

    def test_guestbook_hash_only_and_persists(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "guests.json"
            g = GuestBook(path=path).issue("Sam")
            text = path.read_text()
            self.assertNotIn(g["code"], text); self.assertNotIn(normalize(g["code"]), text)
            self.assertIn(digest(normalize(g["code"])), text)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            again = GuestBook(path=path)
            self.assertEqual(again.check(g["code"].lower()), g["id"])  # case-insensitive, survives restart
            again.revoke(g["id"])
            self.assertIsNone(GuestBook(path=path).check(g["code"]))
            self.assertNotIn("code", json.dumps(GuestBook(path=path).listing()))
        col = Collection()
        g = GuestBook(collection=col).issue("Firestore friend")
        self.assertNotIn(g["code"], json.dumps(col.docs))
        self.assertEqual(GuestBook(collection=col).check(g["code"]), g["id"])  # reload after a Render restart
        with self.assertRaises(ValueError): GuestBook().issue("   ")

    def test_build_refuses_unsafe_config(self):
        with self.assertRaises(SystemExit):
            serve_public.build(args(), env={"AQUA_ADMIN_CODE": "short"}, store=Store(":memory:"), guests=GuestBook())
        with self.assertRaises(SystemExit):  # 18 characters: below the minimum
            serve_public.build(args(), env={"AQUA_ADMIN_CODE": "x" * 18}, store=Store(":memory:"), guests=GuestBook())
        http, _ = serve_public.build(args(), env={"AQUA_ADMIN_CODE": "x" * 19}, store=Store(":memory:"), guests=GuestBook())  # 19 is accepted
        http.server_close()
        with self.assertRaises(SystemExit):
            serve_public.build(args(), env={"AQUA_ADMIN_CODE": "x" * 30, "AQUA_ALLOWED_ORIGIN": "*"}, store=Store(":memory:"), guests=GuestBook())


class HttpTests(unittest.TestCase):
    def setUp(self): self.srv = Server()
    def tearDown(self): self.srv.close()

    def test_cors_only_for_pages_origin(self):
        srv = self.srv
        s, h, _ = srv.request("/core", method="OPTIONS")
        self.assertEqual(s, 204); self.assertEqual(h.get("Access-Control-Allow-Origin"), ORIGIN)
        self.assertIn("Authorization", h.get("Access-Control-Allow-Headers"))
        s, h, _ = srv.request("/core", origin="https://evil.example", method="OPTIONS")
        self.assertEqual(s, 403); self.assertIsNone(h.get("Access-Control-Allow-Origin"))
        s, h, _ = srv.unlock(srv.code, origin="https://evil.example")
        self.assertEqual(s, 403)
        s, h, _ = srv.unlock(srv.code, origin=None)
        self.assertEqual(s, 403)
        self.assertEqual(srv.request("/healthz")[0], 200)
        self.assertEqual(srv.request("/core/serve.py")[0], 404)
        self.assertEqual(srv.request("/index.html")[0], 404)

    def test_admin_unlock_session_and_tamper(self):
        srv = self.srv
        s, _, d = srv.unlock(srv.code)
        self.assertEqual((s, d["role"]), (200, "admin"))
        self.assertNotIn(srv.code, json.dumps(d))
        s, _, h = srv.core(d["token"], "health")
        self.assertEqual((s, h["access"]["role"]), (200, "admin"))
        self.assertEqual(srv.core(None, "health")[0], 403)
        self.assertEqual(srv.core(d["token"][:-3] + "abc", "health")[0], 403)
        self.assertEqual(srv.core(srv.code, "health")[0], 403)  # the raw code is not a session token

    def test_lockout_after_ten_wrong_codes_per_ip(self):
        srv = self.srv
        for i in range(9):
            self.assertEqual(srv.unlock("wrong-%d" % i, ip="203.0.113.9")[0], 403)
        s, h, d = srv.unlock("wrong-9", ip="203.0.113.9")
        self.assertEqual(s, 429); self.assertIn("paused", d["error"]); self.assertTrue(int(h["Retry-After"]) > 0)
        self.assertEqual(srv.unlock(srv.code, ip="203.0.113.9")[0], 429)  # even the right code waits
        self.assertEqual(srv.unlock(srv.code, ip="203.0.113.10")[0], 200)  # other people unaffected

    def test_rate_limits(self):
        srv = self.srv
        srv.http.limits["session"] = (3, 60)
        tok = srv.unlock(srv.code)[2]["token"]
        codes = [srv.core(tok, "health")[0] for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])
        srv.http.limits.update(session=(120, 60), ip=(1, 60))
        srv.http.limiter = Limiter()
        self.assertEqual(srv.request("/core", {"op": "health"}, token=tok, ip="192.0.2.50")[0], 200)
        self.assertEqual(srv.request("/core", {"op": "health"}, token=tok, ip="192.0.2.50")[0], 429)
        self.assertEqual(srv.request("/core", {"op": "health"}, token=tok, ip="192.0.2.51")[0], 200)

    def test_guest_codes_isolation_and_revoke(self):
        srv = self.srv
        admin = srv.unlock(srv.code)[2]["token"]
        s, _, g = srv.core(admin, "guest_issue", label="Sam")
        self.assertEqual(s, 200); self.assertRegex(g["code"], r"^[A-Z2-9]{5}(-[A-Z2-9]{5}){3}$")
        s, _, rows = srv.core(admin, "guest_list")
        self.assertEqual([r["label"] for r in rows], ["Sam"]); self.assertNotIn(g["code"], json.dumps(rows))
        self.assertNotIn("hash", json.dumps(rows))
        s, _, d = srv.unlock(g["code"])
        self.assertEqual((s, d["role"], d["label"]), (200, "guest", "Sam"))
        guest = d["token"]
        mine = srv.core(admin, "start", request="math: 2+2", mode="Surge")[2]
        wait(srv, admin, mine)
        key = srv.core(guest, "start", request="math: 19*23", mode="Surge")[2]
        s, run = wait(srv, guest, key)
        self.assertEqual((s, run["state"]), (200, "complete")); self.assertIn("437", json.dumps(run["result"]))
        self.assertEqual([r["id"] for r in srv.core(guest, "list")[2]], [key])
        self.assertEqual({r["id"] for r in srv.core(admin, "list")[2]}, {key, mine})
        for op, extra in [("get", {"id": mine}), ("delete", {"id": mine}), ("vault_list", {}), ("activity", {}),
                          ("guest_list", {}), ("guest_issue", {"label": "x"}), ("guest_revoke", {"guest": g["id"]})]:
            self.assertEqual(srv.core(guest, op, **extra)[0], 403, op)
        self.assertEqual(srv.core(guest, "health")[2]["access"], {"role": "guest", "label": "Sam"})
        self.assertEqual(srv.core(admin, "guest_revoke", guest=g["id"])[0], 200)
        self.assertEqual(srv.core(guest, "health")[0], 403)          # signed out at once
        self.assertEqual(srv.unlock(g["code"])[0], 403)                # code no longer works
        self.assertEqual(srv.core(admin, "guest_issue", label="")[0], 400)

    def test_guest_daily_budget(self):
        srv = self.srv
        srv.http.guest_daily = 1
        admin = srv.unlock(srv.code)[2]["token"]
        guest = srv.unlock(srv.core(admin, "guest_issue", label="Kim")[2]["code"])[2]["token"]
        self.assertEqual(srv.core(guest, "start", request="math: 1+1", mode="Surge")[0], 200)
        s, h, d = srv.core(guest, "start", request="math: 1+2", mode="Surge")
        self.assertEqual(s, 429); self.assertIn("Retry-After", h)
        self.assertEqual(srv.core(admin, "start", request="math: 1+3", mode="Surge")[0], 200)  # admin unaffected


class StaticSiteTests(unittest.TestCase):
    def test_not_live_build_and_js_guard(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import build_pages, shutil, subprocess
        self.assertRegex((Path(__file__).resolve().parents[1] / "config.js").read_text(), r'apiBase: (null|"https://[a-z0-9-]+\.onrender\.com")')  # null (not live) or the Render service
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(build_pages.build(Path(d) / "site", ""), "")
            html = (Path(d) / "site/index.html").read_text()
            self.assertIn("connect-src 'self';", html)
            self.assertNotIn("onrender.com", html + (Path(d) / "site/config.js").read_text())
        node = shutil.which("node")
        if node:
            out = subprocess.run([node, str(Path(__file__).with_name("public_notlive_test.cjs"))], capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr[-500:])

    def test_pages_build_has_config_csp_and_no_secrets(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import build_pages
        with tempfile.TemporaryDirectory() as d:
            base = build_pages.build(Path(d) / "site", "http://127.0.0.1:9")
            self.assertEqual(base, "http://127.0.0.1:9")
            html = (Path(d) / "site/index.html").read_text()
            self.assertIn('data-public="1"', html); self.assertIn("connect-src 'self' http://127.0.0.1:9;", html)
            self.assertLess(html.index('src="config.js"'), html.index('src="core-connection.js"'))
            names = {p.name for p in (Path(d) / "site").rglob("*")}
            for bad in ("serve.py", "runs.db", "render.yaml", ".env", "AQUA_HANDOFF.md"):
                self.assertNotIn(bad, names)


if __name__ == "__main__":
    unittest.main()
