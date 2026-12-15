import copy,json,math,random,unittest
import portfolio_quant as q
from runtime import Runtime,Store
from runtime_test import finish

class PortfolioQuantTests(unittest.TestCase):
    def test_two_asset_closed_form(self):
        d=q.EXAMPLES["efficient_frontier"];a=q.frontier(d);g=a["global_minimum"]
        expected=(400-50)/(100+400-2*50)
        self.assertEqual(g["weights_pct"],[expected*100,(1-expected)*100])
        self.assertAlmostEqual(g["variance_pct2"],93.75,places=12)
        self.assertAlmostEqual(g["vol_pct"],math.sqrt(93.75),places=12)
        self.assertAlmostEqual(g["expected_return_pct"],6.75,places=12)
        for r in a["frontier"]:
            w=(12-r["expected_return_pct"])/6
            self.assertAlmostEqual(r["weights_pct"][0]/100,w,places=12)
            self.assertAlmostEqual(r["variance_pct2"],100*w*w+400*(1-w)**2+100*w*(1-w),places=8)
        self.assertEqual(q.verify("efficient_frontier",d,a)["status"],"verified")
    def test_boundary_equal_means_and_three_asset(self):
        d=copy.deepcopy(q.EXAMPLES["efficient_frontier"]);d["model"]["correlation"]=[["1","0.9"],["0.9","1"]]
        a=q.frontier(d);self.assertEqual(a["global_minimum"]["weights_pct"],[100.,0.]);q.verify("efficient_frontier",d,a)
        d["model"]["mean_pct"]=["6","6"];a=q.frontier(d);self.assertEqual(len(a["frontier"]),1);q.verify("efficient_frontier",d,a)
        d["model"]=dict(assets=["A","B","C"],mean_pct=["3","8","14"],vol_pct=["10","20","30"],correlation=[["1","0","0"],["0","1","0"],["0","0","1"]])
        a=q.frontier(d);w=[1/x for x in (100,400,900)]
        for x,y in zip(a["global_minimum"]["weights_pct"],w):self.assertAlmostEqual(x,100*y/sum(w),places=10)
        q.verify("efficient_frontier",d,a)
    def test_six_asset_frontier_and_random_two_asset(self):
        d=copy.deepcopy(q.EXAMPLES["efficient_frontier"]);d["model"]=dict(assets=list("ABCDEF"),mean_pct=["2","4","6","9","11","15"],vol_pct=["5","10","15","20","25","30"],correlation=[["1" if i==j else "0.2" for j in range(6)] for i in range(6)]);d["points"]=21
        a=q.frontier(d);q.verify("efficient_frontier",d,a)
        self.assertTrue(all(a["frontier"][i]["vol_pct"]<=a["frontier"][i+1]["vol_pct"] for i in range(20)))
        rng=random.Random(2020)
        for _ in range(40):
            d=copy.deepcopy(q.EXAMPLES["efficient_frontier"]);x,y=rng.randint(1,30),rng.randint(1,30);corr=rng.randint(-90,90)/100;c=corr*x*y
            d["model"]["vol_pct"]=[str(x),str(y)];d["model"]["correlation"]=[["1",str(corr)],[str(corr),"1"]]
            a=q.frontier(d);expected=min(1,max(0,(y*y-c)/(x*x+y*y-2*c)))
            self.assertAlmostEqual(a["global_minimum"]["weights_pct"][0]/100,expected,places=11);q.verify("efficient_frontier",d,a)
    def test_cholesky_reconstruction_and_invalid(self):
        c=[[1,.25,-.2],[.25,1,.5],[-.2,.5,1]];l=q.cholesky(c)
        for i in range(3):
            for j in range(3):self.assertAlmostEqual(q.dot(l[i],l[j]),c[i][j],places=12)
        for corr in [[["1","1"],["1","1"]],[["1","0.2"],["0.3","1"]],[["1","0.999999"],["0.999999","0.9"]]]:
            d=copy.deepcopy(q.EXAMPLES["correlated_mc"]);d["model"]["correlation"]=corr
            with self.assertRaises(ValueError):q.parse("correlated_mc",json.dumps(d))
        d=copy.deepcopy(q.EXAMPLES["efficient_frontier"]);d["model"]=dict(assets=list("ABC"),mean_pct=["1","2","3"],vol_pct=["1","2","3"],correlation=[["1","0.9","0.9"],["0.9","1","-0.9"],["0.9","-0.9","1"]])
        with self.assertRaises(ValueError):q.parse("efficient_frontier",json.dumps(d))
    def test_seeded_correlated_convergence(self):
        d=q.EXAMPLES["correlated_mc"];a=q.mc(d);v=q.verify("correlated_mc",d,a)
        self.assertAlmostEqual(a["analytic"]["mean_pct"],8.4,places=12)
        self.assertAlmostEqual(a["analytic"]["vol_pct"],math.sqrt(124),places=12)
        self.assertLess(v["max_correlation_error"],.02);self.assertTrue(v["within_5se_mean"]);self.assertTrue(v["within_5se_vol"])
        for k in ("var","expected_shortfall"):self.assertLess(abs(a[k]-a["analytic"][k])/a["analytic"][k],.03)
        self.assertEqual(a,q.mc(d))
        d=copy.deepcopy(d);d["model"]["correlation"]=[["1","-0.6"],["-0.6","1"]];d["paths"]=20000
        a=q.mc(d);self.assertLess(abs(a["asset_correlation"][0][1]+.6),.025);q.verify("correlated_mc",d,a)
    def test_three_asset_correlation(self):
        d=copy.deepcopy(q.EXAMPLES["correlated_mc"]);d["model"]=dict(assets=list("ABC"),mean_pct=["1","2","3"],vol_pct=["5","10","15"],correlation=[["1","0.25","-0.2"],["0.25","1","0.5"],["-0.2","0.5","1"]]);d["weights_pct"]=["20","30","50"]
        d["paths"]=30000;a=q.mc(d);v=q.verify("correlated_mc",d,a);self.assertLess(v["max_correlation_error"],.025)
    def test_attribution_and_stress(self):
        d=q.EXAMPLES["portfolio_attribution"];a=q.attribution(d)
        self.assertAlmostEqual(sum(a["component_vol_pct"]),a["vol_pct"],places=12);self.assertAlmostEqual(sum(a["share_pct"]),100,places=12);q.verify("portfolio_attribution",d,a)
        d=copy.deepcopy(d);d["model"]["correlation"]=[["1","-0.9"],["-0.9","1"]];d["weights_pct"]=["90","10"];a=q.attribution(d);self.assertLess(a["component_vol_pct"][1],0);q.verify("portfolio_attribution",d,a)
        d=q.EXAMPLES["portfolio_stress"];a=q.stress(d);self.assertGreater(a["rows"][1]["expected_shortfall"],a["rows"][0]["expected_shortfall"]);self.assertAlmostEqual(a["rows"][1]["vol_pct"],math.sqrt(397.8),places=10);q.verify("portfolio_stress",d,a)
    def test_tamper_cancel_and_preview(self):
        for kind,d in q.EXAMPLES.items():
            a=q.analyze(kind,d)
            if kind=="efficient_frontier":
                # A feasible but suboptimal portfolio with internally valid metrics.
                mu,c=q.terms(d["model"]);a["global_minimum"]=q.row(mu,c,[.5,.5])
            elif kind=="correlated_mc":a["var"]+=100
            elif kind=="portfolio_attribution":a["share_pct"][0]+=1
            else:a["rows"][1]["var"]+=100
            with self.assertRaises(ValueError):q.verify(kind,d,a)
        with self.assertRaises(InterruptedError):q.mc(q.EXAMPLES["correlated_mc"],lambda:True)
        with self.assertRaises(InterruptedError):q.frontier(q.EXAMPLES["efficient_frontier"],lambda:True)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        self.assertTrue(rt.preview("correlated-mc: "+json.dumps(dict(q.EXAMPLES["correlated_mc"],paths=999)),"Aqua")["blocked"])
    def test_all_four_runtime_workflows(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        for k,d in q.EXAMPLES.items():
            req=k.replace("_","-")+": "+json.dumps(d)
            self.assertFalse(rt.preview(req,"Aqua")["blocked"])
            r=finish(rt,rt.start(req,"Aqua"));self.assertEqual(r["state"],"complete",r)
            self.assertEqual(r["model_calls"],0);self.assertIn("Independent check: verified",r["result"])
