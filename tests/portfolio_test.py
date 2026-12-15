"""Synthetic portfolio cases. No market data, investment recommendations or network calls."""
import copy
import json
import math
import random
import statistics
import threading
import time
import unittest
import urllib.request
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import portfolio as p
from runtime import Runtime, Store
from runtime_test import finish,server

BODY=(Path(__file__).parent/"fixtures/portfolio/risk.json").read_text()

def sample(rows,weights=("50","50"),tail=20,frequency="monthly",scenarios=None):
    return dict(frequency=frequency,assets=[f"A{i}" for i in range(len(weights))],
        weights_pct=list(weights),returns_pct=[[str(x) for x in row] for row in rows],
        tail_pct=tail,currency="USD",capital="10000",scenarios=scenarios or [])

def analyze(raw):
    d=p.parse(json.dumps(raw));i=p.intake(d);a=p.primary(d);v=p.verify(d,i,a)
    return d,i,a,v

class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"));self.addCleanup(self.rt.pool.shutdown)

    def test_known_portfolio_and_stress(self):
        d,i,a,v=analyze(sample([[10,0],[-10,0],[20,0]],scenarios=[{"name":"Shock","returns_pct":["-20","0"]}]))
        self.assertEqual(a["compounded_return_pct"],"9.725000")
        self.assertEqual(a["ending_capital"],"10972.500000")
        self.assertEqual(a["max_drawdown_pct"],"5.000000")
        self.assertEqual(a["period_mean_pct"],"3.333333")
        self.assertAlmostEqual(float(a["sample_volatility_pct"]),statistics.stdev([5,-5,10]),places=5)
        self.assertAlmostEqual(float(a["annualized_volatility_pct"]),statistics.stdev([5,-5,10])*math.sqrt(12),places=5)
        self.assertEqual(a["variance_contribution_pct"],["100.000000","0.000000"])
        self.assertEqual(a["correlation"],[["1.000000",None],[None,None]])
        self.assertEqual(a["scenarios"][0],dict(name="Shock",return_pct="-10.000000",pnl="-1000.000000",end_capital="9000.000000"))
        self.assertEqual(v["status"],"verified")
        self.assertEqual(i["input"],d)

    def test_zero_variance_negative_contribution_and_tiny_risk(self):
        rows=[[10,-10],[-10,10],[5,-5]]
        _,_,a,_=analyze(sample(rows))
        self.assertEqual(a["sample_volatility_pct"],"0.000000")
        self.assertEqual(a["variance_contribution_pct"],[None,None])
        self.assertEqual(a["correlation"],[["1.000000","-1.000000"],["-1.000000","1.000000"]])
        _,_,a,_=analyze(sample(rows,("80","20")))
        self.assertEqual(a["variance_contribution_pct"],["133.333333","-33.333333"])
        _,_,a,_=analyze(sample([["0.000001","-0.000001"],["-0.000001","0.000001"],["0.000002","-0.000002"]],("50.000001","49.999999")))
        self.assertIsNotNone(a["variance_contribution_pct"][0])
        self.assertEqual(sum(map(Decimal,a["variance_contribution_pct"])),Decimal(100))
        # The rounded volatility can display zero while exact variance is nonzero.
        self.assertEqual(a["sample_volatility_pct"],"0.000000")

    def test_loss_tail_and_wipeout(self):
        _,_,a,_=analyze(sample([[x,x] for x in [-10,-5,1,2,3,4,5,6,7,8]]))
        self.assertEqual(a["tail_count"],2)
        self.assertEqual(a["tail_threshold_signed_loss_pct"],"5.000000")
        self.assertEqual(a["worst_k_mean_signed_loss_pct"],"7.500000")
        _,_,a,_=analyze(sample([[1,1],[2,2],[3,3]],tail=5))
        self.assertEqual(a["tail_threshold_signed_loss_pct"],"-1.000000")
        self.assertEqual(a["tail_count"],1)
        _,_,a,_=analyze(sample([[-100,-100],[20,20],[5,5]]))
        self.assertEqual(a["compounded_return_pct"],"-100.000000")
        self.assertEqual(a["max_drawdown_pct"],"100.000000")
        self.assertEqual(a["ending_capital"],"0.000000")

    def test_strict_inputs(self):
        t=json.loads(BODY)
        for key,value in [("frequency",[]),("assets",["a","A","b"]),("weights_pct",["50","35","14.999999"]),
             ("weights_pct",["50","51","-1"]),("returns_pct",[[0,1,2]]*3),("returns_pct",[["-100.000001","1","2"]]*3),
             ("returns_pct",[["201","2","3"]]*3),("returns_pct",[["1","2"]]*3),("returns_pct",[["1","2","3"]]*2),
             ("returns_pct",[["1","2","3"]]*61),("tail_pct",True),("tail_pct",1),("capital","0"),
             ("capital","NaN"),("currency","USD\n"),("scenarios",[{"name":"x","returns_pct":["1","2"]}]),
             ("scenarios",[{"name":"x","returns_pct":["1","2","3"]},{"name":"X","returns_pct":["1","2","3"]}])]:
            d=copy.deepcopy(t);d[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):p.parse(json.dumps(d))
        for body in ['{"frequency":"annual","frequency":"monthly"}',"x"*7501]:
            with self.assertRaises(ValueError):p.parse(body)

    def test_maximum_bounds(self):
        weights=("10","20","10","20","10","30")
        raw=sample([["200"]*6]*60,weights,scenarios=[{"name":f"Shock {i}","returns_pct":[str(i)]*6} for i in range(8)])
        _,_,a,v=analyze(raw)
        self.assertEqual(len(a["series"]),60);self.assertEqual(len(a["scenarios"]),8)
        self.assertEqual(a["tail_count"],12)
        self.assertEqual(a["sample_volatility_pct"],"0.000000")
        self.assertEqual(Decimal(a["compounded_return_pct"]),Decimal(3**60-1)*100)
        self.assertLess(len(p.pr.dump(a)),14500)

    def test_tamper_and_independent_disagreement(self):
        d,i,a,v=analyze(json.loads(BODY))
        for k,fn in [(0,lambda x:x.update(observations=100)),(1,lambda x:x.update(max_drawdown_pct="0.000000")),
                     (1,lambda x:x["scenarios"][0].update(pnl="0.000000"))]:
            args=list(copy.deepcopy((i,a)));fn(args[k])
            with self.assertRaises(ValueError):p.verify(d,*args)
        bad=copy.deepcopy(a);bad["sample_volatility_pct"]="999.000000"
        with patch.object(p,"secondary",return_value=bad):
            with self.assertRaises(ValueError):p.verify(d,i,a)
        artifacts={"portfolio_intake":p.pr.dump(i),"portfolio_analyze":p.pr.dump(a),
                   "portfolio_verify":p.pr.dump(dict(v,status="passed"))}
        with self.assertRaises(ValueError):p.step("portfolio_report",BODY,artifacts)

    def test_200_random_portfolio_oracles(self):
        rng=random.Random(1010)
        for _ in range(200):
            m=rng.randint(2,5);n=rng.randint(3,20)
            cuts=[0]+sorted(rng.sample(range(1,100),m-1))+[100]
            weights=[str(b-a) for a,b in zip(cuts,cuts[1:])]
            rows=[[rng.randint(-200,200)/10 for _ in range(m)] for _ in range(n)]
            shocks=[rng.randint(-900,500)/10 for _ in range(m)]
            d,i,a,v=analyze(sample(rows,weights,scenarios=[{"name":"Synthetic","returns_pct":[str(x) for x in shocks]}]))
            wf=[int(w)/100 for w in weights];period=[sum(x*y for x,y in zip(row,wf)) for row in rows]
            path=[1.0]
            for ret in period:path.append(path[-1]*(1+ret/100))
            dd=max(100*(1-x/max(path[:j+1])) for j,x in enumerate(path))
            self.assertAlmostEqual(float(a["period_mean_pct"]),statistics.mean(period),places=5)
            self.assertAlmostEqual(float(a["sample_volatility_pct"]),statistics.stdev(period),places=5)
            self.assertAlmostEqual(float(a["compounded_return_pct"]),100*(path[-1]-1),places=5)
            self.assertAlmostEqual(float(a["max_drawdown_pct"]),dd,places=5)
            worst=sorted(period)[:math.ceil(n*.2)]
            self.assertAlmostEqual(float(a["worst_k_mean_signed_loss_pct"]),-statistics.mean(worst),places=5)
            self.assertAlmostEqual(float(a["scenarios"][0]["pnl"]),100*sum(x*y for x,y in zip(wf,shocks)),places=5)
            self.assertAlmostEqual(sum(float(x) for x in a["variance_contribution_pct"]),100,places=5)
            self.assertEqual(v["status"],"verified")

    def test_actual_runtime_and_help(self):
        h=finish(self.rt,self.rt.start("portfolio-risk: help"))
        self.assertEqual(h["state"],"complete");self.assertEqual(len(p.parse(h["result"].split("Example: ")[1].splitlines()[0])["assets"]),2)
        q="portfolio-risk: "+BODY
        preview=self.rt.preview(q,"Aqua",external=True)
        self.assertFalse(preview["destination"]);self.assertFalse(preview["usesModel"])
        r=finish(self.rt,self.rt.start(q,"Aqua"))
        self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0)
        self.assertEqual(len(r["events"]),4);self.assertIn("Hypothetical simultaneous",r["result"])

    def test_authenticated_http_no_network(self):
        http=server(":memory:",0);threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**kw)).encode(),
                headers={"Origin":base,"Authorization":"Bearer "+http.token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
        try:
            with patch("network._send",side_effect=AssertionError("No external requests")) as send:
                req="portfolio-risk: "+BODY
                self.assertFalse(call("preview",request=req,mode="Aqua",external=True)["destination"])
                key=call("start",request=req,mode="Aqua")
                for _ in range(200):
                    r=call("get",id=key)
                    if r["state"]!="running":break
                    time.sleep(.01)
                self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0)
                self.assertIn("Independent arithmetic check: verified",r["result"]);send.assert_not_called()
        finally:
            http.shutdown();http.server_close();http.runtime.pool.shutdown()

if __name__=="__main__":unittest.main()
