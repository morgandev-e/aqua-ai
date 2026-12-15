"""Local regression triage; snapshot imports are only parsed, never executed."""
import copy
import json
import random
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch
import regression as rg
from runtime import Runtime, Store
from runtime_test import finish,server

BODY=(Path(__file__).parent/"fixtures/regression/changes.json").read_text()

def pair(before,after,ext_before=None,ext_after=None):
    return json.dumps({"before":{"files":before,"external":ext_before or []},
                       "after":{"files":after,"external":ext_after or []}})

def analyze(body):
    p=rg.parse(body);delta=rg.changes(p)
    b=rg.analyze(p["before"]);a=rg.analyze(p["after"])
    return p,delta,b,a,rg.compare(p,delta,b,a)

class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"));self.addCleanup(self.rt.pool.shutdown)

    def test_real_regression_workflow(self):
        p,d,b,a,r=analyze(BODY)
        self.assertEqual(d["added"],["added.py"]);self.assertEqual(d["removed"],["legacy.py"])
        self.assertEqual(d["modified"],["bad.py","billing.py","util.py"])
        self.assertEqual(r["matched_findings"],1) # shifted unchanged mutable default
        self.assertEqual(r["unmatched_after_findings"],2)
        self.assertEqual(r["unmatched_before_findings"],0)
        self.assertEqual(r["affected"],["main.py","stable.py"])
        self.assertEqual(r["new_cycle_groups"],[["billing.py","main.py"]])
        self.assertEqual(r["added_edges"],[["billing.py","main.py"]])
        self.assertEqual(r["removed_edges"],[["main.py","legacy.py"]])
        got={(s["path"],s["kind"]) for s in r["signals"]}
        self.assertEqual(got,{("bad.py","syntax_failure"),("billing.py","declaration_removed"),
            ("billing.py","declaration_shape"),("billing.py","unmatched_finding"),("added.py","unmatched_finding"),("main.py","import_change")})
        imp=next(s for s in r["signals"] if s["kind"]=="import_change")
        self.assertEqual(imp["before"],[[2,"local","legacy.py"]])
        self.assertEqual(imp["after"],[[2,"unclassified",None]])
        self.assertEqual(r["tests"][0]["priority"],0)
        self.assertEqual(r["tests"][0]["path"],"bad.py")
        self.assertEqual(rg.verify(p,d,b,a,r),rg.pr.digest([d,b,a,r]))
        q="regression-review: "+BODY
        preview=self.rt.preview(q,"Aqua",external=True)
        self.assertFalse(preview["destination"]);self.assertFalse(preview["usesModel"])
        run=finish(self.rt,self.rt.start(q,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(len(run["events"]),6)
        self.assertEqual(run["model_calls"],0)
        self.assertEqual(json.loads(run["artifacts"]["regression_compare"]),r)
        self.assertIn("Proposed regression test plan (not executed)",run["result"])
        self.assertIn("P0 · bad.py",run["result"])

    def test_identical_and_behavior_only_change(self):
        src={"main.py":"def f(a,b): return a+b"}
        p,d,b,a,r=analyze(pair(src,src))
        self.assertEqual(r["tests"],[]);self.assertEqual(r["signals"],[])
        self.assertEqual(d["unchanged"],["main.py"])
        p,d,b,a,r=analyze(pair(src,{"main.py":"def f(a,b): return a-b"}))
        self.assertEqual(r["signals"],[]) # no false semantic equivalence claim
        self.assertEqual(r["tests"],[{"path":"main.py","priority":2,"reasons":["changed_file"]}])
        self.assertIn("Not proof of unchanged behavior.",rg.render(r))

    def test_finding_matching_and_incomplete(self):
        old={"a.py":"def f(cache=[]):\n    return cache\n","b.py":"def f(:\n  pass\n"}
        new={"a.py":"# comment\ndef f(cache=None):\n    return cache\n","b.py":"def f(): return 2"}
        p,d,b,a,r=analyze(pair(old,new))
        self.assertEqual(r["unmatched_before_findings"],1)
        self.assertEqual(r["unmatched_after_findings"],0)
        self.assertEqual(r["uncomparable"],["b.py"])
        self.assertEqual([s["kind"] for s in r["signals"]],["syntax_recovered"])
        self.assertIn("Unmatched before does NOT mean repaired.",rg.render(r))
        p,d,b,a,r=analyze(pair({"a.py":"def f(): return 1\nimport x","x.py":"pass"},
                               {"a.py":"def f(:\n  pass","x.py":"pass"}))
        self.assertEqual(r["removed_edges"],[])
        self.assertFalse(any(s["kind"]=="declaration_removed" for s in r["signals"]))
        self.assertEqual(r["uncomparable"],["a.py"])

    def test_declaration_shapes_and_ambiguous(self):
        old={"mod.py":"def f(a,/,b=1,*args,c,**kw): pass\nclass Thing: pass\ndef duplicate(x):pass\ndef duplicate(y):pass"}
        new={"mod.py":"async def f(a,/,b,*things,c=1,**kw): pass\ndef Thing():pass\ndef duplicate(x):pass\ndef duplicate(y):pass\ndef fresh():pass"}
        p,d,b,a,r=analyze(pair(old,new))
        types=[s["kind"] for s in r["signals"]]
        self.assertEqual(types.count("declaration_shape"),2)
        self.assertEqual(types.count("ambiguous_declaration"),1)
        self.assertFalse(any(s["kind"]=="declaration_removed" for s in r["signals"]))
        self.assertEqual([s for s in r["signals"] if s["detail"].endswith(": f")][0]["after"][1][0],"async")

    def test_manifest_budgets_and_no_execution(self):
        for body in ['{}','{"before":{},"after":{},"extra":1}',
            '{"before":{"files":{"a.py":"pass"}},"before":{},"after":{}}',
            pair({"../a.py":"pass"},{"a.py":"pass"}),
            json.dumps({"before":{"files":{"a.py":"pass"},"changed":["a.py"]},"after":{"files":{"a.py":"pass"}}}),
            "x"*7501]:
            with self.assertRaises(ValueError):rg.parse(body)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"must-not-exist"
            q=pair({"a.py":"pass"},{"a.py":f"open({str(path)!r}, 'w').write('bad')\n"})
            r=finish(self.rt,self.rt.start("regression-review: "+q,"Aqua"))
            self.assertEqual(r["state"],"complete")
            self.assertFalse(path.exists())
        p=rg.parse(pair({"a.py":"pass"},{"a.py":"\n".join("assert True" for _ in range(37))}))
        with self.assertRaises(ValueError):rg.analyze(p["after"])

    def test_tampered_evidence(self):
        p,d,b,a,r=analyze(BODY)
        for i,fn in [(0,lambda x:x["modified"].clear()),
                     (1,lambda x:x["network"]["edges"].clear()),
                     (2,lambda x:x["public"].clear()),
                     (3,lambda x:x["affected"].clear()),
                     (3,lambda x:x["tests"].clear()),
                     (3,lambda x:x["signals"][0].update(priority=3))]:
            args=list(copy.deepcopy((d,b,a,r)));fn(args[i])
            with self.assertRaises(ValueError):rg.verify(p,*args)

    def test_random_snapshots_independent_impact_oracle(self):
        rng=random.Random(808)
        for _ in range(120):
            n=rng.randint(3,8);names=[f"m{i}.py" for i in range(n)]
            edges={(i,j) for i in range(n) for j in range(n) if rng.random()<.17}
            targets={(i,j) for i in range(n) for j in range(n) if rng.random()<.17}
            # Change only selected source rows, leaving other importers intact.
            modified=set(rng.sample(range(n),rng.randint(1,n-1)))
            newer={(i,j) for i,j in edges if i not in modified}|{(i,j) for i,j in targets if i in modified}
            def sources(graph,after=False):
                return {names[i]:"\n".join(f"import m{j}" for a,j in sorted(graph) if a==i)+("\n# revised" if after and i in modified else "\n# baseline") for i in range(n)}
            p,d,b,a,r=analyze(pair(sources(edges),sources(newer,True)))
            def oracle(graph):
                paths=set(graph)
                for _ in range(n):
                    paths|={(i,k) for i,j in paths for x,k in graph if x==j}
                return {i for i,j in paths if j in modified}
            want=sorted(names[i] for i in (oracle(edges)|oracle(newer))-modified)
            self.assertEqual(r["affected"],want)
            self.assertEqual(d["modified"],sorted(names[i] for i in modified))
            self.assertEqual(rg.verify(p,d,b,a,r),rg.pr.digest([d,b,a,r]))

    def test_external_declarations_and_help(self):
        p,d,b,a,r=analyze(pair({"a.py":"import requests"},{"a.py":"import requests"},["requests"],[]))
        self.assertTrue(d["external_changed"])
        self.assertEqual(r["signals"][0]["kind"],"import_change")
        self.assertIn("external_context",r["tests"][0]["reasons"])
        h=finish(self.rt,self.rt.start("regression-review: help"))
        self.assertEqual(h["state"],"complete")
        self.assertIn("before",rg.parse(h["result"].split("Example: ")[1].splitlines()[0]))

    def test_authenticated_no_network(self):
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),
                headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("No external requests")) as send:
                req="regression-review: "+BODY
                self.assertFalse(call("preview",request=req,mode="Aqua",external=True)["destination"])
                key=call("start",request=req,mode="Aqua")
                for _ in range(200):
                    r=call("get",id=key)
                    if r["state"]!="running":break
                    time.sleep(.01)
                self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0)
                self.assertIn("test plan (not executed)",r["result"]);send.assert_not_called()
        finally:
            http.shutdown();http.server_close();http.runtime.pool.shutdown()

if __name__=="__main__":unittest.main()
