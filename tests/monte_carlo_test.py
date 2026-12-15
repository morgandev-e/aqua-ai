import copy,json,unittest,math
from unittest.mock import patch
import monte_carlo as m
from runtime import Runtime,Store
from runtime_test import finish

class MonteCarloTests(unittest.TestCase):
    def test_seeded_convergence_and_runtime(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        q="monte-carlo: "+json.dumps(m.EXAMPLE)
        self.assertFalse(rt.preview(q,"Aqua")["blocked"])
        r=finish(rt,rt.start(q,"Aqua"));self.assertEqual(r["state"],"complete",r)
        self.assertEqual(r["model_calls"],0)
        a=json.loads(r["artifacts"]["mc_simulate"]);v=json.loads(r["artifacts"]["mc_verify"])
        self.assertEqual(v["convergence"],"within_4se")
        self.assertEqual(a,m.simulate(m.EXAMPLE))
        first,last=a["rows"][0],a["rows"][-1]
        for k in ("call","put"):
            self.assertLess(last[k]["absolute_error"],first[k]["absolute_error"])
            self.assertLess(last[k]["standard_error"],first[k]["standard_error"]/5)
            self.assertLess(last[k]["absolute_error"],.1)
            self.assertLessEqual(last[k]["absolute_error"],3*last[k]["standard_error"])
        self.assertAlmostEqual(last["call"]["reference"],10.450583572185565,places=10)
        self.assertAlmostEqual(last["put"]["reference"],5.573526022256971,places=10)
        self.assertIn("Independent replay: verified",r["result"])
    def test_multiple_scenarios_and_non_monotone_allowed(self):
        for seed in range(12):
            d=copy.deepcopy(m.EXAMPLE);d.update(seed=seed,paths=10000)
            d["option"].update(strike=str(65+seed*6),dividend_pct=str(seed%4),volatility_pct=str(10+seed*2))
            a=m.simulate(d);v=m.verify(d,a)
            self.assertEqual(v["status"],"verified")
            self.assertTrue(math.isfinite(a["rows"][-1]["call"]["estimate"]))
        d=copy.deepcopy(m.EXAMPLE);d["paths"]=1000;a=m.simulate(d)
        a["rows"][-1]["call"]["estimate"]+=1
        with self.assertRaises(ValueError):m.verify(d,a)
    def test_invalid_and_stop(self):
        for change in ({"paths":999},{"paths":200002},{"paths":1001},{"seed":True},{"seed":-1}):
            with self.assertRaises(ValueError):m.parse(json.dumps(dict(m.EXAMPLE,**change)))
        d=copy.deepcopy(m.EXAMPLE);d["option"]["volatility_pct"]="300"
        with self.assertRaises(ValueError):m.parse(json.dumps(d))
        with self.assertRaises(InterruptedError):m.simulate(m.EXAMPLE,lambda:True)
