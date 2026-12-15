"""Checkpoint 2: registry matches executable steps; finance scope and exact results."""
import unittest, random
from decimal import Decimal
from unittest.mock import patch
from runtime_test import finish
from runtime import Runtime, Store
from skills import ROLES, MODEL_STEPS, plan
from providers import ExternalAdapter, LocalModel
import capabilities,knowledge

class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"))
        self.addCleanup(self.rt.pool.shutdown)
    def run_job(self,query):
        p=self.rt.preview(query,"Aqua",external=True)
        self.assertFalse(p["destination"])
        r=finish(self.rt,self.rt.start(query,"Aqua"))
        self.assertEqual(r["state"],"complete",r)
        return r
    def test_every_operation_has_unique_contract(self):
        self.assertTrue(capabilities.validate_registry(ROLES,MODEL_STEPS))
        self.assertEqual(len(ROLES),208)
        self.assertEqual(len({v[0].split(".")[0] for v in ROLES.values()}),12)
        for name in ROLES:
            with self.subTest(name=name):
                c=capabilities.CONTRACTS[name]
                self.assertTrue(c["kinds"])
                for key in capabilities.FIELDS:
                    self.assertGreater(len(c[key]),8)
                self.assertIn(c["limit"],capabilities.describe(name,ROLES))
        with self.assertRaises(RuntimeError):
            capabilities.validate_registry(dict(ROLES,unknown=("ops","Unknown")),MODEL_STEPS)
    def test_preview_and_events(self):
        p=self.rt.preview("Build a calculator with research","Aqua")
        self.assertEqual(len(p["contracts"]),len(p["roles"]))
        self.assertEqual({c["effect"] for c in p["contracts"]},{"local"})
        r=self.run_job("Build a calculator with design research")
        self.assertTrue(r["events"])
        for e in r["events"]:
            self.assertEqual(e["contract"]["effect"],capabilities.CONTRACTS[e["step"]]["effect"])
            self.assertIn("limit",e["contract"])
        self.assertIn("Financial scenario calculator",self.run_job("capabilities: finance")["result"])
        self.assertIn("not independent AI models",self.run_job("capabilities: all")["result"])
        self.assertIn("No callable operation",self.run_job("specialist: Hermes")["result"])
    def test_grants(self):
        a=ExternalAdapter("groq","fixture",["text"],"synthetic-secret")
        for args in [
            ("web","answer","",LocalModel(),False),
            ("web","web","api.crossref.org",LocalModel(),False),
            ("web","web","wrong",LocalModel(),True),
            ("answer","answer","",a,False),
            ("answer","answer","wrong",a,False),
            ("evaluate","web","api.crossref.org",LocalModel(),True),
            ("finance","finance",a.label,a,False),
            ("unknown","math","",LocalModel(),False)
        ]:
            with self.subTest(args=args[:3]),self.assertRaises(PermissionError):
                capabilities.authorize(*args)
        with self.assertRaises(ValueError):
            capabilities.authorize("answer","answer","",LocalModel(),False)
        capabilities.authorize("answer","answer",a.label,a,False)
        capabilities.authorize("web","web","api.crossref.org",LocalModel(),True)
    def test_resume_rejects_mismatched_registered_operation(self):
        r=self.run_job("finance: margin 100 25")
        stored=self.rt.store.get(r["id"])
        stored.update(state="interrupted",tasks={"source":[]},outputs={},events=[])
        self.rt.store.save(stored)
        with patch("skills.ROOT",side_effect=AssertionError("no source read")):
            resumed=finish(self.rt,self.rt.start("",resume=r["id"]))
        self.assertEqual(resumed["state"],"failed")
        self.assertEqual(resumed["model_calls"],0)
        self.assertNotIn("source",resumed["artifacts"])
    def test_registry_preview_enforces_effects(self):
        p=self.rt.preview("Find papers about finance","Aqua")
        self.assertEqual([c["effect"] for c in p["contracts"]],["crossref","crossref","local"])
        self.assertTrue(p["blocked"])
        p=self.rt.preview("What is capital markets theory?","Aqua")
        self.assertTrue(p["usesModel"])
        self.assertTrue(p["blocked"])
    def test_expanded_finance(self):
        self.assertEqual(len(knowledge.CARDS),221)
        self.assertEqual(sum(c["domain"]=="finance" for c in knowledge.CARDS),123)
        self.assertEqual(len(knowledge.FORMATS),14)
        examples=[
            ("current-ratio 300 150","2.00×"),
            ("debt-equity 40 80","0.50×"),
            ("real-return 10 5","4.76%"),
            ("total-return 100 120 5","25.00%"),
            ("wacc 60 40 10 5 25","7.50%"),
            ("break-even 100 12 9","Minimum whole units under these assumptions: 34."),
            ("return-assets 30 200","15.00%"),
            ("portfolio-return 60 8 40 3","6.00%")]
        for q, expected in examples:
            with self.subTest(q=q):
                r=self.run_job("finance: "+q)
                self.assertIn(expected,r["result"])
                self.assertEqual(r["model_calls"],0)
        for q in ["current-ratio 100 0","debt-equity 1 -1","real-return 0 -100","total-return 0 1 1","wacc 60 30 10 5 25","break-even 100 1 2","return-assets 5 0","portfolio-return 10 1 20 2","portfolio-return 100 2 50"]:
            with self.subTest(q=q),self.assertRaises(ValueError):
                knowledge.finance(q)
    def test_250_exact_scenario_cases(self):
        rng=random.Random(20261214)
        for _ in range(125):
            b=rng.randint(1,10000)
            multiplier=rng.randint(1,10)
            self.assertIn(f"{Decimal(multiplier):,.2f}×",knowledge.finance(f"current-ratio {b*multiplier} {b}"))
            weights=rng.randint(1,99)
            expected=rng.randint(-50,50)
            self.assertIn(f"{Decimal(expected):,.2f}%",knowledge.finance(f"portfolio-return {weights} {expected} {100-weights} {expected}"))
if __name__=="__main__":unittest.main()
