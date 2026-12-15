import copy,json,math,random,unittest
from pathlib import Path
import portfolio_lab as p
from runtime import Runtime,Store
from runtime_test import finish
class PortfolioLabTests(unittest.TestCase):
    def test_gbm_analytic_reference(self):
        d=p.EXAMPLES["gbm_simulation"];a=p.gbm(d);v=p.verify("gbm_simulation",d,a)
        self.assertTrue(all(v["mean_within_5se"]));self.assertLess(v["max_log_correlation_error"],.025)
        for row,mu,vol in zip(a["terminal"],(.06,.12),(.1,.2)):
            self.assertAlmostEqual(row["analytic_mean"],100*math.exp(mu),places=10)
            self.assertAlmostEqual(row["analytic_sd"],100*math.exp(mu)*math.sqrt(math.exp(vol**2)-1),places=10)
            self.assertLess(abs(row["sample_sd"]/row["analytic_sd"]-1),.04)
            self.assertLess(max(abs(x/y-1) for x,y in zip(row["sample_quantiles"],row["analytic_quantiles"])),.025)
        self.assertEqual(a,p.gbm(d))
        self.assertTrue(all(v>0 for path in a["sample_paths"] for row in path for v in row))
    def test_gbm_negative_correlation(self):
        d=copy.deepcopy(p.EXAMPLES["gbm_simulation"]);d["model"]["correlation"]=[["1","-0.7"],["-0.7","1"]];d["steps"]=3
        a=p.gbm(d);v=p.verify("gbm_simulation",d,a);self.assertLess(v["max_log_correlation_error"],.025)
    def test_ratios_known(self):
        r=[-2,0,2,4];m=p.metrics(r,0,"annual")
        self.assertAlmostEqual(m["sharpe"],1/math.sqrt(20/3),places=12)
        self.assertAlmostEqual(m["sortino"],1.,places=12)
        self.assertIsNone(p.metrics([1,1,1],0,"annual")["sharpe"])
        self.assertIsNone(p.metrics([1,2,3],0,"annual")["sortino"])
    def test_grid_and_ties(self):
        d=p.EXAMPLES["ratio_optimizer"];a=p.ratios(d);self.assertEqual(a["candidates"],66);self.assertEqual(a["valid"],{"sharpe":65,"sortino":65})
        self.assertEqual(a["sharpe"]["weights_pct"],[10,10,80]);self.assertEqual(a["sortino"]["weights_pct"],[20,10,70]);p.verify("ratio_optimizer",d,a)
        d=dict(d,assets=["A","B"],returns_pct=[["-1","-1"],["2","2"],["3","3"],["-2","-2"]],grid_pct=20)
        a=p.ratios(d);self.assertEqual(a["sharpe"]["weights_pct"],[0,100]);p.verify("ratio_optimizer",d,a)
    def test_sample_backtest_and_costs(self):
        d=p.EXAMPLES["portfolio_backtest"];sample=json.loads((Path(__file__).parent/"fixtures/portfolio/risk.json").read_text())
        self.assertEqual(d["returns_pct"],sample["returns_pct"]);self.assertEqual(d["assets"],sample["assets"])
        a=p.backtest(d);p.verify("portfolio_backtest",d,a)
        self.assertAlmostEqual(a["strategies"]["sharpe"]["ending_capital"],102578.17069023137,places=6)
        self.assertAlmostEqual(a["strategies"]["sortino"]["ending_capital"],103648.31976762085,places=6)
        self.assertAlmostEqual(a["strategies"]["benchmark"]["ending_capital"],104896.95939372142,places=6)
        no_cost=p.backtest(dict(d,cost_bps="0"))
        for k,x in a["strategies"].items():
            self.assertGreater(no_cost["strategies"][k]["ending_capital"],x["ending_capital"])
            self.assertEqual(x["periods"][0]["fee"],0)
            for row in x["periods"]:self.assertLess(row["training_last_row"],row["test_row"])
    def test_backtest_no_lookahead(self):
        d=copy.deepcopy(p.EXAMPLES["portfolio_backtest"]);base=p.backtest(d)
        d["returns_pct"][6]=["-90","100","-10"];other=p.backtest(d)
        for k,x in base["strategies"].items():self.assertEqual(x["periods"][0]["target_weights_pct"],other["strategies"][k]["periods"][0]["target_weights_pct"])
        d=copy.deepcopy(p.EXAMPLES["portfolio_backtest"]);d["returns_pct"][-1]=["200","-99","0"];other=p.backtest(d)
        for k,x in base["strategies"].items():
            self.assertEqual(x["wealth"][:-1],other["strategies"][k]["wealth"][:-1])
            self.assertEqual(x["periods"][-1]["target_weights_pct"],other["strategies"][k]["periods"][-1]["target_weights_pct"])
    def test_backtest_hand_compound(self):
        d=dict(p.EXAMPLES["portfolio_backtest"],assets=["A","B"],returns_pct=[["1","1"]]*4+[["10","0"],["0","10"]],benchmark_weights_pct=["50","50"],lookback=4,cost_bps="0",target_period_pct="0")
        a=p.backtest(d)
        # Constant training series cannot produce Sharpe or Sortino; explicit fallback.
        self.assertTrue(a["strategies"]["sharpe"]["periods"][0]["fallback"])
        self.assertAlmostEqual(a["strategies"]["benchmark"]["ending_capital"],110250,places=7)
        p.verify("portfolio_backtest",d,a)
    def test_capm_perfect_fit(self):
        d=dict(frequency="monthly",market_returns_pct=["-2","0","2","4"],asset_returns_pct=["-2.5","1.5","5.5","9.5"],risk_free_period_pct="0.5")
        a=p.capm(d);self.assertEqual(a["beta"],2);self.assertEqual(a["alpha_period_pct"],2);self.assertEqual(a["r_squared"],1);self.assertEqual(a["residual_std_error_pct"],0);p.verify("capm_analysis",d,a)
    def test_risk_parity_closed_form_and_custom_budget(self):
        d=p.EXAMPLES["risk_parity"];a=p.parity(d);self.assertAlmostEqual(a["weights_pct"][0],200/3,places=8);self.assertAlmostEqual(a["risk_share_pct"][0],50,places=8);p.verify("risk_parity",d,a)
        d=copy.deepcopy(d);d["budget_pct"]=["20","80"];d["model"]["correlation"]=[["1","-0.4"],["-0.4","1"]];a=p.parity(d);p.verify("risk_parity",d,a);self.assertAlmostEqual(a["risk_share_pct"][0],20,places=6)
    def test_invalid_cancel_and_tamper(self):
        for k,change in [("gbm_simulation",{"paths":30001}),("ratio_optimizer",{"grid_pct":1}),("portfolio_backtest",{"lookback":12}),("capm_analysis",{"market_returns_pct":["1"]*12}),("risk_parity",{"budget_pct":["0","100"]})]:
            with self.assertRaises(ValueError):p.parse(k,json.dumps(dict(p.EXAMPLES[k],**change)))
        with self.assertRaises(InterruptedError):p.gbm(p.EXAMPLES["gbm_simulation"],lambda:True)
        with self.assertRaises(InterruptedError):p.backtest(p.EXAMPLES["portfolio_backtest"],lambda:True)
        for k,d in p.EXAMPLES.items():
            a=p.analyze(k,d)
            if k=="gbm_simulation":a["terminal"][0]["sample_mean"]+=1
            elif k=="ratio_optimizer":a["sharpe"]["metrics"]["sharpe"]+=1
            elif k=="portfolio_backtest":a["strategies"]["benchmark"]["ending_capital"]+=10
            elif k=="capm_analysis":a["beta"]+=1
            else:a["risk_share_pct"][0]+=1
            with self.assertRaises(ValueError):p.verify(k,d,a)
    def test_all_five_runtime_workflows(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        for k,d in p.EXAMPLES.items():
            req=k.replace("_","-")+": "+json.dumps(d);self.assertFalse(rt.preview(req,"Aqua")["blocked"])
            r=finish(rt,rt.start(req,"Aqua"));self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0);self.assertIn("Independent check: verified",r["result"])
