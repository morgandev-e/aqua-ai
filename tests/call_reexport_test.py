"""Bounded explicit Python re-export checks, using only trusted fixtures."""
import json
import types
import unittest
from unittest.mock import patch
import regression as rg
import call_sites_checkpoint49 as baseline
from regression_test import analyze,pair
from runtime import Runtime,Store
from runtime_test import finish

OLD="def price(qty,tax=0): return qty+tax"
NEW="def price(qty,*,tax): return qty+tax"
ROUTES=[
    {"relay.py":"from billing import price as quote","main.py":"from relay import quote as f"},
    {"relay.py":"from billing import price as quote","main.py":"import relay as r\nf=r.quote"},
    {"relay.py":"import billing as b\nquote=b.price","main.py":"from relay import quote as f"},
    {"relay.py":"from billing import price as quote","api.py":"from relay import quote as cost","main.py":"from api import cost as f"},
]
CALLS=("f(3)","f(3,2)","f(qty=3)","f(3,tax=2)","f()","f(*[3],**{'tax':1})")

def review(files,updated=None,old=OLD,new=NEW):
    return analyze(pair(dict(files,**{"billing.py":old}),
                        dict(files if updated is None else updated,**{"billing.py":new})))[-1]["call_site_review"]

def actual(route,call,definition):
    modules={}
    def import_fixture(name,*args,**kw):
        return modules[name]
    for path,source in dict([("billing.py",definition),*route.items()]).items():
        module=types.ModuleType(path[:-3])
        module.__dict__["__builtins__"]={"__import__":import_fixture}
        exec(source,module.__dict__) # trusted fixed test fixtures only
        modules[path[:-3]]=module
    try:eval(call,modules["main"].__dict__);return True
    except TypeError:return False

class ReexportTests(unittest.TestCase):
    def test_oracle_and_frozen_baseline(self):
        before=after=tp=fp=fn=0
        for route in ROUTES:
            for call in CALLS:
                expected=actual(route,call,OLD) and not actual(route,call,NEW)
                files=dict(route,**{"main.py":route["main.py"]+"\n"+call})
                with patch.object(rg.call_sites,"collect",baseline.collect):
                    old=review(files)
                new=review(files)
                before+=old["matched_calls"];after+=new["matched_calls"]
                found=bool(new["findings"])
                tp+=found and expected;fp+=found and not expected;fn+=expected and not found
                self.assertEqual(found,expected,(files,call))
        self.assertEqual((before,after,tp,fp,fn),(0,24,12,0,0))

    def test_relative_package_initializer(self):
        before={"pkg/__init__.py":"from .billing import price as quote",
                "pkg/billing.py":OLD,"main.py":"from pkg import quote\nquote(3)"}
        after=dict(before,**{"pkg/billing.py":NEW})
        *_,r=analyze(pair(before,after))
        f=r["call_site_review"]["findings"][0]
        self.assertEqual((f["target"],f["name"],f["path"]),("pkg/billing.py","price","main.py"))

    def test_cycles_and_unknown_abstain(self):
        for relay,extra in (
            ("from api import quote",{"api.py":"from relay import quote"}),
            ("from billing import missing as quote",{}),
            ("from billing import price as quote\nquote=other",{}),
            ("from billing import price as quote\nif flag: quote=other",{}),
            ("from billing import price as quote\nfrom external import *",{}),
            ("def quote(x): return x\nfrom billing import price as quote",{}),
            ("from billing import price as _quote",{}),
        ):
            with self.subTest(relay=relay):
                files=dict(extra,**{"relay.py":relay,"main.py":"from relay import quote as f\nf(3)"})
                self.assertFalse(review(files)["findings"])
                self.assertEqual(review(files)["matched_calls"],0)

    def test_chain_bound(self):
        def chain(n):
            files={}
            target="billing";name="price"
            for i in range(n):
                module=f"relay{i}"
                files[module+".py"]=f"from {target} import {name} as quote"
                target=module;name="quote"
            files["main.py"]=f"from {target} import quote as f\nf(3)"
            return files
        self.assertEqual(len(review(chain(6))["findings"]),1)
        self.assertEqual(review(chain(7))["matched_calls"],0)

    def test_changed_target_and_fixed_caller(self):
        files=dict(ROUTES[0],**{"main.py":ROUTES[0]["main.py"]+"\nf(3)","other.py":OLD})
        updated=dict(files,**{"relay.py":"from other import price as quote"})
        self.assertEqual(review(files,updated)["matched_calls"],0)
        fixed=dict(files,**{"main.py":files["main.py"].replace("f(3)","f(3,tax=0)")})
        self.assertFalse(review(files,fixed)["findings"])

    def test_shift_and_tamper(self):
        files=dict(ROUTES[0],**{"main.py":ROUTES[0]["main.py"]+"\nf(3)"})
        updated=dict(files,**{"main.py":"# shift\n"+files["main.py"]})
        p,d,b,a,r=analyze(pair(dict(files,**{"billing.py":OLD}),dict(updated,**{"billing.py":NEW})))
        f=r["call_site_review"]["findings"][0]
        self.assertEqual((f["before_line"],f["after_line"]),(2,3))
        self.assertEqual(rg.verify(p,d,b,a,r),rg.pr.digest([d,b,a,r]))
        f["target"]="relay.py"
        with self.assertRaises(ValueError):rg.verify(p,d,b,a,r)

    def test_runtime_gate(self):
        from behavior_test import analyze as behavior_analyze,manifest
        files=dict(ROUTES[0],**{"main.py":ROUTES[0]["main.py"]+"\nf(3)"})
        raw=json.loads(manifest("def f(a,b): return a-b","def f(a,b): return a+b",
                                [{"args":[2,3],"expected":5}]))
        raw["before"]["files"].update(dict(files,**{"billing.py":OLD}))
        raw["after"]["files"].update(dict(files,**{"billing.py":NEW}))
        *_,r=behavior_analyze(json.dumps(raw))
        self.assertEqual(r["repair_assessment"]["decision"],"review_static_risk")
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        body=pair(dict(files,**{"billing.py":OLD}),dict(files,**{"billing.py":NEW}))
        run=finish(rt,rt.start("regression-review: "+body,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("Potential unchanged caller regression",run["result"])

if __name__=="__main__":unittest.main()
