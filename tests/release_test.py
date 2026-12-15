import json
import shutil
import tempfile
import unittest
from pathlib import Path
import capabilities
import release_check as r
from runtime import Runtime,Store
from runtime_test import finish
from skills import ROLES, MODEL_STEPS
from providers import LocalModel

class ReleaseTests(unittest.TestCase):
    def test_scan(self):
        inventory=json.loads(r.step("release_scan","run",{}))
        self.assertEqual(set(inventory["assets"]),set(r.PUBLIC))
        self.assertIn("core-connection.js",inventory["html_references"])
        self.assertTrue(all(len(a["sha256"])==64 for a in inventory["assets"].values()))
    def test_verify(self):
        inventory=r.scan()
        result=json.loads(r.step("release_verify","run",{"release_scan":json.dumps(inventory)}))
        self.assertEqual(result["operations"],208)
        self.assertEqual(result["currency_mismatch"],"rejected")
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in r.PUBLIC:
                target=root/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(r.ROOT/name,target)
            with (root/"app.js").open("r+b") as f: f.write(b"!")
            with self.assertRaisesRegex(ValueError,"changed"):r.verify(inventory,root)
    def test_report(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        run=finish(rt,rt.start("release-check: run","Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(list(run["artifacts"]),["release_scan","release_verify","release_report"])
        self.assertIn("Physical iPhone/iPad: NOT TESTED",run["result"])
        self.assertEqual(run["model_calls"],0)

class OperationContractTests(unittest.TestCase):
    pass

def contract_test(name):
    def test(self):
        c=capabilities.CONTRACTS[name]
        self.assertIn(c["effect"],capabilities.EFFECTS)
        self.assertTrue(c["kinds"])
        self.assertIn(c["limit"],capabilities.describe(name,ROLES))
        with self.assertRaises(PermissionError):
            capabilities.authorize(name,"not_a_workflow","",LocalModel(),False)
        for kind in c["kinds"]:
            if c["effect"]=="local":
                capabilities.authorize(name,kind,"",LocalModel(),False)
            elif c["effect"]=="crossref":
                with self.assertRaises(PermissionError): capabilities.authorize(name,kind,"",LocalModel(),False)
            elif c["effect"]=="model":
                with self.assertRaises(ValueError): capabilities.authorize(name,kind,"",LocalModel(),False)
    return test
for name in ROLES:
    setattr(OperationContractTests,"test_"+name,contract_test(name))
