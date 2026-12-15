"""Hypothetical forecasts; independent numeric oracles, failure and integration checks."""
import copy,json,random,unittest,threading,urllib.request
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import forecast as f
import valuation
from runtime import Runtime,Store
from runtime_test import finish,server
class ForecastTests(unittest.TestCase):
    def check(self,raw):
        d=f.parse(json.dumps(raw));i=f.intake(d);a=f.primary(d);v=f.verify(d,i,a)
        self.assertEqual(v["status"],"verified")
        return d,i,a,v
    def test_golden_base(self):
        d,i,a,v=self.check(f.EXAMPLE);y=a["scenarios"][1]["years"][0]
        expected={"revenue":"110.000000","ebitda":"22.000000","ebit":"17.600000","interest":"1.800000","tax":"3.950000","net_income":"11.850000","change_nwc":"1.500000","cfo":"14.750000","fcff":"9.500000","cash_change":"3.150000","closing_cash":"18.150000","closing_debt":"25.000000"}
        for k,z in expected.items():self.assertEqual(y[k],z,k)
        self.assertEqual(a["scenarios"][1]["years"][1]["closing_cash"],"23.476000")
    def test_deficit_opening_and_no_tax_benefit(self):
        d=copy.deepcopy(f.EXAMPLE);d.update(opening_cash="0",opening_debt="0")
        d["scenarios"]=[dict(name="Base",years=[f.example_year("0","-10","0"),f.example_year("0","25","0")])]
        _,_,a,_=self.check(d);s=a["scenarios"][0];y=s["years"][0]
        self.assertEqual(s["first_buffer_breach"],0)
        self.assertEqual(s["peak_buffer_shortfall"],"21.000000")
        self.assertEqual(y["closing_cash"],"-16.000000")
        self.assertEqual(y["tax"],"0.000000")
        self.assertIsNone(y["interest_coverage"])
    def test_zero_revenue_and_working_capital_release(self):
        d=copy.deepcopy(f.EXAMPLE);d["scenarios"]=[dict(name="Base",years=[f.example_year("-100","20","0")])]
        _,_,a,_=self.check(d);y=a["scenarios"][0]["years"][0]
        self.assertEqual(y["revenue"],"0.000000");self.assertEqual(y["change_nwc"],"-15.000000")
        self.assertEqual(y["fcff"],"15.000000");self.assertEqual(y["closing_cash"],"28.200000")
    def test_bad_inputs(self):
        for key,value in [("opening_cash","-1"),("opening_debt","1"),("minimum_cash","NaN"),("opening_revenue",10),("currency","usd"),("scale",[]),("extra",1)]:
            d=copy.deepcopy(f.EXAMPLE);d[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):f.parse(json.dumps(d))
        for key,value in [("growth_pct","-100.000001"),("principal","31"),("tax_pct","101"),("nwc_pct","-101"),("capex_pct","-1"),("interest_pct",True)]:
            d=copy.deepcopy(f.EXAMPLE);d["scenarios"][0]["years"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):f.parse(json.dumps(d))
        d=copy.deepcopy(f.EXAMPLE);d["scenarios"][1]["years"].pop()
        with self.assertRaises(ValueError):f.parse(json.dumps(d))
        with self.assertRaises(ValueError):f.parse('{"currency":"USD","currency":"EUR"}')
    def test_max_size_and_tamper(self):
        d=copy.deepcopy(f.EXAMPLE);d.update(opening_revenue="1000000000000",opening_cash="1000000000000",opening_debt="1000000000000",opening_nwc="-1000000000000")
        y={k:"100" for k in f.DRIVERS};y.update(principal="0",ebitda_margin_pct="-100")
        d["scenarios"]=[dict(name=x,years=[dict(y) for _ in range(6)]) for x in ["A","B","C"]]
        d,i,a,v=self.check(d)
        for part in [f.pr.dump(i),f.pr.dump(a),f.render(d,a,v)]:self.assertLess(len(part),15000)
        bad=copy.deepcopy(a);bad["scenarios"][0]["years"][0]["closing_cash"]="0.000000"
        with self.assertRaises(ValueError):f.verify(d,i,bad)
        with patch.object(f,"secondary",return_value=bad),self.assertRaises(ValueError):f.verify(d,i,a)
    def test_300_independent_oracle_cases(self):
        rng=random.Random(1212)
        for _ in range(300):
            d=copy.deepcopy(f.EXAMPLE)
            revenue=rng.randint(0,1000);cash=rng.randint(0,100);debt=rng.randint(0,100);nwc=rng.randint(-100,100);floor=rng.randint(0,30)
            d.update(opening_revenue=str(revenue),opening_cash=str(cash),opening_debt=str(debt),opening_nwc=str(nwc),minimum_cash=str(floor))
            ys=[];expected=[];peak=max(0,floor-cash);first=0 if cash<floor else None
            for t in range(1,rng.randint(1,6)+1):
                g=rng.randint(-100,100);m=rng.randint(-50,50);dep=rng.randint(0,15);capex=rng.randint(0,25);working=rng.randint(-20,50);tax=rng.randint(0,40);interest=rng.randint(0,20);principal=rng.randint(0,debt)
                ys.append(dict(growth_pct=str(g),ebitda_margin_pct=str(m),depreciation_pct=str(dep),capex_pct=str(capex),nwc_pct=str(working),tax_pct=str(tax),interest_pct=str(interest),principal=str(principal)))
                revenue=revenue+revenue*g/100
                earnings=revenue*(m-dep)/100;int_cost=debt*interest/100
                actual_tax=(earnings-int_cost)*tax/100 if earnings>int_cost else 0
                unlevered_tax=max(earnings,0)*tax/100
                end_nwc=revenue*working/100
                fcff=revenue*m/100-unlevered_tax-revenue*capex/100+nwc-end_nwc
                cash+=revenue*m/100-int_cost-actual_tax-revenue*capex/100+nwc-end_nwc-principal
                nwc=end_nwc;debt-=principal;gap=max(0,floor-cash);peak=max(peak,gap)
                if gap>1e-8 and first is None:first=t
                expected.append((revenue,fcff,cash,debt,gap))
            d["scenarios"]=[dict(name="Random",years=ys)]
            _,_,a,_=self.check(d);s=a["scenarios"][0]
            for row,truth in zip(s["years"],expected):
                for k,z in zip(("revenue","fcff","closing_cash","closing_debt","buffer_shortfall"),truth):self.assertAlmostEqual(float(row[k]),z,places=5)
            self.assertAlmostEqual(float(s["peak_buffer_shortfall"]),peak,places=5)
            self.assertEqual(s["first_buffer_breach"],first)
    def test_end_to_end_local_and_dcf_handoff(self):
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start();base="http://"+http.host
        def call(op,**args):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**args)).encode(),headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("network forbidden")) as send:
                request="financial-forecast: "+json.dumps(f.EXAMPLE)
                self.assertFalse(call("preview",request=request,mode="Aqua",external=True)["destination"])
                run=finish(http.runtime,call("start",request=request,mode="Aqua"))
                self.assertEqual(run["state"],"complete",run);self.assertEqual(run["model_calls"],0)
                self.assertIn("Independent arithmetic check: verified",run["result"])
                a=json.loads(run["artifacts"]["forecast_analyze"])
                # Caller explicitly supplies WACC/growth/bridge; forecast only supplies FCFF.
                d=copy.deepcopy(valuation.EXAMPLE);d["cash"]="15";d["debt"]="30"
                for x,y in zip(d["scenarios"],a["scenarios"]):x["fcff"]=[z["fcff"] for z in y["years"]]
                val=finish(http.runtime,call("start",request="dcf-valuation: "+json.dumps(d),mode="Aqua"))
                self.assertEqual(val["state"],"complete",val);self.assertIn("Independent arithmetic check: verified",val["result"])
                send.assert_not_called()
        finally:http.shutdown();http.server_close();http.runtime.pool.shutdown()
    def test_help(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("financial-forecast: help","Aqua"));self.assertIn("Example:",r["result"])
if __name__=="__main__":unittest.main()
