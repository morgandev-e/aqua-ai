"""Static review and restricted repair; only owned Python oracle functions run."""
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
from runtime import Runtime, Store
from runtime_test import finish,server
import code_review as cr
import code_repair as rp

FIX=Path(__file__).parent/"fixtures"/"engineering"
REVIEW=(FIX/"defective_review.py").read_text()
REPAIR=json.loads((FIX/"repair-add.json").read_text())
def request(code,train,held):
    return dict(code=code,tests=[dict(args=list(x),expected=y) for x,y in train],
        held_out=[dict(args=list(x),expected=y) for x,y in held])

class EngineeringTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"));self.addCleanup(self.rt.pool.shutdown)
    def job(self,kind,body):
        return finish(self.rt,self.rt.start(kind+": "+body,"Aqua"))

    def test_real_static_findings(self):
        r=self.job("code-review",REVIEW)
        self.assertEqual(r["state"],"complete",r)
        self.assertEqual(r["model_calls"],0)
        self.assertEqual(len(r["events"]),3)
        data=json.loads(r["artifacts"]["code_scan"])
        got={x["rule"]:x["line"] for x in data["findings"]}
        self.assertEqual(got,{"mutable_default":2,"unreachable":5,"assert_check":8,"literal_zero_divisor":10,
            "bare_except":11,"swallowed_exception":11,"duplicate_dict_key":15,"finally_return":21,"dynamic_execution":24})
        self.assertIn("source was never run",r["result"])
        bad=copy.deepcopy(data);bad["findings"][0]["line"]=1
        with self.assertRaises(ValueError):cr.verify(REVIEW.strip(),bad)

    def test_static_compile_and_safe_review(self):
        for code in ["return 1","def f(:\n  pass","break","nonlocal x"]:
            r=self.job("code-review",code)
            self.assertEqual(r["state"],"complete",r)
            self.assertIn("DEFECT · syntax",r["result"])
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"must-not-exist"
            code=f"open({str(path)!r}, 'w').write('bad')\nraise RuntimeError('not executed')"
            r=self.job("code-review",code)
            self.assertEqual(r["state"],"complete")
            self.assertFalse(path.exists())
        clean=cr.inspect("def f(a):\n    if a:\n        return 1\n    return 0")
        self.assertEqual(clean["findings"],[])
        # Do not misidentify a nested return inside a class/function in finally.
        nested=cr.inspect("def f():\n    try:\n        x=1\n    finally:\n        def g():\n            return 2")
        self.assertNotIn("finally_return",[x["rule"] for x in nested["findings"]])

    def test_golden_repair_workspace(self):
        info=self.rt.preview("code-repair: "+json.dumps(REPAIR),"Aqua",external=True)
        self.assertEqual(info["calls"],0);self.assertFalse(info["destination"])
        r=self.job("code-repair",json.dumps(REPAIR))
        self.assertEqual(r["state"],"complete",r)
        self.assertEqual([e["step"] for e in r["events"]],["repair_intake","repair_baseline","repair_search","repair_verify","repair_report"])
        out=json.loads(r["artifacts"]["repair_verify"])
        self.assertEqual(out["status"],"accepted")
        self.assertEqual(out["patch"]["code"],"def add(a,b):\n    return a + b")
        self.assertEqual(out["patch"]["from"],"-");self.assertEqual(out["patch"]["to"],"+")
        self.assertEqual(r["model_calls"],0);self.assertIn("2/2",r["result"])
        self.assertTrue(out["probes"]);self.assertTrue(all(p["agreement"] for p in out["probes"]))
        self.assertEqual(set(json.loads(r["artifacts"]["repair_intake"])),{"code","tests"})

    def test_loop_and_conditional_repairs(self):
        # Unique sum-loop operator fault.
        d=request("def total(n):\n    s=0\n    for i in range(n):\n        s -= i\n    return s",
            [((3,),3),((4,),6),((5,),10)],[((0,),0),((8,),28)])
        r=self.job("code-repair",json.dumps(d));self.assertEqual(r["state"],"complete",r)
        self.assertIn("ACCEPTED",r["result"])
        self.assertIn("s += i",r["result"])
        # An ambiguous integer-boundary change must abstain.
        d=request("def eligible(n):\n    return n > 18",
            [((18,),True),((17,),False),((19,),True)],[((25,),True)])
        r=self.job("code-repair",json.dumps(d))
        self.assertIn("AMBIGUOUS",r["result"])
        self.assertNotIn("Candidate source:",r["result"])

    def test_held_out_rejection_and_no_edit(self):
        bad=copy.deepcopy(REPAIR);bad["held_out"][0]["expected"]=999
        r=self.job("code-repair",json.dumps(bad))
        self.assertIn("HELD OUT REJECTED",r["result"])
        self.assertNotIn("Candidate source:",r["result"])
        good=copy.deepcopy(REPAIR);good["code"]="def add(a,b):\n    return a + b"
        r=self.job("code-repair",json.dumps(good))
        self.assertIn("UNCHANGED VERIFIED",r["result"])
        self.assertNotIn("Candidate source:",r["result"])

    def test_tampered_artifact(self):
        body=json.dumps(REPAIR)
        d=rp.parse(body);i={"code":d["code"],"tests":d["tests"]}
        b=rp.check(i["code"],i["tests"]);c=rp.search(i,b)
        changed=copy.deepcopy(c);changed["patch"]["code"]="def add(a,b):\n    return 0"
        with self.assertRaises(ValueError):rp.verify(body,i,b,changed)
        with patch("code_repair.run_vm",return_value=123):
            r=self.job("code-repair",body)
            self.assertNotIn("Candidate source:",r["result"])
        self.assertEqual(r["state"],"complete")

    def test_reject_arbitrary_execution_and_contracts(self):
        bad=[
          "def add(a,b):\n    return __import__('os').system('echo no')",
          "def add(a,b):\n    return open('test')",
          "def add(a,b):\n    while a: a-=1\n    return a",
          "def add(a,b):\n    return a ** b",
          "def add(a,b):\n    return 1.5",
          "def add(a,b):\n    return a.real",
          "def add(a,b):\n    return add(a,b)",
          "import os\ndef add(a,b):\n    return a+b",
          "@print\ndef add(a,b):\n    return a+b",
          "def add(a,b):\n    return 999999999999999999",
        ]
        for code in bad:
            with self.subTest(code=code),self.assertRaises(ValueError):
                rp.parse(json.dumps(dict(REPAIR,code=code)))
        dup=copy.deepcopy(REPAIR);dup["held_out"][0]["args"]=dup["tests"][0]["args"]
        with self.assertRaises(ValueError):rp.parse(json.dumps(dup))
        with self.assertRaises(ValueError):rp.parse('{"code":"a","code":"b","tests":[],"held_out":[]}')
        # Bounded range must never expand millions of iterations.
        f=rp.tree("def f(n):\n    s=0\n    for i in range(n):\n        s += i\n    return s")
        for runner in (rp.run_ast,rp.run_vm):
            with self.assertRaises(rp.BudgetError):runner(f,[1000000])

    def test_independent_owned_oracles(self):
        # These oracle functions are hand-authored here, not evaluated user source.
        def oracle(a,b):
            s=0
            for i in range(a):
                if i%2==0:s+=i*b
                else:s-=i
            return s
        code="def f(a,b):\n    s=0\n    for i in range(a):\n        if i % 2 == 0:\n            s += i * b\n        else:\n            s -= i\n    return s"
        f=rp.tree(code);randomizer=random.Random(20261214)
        for _ in range(200):
            a=randomizer.randint(-3,25);b=randomizer.randint(-20,20)
            self.assertEqual(rp.run_ast(f,[a,b]),oracle(a,b))
            self.assertEqual(rp.run_vm(f,[a,b]),oracle(a,b))
        for code,args,want in [
            ("def f(x):\n    return x and 10 // x",[0],0),
            ("def f(x):\n    return x or 10 // x",[2],2),
            ("def f(x):\n    return -x // 3",[5],-2),
            ("def f(x):\n    return -x % 3",[5],1),
            ("def f(x):\n    for i in range(x):\n        for j in range(i):\n            if j == 2:\n                return i\n    return -1",[6],3),
        ]:
            f=rp.tree(code)
            self.assertEqual(rp.run_ast(f,args),want);self.assertEqual(rp.run_vm(f,args),want)

    def test_authenticated_http(self):
        http=server(":memory:",0)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",json.dumps(dict(op=op,**kw)).encode(),
                {"Authorization":"Bearer "+http.token,"Origin":base,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("External request disallowed")) as send:
                req="code-repair: "+json.dumps(REPAIR)
                self.assertFalse(call("preview",request=req,mode="Aqua",external=True)["destination"])
                key=call("start",request=req,mode="Aqua")
                for _ in range(200):
                    r=call("get",id=key)
                    if r["state"]!="running":break
                    time.sleep(.01)
                self.assertEqual(r["state"],"complete",r)
                self.assertIn("ACCEPTED",r["result"]);self.assertEqual(r["model_calls"],0)
                send.assert_not_called()
        finally:
            http.shutdown();http.server_close();http.runtime.pool.shutdown()
if __name__=="__main__":unittest.main()
