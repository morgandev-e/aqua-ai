"""Static alias resolution tests. Executable oracle uses only fixed test fixtures."""
import json
import types
import unittest
from unittest.mock import patch
import regression as rg
import call_sites_checkpoint46 as baseline
from regression_test import analyze, pair
from runtime import Runtime, Store
from runtime_test import finish

OLD="def price(qty, tax=0): return qty+tax"
NEW="def price(qty, *, tax): return qty+tax"
PREFIXES=(
    "from billing import price\nf=price",
    "from billing import price as p\nf=p",
    "import billing as b\nf=b.price",
    "import billing as b\nc=b\nf=c.price",
    "from billing import price\nx=f=price",
    "from billing import price\ng: object=price\nf=g",
)
CALLS=("f(3)","f(3,2)","f(qty=3)","f(3,tax=2)","f()","f(*[3],**{'tax':1})")

def review(src, updated=None, old=OLD,new=NEW):
    return analyze(pair({"billing.py":old,"main.py":src},
                        {"billing.py":new,"main.py":src if updated is None else updated}))[-1]["call_site_review"]

def oracle(prefix,call,definition):
    module=types.ModuleType("billing")
    exec(definition,module.__dict__)
    # Replace only the fixture import with a synthetic module.
    def fixture_import(name,*a,**kw):
        assert name=="billing"
        return module
    env={"__builtins__":{"__import__":fixture_import,"object":object}}
    exec(prefix,env)
    try:
        eval(call,env)
        return True
    except TypeError:
        return False

class AliasTests(unittest.TestCase):
    def test_oracle_matrix(self):
        tp=fp=fn=matched=0
        for prefix in PREFIXES:
            for call in CALLS:
                expected=oracle(prefix,call,OLD) and not oracle(prefix,call,NEW)
                src=prefix+"\n"+call
                r=review(src)
                actual=bool(r["findings"])
                matched+=r["matched_calls"]
                tp+=expected and actual;fp+=actual and not expected;fn+=expected and not actual
                self.assertEqual(actual,expected,src)
        self.assertEqual((matched,tp,fp,fn),(36,18,0,0))

    def test_frozen_baseline(self):
        with patch.object(rg.call_sites,"collect",baseline.collect):
            for prefix in PREFIXES:
                for call in CALLS:
                    result=review(prefix+"\n"+call)
                    self.assertEqual(result["matched_calls"],0)
                    self.assertFalse(result["findings"])

    def test_shadowing_and_unknown(self):
        for prefix in ("from billing import price\nf=price\nf=other",
                       "import billing as b\nf=b.missing",
                       "from billing import price\nf=make(price)",
                       "from billing import price\nf,other=price,1",
                       "from billing import price\nf=price\nif flag: f=other",
                       "import billing as b\nf=b.price\nb.price=other",
                       "from billing import price\nf=price\ng=(f:=other)"):
            with self.subTest(prefix=prefix):
                self.assertEqual(review(prefix+"\nf(3)")["matched_calls"],0)

    def test_snapshot_alias_and_address(self):
        src="from billing import price\nf=price\nprice=other\nf(3)"
        r=review(src,"# shift\n"+src)
        self.assertEqual((r["findings"][0]["before_line"],r["findings"][0]["after_line"]),(4,5))
        fixed=src.replace("f(3)","f(3,tax=0)")
        self.assertFalse(review(src,fixed)["findings"])

    def test_local_alias_and_non_export_rebinding(self):
        before=OLD+"\nf=price\nf(3)"
        after=NEW+"\nf=price\nf(3)"
        *_,r=analyze(pair({"local.py":before},{"local.py":after}))
        self.assertEqual(r["call_site_review"]["findings"][0]["target"],"local.py")
        # A public declaration overwritten with another function must not be
        # mistaken for an unchanged direct export.
        self.assertFalse(review("from billing import price\nf=price\nf(3)",
            old=OLD+"\ndef other(x): return x\nprice=other",
            new=NEW+"\ndef other(x): return x\nprice=other")["findings"])

    def test_changed_alias_target_does_not_match(self):
        before={"billing.py":OLD,"other.py":OLD,
                "main.py":"import billing as b\nimport other as o\nf=b.price\nf(3)"}
        after={"billing.py":NEW,"other.py":NEW,
               "main.py":before["main.py"].replace("f=b.price","f=o.price")}
        *_,r=analyze(pair(before,after))
        self.assertEqual(r["call_site_review"]["matched_calls"],0)

    def test_artifact_tamper(self):
        caller=PREFIXES[2]+"\nf(3)"
        p,d,b,a,r=analyze(pair({"billing.py":OLD,"main.py":caller},
                               {"billing.py":NEW,"main.py":caller}))
        self.assertEqual(rg.verify(p,d,b,a,r),rg.pr.digest([d,b,a,r]))
        r["call_site_review"]["findings"][0]["name"]="different"
        with self.assertRaises(ValueError):rg.verify(p,d,b,a,r)

    def test_runtime_and_gate(self):
        from behavior_test import analyze as behavior_analyze, manifest
        caller=PREFIXES[3]+"\nf(3)"
        raw=json.loads(manifest("def f(a,b): return a-b","def f(a,b): return a+b",
                                 [{"args":[2,3],"expected":5}]))
        raw["before"]["files"].update({"billing.py":OLD,"caller.py":caller})
        raw["after"]["files"].update({"billing.py":NEW,"caller.py":caller})
        *_,r=behavior_analyze(json.dumps(raw))
        self.assertEqual(r["repair_assessment"]["decision"],"review_static_risk")
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        body=pair({"billing.py":OLD,"caller.py":caller},{"billing.py":NEW,"caller.py":caller})
        run=finish(rt,rt.start("regression-review: "+body,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("Potential unchanged caller regression",run["result"])

if __name__=="__main__": unittest.main()
