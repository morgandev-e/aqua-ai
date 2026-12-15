"""Buyout golden fixtures and independent seeded transaction oracles."""
import copy,json,random,threading,unittest,urllib.request
from decimal import Decimal
from unittest.mock import patch
import buyout as b
from runtime import Runtime,Store
from runtime_test import finish,server
class BuyoutTests(unittest.TestCase):
    def check(self,raw):
        d=b.parse(json.dumps(raw));i=b.intake(d);a=b.primary(d);v=b.verify(d,i,a);self.assertEqual(v["status"],"verified");return d,i,a,v
    def test_golden_and_sources(self):
        _,_,a,_=self.check(b.EXAMPLE)
        self.assertEqual(a["sources_uses"]["total_uses"],"108.000000")
        self.assertEqual(a["sources_uses"]["sponsor_equity"],"48.000000")
        self.assertEqual(a["sources_uses"]["total_sources"],"108.000000")
        s=a["scenarios"][1];self.assertEqual(s["years"][0]["sweep"],"0.150000")
        self.assertEqual(s["years"][-1]["closing_debt"],"36.719460")
        self.assertEqual(s["sponsor_proceeds"],"160.360540")
        self.assertEqual(s["irr_pct"],"49.492277")
        self.assertEqual(a["base_sensitivity"][1]["irr_pct"],s["irr_pct"])
    def test_shortfall_and_opening_floor(self):
        d=copy.deepcopy(b.EXAMPLE);_,_,a,_=self.check(d);s=a["scenarios"][0]
        self.assertEqual(s["status"],"funding_shortfall");self.assertEqual(s["first_buffer_breach"],1)
        self.assertEqual(s["peak_buffer_shortfall"],"9.900000");self.assertIsNone(s["irr_pct"])
        d["minimum_cash"]="10";_,_,a,_=self.check(d)
        self.assertTrue(all(s["first_buffer_breach"]==0 and s["moic"] is None for s in a["scenarios"]))
        self.assertTrue(all(x["irr_pct"] is None for x in a["base_sensitivity"]))
    def test_debt_cap_and_total_loss(self):
        d=copy.deepcopy(b.EXAMPLE);d.update(initial_debt="1",interest_pct="0",minimum_cash="0",initial_cash="0")
        d["scenarios"]=[dict(name="Base",exit_multiple="7",years=[b.year("100","100"),b.year("100","100")])]
        _,_,a,_=self.check(d);s=a["scenarios"][0]
        self.assertEqual(s["years"][0]["mandatory_paid"],"1.000000");self.assertEqual(s["years"][1]["mandatory_paid"],"0.000000")
        self.assertEqual(s["years"][1]["closing_debt"],"0.000000")
        d.update(initial_debt="60",entry_fees="0",tax_pct="0",sweep_pct="0",exit_fee_pct="100")
        d["scenarios"]=[dict(name="Base",exit_multiple="1",years=[dict(ebitda="1",depreciation="0",capex="0",change_nwc="0",mandatory_principal="0")])]
        _,_,a,_=self.check(d);s=a["scenarios"][0]
        self.assertEqual(s["status"],"modeled");self.assertEqual(s["sponsor_proceeds"],"0.000000")
        self.assertEqual(s["moic"],"0.000000");self.assertIsNone(s["irr_pct"])
        d["scenarios"][0]["years"][0]["ebitda"]="0"
        _,_,a,_=self.check(d);self.assertEqual(a["scenarios"][0]["status"],"nonpositive_exit_ebitda")
    def test_bad_inputs(self):
        for k,val in [("entry_ev","0"),("initial_debt","108"),("minimum_cash","-1"),("interest_pct","101"),("exit_fee_pct",2),("sweep_pct","NaN"),("base","Other"),("scale",[]),("exit_multiples",["5","5.0"])]:
            d=copy.deepcopy(b.EXAMPLE);d[k]=val
            with self.subTest(k=k),self.assertRaises(ValueError):b.parse(json.dumps(d))
        for k,val in [("capex","-1"),("depreciation","-1"),("mandatory_principal","-1"),("ebitda","1e5")]:
            d=copy.deepcopy(b.EXAMPLE);d["scenarios"][0]["years"][0][k]=val
            with self.assertRaises(ValueError):b.parse(json.dumps(d))
        with self.assertRaises(ValueError):b.parse('{"currency":"USD","currency":"EUR"}')
    def test_300_random_independent_oracles(self):
        rng=random.Random(1414)
        for _ in range(300):
            d=copy.deepcopy(b.EXAMPLE);entry=rng.randint(100,500);fees=rng.randint(0,20);opening=rng.randint(0,30);floor=rng.randint(0,20);debt0=rng.randint(0,entry-1);ir=rng.randint(0,20);taxrate=rng.randint(0,40);sweep_rate=rng.randint(0,100);exit_fees=rng.randint(0,10);mult=rng.randint(1,15)
            d.update(entry_ev=str(entry),entry_fees=str(fees),initial_cash=str(opening),minimum_cash=str(floor),initial_debt=str(debt0),interest_pct=str(ir),tax_pct=str(taxrate),sweep_pct=str(sweep_rate),exit_fee_pct=str(exit_fees))
            cash=opening;debt=debt0;first=0 if cash<floor else None;peak=max(0,floor-cash);yrs=[];expect=[]
            for t in range(1,rng.randint(1,6)+1):
                e=rng.randint(-20,150);dep=rng.randint(0,10);cap=rng.randint(0,30);nwc=rng.randint(-10,10);m=rng.randint(0,30)
                yrs.append(dict(ebitda=str(e),depreciation=str(dep),capex=str(cap),change_nwc=str(nwc),mandatory_principal=str(m)))
                interest=debt*ir/100;tax=max(e-dep-interest,0)*taxrate/100;mandatory=min(m,debt)
                cash_before=cash+e-interest-tax-cap-nwc-mandatory
                sweep=min(debt-mandatory,max(0,cash_before-floor)*sweep_rate/100)
                debt-=mandatory+sweep;cash=cash_before-sweep;gap=max(0,floor-cash);peak=max(peak,gap)
                if gap>1e-8 and first is None:first=t
                expect.append((debt,cash,gap,sweep))
            d["scenarios"]=[dict(name="Base",exit_multiple=str(mult),years=yrs)]
            _,_,a,_=self.check(d);s=a["scenarios"][0]
            for row,truth in zip(s["years"],expect):
                for k,z in zip(("closing_debt","closing_cash","buffer_shortfall","sweep"),truth):self.assertAlmostEqual(float(row[k]),z,places=5)
            self.assertEqual(s["first_buffer_breach"],first);self.assertAlmostEqual(float(s["peak_buffer_shortfall"]),peak,places=5)
            if first is not None or e<=0:self.assertIsNone(s["moic"])
            else:
                proceeds=max(0,e*mult*(1-exit_fees/100)+cash-debt);ratio=proceeds/(entry+fees+opening-debt0)
                self.assertAlmostEqual(float(s["moic"]),ratio,places=5)
                if ratio:self.assertAlmostEqual(float(s["irr_pct"]),(ratio**(1/len(yrs))-1)*100,places=5)
                else:self.assertIsNone(s["irr_pct"])
    def test_extreme_bounds_tamper(self):
        d=copy.deepcopy(b.EXAMPLE);d.update(entry_ev="1000000000000",entry_fees="0",initial_cash="0",minimum_cash="0",initial_debt="999999999999.999999",interest_pct="0",tax_pct="0",sweep_pct="100",exit_fee_pct="0")
        y=dict(ebitda="1000000000000",depreciation="0",capex="0",change_nwc="-1000000000000",mandatory_principal="0")
        d["scenarios"]=[dict(name=n,exit_multiple="50",years=[dict(y) for i in range(6)]) for n in ["Base","Bull","Bear"]]
        d["exit_multiples"]=["1","10","20","30","40","45","50"]
        d,i,a,v=self.check(d)
        for val in (b.pr.dump(i),b.pr.dump(a),b.render(d,a,v)):self.assertLess(len(val),15000)
        bad=copy.deepcopy(a);bad["scenarios"][0]["years"][0]["closing_debt"]="999.000000"
        with self.assertRaises(ValueError):b.verify(d,i,bad)
        with patch.object(b,"secondary",return_value=bad),self.assertRaises(ValueError):b.verify(d,i,a)
    def test_authenticated_workflow(self):
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start();base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("No external calls")) as send:
                q="leveraged-buyout: "+json.dumps(b.EXAMPLE)
                self.assertFalse(call("preview",request=q,mode="Aqua",external=True)["destination"])
                run=finish(http.runtime,call("start",request=q,mode="Aqua"));self.assertEqual(run["state"],"complete",run)
                self.assertEqual(run["model_calls"],0);self.assertIn("Independent arithmetic check: verified",run["result"]);self.assertEqual(len(run["artifacts"]),4);send.assert_not_called()
        finally:http.shutdown();http.server_close();http.runtime.pool.shutdown()
    def test_help(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("leveraged-buyout: help","Aqua"));self.assertIn("Example:",r["result"])
if __name__=="__main__":unittest.main()
