"""End-to-end repair assessment decision tests."""
import json
import unittest
from unittest.mock import patch
import behavior as bh
import repair_gate as gate
from behavior_test import analyze, manifest
from runtime import Runtime, Store
from runtime_test import finish

CASES=[{"args":[2,3],"expected":5},{"args":[4,0],"expected":4}]
OLD="def f(a,b): return a-b"
NEW="def f(a,b): return a+b"

class RepairGateTests(unittest.TestCase):
    def test_demonstrated_improvement(self):
        *_,r=analyze(manifest(OLD,NEW,CASES))
        self.assertEqual(r["changes"]["improved"],1)
        self.assertEqual(r["changes"]["retained"],1)
        self.assertEqual(r["repair_assessment"]["decision"],"improvement_on_supplied_cases")
        self.assertEqual(r["repair_assessment"]["static"]["risks"],0)
        self.assertIn("not a verified full-project fix",bh.render(r))

    def test_failed_case_and_no_reproduced_fix(self):
        *_,r=analyze(manifest(NEW,OLD,CASES))
        self.assertEqual(r["repair_assessment"]["decision"],"reject_supplied_case_failure")
        *_,r=analyze(manifest(NEW,NEW,CASES))
        self.assertEqual(r["repair_assessment"]["decision"],"no_reproduced_fix")

    def test_uncovered_changes(self):
        raw=json.loads(manifest(OLD,NEW,CASES))
        raw["before"]["files"]["util.py"]="def g(a): return a"
        raw["after"]["files"]["util.py"]="def g(a): return a+1"
        *_,r=analyze(json.dumps(raw))
        self.assertEqual(r["candidate_status"],"passes_supplied_cases")
        self.assertEqual(r["repair_assessment"]["decision"],"review_uncovered_changes")
        self.assertEqual(r["repair_assessment"]["uncovered_changed_files"],["util.py"])
        raw["after"]["files"]["util.py"]=raw["before"]["files"]["util.py"]
        raw["after"]["external"]=["some_module"]
        *_,r=analyze(json.dumps(raw))
        self.assertEqual(r["repair_assessment"]["decision"],"review_uncovered_changes")
        self.assertTrue(r["repair_assessment"]["external_changed"])

    def test_passing_contract_with_broken_uncovered_caller(self):
        raw=json.loads(manifest(OLD,NEW,CASES))
        raw["before"]["files"].update({"util.py":"def g(a,b=1): return a+b","caller.py":"from util import g\ng(1,2)"})
        raw["after"]["files"].update({"util.py":"def g(a,*,b): return a+b","caller.py":"from util import g\ng(1,2)"})
        *_,r=analyze(json.dumps(raw))
        self.assertEqual(r["candidate_status"],"passes_supplied_cases")
        g=r["repair_assessment"]
        self.assertEqual(g["decision"],"review_static_risk")
        self.assertIn({"path":"caller.py","kind":"call_site_regression"},g["static"]["examples"])

    def test_inconclusive_and_static_unavailable(self):
        with patch.object(bh.rp,"run_vm",return_value=99):
            *_,r=analyze(manifest(OLD,NEW,CASES))
        self.assertEqual(r["repair_assessment"]["decision"],"inconclusive")
        with patch.object(gate.rg,"analyze",side_effect=ValueError("budget")):
            *_,r=analyze(manifest(OLD,NEW,CASES))
        self.assertEqual(r["repair_assessment"]["static"]["state"],"unavailable")
        self.assertEqual(r["repair_assessment"]["decision"],"inconclusive")

    def test_runtime_and_artifact_tampering(self):
        q=manifest(OLD,NEW,CASES)
        d,i,b,a,r=analyze(q)
        r["repair_assessment"]["decision"]="no_reproduced_fix"
        inp={k:bh.pr.dump(v) for k,v in zip(("behavior_intake","behavior_before","behavior_after","behavior_verify"),(i,b,a,r))}
        with self.assertRaises(ValueError):bh.step("behavior_report",q,inp)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        run=finish(rt,rt.start("behavior-review: "+q,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("IMPROVEMENT ON SUPPLIED CASES",run["result"])
        self.assertEqual(len(run["events"]),5)
