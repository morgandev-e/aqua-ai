"""Controlled fixture functions exercise CPython's actual argument binding."""
import ast
import itertools
import unittest
import call_compat as cc
import regression as rg
from regression_test import analyze, pair
from runtime import Runtime, Store
from runtime_test import finish

PARAMS = [
    "", "a", "a=1", "a, /", "a=1, /, **kw", "a, /, **kw",
    "a, b=1", "a=1, *, b", "*, a=1", "*, a", "*args",
    "**kw", "*args, **kw", "a, /, b=1, *args, c, **kw",
    "a, *, b=1", "b, a=1", "a=1, /, *, b=2", "a, /, b, **kw",
]

def fixture(params):
    # Only the fixed, trusted test strings above are executed.
    src = f"def f({params}): return None"
    env = {}
    exec(src, env)
    return rg.signature(ast.parse(src).body[0]), env["f"]

def accepts(fn, n, keys):
    try:
        fn(*([0]*n), **dict.fromkeys(keys, 0))
    except TypeError:
        return False
    return True

class InterfaceTests(unittest.TestCase):
    def test_binding_oracle(self):
        keys = ("a", "b", "c", "kw", "args", "_unknown")
        shapes = [(n, k) for n in range(5) for i in range(len(keys)+1)
                  for k in itertools.combinations(keys,i)]
        for params in PARAMS:
            sig, fn = fixture(params)
            for n, k in shapes:
                self.assertEqual(cc.rejection(sig,n,k) is None, accepts(fn,n,k),(params,n,k))

    def test_witness_matrix(self):
        keys = ("a", "b", "c", "kw", "args", "_aqua_extra_keyword")
        shapes = [(n,k) for n in range(5) for i in range(len(keys)+1)
                  for k in itertools.combinations(keys,i)]
        fixtures = [fixture(p) for p in PARAMS]
        for (s,f),(t,g) in itertools.product(fixtures,repeat=2):
            actual = any(accepts(f,n,k) and not accepts(g,n,k) for n,k in shapes)
            result=cc.compare(s,t)
            self.assertEqual(bool(result["witnesses"]),actual,(s,t))
            for w in result["witnesses"]:
                self.assertTrue(accepts(f,w["positional"],w["keywords"]))
                self.assertFalse(accepts(g,w["positional"],w["keywords"]))

    def test_report_and_workflow(self):
        before={"a.py":"def quote(price, tax=0): return price+tax"}
        after={"a.py":"def quote(price, *, tax): return price+tax"}
        body=pair(before,after)
        p,d,b,a,r=analyze(body)
        self.assertTrue(r["call_compatibility"][0]["witnesses"])
        self.assertIn("Formerly accepted call shape rejected",rg.render(r))
        self.assertEqual(rg.verify(p,d,b,a,r),rg.pr.digest([d,b,a,r]))
        r["call_compatibility"][0]["witnesses"][0]["positional"]=999
        with self.assertRaises(ValueError):rg.verify(p,d,b,a,r)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        run=finish(rt,rt.start("regression-review: "+body,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertIn("Formerly accepted call shape rejected",run["result"])
        self.assertEqual(run["model_calls"],0)

    def test_widened_signature_and_async(self):
        old={"a.py":"def f(a): pass"}
        new={"a.py":"async def f(a, b=1, **kw): pass"}
        *_,r=analyze(pair(old,new))
        c=r["call_compatibility"][0]
        self.assertFalse(c["witnesses"]);self.assertTrue(c["kind_changed"])
        self.assertIn("no rejected old call shape found",rg.render(r))
        self.assertIn("execution kind changed",rg.render(r))
