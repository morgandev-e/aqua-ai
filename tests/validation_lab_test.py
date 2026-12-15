import copy,json,math,unittest
import validation_lab as v
from runtime import Runtime,Store
from runtime_test import finish
class ValidationLabTests(unittest.TestCase):
    def test_walk_no_lookahead(self):
        d=copy.deepcopy(v.EXAMPLES["walk_forward"]);a=v.walk(d);self.assertEqual(a["outer_observations"],4)
        d["backtest"]["returns_pct"][-1]=["200","-99","0"]
        b=v.walk(d);self.assertEqual(a["folds"][:-1],b["folds"][:-1]);self.assertEqual(a["folds"][-1]["chosen"],b["folds"][-1]["chosen"]);self.assertEqual(a["folds"][-1]["weights_pct"],b["folds"][-1]["weights_pct"])
        for f in a["folds"]:self.assertLess(f["inner_last_row"],f["test_row"])
        v.verify("walk_forward",v.EXAMPLES["walk_forward"],a)
    def test_paired_bootstrap_known(self):
        series={"benchmark":[1,1,1],"same":[1,1,1],"gain":[1.01]*3,"loss":[.99]*3}
        for l in (1,2,3):
            a=v.bootstrap_paths(series,l,1000,123,95);self.assertEqual(a["same"],dict(observed_pp=0,lower_pp=0,upper_pp=0,positive_fraction=0))
            for key,z in [("gain",1.01),("loss",.99)]:
                for k in ("observed_pp","lower_pp","upper_pp"):self.assertAlmostEqual(a[key][k],100*(z**3-1),places=10)
        d=v.EXAMPLES["backtest_bootstrap"];a=v.bootstrap(d);self.assertEqual(a,v.bootstrap(d));v.verify("backtest_bootstrap",d,a)
        for block in a["blocks"]:
            for x in block["strategies"].values():self.assertLess(x["lower_pp"],0);self.assertGreater(x["upper_pp"],0)
        self.assertAlmostEqual(a["blocks"][0]["strategies"]["sharpe"]["observed_pp"],-2.31878870349,places=8)
    def test_exact_factor(self):
        d=copy.deepcopy(v.EXAMPLES["multi_factor"]);d["asset_excess_pct"]=[str(1+2*int(a)-3*int(b)) for a,b in d["factor_returns_pct"]]
        a=v.factor(d);self.assertEqual(a["loadings"],{"Market":2,"Size":-3});self.assertEqual(a["intercept_pct"],1);self.assertEqual(a["r_squared"],1);v.verify("multi_factor",d,a)
        d["factor_returns_pct"]=[[a,a] for a,b in d["factor_returns_pct"]]
        with self.assertRaisesRegex(ValueError,"Rank-deficient"):v.parse("multi_factor",json.dumps(d))
    def test_bond_exact_zero_coupon(self):
        d=copy.deepcopy(v.EXAMPLES["bond_portfolio"]);d["bonds"]=[dict(d["bonds"][0],coupon_pct="0",periods=2,payments_per_year=1)]*2
        a=v.bonds(d);self.assertAlmostEqual(a["price"],2000/1.04**2);self.assertAlmostEqual(a["up_exact"],2000/1.05**2);self.assertAlmostEqual(a["modified_duration"],2/1.04);self.assertAlmostEqual(a["convexity"],6/1.04**2);v.verify("bond_portfolio",d,a)
    def test_drawdown_recovery(self):
        a=v.drawdown(v.EXAMPLES["drawdown_recovery"]);self.assertEqual(a["max_drawdown_pct"],20);self.assertEqual(a["episodes"][0]["recovery_row"],4);self.assertIsNone(a["episodes"][1]["recovery_row"]);self.assertTrue(a["unrecovered"]);v.verify("drawdown_recovery",v.EXAMPLES["drawdown_recovery"],a)
    def test_guards_and_cancel(self):
        for k,change in [("walk_forward",{"lookbacks":[12]}),("backtest_bootstrap",{"block_lengths":[0]}),("drawdown_recovery",{"returns_pct":["-100","1"]})]:
            with self.assertRaises(ValueError):v.parse(k,json.dumps(dict(v.EXAMPLES[k],**change)))
        d=copy.deepcopy(v.EXAMPLES["bond_portfolio"]);d["bonds"][1]["currency"]="EUR"
        with self.assertRaisesRegex(ValueError,"Currency mismatch"):v.parse("bond_portfolio",json.dumps(d))
        for k in ("walk_forward","backtest_bootstrap"):
            with self.assertRaises(InterruptedError):v.analyze(k,v.EXAMPLES[k],lambda:True)
        for k,d in v.EXAMPLES.items():
            a=v.analyze(k,d);a["invalid"]=True
            with self.assertRaises(ValueError):v.verify(k,d,a)
    def test_all_workflows(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        for k,d in v.EXAMPLES.items():
            req=k.replace("_","-")+": "+json.dumps(d);self.assertFalse(rt.preview(req,"Aqua")["blocked"])
            r=finish(rt,rt.start(req,"Aqua"));self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0);self.assertIn("Independent check: verified",r["result"])
