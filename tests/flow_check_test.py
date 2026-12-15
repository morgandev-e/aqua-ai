"""Owned, deterministic static-analysis fixtures; never execute submitted source."""
import itertools
import json
import unittest
from unittest.mock import patch
from code_review import inspect,verify
from runtime import Runtime,Store
from runtime_test import finish

FLOW={"local_before_assignment","local_maybe_unassigned"}

def findings(source):
    return [(x["rule"],x["line"]) for x in inspect(source)["findings"] if x["rule"] in FLOW]

class FlowCheckTest(unittest.TestCase):
    def test_read_before_assignment(self):
        self.assertEqual(findings("def f():\n    y=x\n    x=1\n    return y"),[("local_before_assignment",2)])
        self.assertEqual(findings("def f():\n    x: int\n    return x"),[("local_before_assignment",3)])
        self.assertEqual(findings("def f():\n    x += 1\n    return x"),[("local_before_assignment",2)])

    def test_partial_and_joined_assignments(self):
        self.assertEqual(findings("def f(flag):\n    if flag:\n        x=1\n    return x"),[("local_maybe_unassigned",4)])
        self.assertEqual(findings("def f(flag):\n    if flag:\n        x=1\n    else:\n        x=2\n    return x"),[])
        self.assertEqual(findings("def f(flag):\n    if flag:\n        return 0\n    else:\n        x=2\n    return x"),[])

    def test_params_globals_and_tuple_targets(self):
        self.assertEqual(findings("z=3\ndef f(x,/,y=2,*args,k=1,**kw):\n    a,*rest=(x,y,k)\n    return a+rest[0]+z+len(args)+len(kw)"),[])
        self.assertEqual(findings("def f():\n    a,b = b,1\n    return a"),[("local_before_assignment",2)])

    def test_constant_short_circuit(self):
        for code in ("def f():\n    y=False and x\n    x=1\n    return y",
                     "def f():\n    y=1 if True else x\n    x=1\n    return y",
                     "def f():\n    if False:\n        y=x\n    x=1\n    return x"):
            self.assertEqual(findings(code),[])

    def test_unsupported_scopes_abstain(self):
        cases=("def f(flag):\n    for i in []:\n        x=1\n    return x",
               "def f():\n    try:\n        x=1\n    except Exception:\n        pass\n    return x",
               "def f():\n    global x\n    y=x\n    x=1",
               "def f():\n    return [x for x in []]",
               "def f():\n    y=x\n    x=1\n    exec('pass')",
               "def f():\n    obj.x=1\n    return obj.x")
        for code in cases:
            with self.subTest(code=code):self.assertEqual(findings(code),[])

    def test_literal_defects_and_clean_examples(self):
        bad=inspect("x = [1,2][2]\ny = 'hi'[-3]\nz = (1,)()")
        self.assertEqual([(f["rule"],f["line"]) for f in bad["findings"]],
                         [("literal_index_bounds",1),("literal_index_bounds",2),("literal_noncallable",3)])
        clean=inspect("x=[1,2][-2]\ny='hi'[1]\nz=[*others][99]\nw=[1,2][:99]\na=func()")
        self.assertEqual(clean["findings"],[])

    def test_generated_owned_branch_oracles(self):
        # All source text is drawn from fixed internal strings. This test alone
        # invokes these owned functions, not user input or Aqua's review path.
        branches=("pass","x=1","return 7","raise RuntimeError('fixture')")
        for initialized,yes,no in itertools.product((False,True),branches,branches):
            code="def f(flag):\n"+("    x=0\n" if initialized else "")+f"    if flag:\n        {yes}\n    else:\n        {no}\n    return x"
            namespace={}
            exec(compile(code,"<owned branch oracle>","exec"),namespace)
            outcomes=[]
            for flag,branch in ((True,yes),(False,no)):
                try:
                    namespace["f"](flag)
                    if not branch.startswith("return"):outcomes.append("assigned")
                except UnboundLocalError:outcomes.append("unbound")
                except NameError:pass  # no local binding: out of scope for this rule
                except RuntimeError:pass
            expected=[]
            if "unbound" in outcomes:
                expected=[("local_maybe_unassigned" if "assigned" in outcomes else "local_before_assignment",len(code.splitlines()))]
            with self.subTest(initialized=initialized,yes=yes,no=no):
                self.assertEqual(findings(code),expected)

    def test_live_workflow_source_bound_and_no_network(self):
        source="def f(flag):\n    if flag:\n        result=1\n    return result"
        runtime=Runtime(Store(":memory:"))
        try:
            with patch("network._send",side_effect=AssertionError("No network")) as send:
                run=finish(runtime,runtime.start("code-review: "+source,"Aqua"))
                self.assertEqual(run["state"],"complete")
                self.assertEqual(run["model_calls"],0)
                self.assertIn("local_maybe_unassigned",run["result"])
                report=json.loads(run["artifacts"]["code_scan"])
                self.assertEqual(verify(source,report),run["artifacts"]["code_review_verify"])
                report["findings"][0]["line"]=1
                with self.assertRaises(ValueError):verify(source,report)
                send.assert_not_called()
        finally:
            runtime.pool.shutdown(wait=True);runtime.store.db.close()

    def test_project_and_regression_integration(self):
        from regression_test import analyze,pair
        before={"main.py":"from util import f\n","util.py":"def f(flag):\n    x=0\n    if flag:\n        x=1\n    return x"}
        after={"main.py":before["main.py"],"util.py":"def f(flag):\n    if flag:\n        x=1\n    return x"}
        _,_,old,new,report=analyze(pair(before,after))
        self.assertEqual(old["static"]["util.py"]["findings"],[])
        self.assertEqual(new["static"]["util.py"]["findings"][0]["rule"],"local_maybe_unassigned")
        self.assertEqual(report["unmatched_after_findings"],1)
        self.assertTrue(any(s["path"]=="util.py" and s["kind"]=="unmatched_finding" for s in report["signals"]))
        self.assertIn("main.py",report["affected"])
