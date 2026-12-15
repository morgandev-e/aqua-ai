"""Project review regression; generated imports are parsed, never run."""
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
import project_review as pr
from runtime import Runtime, Store
from runtime_test import finish,server

BODY=(Path(__file__).parent/"fixtures/project/architecture.json").read_text()

def calculate(body):
    p=pr.parse(body);i=pr.inventory(p);f=pr.scan(p,i);g=pr.graph(p,i)
    return p,i,f,g

class ProjectReviewTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"))
        self.addCleanup(self.rt.pool.shutdown)

    def test_real_workflow(self):
        p,i,f,g=calculate(BODY);paths=[r["path"] for r in i["files"]]
        self.assertEqual(paths,sorted(p["files"]))
        self.assertEqual([r["module"] for r in i["files"] if r["package"]],["pkg","pkg.nested"])
        pairs={(paths[s],paths[t]) for s,t in g["edges"]}
        self.assertIn(("app.py","pkg/engine.py"),pairs)
        self.assertIn(("pkg/engine.py","pkg/helper.py"),pairs)
        self.assertIn(("pkg/helper.py","pkg/engine.py"),pairs)
        self.assertIn(("pkg/nested/service.py","pkg/helper.py"),pairs)
        self.assertNotIn(("pkg/__init__.py","pkg/__init__.py"),pairs)
        self.assertEqual([paths[x] for x in g["skipped"]],["broken.py"])
        self.assertEqual({row[4] for row in g["references"]},{"local","possible_submodule","declared_external","unclassified","unresolved_local","context","invalid_relative","compiler_directive"})
        self.assertTrue(any(row[2]=="nested" and row[3]=="app" for row in g["references"]))
        self.assertEqual({paths[j] for j in g["cycles"][0]},{"app.py","pkg/__init__.py","pkg/engine.py","pkg/helper.py","pkg/nested/service.py"})
        self.assertEqual({paths[j] for j in g["impacted"]},{"app.py","pkg/__init__.py","pkg/engine.py","pkg/nested/service.py"})
        self.assertIn("literal_zero_divisor",{item["rule"] for row in f for item in row["findings"]})
        preview=self.rt.preview("project-review: "+BODY,"Aqua",external=True)
        self.assertFalse(preview["destination"]);self.assertFalse(preview["usesModel"]);self.assertEqual(preview["calls"],0)
        r=finish(self.rt,self.rt.start("project-review: "+BODY,"Aqua"))
        self.assertEqual(r["state"],"complete",r)
        self.assertEqual(r["model_calls"],0)
        self.assertEqual(len(r["events"]),5)
        self.assertIn("Potential cyclic dependency groups",r["result"])
        self.assertIn("L5:16 defect · literal_zero_divisor",r["result"])
        self.assertEqual(json.loads(r["artifacts"]["project_dependencies"]),g)

    def test_manifest_rejects_unsafe_or_ambiguous(self):
        cases=[
            {"files":{"../bad.py":"pass"}},{"files":{"/tmp/x.py":"pass"}},
            {"files":{"a\\b.py":"pass"}},{"files":{"pkg/mod.py":"pass"}},
            {"files":{"pkg.py":"pass","pkg/__init__.py":"pass"}},
            {"files":{"A.py":"pass","a.py":"pass"}},{"files":{"a.py":"pass"},"external":["a"]},
            {"files":{"a.py":"pass"},"changed":["absent.py"]},{"files":{"a.py":None}},
            {"files":{"a.py":"pass"},"external":["a.b"]},{"files":{"class.py":"pass"}},
            {"files":{"a.py":"\u0000"}},{"files":{"a.py":"\ud800"}},
            {"files":{"a.py":"pass"},"other":True},{"files":{}},
            {"files":{f"v{i}.py":"pass" for i in range(13)}}]
        for case in cases:
            with self.subTest(case=repr(case)),self.assertRaises(ValueError):pr.parse(json.dumps(case))
        for body in ['{"files":{"a.py":"pass","a.py":"raise Error"}}','{"files":{},"files":{"a.py":"pass"}}','['*1100+']'*1100]:
            with self.assertRaises(ValueError):pr.parse(body)

    def test_no_execution_or_disk_resolution(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"must-not-exist"
            body=json.dumps({"files":{"a.py":f"open({str(file)!r}, 'w').write('bad')\nimport imaginary_file\n"}})
            r=finish(self.rt,self.rt.start("project-review: "+body,"Aqua"))
            self.assertEqual(r["state"],"complete")
            self.assertFalse(file.exists())
            self.assertIn("imaginary_file · unclassified",r["result"])
        p,i,f,g=calculate('{"files":{"a.py":"import math"}}')
        self.assertEqual(g["references"][0][4],"unclassified")

    def test_cycles_and_relative_boundaries(self):
        body=json.dumps({"files":{"a.py":"import a\nfrom . import missing\n","b.py":"from p import thing\n",
             "p/__init__.py":"thing=2\n","p/thing.py":"pass","p/x.py":"from . import absent\n"},
             "changed":["p/thing.py"]})
        p,i,f,g=calculate(body);paths=[r["path"] for r in i["files"]]
        self.assertEqual(g["cycles"],[[paths.index("a.py")]])
        self.assertEqual([paths[x] for x in g["impacted"]],["b.py"])
        self.assertTrue(any(x[4]=="possible_submodule" for x in g["references"]))
        self.assertTrue(any(x[4]=="invalid_relative" for x in g["references"]))
        self.assertNotIn("p.absent",[x[3] for x in g["references"]]) # symbol existence is not inferred
        self.assertEqual(pr.verify(p,i,f,g),pr.digest([i,f,g]))

    def test_tamper_every_artifact(self):
        p,i,f,g=calculate(BODY)
        for obj,change in [(i,lambda x:x["files"][0].update(sha256="bad")),
                           (f,lambda x:x[0].update(count=999)),
                           (g,lambda x:x["references"][0].__setitem__(1,900)),
                           (g,lambda x:x["edges"].clear()),
                           (g,lambda x:x["cycles"].clear()),
                           (g,lambda x:x["impacted"].clear())]:
            i2,f2,g2=copy.deepcopy((i,f,g))
            target=i2 if obj is i else f2 if obj is f else g2
            change(target)
            with self.assertRaises(ValueError):pr.verify(p,i2,f2,g2)

    def test_generated_graphs_against_known_edges(self):
        rng=random.Random(710)
        for trial in range(160):
            n=rng.randint(2,9)
            names=[f"m{i}.py" for i in range(n)]
            edges={(i,j) for i in range(n) for j in range(n) if rng.random()<0.21}
            changed=rng.sample(range(n),rng.randint(1,min(3,n)))
            body=json.dumps({"files":{names[i]:"\n".join(f"import m{j}" for a,j in sorted(edges) if a==i) or "pass" for i in range(n)},"changed":[names[i] for i in changed]})
            p,i,f,g=calculate(body)
            self.assertEqual({tuple(e) for e in g["edges"]},edges)
            # Independent oracle: repeatedly compose directed paths until size stabilizes.
            transitive=set(edges)
            while True:
                expanded=transitive|{(a,d) for a,b in transitive for c,d in transitive if b==c}
                if expanded==transitive:break
                transitive=expanded
            self.assertEqual(g["impacted"],sorted({a for a,b in transitive if b in changed}-set(changed)))
            self.assertEqual(g["downstream"],[sorted(a for a,b in transitive if b==i and a!=i) for i in range(n)])
            self.assertEqual({k for c in g["cycles"] for k in c},{a for a,b in transitive if a==b})
            self.assertEqual(pr.verify(p,i,f,g),pr.digest([i,f,g]))

    def test_bounds_help_and_truncation(self):
        h=finish(self.rt,self.rt.start("project-review: help","Surge"))
        self.assertEqual(h["state"],"complete")
        sample=h["result"].split("Example: ")[1].splitlines()[0]
        self.assertEqual(len(pr.parse(sample)["files"]),2)
        body=json.dumps({"files":{"a.py":"\n".join("import x" for _ in range(49))}})
        with self.assertRaises(ValueError):
            p=pr.parse(body);pr.graph(p,pr.inventory(p))
        body=json.dumps({"files":{"a.py":"\n".join("assert True" for _ in range(15))}})
        p,i,f,g=calculate(body)
        self.assertTrue(f[0]["truncated"]);self.assertEqual(f[0]["count"],15);self.assertEqual(len(f[0]["findings"]),8)

    def test_authenticated_http_no_provider(self):
        http=server(":memory:",0)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),
                headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as response:return json.load(response)
        try:
            with patch("network._send",side_effect=AssertionError("No external traffic")) as send:
                request="project-review: "+BODY
                preview=call("preview",request=request,mode="Aqua",external=True)
                self.assertFalse(preview["destination"]);self.assertFalse(preview["usesModel"])
                key=call("start",request=request,mode="Aqua")
                for _ in range(200):
                    run=call("get",id=key)
                    if run["state"]!="running":break
                    time.sleep(.01)
                self.assertEqual(run["state"],"complete",run)
                self.assertEqual(run["model_calls"],0)
                self.assertIn("Other potentially affected files:",run["result"])
                send.assert_not_called()
        finally:
            http.shutdown();http.server_close();http.runtime.pool.shutdown()

if __name__=="__main__":unittest.main()
