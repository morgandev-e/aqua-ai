import copy
import json
import unittest
from unittest.mock import patch
import code_repair as rp
from runtime import Runtime, Store
from runtime_test import finish
from engineering_test import REPAIR

def run(d):
    body=json.dumps(d)
    parsed=rp.parse(body);i={k:parsed[k] for k in ("code","tests")}
    baseline=rp.check(i["code"],i["tests"])
    candidate=rp.search(i,baseline)
    return rp.verify(body,i,baseline,candidate)

class RepairPropertyTests(unittest.TestCase):
    def test_commutative_fix(self):
        d=dict(REPAIR,properties=["commutative"])
        result=run(d)
        self.assertEqual(result["status"],"accepted")
        self.assertEqual(result["properties"][0]["counts"],{"pass":21,"fail":0,"inconclusive":0})
        self.assertIn("Explicit property checks",rp.report(json.dumps(d),result))

    def test_property_rejects_even_when_examples_pass(self):
        d={"code":"def f(a,b): return a + b",
           "tests":[{"args":[2,1],"expected":1},{"args":[5,2],"expected":3},{"args":[4,3],"expected":1}],
           "held_out":[{"args":[7,2],"expected":5}],"properties":["commutative"]}
        result=run(d)
        self.assertEqual(result["status"],"property_rejected")
        self.assertTrue(all(x["pass"] for x in result["training"]+result["held_out"]))
        self.assertNotIn("patch",result)
        self.assertGreater(result["properties"][0]["counts"]["fail"],0)
        self.assertNotIn("Candidate source:",rp.report(json.dumps(d),result))

    def test_unchanged_and_property_failure(self):
        d={"code":"def f(n):return n*n","tests":[{"args":[2],"expected":4},{"args":[3],"expected":9}],
           "held_out":[{"args":[4],"expected":16}],"properties":["even","odd","nondecreasing"]}
        r=run(d)
        self.assertEqual(r["status"],"property_rejected")
        self.assertEqual([x["counts"]["fail"] for x in r["properties"]],[0,3,3])

    def test_bounded_uncertainty(self):
        d={"code":"def f(n):return n*1000000000000","tests":[{"args":[0],"expected":0},{"args":[1],"expected":1000000000000}],
           "held_out":[{"args":[-1],"expected":-1000000000000}],"properties":["odd"]}
        r=run(d)
        self.assertEqual(r["status"],"property_inconclusive")
        self.assertGreater(r["properties"][0]["counts"]["inconclusive"],0)

    def test_ambiguous_discrimination(self):
        d={"code":"def f(n): return n > 18",
           "tests":[{"args":[18],"expected":True},{"args":[17],"expected":False}],
           "held_out":[{"args":[19],"expected":True}]}
        r=run(d)
        self.assertEqual(r["status"],"ambiguous")
        self.assertNotIn("patch",r)
        # >=18 and >17 are equivalent for integer input; no fake counterexample.
        self.assertEqual(r["discriminating_examples"],[])
        # a+b and a*b both fit at (2,2) and (0,0) but differ elsewhere.
        d={"code":"def f(a,b): return a - b",
           "tests":[{"args":[2,2],"expected":4},{"args":[0,0],"expected":0}],
           "held_out":[{"args":[1,1],"expected":2}]}
        r=run(d)
        self.assertEqual(r["status"],"ambiguous")
        self.assertTrue(r["discriminating_examples"])
        forbidden={tuple(x["args"]) for x in d["tests"]+d["held_out"]}
        for item in r["discriminating_examples"]:
            self.assertNotIn(tuple(item["args"]),forbidden)
            self.assertGreater(item["groups"],1)
            self.assertNotIn("expected",item)
            self.assertEqual(sum(p["candidate_count"] for p in item["predictions"])+item["unresolved"],r["passing_candidates"])
        self.assertNotIn("Candidate source:",rp.report(json.dumps(d),r))

    def test_invalid_properties_and_tamper(self):
        for p in (["odd"],["commutative","commutative"],["wrong"],"commutative",[{}]):
            with self.assertRaises(ValueError):rp.parse(json.dumps(dict(REPAIR,properties=p)))
        d=dict(REPAIR,properties=["commutative"]);r=run(d)
        r["patch"]["code"]="def add(a,b): return 0"
        with self.assertRaises(ValueError):rp.step("repair_report",json.dumps(d),{"repair_verify":rp.dump(r)})

    def test_runtime(self):
        d=dict(REPAIR,properties=["commutative"])
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("code-repair: "+json.dumps(d),"Aqua"))
        self.assertEqual(r["state"],"complete",r)
        self.assertEqual(r["model_calls"],0)
        self.assertIn("commutative",r["result"])
        self.assertIn("ACCEPTED",r["result"])
