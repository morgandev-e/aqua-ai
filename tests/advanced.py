"""Offline acceptance cases. External protocols are exercised only through fakes."""

import os
os.environ.setdefault("AQUA_VISUALS", "off")  # these cases count provider calls; visuals add planning calls
from runtime_test import finish
from unittest.mock import patch
import json, random, unittest
from runtime import Runtime, Store
from skills import plan, ROLES, work
from router import validate
from providers import ExternalAdapter
from network import research


class Advanced(unittest.TestCase):
    def setUp(self):
        self.rt = Runtime(Store(":memory:"))

    def run_job(self, text, **kwargs):
        result = finish(self.rt, self.rt.start(text, **kwargs))
        self.assertEqual(result["state"], "complete", result)
        return result

    def test_intents(self):
        cases = {
            "Would you summarize these meeting notes: Revenue rose 5%.": "document",
            "Give me the key points from this text: A test": "document",
            "Can you plot these values 1, 3, 9?": "graph",
            "Show the source for core/runtime.py": "source",
            "Audit accessibility of this markup: <img>": "access",
            "Find papers about steam": "web",
            "How far is it from 0,0 to 0,90?": "map",
            "What can you do?": "manifest",
            "Find PDF in the catalog": "lookup",
            "Which tools are available?": "manifest",
            "Tell me about the year 1945": "answer",
            "Do not search the web for this": "answer",
            "Build a calculator": "project",
            "Can you debug this function: if x": "syntax",
            "Could you work out 24 divided by 3?": "math",
            "How much is 45% of 20?": "math",
            "What is the capital of France?": "answer",
            "Add up these rows:\nX,Y\n1,2": "table",
        }
        for q, target in cases.items():
            with self.subTest(q=q):
                self.assertEqual(plan(q, "Deep")[0], target)

    def test_math(self):
        rng = random.Random(733)
        for _ in range(100):
            a, b, c = [rng.randint(1, 999) for _ in range(3)]
            r = self.run_job(f"What is ({a} plus {b}) times {c}?", temporary=True)
            self.assertEqual(int(r["result"]), (a + b) * c)
        self.assertEqual(self.rt.snapshot(), [])
        self.assertEqual(self.rt.store.db.execute("select count(*) from runs").fetchone()[0], 0)

    def test_independent(self):
        yes = self.run_job("All cats are mammals. All mammals are animals. Are all cats animals?")
        self.assertTrue(yes["result"].startswith("Yes"))
        self.assertIn(
            "Unknown", self.run_job("All birds are animals. Are all animals birds?")["result"]
        )
        self.assertIn("10007.54 km", self.run_job("Distance between 0,0 and 0,90")["result"])
        self.assertIn("Value = 0.3", self.run_job("csv: A,Value\nx,0.1\ny,0.2")["result"])
        for k, body, wrong in [
            ("math", "4*3", "11"),
            ("logic", "All birds are animals. Are all birds animals?", "Unknown"),
            ("graph", "1,2", "1 █\n2 █"),
            ("map", "1,2", "wrong"),
            ("table", "Value\n12", "Value = 13"),
        ]:
            with self.assertRaises(ValueError):
                work("verify", k, body, {k: wrong}, None, "Surge", None)

    def test_plan(self):
        for bad in [
            {},
            {"fake": []},
            {"plan": ["plan"]},
            {"math": [], "map": []},
            {"map": ["graph"], "graph": ["map"]},
            {"build": [], "tests": ["build", "build"]},
        ]:
            with self.assertRaises(ValueError):
                validate(bad, ROLES)
        a = self.run_job("Build a dark calculator with design research and tests")
        self.assertIn("patterns", a["tasks"])
        self.assertNotIn("patterns", self.run_job("Build a calculator")["tasks"])
        self.assertIn("03-06", a["result"])
        self.assertIn(
            "syntax rechecked", self.run_job("Debug Python: if True\n    print(123)")["result"]
        )
        self.assertNotIn("diagnose", self.run_job("python: print(123)")["tasks"])

    def test_deny(self):
        self.assertTrue(self.rt.preview("web: photosynthesis", "Deep")["blocked"])
        with self.assertRaises(ValueError):
            self.rt.start("web: photosynthesis")
        with self.assertRaises(ValueError):
            ExternalAdapter("openrouter", "a/b", ["text"], "dummy")
        for q in ["csv: Cost\n2\nbad", "source: ../secret", "math: 999**9999", "map: 185,0"]:
            self.assertEqual(finish(self.rt, self.rt.start(q))["state"], "failed")

    def test_research(self):
        item = {
            "DOI": "10.1111/test",
            "title": ["Impact of water on seeds"],
            "issued": {"date-parts": [[2022]]},
        }
        q = "Find papers about water"
        self.rt.web = True

        def reply(url, stop):
            return {"message": {"items": [item]} if "?" in url else item}

        with patch("network.transfer", side_effect=reply) as tr:
            info = self.rt.preview(q, "Surge")
            with self.assertRaises(ValueError):
                self.rt.start(q + "x", ticket=info["ticket"])
            self.assertEqual(tr.call_count, 0)
            info = self.rt.preview(q, "Surge")
            r = self.run_job(q, ticket=info["ticket"])
            self.assertIn("https://doi.org/10.1111/test", r["result"])
            self.assertEqual(tr.call_count, 2)
            with self.assertRaises(ValueError):
                self.rt.start(q, ticket=info["ticket"])
            with patch(
                "network.transfer", return_value={"message": dict(item, title=["Different title"])}
            ):
                with self.assertRaises(ValueError):
                    research("citations", "water", r["artifacts"], lambda: False)

    def test_providers(self):
        for provider, model in [("groq", "a"), ("gemini", "b"), ("openrouter", "org/model:free")]:
            adapter = ExternalAdapter(provider, model, ["code"], "synthetic-key")
            self.rt.adapters = [adapter]
            self.assertTrue(self.rt.preview("Explain a paradox", "Deep", True)["blocked"])
            q = "Write Python code for sorting"
            grant = self.rt.preview(q, "Deep", True)
            self.assertEqual(grant["destination"], provider + "/" + model)
            with self.assertRaises(ValueError):
                self.rt.start(q, "Surge", ticket=grant["ticket"])
            grant = self.rt.preview(q, "Deep", True)
            res = {
                "candidates": [dict(finishReason="STOP", content=dict(parts=[dict(text="ok")]))],
                "choices": [dict(finish_reason="stop", message=dict(content="ok"))],
            }
            with patch("providers.transfer", return_value=res) as post:
                run = self.run_job(q, mode="Deep", ticket=grant["ticket"])
                self.assertEqual(run["model_calls"], 3)
                self.assertEqual(post.call_count, 3)
                self.assertNotIn("synthetic-key", json.dumps(self.rt.store.get(run["id"])))
                self.assertNotIn("synthetic-key", post.call_args.args[0])
                with self.assertRaises(ValueError):
                    self.rt.start(q, "Deep", ticket=grant["ticket"])

    def test_coding(self):
        class Fixture:
            engine = True
            outputs = iter(["def scale(x): return x+3", "def scale(x): return x*3"])

            def generate(self, *args):
                return next(self.outputs)

        self.rt.model = Fixture()
        q = "Write Python to transform input. Tests: scale(4) == 12, scale(-1) == -3"
        r = self.run_job(q)
        self.assertIn("2 supplied examples passed", r["result"])
        self.assertEqual(r["model_calls"], 2)
        self.assertEqual(list(r["tasks"])[-2:], ["repair", "retest"])
        import coding

        for invalid in [
            "import os",
            "def scale(x): return abs(x)",
            "def scale(x): return x**3",
            "def scale(x): return x+3",
            "@other\ndef scale(x): return x*3",
        ]:
            with self.assertRaises(ValueError):
                coding.check(invalid, coding.examples(q))

    def test_offline_coding(self):
        for instruction, expected in [
            ("triple a number", 12),
            ("double x then add 5", 13),
            ("square the input", 16),
            ("subtract 9 from x", -5),
            ("divide by 2", 2),
            ("multiply x by 2 then negate it", -8),
            ("halve x", 2),
            ("cube x", 64),
        ]:
            r = self.run_job(f"Write Python to {instruction}. Tests: scale(4) == {expected}")
            self.assertEqual(r["model_calls"], 0)
            self.assertEqual(r["kind"], "formula")
            self.assertIn("examples passed", r["result"])
        r = finish(self.rt, self.rt.start("Write Python to triple x. Tests: scale(4) == 10"))
        self.assertEqual(r["state"], "failed")
        self.assertNotIn("result", r)

    def test_doc(self):
        body = "AQUA-PDF\n" + json.dumps({"question":"How many units in February?", "total":2, "pages":[
            {"physical":1,"label":"i","text":"Unrelated text"},
            {"physical":2,"label":"1","text":"February volume was 122 units"}]})
        r = self.run_job("document: " + body)
        self.assertIn("Physical PDF page 2", r["result"])
        self.assertNotIn("Unrelated text", r["result"])
        import specialists

        with self.assertRaises(ValueError):
            specialists.check_spans(body, r["artifacts"]["search"].replace("Physical PDF page 2", "Physical PDF page 1"))

    def test_manifest(self):
        self.assertIn("Public research: off", self.run_job("Which tools are available?")["result"])
        self.assertIn("def classify", self.run_job("Show source core/router.py classify")["result"])


if __name__ == "__main__":
    unittest.main()
