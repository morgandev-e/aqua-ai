"""Saved-run store: 1,000-run limit, 90% warning, and a clear (never silent) error at the cap."""
import json, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import runtime
from runtime import RUN_LIMIT, RUN_WARN, RunLimitError, Runtime, Store, storage
from serve import server


def fill(store, n):
    """Insert n placeholder rows into a TEMPORARY test database (never the real store)."""
    with store.db:
        store.db.executemany("INSERT INTO runs VALUES (?,?)",
                             [("t%05d" % i, json.dumps({"id": "t%05d" % i})) for i in range(n)])


def finish(rt, key):
    for _ in range(1000):
        if key not in rt.active:
            return rt.snapshot(key)
        time.sleep(.01)
    raise AssertionError("timeout")


class LimitTests(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(RUN_LIMIT, 1000)
        self.assertEqual(RUN_WARN, 900)
        self.assertEqual(storage(899), dict(saved=899, limit=1000, warnAt=900, warning=False, full=False))
        self.assertTrue(storage(900)["warning"])
        self.assertFalse(storage(999)["full"])
        self.assertTrue(storage(1000)["full"])

    def test_saves_past_old_100_limit_and_warns_at_90_percent(self):
        with tempfile.TemporaryDirectory() as folder:
            rt = Runtime(Store(Path(folder) / "t.db"))
            fill(rt.store, 100)  # the old cap
            finish(rt, rt.start("calculate: 2+2", "Surge"))
            self.assertEqual(rt.store.count(), 101)
            self.assertFalse(rt.health()["storage"]["warning"])
            fill_more = RUN_WARN - rt.store.count()
            with rt.store.db:
                rt.store.db.executemany("INSERT INTO runs VALUES (?,?)",
                                        [("w%05d" % i, "{}") for i in range(fill_more)])
            h = rt.health()["storage"]
            self.assertEqual((h["saved"], h["warning"], h["full"]), (900, True, False))

    def test_cap_raises_clear_error_and_deletes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            rt = Runtime(Store(Path(folder) / "t.db"))
            fill(rt.store, RUN_LIMIT - 1)
            finish(rt, rt.start("calculate: 1+1", "Surge"))  # run 1000 is still saved
            self.assertEqual(rt.store.count(), RUN_LIMIT)
            with self.assertRaises(RunLimitError) as ctx:
                rt.start("calculate: 3+3", "Surge")
            self.assertIn("1000 of 1000", str(ctx.exception))
            self.assertIn("Nothing was deleted", str(ctx.exception))
            self.assertEqual(rt.store.count(), RUN_LIMIT)  # nothing removed
            self.assertTrue(rt.health()["storage"]["full"])
            # temporary (unsaved) runs still work at the cap
            finish(rt, rt.start("calculate: 4+4", "Surge", temporary=True))
            self.assertEqual(rt.store.count(), RUN_LIMIT)

    def test_endpoint_returns_409_with_message_and_health_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            http = server(Path(folder) / "t.db", 0)
            threading.Thread(target=http.serve_forever, daemon=True).start()
            self.addCleanup(http.server_close)
            self.addCleanup(http.shutdown)
            base = "http://" + http.host

            def post(body):
                req = urllib.request.Request(base + "/core", data=json.dumps(body).encode(), method="POST",
                                             headers={"Content-Type": "application/json", "Origin": base,
                                                      "Authorization": "Bearer " + http.token})
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.loads(r.read())

            fill(http.runtime.store, RUN_WARN)
            self.assertTrue(post({"op": "health"})["storage"]["warning"])
            fill_rest = RUN_LIMIT - RUN_WARN
            with http.runtime.store.db:
                http.runtime.store.db.executemany("INSERT INTO runs VALUES (?,?)",
                                                  [("z%05d" % i, "{}") for i in range(fill_rest)])
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post({"op": "start", "request": "calculate: 2+2", "mode": "Surge"})
            self.assertEqual(ctx.exception.code, 409)
            body = json.loads(ctx.exception.read())
            ctx.exception.close()
            self.assertEqual(body["code"], "run_limit")
            self.assertIn("Saved-run limit reached", body["error"])
            self.assertTrue(body["storage"]["full"])
            self.assertEqual(http.runtime.store.count(), RUN_LIMIT)


if __name__ == "__main__":
    unittest.main(verbosity=2)

