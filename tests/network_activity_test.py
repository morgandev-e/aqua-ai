"""Live Network view: activity journal and the authenticated /core "activity" op."""
import json, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from activity import Activity, TYPES, place
from runtime import Runtime, Store
from serve import server
from skills import ROLES


def finish(rt, key):
    for _ in range(1000):
        if key not in rt.active:
            return rt.snapshot(key)
        time.sleep(.01)
    raise AssertionError("timeout")


class JournalTests(unittest.TestCase):
    def test_schema_and_cursor(self):
        a = Activity(size=3)
        for i in range(5):
            a.emit("file_move", run="r", source="research.web", target="core", file="f%d" % i, bytes=i)
        out = a.since(0)
        self.assertEqual(out["cursor"], 5)
        self.assertEqual([e["seq"] for e in out["events"]], [3, 4, 5])
        e = out["events"][-1]
        self.assertEqual(set(e), {"seq", "ts", "type", "run", "agent", "role", "from", "to", "file", "bytes", "ms", "status", "detail"})
        self.assertEqual(e["from"], {"dept": "research", "room": "research.web"})
        self.assertEqual(e["to"], {"dept": "core", "room": "core"})
        self.assertEqual(a.since(4)["events"][0]["seq"], 5)
        self.assertEqual(a.since(5)["events"], [])
        self.assertTrue(a.since(1)["truncated"])
        with self.assertRaises(ValueError):
            a.emit("teleport")
        with self.assertRaises(ValueError):
            a.since(-1)
        self.assertEqual(place(""), {"dept": "core", "room": "core"})
        self.assertIn("agent_move", TYPES)


class RuntimeActivityTests(unittest.TestCase):
    def test_real_run_emits_agent_and_file_hops(self):
        rt = Runtime(Store(":memory:"))
        self.addCleanup(rt.pool.shutdown)
        run = finish(rt, rt.start("calculate: (3+2)*4", "Deep"))
        self.assertEqual(run["state"], "complete", run)
        events = rt.activity.since(0)["events"]
        types = [e["type"] for e in events]
        self.assertEqual(types[0], "run_start")
        self.assertEqual(types[-1], "run_end")
        self.assertEqual(events[-1]["status"], "complete")
        steps = [e for e in run["events"]]
        starts = [e for e in events if e["type"] == "step_start"]
        self.assertEqual(len(starts), len(steps))
        agents = [e for e in events if e["type"] == "agent_move"]
        self.assertEqual(len(agents), 2 * len(steps))  # dispatched and returned
        for step in steps:
            out = [e for e in agents if e["detail"] == step["step"] and e["to"]["room"] == step["room"]]
            back = [e for e in agents if e["detail"] == step["step"] and e["to"]["room"] == "core"]
            self.assertEqual(len(out), 1)
            self.assertEqual(len(back), 1)
            self.assertEqual(out[0]["from"]["dept"], "core")
            self.assertEqual(out[0]["agent"], step["step"] + "@" + run["id"][:8])
        files = [e for e in events if e["type"] == "file_move"]
        handoffs = [e for e in files if e["status"] == "handoff"]
        self.assertEqual(len(handoffs), sum(len(s["dependencies"]) for s in steps))
        for f in handoffs:
            dep = f["file"][:-4]
            self.assertEqual(f["from"]["room"], ROLES[dep][0])
            self.assertIsInstance(f["bytes"], int)
        self.assertTrue(all(e["run"] == run["id"] for e in events))
        seqs = [e["seq"] for e in events]
        self.assertEqual(seqs, sorted(seqs))


class FailureRoutingTests(unittest.TestCase):
    def test_failed_step_routes_error_to_debugging(self):
        def boom(*args):
            raise RuntimeError("simulated step failure")
        rt = Runtime(Store(":memory:"), dispatch=boom)
        self.addCleanup(rt.pool.shutdown)
        run = finish(rt, rt.start("calculate: 1+1", "Surge"))
        self.assertEqual(run["state"], "failed")
        events = rt.activity.since(0)["events"]
        errors = [e for e in events if e["type"] == "error"]
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["to"], {"dept": "debug", "room": "debug.reproduce"})
        self.assertEqual(errors[0]["from"]["room"], run["events"][0]["room"])
        self.assertEqual(events[-1]["type"], "run_end")
        self.assertEqual(events[-1]["status"], "failed")
        self.assertIn("failed", {e["status"] for e in events if e["type"] == "step_end"})


class ActivityHttpTests(unittest.TestCase):
    def test_endpoint_requires_token_and_returns_events(self):
        with tempfile.TemporaryDirectory() as folder:
            http = server(Path(folder) / "t.db", 0)
            threading.Thread(target=http.serve_forever, daemon=True).start()
            self.addCleanup(http.server_close)
            self.addCleanup(http.shutdown)
            base = "http://" + http.host

            def post(body, token=http.token):
                req = urllib.request.Request(base + "/core", data=json.dumps(body).encode(), method="POST",
                                             headers={"Content-Type": "application/json", "Origin": base,
                                                      "Authorization": "Bearer " + token})
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.loads(r.read())

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post({"op": "activity", "since": 0}, token="wrong")
            self.assertEqual(ctx.exception.code, 403)
            empty = post({"op": "activity", "since": 0})
            self.assertEqual(empty["events"], [])
            self.assertEqual(empty["active"], 0)
            rt = http.runtime
            finish(rt, rt.start("calculate: 2+2", "Surge"))
            data = post({"op": "activity", "since": 0})
            self.assertGreater(data["cursor"], 0)
            self.assertIn("agent_move", {e["type"] for e in data["events"]})
            self.assertEqual(post({"op": "activity", "since": data["cursor"]})["events"], [])
            with self.assertRaises(urllib.error.HTTPError) as bad:
                post({"op": "activity", "since": "x"})
            self.assertEqual(bad.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
