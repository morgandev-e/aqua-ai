import copy,json,random,unittest,threading,urllib.request,urllib.error,tempfile
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import valuation as v
from runtime import Runtime,Store
from runtime_test import finish,server
class ValuationTests(unittest.TestCase):
    def check(self,raw):
        d=v.parse(json.dumps(raw));i=v.intake(d);a=v.primary(d);verified=v.verify(d,i,a)
        self.assertEqual(verified["status"],"verified")
        return d,i,a,verified
    def test_golden(self):
        d,i,a,check=self.check(v.EXAMPLE)
        base=a["scenarios"][1];self.assertEqual(base["operating_value"],"163.636364")
        self.assertEqual(base["equity_residual"],"133.636364")
        self.assertEqual(base["per_share"],"13.363636")
        self.assertEqual(a["sensitivity_equity"][1][1],base["equity_residual"])
    def test_invalid_inputs_and_deficit(self):
        for field,value in [("shares","0"),("shares",10),("cash","1e6"),("debt","NaN"),("base","Other"),("scale",[]),("unexpected",1),("sensitivity",{"wacc_pct":["10","10.0"],"growth_pct":["1"]})]:
            d=copy.deepcopy(v.EXAMPLE);d[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):v.parse(json.dumps(d))
        for key,value in [("fcff",["10","10","0"]),("growth_pct","10"),("wacc_pct","0"),("name","Bear"),("fcff",["1"])]:
            d=copy.deepcopy(v.EXAMPLE);d["scenarios"][1][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):v.parse(json.dumps(d))
        d=copy.deepcopy(v.EXAMPLE);d["debt"]="10000";d["scenarios"][1]["fcff"]=["-100","5","14"]
        d["sensitivity"]={"wacc_pct":["2","10"],"growth_pct":["2","4"]}
        _,_,a,_=self.check(d);self.assertIsNone(a["scenarios"][1]["per_share"]);self.assertEqual(a["sensitivity_equity"][0],[None,None])
    def test_extreme_and_tamper(self):
        d=copy.deepcopy(v.EXAMPLE);d["scenarios"]=[{"name":"Base","fcff":["1000000000000"]*8,"wacc_pct":"0.01","growth_pct":"0"}];d["shares"]="0.000001"
        d["sensitivity"]={"wacc_pct":[str(x) for x in range(1,8)],"growth_pct":[str(x) for x in range(-3,4)]}
        d,i,a,check=self.check(d)
        self.assertLess(len(v.pr.dump(a)),14500)
        self.assertLess(len(v.render(d,a,check)),14500)
        bad=copy.deepcopy(a);bad["scenarios"][0]["equity_residual"]="1.000000"
        with self.assertRaises(ValueError):v.verify(d,i,bad)
        with patch.object(v,"secondary",return_value=bad),self.assertRaises(ValueError):v.verify(d,i,a)
    def test_200_seeded_independent_oracles(self):
        rng=random.Random(1111)
        for _ in range(200):
            d=copy.deepcopy(v.EXAMPLE);n=rng.randint(1,8)
            flows=[rng.randint(-50,100) for _ in range(n-1)]+[rng.randint(1,100)]
            w=rng.randint(6,25);g=rng.randint(-5,5);cash=rng.randint(0,100);debt=rng.randint(0,1000)
            d.update(cash=str(cash),debt=str(debt),shares="10",scenarios=[dict(name="Base",fcff=list(map(str,flows)),wacc_pct=str(w),growth_pct=str(g))])
            _,_,a,_=self.check(d)
            future=sum(f/(1+w/100)**(t+1) for t,f in enumerate(flows))
            oracle=future+flows[-1]*(1+g/100)/((w-g)/100)/(1+w/100)**n
            self.assertAlmostEqual(float(a["scenarios"][0]["operating_value"]),oracle,places=5)
            self.assertAlmostEqual(float(a["scenarios"][0]["equity_residual"]),oracle+cash-debt,places=5)
            for row in a["sensitivity_equity"]:self.assertEqual(list(map(Decimal,row)),sorted(map(Decimal,row)))
    def test_workflow_and_http_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"runs.db"
            first=server(db,0)
            def boot(http):
                threading.Thread(target=http.serve_forever,daemon=True).start()
                base="http://"+http.host
                def call(op,token=None,**args):
                    req=urllib.request.Request(base+"/core",data=json.dumps(dict(op=op,**args)).encode(),headers={"Origin":base,"Authorization":"Bearer "+(http.token if token is None else token),"Content-Type":"application/json"})
                    with urllib.request.urlopen(req,timeout=3) as res:return json.load(res)
                return base,call
            def close(http):
                http.shutdown();http.server_close();http.runtime.pool.shutdown();http.runtime.store.db.close()
            base,call=boot(first);req="dcf-valuation: "+json.dumps(v.EXAMPLE)
            try:
                with patch("network._send",side_effect=AssertionError("network forbidden")) as send:
                    self.assertFalse(call("preview",request=req,mode="Aqua",external=True)["destination"])
                    key=call("start",request=req,mode="Aqua");r=finish(first.runtime,key)
                    self.assertEqual(r["state"],"complete",r);self.assertEqual(r["model_calls"],0);self.assertIn("Independent arithmetic check: verified",r["result"])
                    with urllib.request.urlopen(base+"/core-connection.js") as res:self.assertIn(b"createCoreTransport",res.read())
                    send.assert_not_called()
            finally:close(first)
            second=server(db,0);base,call=boot(second)
            try:
                with self.assertRaises(urllib.error.HTTPError) as error:call("health",token=first.token)
                self.assertEqual(error.exception.code,403)
                again=call("get",id=key);self.assertEqual(again["artifacts"],r["artifacts"]);self.assertEqual(again["state"],"complete")
                self.assertEqual(len(call("list")),1)
            finally:close(second)
    def test_help(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        r=finish(rt,rt.start("dcf-valuation: help","Aqua"));self.assertIn("Example:",r["result"])
if __name__=="__main__":unittest.main()
