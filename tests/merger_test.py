"""M&A accretion tests, including failed currency intake without any arithmetic."""
import copy,json,random,threading,unittest,urllib.request
from decimal import Decimal
from unittest.mock import patch
import merger as m
from runtime import Runtime,Store
from runtime_test import finish,server
class MergerTests(unittest.TestCase):
    def check(self,raw):
        d=m.parse(json.dumps(raw));i=m.intake(d);a=m.primary(d);v=m.verify(d,i,a);self.assertEqual(v["status"],"verified");return d,i,a,v
    def test_golden_financing_and_eps(self):
        _,_,a,_=self.check(m.EXAMPLE);d=a["deal"];s=a["scenarios"][1]
        self.assertEqual(d["purchase_equity_value"],"150.000000")
        self.assertEqual(d["new_shares"],"3.000000");self.assertEqual(d["combined_shares"],"53.000000")
        self.assertEqual(d["remaining_available_cash"],"12.000000")
        self.assertEqual(s["net_operating_synergy"],"10.000000")
        self.assertEqual(s["recurring"]["eps"],"2.290472");self.assertEqual(s["recurring"]["accretion_pct"],"14.523585")
        self.assertEqual(s["first_year"]["accretion_pct"],"8.155660")
        self.assertEqual(a["scenarios"][0]["first_year"]["direction"],"decrease")
        self.assertEqual(s["break_even_net_synergy"],"-10.526667")
    def test_currency_mismatch_no_calculation(self):
        d=copy.deepcopy(m.EXAMPLE);d["target"]["currency"]="EUR";q="merger-analysis: "+json.dumps(d)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch.object(m,"primary",side_effect=AssertionError("No calculation allowed")) as primary,patch.object(m,"secondary",side_effect=AssertionError("No verification allowed")) as secondary:
            preview=rt.preview(q,"Aqua",external=True)
            self.assertIn("Currency mismatch",preview["blocked"]);self.assertFalse(preview["destination"])
            run=finish(rt,rt.start(q,"Aqua"))
            self.assertEqual(run["state"],"failed");self.assertIn("Currency mismatch",run["error"])
            self.assertEqual(run["artifacts"],{});self.assertEqual([e["step"] for e in run["events"]],["merger_intake"])
            self.assertEqual(run["model_calls"],0);primary.assert_not_called();secondary.assert_not_called()
    def test_negative_zero_baseline_and_exact_neutral(self):
        d=copy.deepcopy(m.EXAMPLE)
        for x in ("0","-10"):
            d["acquirer"]["net_income"]=x;_,_,a,_=self.check(d)
            self.assertTrue(all(s["recurring"]["accretion_pct"] is None and s["first_year"]["accretion_pct"] is None for s in a["scenarios"]))
        d["acquirer"]["net_income"]="100";d["target"]["net_income"]="10";d.update(cash_pct="0",debt_pct="0",stock_pct="100",offer_price="10",transaction_fees="0",incremental_tax_pct="0")
        d["scenarios"]=[dict(name="Neutral",cost_savings="0",incremental_revenue="0",contribution_margin_pct="0",dis_synergies="0",incremental_amortization="0",integration_cost="0")]
        _,_,a,_=self.check(d);self.assertEqual(a["scenarios"][0]["recurring"]["direction"],"unchanged")
        self.assertEqual(a["scenarios"][0]["recurring"]["accretion_pct"],"0.000000")
        d["incremental_tax_pct"]="100";_,_,a,_=self.check(d);self.assertIsNone(a["scenarios"][0]["break_even_net_synergy"])
    def test_reject_inconsistent_inputs(self):
        for key,value in [("scale","units"),("period_end","2025-09-30"),("basis","IFRS"),("currency","EUR"),("diluted_shares","0"),("share_price","NaN"),("net_income",100)]:
            d=copy.deepcopy(m.EXAMPLE);d["target"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):m.parse(json.dumps(d))
        for key,value in [("cash_pct","31"),("available_cash","47"),("offer_price","0"),("new_debt_rate_pct","201"),("transaction_fees","-1")]:
            d=copy.deepcopy(m.EXAMPLE);d[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):m.parse(json.dumps(d))
        with self.assertRaises(ValueError):m.parse('{"acquirer":{},"acquirer":{}}')
    def test_300_independent_cases(self):
        rng=random.Random(1515)
        for _ in range(300):
            d=copy.deepcopy(m.EXAMPLE)
            ain=rng.randint(-100,300);tin=rng.randint(-80,100);ash=rng.randint(1,200);tsh=rng.randint(1,100);ap=rng.randint(1,100);tp=rng.randint(1,100);offer=rng.randint(1,100)
            cashpc=rng.randint(0,100);debtpc=rng.randint(0,100-cashpc);stockpc=100-cashpc-debtpc
            fee=rng.randint(0,20);ir=rng.randint(0,20);yieldp=rng.randint(0,10);tax=rng.randint(0,100)
            sy=rng.randint(0,100);rev=rng.randint(0,100);margin=rng.randint(0,100);dis=rng.randint(0,50);amort=rng.randint(0,50);integration=rng.randint(0,100)
            d["acquirer"].update(net_income=str(ain),diluted_shares=str(ash),share_price=str(ap))
            d["target"].update(net_income=str(tin),diluted_shares=str(tsh),share_price=str(tp))
            d.update(offer_price=str(offer),cash_pct=str(cashpc),debt_pct=str(debtpc),stock_pct=str(stockpc),available_cash="1000000",transaction_fees=str(fee),new_debt_rate_pct=str(ir),cash_yield_pct=str(yieldp),incremental_tax_pct=str(tax))
            d["scenarios"]=[dict(name="Trial",cost_savings=str(sy),incremental_revenue=str(rev),contribution_margin_pct=str(margin),dis_synergies=str(dis),incremental_amortization=str(amort),integration_cost=str(integration))]
            _,_,a,_=self.check(d);s=a["scenarios"][0]
            purchase=offer*tsh;shares=ash+purchase*stockpc/100/ap;net_sy=sy+rev*margin/100-dis
            financing=purchase*debtpc/100*ir/100+(purchase*cashpc/100+fee)*yieldp/100
            rec=ain+tin+(net_sy-amort-financing)*(100-tax)/100
            first=rec-integration*(100-tax)/100-fee
            self.assertAlmostEqual(float(a["deal"]["combined_shares"]),shares,places=5)
            self.assertAlmostEqual(float(s["net_operating_synergy"]),net_sy,places=5)
            for key,earn in (("recurring",rec),("first_year",first)):
                eps=earn/shares;self.assertAlmostEqual(float(s[key]["eps"]),eps,places=5)
                if ain>0:self.assertAlmostEqual(float(s[key]["accretion_pct"]),(eps/(ain/ash)-1)*100,places=5)
                else:self.assertIsNone(s[key]["accretion_pct"])
    def test_extreme_tamper(self):
        d=copy.deepcopy(m.EXAMPLE)
        d["acquirer"].update(net_income="1000000000000",diluted_shares="0.000001",share_price="0.000001")
        d["target"].update(net_income="-1000000000000",diluted_shares="1000000000000",share_price="0.000001")
        d.update(offer_price="1000000000000",cash_pct="0",debt_pct="0",stock_pct="100",transaction_fees="0")
        d,i,a,v=self.check(d)
        self.assertLess(len(m.pr.dump(a)),15000)
        bad=copy.deepcopy(a);bad["scenarios"][0]["recurring"]["eps"]="123.000000"
        with self.assertRaises(ValueError):m.verify(d,i,bad)
        with patch.object(m,"secondary",return_value=bad),self.assertRaises(ValueError):m.verify(d,i,a)
    def test_http_preflight_and_valid_workflow(self):
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start();base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("No external calls")) as send:
                wrong=copy.deepcopy(m.EXAMPLE);wrong["target"]["currency"]="EUR"
                self.assertIn("Currency mismatch",call("preview",request="merger-analysis: "+json.dumps(wrong),mode="Aqua",external=True)["blocked"])
                q="merger-analysis: "+json.dumps(m.EXAMPLE);self.assertFalse(call("preview",request=q,mode="Aqua",external=True)["blocked"])
                run=finish(http.runtime,call("start",request=q,mode="Aqua"));self.assertEqual(run["state"],"complete",run);self.assertEqual(run["model_calls"],0)
                self.assertIn("Independent arithmetic check: verified",run["result"]);self.assertEqual(len(run["artifacts"]),4);send.assert_not_called()
        finally:http.shutdown();http.server_close();http.runtime.pool.shutdown()
    def test_help(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("merger-analysis: help","Aqua"));self.assertIn("Example:",r["result"])
if __name__=="__main__":unittest.main()
