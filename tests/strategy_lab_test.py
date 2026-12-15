import copy,json,unittest,random
import strategy_lab as s
from runtime import Runtime,Store
from runtime_test import finish
class StrategyTests(unittest.TestCase):
    def test_cost_closed_form(self):
        rows=[[2.,0.],[2.,0.],[2.,0.],[2.,0.]]
        a=s.choose(rows,[0.,1.],10,0,0,0);self.assertEqual(a["weights_pct"],[100,0])
        b=s.choose(rows,[0.,1.],10,0,0,3);self.assertEqual(b["weights_pct"],[0,100]);self.assertEqual(b["turnover_pct"],0)
        self.assertEqual(b,s.choose(rows,[0.,1.],10,0,0,3,alternate=True))
    def test_covariance_exact(self):
        rows=[[1.,2.],[2.,4.],[3.,6.]]
        m,c,a=s.moments(rows,.5);self.assertEqual(m,[2,4]);self.assertEqual(c,[[1,2],[2,4]]);self.assertEqual(a,[[1,1],[1,4]])
        self.assertEqual((m,c,a),s.moments(rows,.5,True));self.assertEqual(s.moments(rows,1)[2],[[1,0],[0,4]])
    def test_threshold_endpoints(self):
        d=copy.deepcopy(s.EXAMPLES["threshold_rebalance"]);d["threshold_pct"]="0";a=s.analyze("threshold_rebalance",d)
        self.assertAlmostEqual(a["strategies"]["benchmark"]["ending_capital"],a["strategies"]["threshold"]["ending_capital"],places=7)
        d["threshold_pct"]="100";a=s.analyze("threshold_rebalance",d);self.assertEqual(a["strategies"]["threshold"]["total_cost"],0);self.assertEqual(a["strategies"]["threshold"],a["strategies"]["buy_hold"])
    def test_no_lookahead(self):
        for k in ("strategy_compare","regime_diagnostics","threshold_rebalance"):
            d=copy.deepcopy(s.EXAMPLES[k]);a=s.analyze(k,d);d["backtest"]["returns_pct"][-1]=["200","-99","0"];b=s.analyze(k,d)
            if k=="regime_diagnostics":
                self.assertEqual(a["labels"][:-1],b["labels"][:-1]);self.assertEqual(a["labels"][-1]["label"],b["labels"][-1]["label"])
            else:
                self.assertEqual(a["periods"][:-1],b["periods"][:-1])
                for name,v in a["periods"][-1]["strategies"].items():self.assertEqual(v[0],b["periods"][-1]["strategies"][name][0])
    def test_cost_accounting_and_replay(self):
        d=s.EXAMPLES["strategy_compare"];a=s.analyze("strategy_compare",d)
        for k,v in a["strategies"].items():
            self.assertAlmostEqual(v["total_cost"],sum(r["strategies"][k][2] for r in a["periods"]),places=8)
            for i,r in enumerate(a["periods"]):
                z=r["strategies"][k];self.assertAlmostEqual(z[2],v["wealth"][i]*z[1]/100*float(d["backtest"]["cost_bps"])/10000)
        self.assertLess(a["strategies"]["fee_aware"]["total_cost"],a["strategies"]["gross_grid"]["total_cost"])
        s.verify("strategy_compare",d,a)
    def test_randomized_grid_replay(self):
        rng=random.Random(23023)
        for _ in range(25):
            rows=[[rng.randint(-8,8) for _ in range(3)] for _ in range(6)]
            a=s.choose(rows,[.3,.4,.3],10,.2,.3,.1)
            b=s.choose(rows,[.3,.4,.3],10,.2,.3,.1,alternate=True)
            self.assertEqual(a["weights_pct"],b["weights_pct"]);self.assertAlmostEqual(a["objective_pp"],b["objective_pp"],places=9)
    def test_validation_and_tamper(self):
        for k,d in s.EXAMPLES.items():
            a=s.analyze(k,d);a["tampered"]=True
            with self.assertRaises(ValueError):s.verify(k,d,a)
            with self.assertRaises(InterruptedError):s.analyze(k,d,lambda:True)
        for k,field,value in [("cost_optimizer","current_weights_pct",["30","30","30"]),("robust_covariance","shrinkage_pct","101"),("threshold_rebalance","threshold_pct","-1")]:
            d=dict(s.EXAMPLES[k],**{field:value})
            with self.assertRaises(ValueError):s.parse(k,json.dumps(d))
    def test_all_workflows(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        for k,d in s.EXAMPLES.items():
            req=k.replace("_","-")+": "+json.dumps(d);self.assertFalse(rt.preview(req,"Aqua")["blocked"])
            r=finish(rt,rt.start(req,"Aqua"));self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0);self.assertIn("Independent check: verified",r["result"])
    def test_extended_runtime_holdout(self):
        rng=random.Random(23023);d=copy.deepcopy(s.EXAMPLES["strategy_compare"])
        d["backtest"]["returns_pct"]=[[f"{rng.gauss(.6,4):.4f}",f"{rng.gauss(.3,1.8):.4f}","0.2"] for _ in range(36)]
        d["backtest"]["lookback"]=12
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("strategy-compare: "+json.dumps(d),"Aqua"));self.assertEqual(r["state"],"complete",r)
        a=json.loads(r["artifacts"]["strategy_compare_analyze"]);self.assertEqual(a["test_observations"],24)
        self.assertEqual(r["model_calls"],0);s.verify("strategy_compare",d,a)
