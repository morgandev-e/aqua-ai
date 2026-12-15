"""Behavior review: independently checked interpreter outcomes against owned oracles."""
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
import behavior as bh
from runtime import Runtime, Store
from runtime_test import finish,server

BODY=(Path(__file__).parent/"fixtures/behavior/comparison.json").read_text()

def manifest(before,after,cases,name="f"):
    return json.dumps({"before":{"files":{"f.py":before}},"after":{"files":{"f.py":after}},
        "contracts":[{"path":"f.py","function":name,"cases":cases}]})

def analyze(body):
    d=bh.parse(body);i=bh.intake(d)
    b=bh.evaluate(d,"before",bh.rp.run_ast);a=bh.evaluate(d,"after",bh.rp.run_ast)
    return d,i,b,a,bh.verify(d,i,b,a)

class BehaviorTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"));self.addCleanup(self.rt.pool.shutdown)

    def test_fixture_contract_and_runtime(self):
        d,i,b,a,r=analyze(BODY)
        self.assertEqual(r["changes"],dict(retained=2,regressed=2,improved=1,still_failing=1,inconclusive=2))
        self.assertEqual(r["versions"]["before"],{"pass":5,"fail":2,"inconclusive":1})
        self.assertEqual(r["versions"]["after"],{"pass":3,"fail":3,"inconclusive":2})
        self.assertEqual(r["candidate_status"],"fails_supplied_cases")
        truth=r["contracts"][2]["cases"][0]
        self.assertEqual(truth["before"]["ast"]["actual_type"],"bool")
        self.assertEqual(truth["after"]["ast"]["actual_type"],"int")
        self.assertEqual(truth["change"],"regressed")
        self.assertEqual(r["contracts"][3]["cases"][0]["after"]["ast"]["reason"],"missing_file")
        self.assertEqual(r["contracts"][4]["cases"][0]["after"]["ast"]["reason"],"zero_division")
        self.assertEqual(r["contracts"][5]["cases"][0]["after"]["ast"]["state"],"budget")
        q="behavior-review: "+BODY
        preview=self.rt.preview(q,"Aqua",external=True)
        self.assertFalse(preview["destination"]);self.assertFalse(preview["usesModel"])
        run=finish(self.rt,self.rt.start(q,"Aqua"))
        self.assertEqual(run["state"],"complete",run);self.assertEqual(run["model_calls"],0)
        self.assertEqual(len(run["events"]),5)
        self.assertEqual(json.loads(run["artifacts"]["behavior_verify"]),r)
        self.assertIn("REGRESSED",run["result"]);self.assertIn("INCONCLUSIVE",run["result"])

    def test_typed_expected_values(self):
        src="def f(n):\n    return n"
        d,i,b,a,r=analyze(manifest(src,src,[{"args":[True],"expected":1},{"args":[1],"expected":True}]))
        self.assertEqual(r["changes"]["still_failing"],2)
        self.assertEqual(r["contracts"][0]["cases"][0]["before"]["ast"]["actual_type"],"bool")
        self.assertEqual(r["contracts"][0]["cases"][1]["before"]["ast"]["actual_type"],"int")
        d,i,b,a,r=analyze(manifest(src,src,[{"args":[True],"expected":True},{"args":[1],"expected":1}]))
        self.assertEqual(r["candidate_status"],"passes_supplied_cases")
        self.assertEqual(r["changes"]["retained"],2)

    def test_unsupported_missing_arity_and_name(self):
        cases=[{"args":[1],"expected":1}]
        for candidate,reason in [("def other(n): return n","target_name_mismatch"),
                                 ("def f(n,m): return n","arity"),
                                 ("import os\ndef f(n): return n","unsupported_source"),
                                 ("def f(n): return open('x')","unsupported_source"),
                                 ("def f(:","unsupported_source")]:
            with self.subTest(reason=reason):
                d,i,b,a,r=analyze(manifest("def f(n): return n",candidate,cases))
                self.assertEqual(r["candidate_status"],"inconclusive")
                self.assertEqual(r["changes"]["inconclusive"],1)
                self.assertEqual(r["contracts"][0]["cases"][0]["after"]["ast"]["reason"],reason)
        # A name mismatch before must not block a separately conclusive candidate result.
        d,i,b,a,r=analyze(manifest("def other(n): return n","def f(n):return n",cases))
        self.assertEqual(r["candidate_status"],"passes_supplied_cases")
        self.assertEqual(r["changes"]["inconclusive"],1)

    def test_error_vs_budget_vs_mismatch(self):
        cases=[{"args":[0],"expected":0},{"args":[1],"expected":1}]
        d,i,b,a,r=analyze(manifest("def f(n):return n","def f(n):return n//n",cases))
        self.assertEqual(r["changes"]["regressed"],1)
        self.assertEqual(r["changes"]["retained"],1)
        self.assertEqual(r["contracts"][0]["cases"][0]["after"]["ast"]["reason"],"zero_division")
        d,i,b,a,r=analyze(manifest("def f(n):return n","def f(n):return absent",cases))
        self.assertEqual(r["changes"]["regressed"],2)
        self.assertEqual(r["contracts"][0]["cases"][0]["after"]["ast"]["reason"],"missing_local")
        d,i,b,a,r=analyze(manifest("def f(n):return n","def f(n):return n*1000000000000", [{"args":[2],"expected":2}]))
        self.assertEqual(r["changes"]["inconclusive"],1)

    def test_disagreement_is_inconclusive(self):
        q=manifest("def f(n):return n","def f(n):return n",[{"args":[2],"expected":2}])
        d=bh.parse(q);i=bh.intake(d);b=bh.evaluate(d,"before",bh.rp.run_ast);a=bh.evaluate(d,"after",bh.rp.run_ast)
        with patch.object(bh.rp,"run_vm",return_value=3):
            r=bh.verify(d,i,b,a)
        self.assertEqual(r["candidate_status"],"inconclusive")
        self.assertEqual(r["changes"]["inconclusive"],1)
        self.assertIn("VM: 3",bh.render(r))

    def test_tampered_observations_and_contract(self):
        d,i,b,a,r=analyze(BODY)
        for k,fn in [(0,lambda x:x.update(cases=99)),
                     (1,lambda x:x[0]["outcomes"][0].update(actual=999)),
                     (2,lambda x:x[2]["outcomes"][0].update(actual=True))]:
            args=list(copy.deepcopy((i,b,a)));fn(args[k])
            with self.assertRaises(ValueError):bh.verify(d,*args)
        artifacts={"behavior_intake":bh.pr.dump(i),"behavior_before":bh.pr.dump(b),
                   "behavior_after":bh.pr.dump(a),"behavior_verify":bh.pr.dump(dict(r,candidate_status="passes_supplied_cases"))}
        with self.assertRaises(ValueError):bh.step("behavior_report",BODY,artifacts)

    def test_strict_contract_limits_and_no_execution(self):
        src="def f(n):return n"
        q=manifest(src,src,[{"args":[1],"expected":1}]);d=json.loads(q)
        wrong=[]
        x=copy.deepcopy(d);x["contracts"][0]["path"]="../f.py";wrong.append(x)
        x=copy.deepcopy(d);x["contracts"][0]["cases"].append({"args":[1],"expected":2});wrong.append(x)
        x=copy.deepcopy(d);x["contracts"][0]["cases"][0]["expected"]=1.0;wrong.append(x)
        x=copy.deepcopy(d);x["contracts"][0]["cases"][0]["args"]=[10**13];wrong.append(x)
        x=copy.deepcopy(d);x["contracts"].append(copy.deepcopy(x["contracts"][0]));wrong.append(x)
        x=copy.deepcopy(d);x["contracts"][0]["function"]="range";wrong.append(x)
        x=copy.deepcopy(d);x["contracts"][0]["cases"]=[{"args":[i],"expected":i} for i in range(9)];wrong.append(x)
        for item in wrong:
            with self.assertRaises(ValueError):bh.parse(json.dumps(item))
        for bad in ['{"before":{},"before":{},"after":{},"contracts":[]}',"x"*7501]:
            with self.assertRaises(ValueError):bh.parse(bad)
        with tempfile.TemporaryDirectory() as td:
            target=Path(td)/"must-not-exist"
            bad=f"def f(n):\n    return open({str(target)!r},'w').write('bad')"
            r=finish(self.rt,self.rt.start("behavior-review: "+manifest(src,bad,[{"args":[1],"expected":1}])))
            self.assertEqual(r["state"],"complete",r)
            self.assertIn("INCONCLUSIVE",r["result"]);self.assertFalse(target.exists())

    def test_240_random_cases_against_owned_oracles(self):
        rng=random.Random(909)
        for group in range(30):
            k=group%3
            if k==0:
                old="def f(a,b):return a*b+a"
                new="def f(a,b):return a*b-a"
                args=[list(x) for x in rng.sample([(a,b) for a in range(-10,11) for b in range(-6,7)],8)]
                expected=lambda a,b:a*b+a
                candidate=lambda a,b:a*b-a
            elif k==1:
                old="def f(a):return a<3"
                new="def f(a):return a<=3"
                args=[[x] for x in rng.sample(range(-10,11),8)]
                expected=lambda a:a<3
                candidate=lambda a:a<=3
            else:
                old="def f(n):\n    s=0\n    for i in range(n):\n        s += i\n    return s"
                new="def f(n):\n    s=0\n    for i in range(n):\n        s -= i\n    return s"
                args=[[x] for x in rng.sample(range(-5,20),8)]
                expected=lambda n:sum(range(n))
                candidate=lambda n:-sum(range(n))
            cases=[dict(args=x,expected=expected(*x)) for x in args]
            d,i,b,a,r=analyze(manifest(old,new,cases))
            for x,row in zip(args,r["contracts"][0]["cases"]):
                self.assertEqual(row["before"]["status"],"pass")
                self.assertEqual(row["after"]["ast"]["actual"],candidate(*x))
                self.assertEqual(row["after"]["vm"]["actual"],candidate(*x))
                self.assertEqual(row["change"],"retained" if candidate(*x)==expected(*x) else "regressed")

    def test_maximum_case_budget_and_output(self):
        paths=[f"module_long_name_{i}.py" for i in range(6)]
        files={p:"def f(a,b,c):return a" for p in paths}
        raw={"before":{"files":files},"after":{"files":files},
             "contracts":[{"path":p,"function":"f","cases":[{"args":[10**12-i,10**12-i,-10**12+i],"expected":10**12-i} for i in range(4)]} for p in paths]}
        data,i,b,a,r=analyze(json.dumps(raw))
        self.assertEqual(r["changes"]["retained"],24)
        self.assertEqual(r["candidate_status"],"passes_supplied_cases")
        self.assertLessEqual(len(bh.rg.bounded(r)),14500)
        self.assertLessEqual(len(bh.render(r)),14500)
        raw["contracts"][0]["cases"].append({"args":[0,1,2],"expected":0})
        with self.assertRaises(ValueError):bh.parse(json.dumps(raw))

    def test_authenticated_http_and_help(self):
        h=finish(self.rt,self.rt.start("behavior-review: help"))
        self.assertEqual(h["state"],"complete")
        self.assertEqual(len(bh.parse(h["result"].split("Example: ")[1].splitlines()[0])["contracts"]),1)
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),
                headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("No external requests")) as send:
                req="behavior-review: "+BODY
                self.assertFalse(call("preview",request=req,mode="Aqua",external=True)["destination"])
                key=call("start",request=req,mode="Aqua")
                for _ in range(200):
                    r=call("get",id=key)
                    if r["state"]!="running":break
                    time.sleep(.01)
                self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0)
                self.assertIn("FAILS SUPPLIED CASES",r["result"]);send.assert_not_called()
        finally:
            http.shutdown();http.server_close();http.runtime.pool.shutdown()

if __name__=="__main__":unittest.main()
