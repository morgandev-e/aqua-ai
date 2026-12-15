"""Comparable company arithmetic and strict comparability checks."""
import copy,json,random,statistics,threading,unittest,urllib.request
from decimal import Decimal
from unittest.mock import patch
import peers as p
from runtime import Runtime,Store
from runtime_test import finish,server
class PeerTests(unittest.TestCase):
    def check(self,raw):
        d=p.parse(json.dumps(raw));i=p.intake(d);a=p.primary(d);v=p.verify(d,i,a);self.assertEqual(v["status"],"verified")
        return d,i,a,v
    def test_golden_and_medians(self):
        _,_,a,_=self.check(p.EXAMPLE);m=a["companies"][0]["metrics"]
        for k,n in {"gross_margin_pct":"40.000000","ev_ebitda":"7.000000","price_earnings":"12.000000","current_ratio":"2.000000","return_average_assets_pct":"10.526316","return_average_equity_pct":"26.666667","fcf_margin_pct":"10.000000"}.items():self.assertEqual(m[k],n)
        self.assertEqual(a["companies"][0]["enterprise_value"],"140.000000")
        self.assertIsNone(a["companies"][2]["metrics"]["price_earnings"])
        self.assertEqual(a["group"]["price_earnings"],dict(valid=2,median="11.714286"))
    def test_comparability_fail_closed(self):
        for k,val in [("scale","units"),("currency","EUR"),("basis","IFRS"),("industry","Other"),("period_end","2025-09-30"),("valuation_date","2026-01-01"),("period_end","2025-02-30"),("name","alpha"),("assets","101"),("cash","51"),("debt","61"),("current_liabilities","61"),("prior_equity","91"),("current_assets","101"),("market_cap",None),("preferred_market_value","1"),("minority_market_value","1"),("nonoperating_cash","11"),("revenue",100),("capex","-1")]:
            d=copy.deepcopy(p.EXAMPLE);d["peers"][1][k]=val
            with self.subTest(k=k,val=val),self.assertRaises(ValueError):p.parse(json.dumps(d))
        with self.assertRaises(ValueError):p.parse('{"peers":[],"peers":[]}')
    def test_invalid_denominators_and_missing_market(self):
        a=p.company("Zero");a.update(revenue="0",prior_revenue="0",interest="0",ebit="-5",depreciation="5",net_income="0",current_liabilities="0",equity="-10",liabilities="110")
        for k in p.MARKET:a[k]=None
        b=copy.deepcopy(a);b["name"]="Other";d,_,out,_=self.check({"peers":[a,b]})
        for k in ("revenue_growth_pct","gross_margin_pct","current_ratio","debt_equity","interest_coverage","net_debt_ebitda","ev_revenue","ev_ebitda","price_earnings","price_book","return_average_equity_pct"):
            self.assertEqual(out["group"][k],{"valid":0,"median":None})
        self.assertIsNone(out["companies"][0]["enterprise_value"])
    def test_negative_ev_and_net_cash(self):
        a=p.company("Cash");a.update(cash="50",debt="0",market_cap="1",nonoperating_cash="50")
        b=p.company("Other")
        _,_,out,_=self.check({"peers":[a,b]});x=out["companies"][0]
        self.assertEqual(x["enterprise_value"],"-49.000000")
        self.assertIsNone(x["metrics"]["ev_ebitda"])
        self.assertEqual(x["metrics"]["net_debt_ebitda"],"-2.500000")
        self.assertEqual(out["group"]["ev_ebitda"],{"valid":1,"median":"7.000000"})
    def test_300_random_independent_oracle_cases(self):
        rng=random.Random(1313)
        for _ in range(300):
            rows=[];truth=[]
            for i in range(rng.randint(2,6)):
                x=p.company("Peer "+str(i))
                r=rng.randint(0,1000);prior=rng.randint(0,1000);ebit=rng.randint(-100,200);dep=rng.randint(0,100);income=rng.randint(-100,200);cfo=rng.randint(-100,200);capex=rng.randint(0,100);mc=rng.randint(1,1000)
                x.update(revenue=str(r),prior_revenue=str(prior),ebit=str(ebit),depreciation=str(dep),net_income=str(income),cfo=str(cfo),capex=str(capex),market_cap=str(mc))
                rows.append(x)
                truth.append(dict(revenue_growth_pct=(r/prior-1)*100 if prior else None,ev_ebitda=(mc+20)/(ebit+dep) if ebit+dep>0 else None,price_earnings=mc/income if income>0 else None,fcf_margin_pct=(cfo-capex)*100/r if r else None,return_average_equity_pct=income*200/75))
            _,_,out,_=self.check({"peers":rows})
            for actual,expected in zip(out["companies"],truth):
                for k,val in expected.items():
                    if val is None:self.assertIsNone(actual["metrics"][k])
                    else:self.assertAlmostEqual(float(actual["metrics"][k]),val,places=5)
            for k in truth[0]:
                vals=[x[k] for x in truth if x[k] is not None]
                self.assertEqual(out["group"][k]["valid"],len(vals))
                if vals:self.assertAlmostEqual(float(out["group"][k]["median"]),statistics.median(vals),places=5)
                else:self.assertIsNone(out["group"][k]["median"])
    def test_max_bounds_and_tamper(self):
        d={"peers":[]}
        for i in range(6):
            a=p.company("X"*38+str(i),revenue="1000000000000",net="0.000001",cap="1000000000000")
            a.update(prior_revenue="0.000001",cogs="1000000000000",ebit="1000000000000",depreciation="1000000000000",assets="1000000000000",prior_assets="1000000000000",equity="0.000001",liabilities="999999999999.999999",prior_equity="0.000001",current_assets="1000000000000",current_liabilities="0.000001",cash="1000000000000",debt="999999999999.999999",interest="0.000001",cfo="-1000000000000",capex="1000000000000",nonoperating_cash="1000000000000",industry="X"*64,basis="Y"*64)
            d["peers"].append(a)
        self.assertLess(len(json.dumps(d)),7501)
        d,i,a,v=self.check(d)
        for x in (p.pr.dump(i),p.pr.dump(a),p.render(d,a,v)):self.assertLess(len(x),15000)
        bad=copy.deepcopy(a);bad["group"]["price_earnings"]["valid"]=0
        with self.assertRaises(ValueError):p.verify(d,i,bad)
        with patch.object(p,"secondary",return_value=bad),self.assertRaises(ValueError):p.verify(d,i,a)
    def test_local_http(self):
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start();base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("No external calls")) as send:
                q="peer-comparison: "+json.dumps(p.EXAMPLE)
                self.assertFalse(call("preview",request=q,mode="Aqua",external=True)["destination"])
                run=finish(http.runtime,call("start",request=q,mode="Aqua"))
                self.assertEqual(run["state"],"complete",run);self.assertEqual(run["model_calls"],0)
                self.assertIn("Independent arithmetic check: verified",run["result"]);self.assertEqual(len(run["artifacts"]),4)
                send.assert_not_called()
        finally:http.shutdown();http.server_close();http.runtime.pool.shutdown()
    def test_help(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("peer-comparison: help","Aqua"));self.assertIn("Example:",r["result"])
if __name__=="__main__":unittest.main()
