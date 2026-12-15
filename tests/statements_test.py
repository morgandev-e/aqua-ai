"""Held-out synthetic arithmetic expectations and adversarial statement inputs."""
import json
import random
import threading
import time
import urllib.request
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from runtime import Runtime, Store
from runtime_test import finish, server
import statements as st

FIXTURE=(Path(__file__).parent/"fixtures/finance/annual-valid.csv").read_text().strip()

def replace(text, key, values):
    return "\n".join(key+","+",".join(map(str,values)) if row.startswith(key+",") else row for row in text.splitlines())

class StatementTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"))
        self.addCleanup(self.rt.pool.shutdown)

    def run_job(self,text,mode="Aqua"):
        return finish(self.rt,self.rt.start("statement: "+text,mode))

    def test_golden_full_workflow(self):
        expected={"gross_margin_pct":"41.67","operating_margin_pct":"21.67",
            "net_margin_pct":"15.83","current_ratio":"2.20","debt_to_equity":"0.40",
            "debt_to_assets":"0.24","operating_cash_margin_pct":"20.00",
            "working_capital":"120.00","simplified_free_cash_flow":"50.00",
            "return_on_average_assets_pct":"21.11","revenue_growth_pct":"20.00"}
        for mode in ("Surge","Deep","Aqua"):
            info=self.rt.preview("statement: "+FIXTURE,mode,external=True)
            self.assertEqual(info["calls"],0);self.assertFalse(info["usesModel"]);self.assertFalse(info["destination"])
            r=self.run_job(FIXTURE,mode)
            self.assertEqual(r["state"],"complete",r)
            self.assertEqual(r["model_calls"],0)
            self.assertEqual([x["step"] for x in r["events"]],["statement_intake","statement_analyze","statement_verify","statement_report"])
            a=json.loads(r["artifacts"]["statement_analyze"])
            self.assertEqual(a[1]["metrics"],expected)
            self.assertTrue(all(v["valid"] for v in a))
            self.assertIn("L5 assets",r["result"])
            self.assertIn("USD thousands",r["result"])
            self.assertIn("not an audit",r["result"])

    def test_flag_each_identity_and_bound(self):
        faults=[
            ("assets",[400,501],"balance"),("current_assets",[170,501],"current_assets_bound"),
            ("current_liabilities",[80,201],"current_liabilities_bound"),
            ("cash_balance",[70,250],"cash_bound"),("interest_bearing_debt",[100,201],"debt_bound"),
            ("gross_profit",[200,251],"gross_profit"),("operating_income",[100,131],"operating_income"),
            ("net_income",[65,96],"net_income"),("cash_from_operations",[90,121],"cash_rollforward"),
            ("cash_balance",[70,91],"cash_tie"),("opening_cash",[50,71],"cash_continuity")
        ]
        for key,values,check in faults:
            with self.subTest(check=check):
                d=st.parse(replace(FIXTURE,key,values))
                a=st.primary(d); b=st.independent(d)
                self.assertEqual(a,b)
                self.assertTrue(a[0]["valid"]);self.assertFalse(a[1]["valid"])
                self.assertFalse(a[1]["checks"][check]["pass"])
                self.assertEqual(a[1]["metrics"],{})
        r=self.run_job(replace(FIXTURE,"net_income",[65,96]))
        self.assertEqual(r["state"],"complete")
        self.assertIn("FLAG net_income",r["result"])
        self.assertIn("Ratios withheld",r["result"])

    def test_reject_malformed(self):
        values=[
            FIXTURE.replace("2025","2026",1),FIXTURE.replace("2025","2024",1),FIXTURE.replace("USD,USD","USD,EUR"),
            FIXTURE.replace("thousands,thousands","units,thousands"),
            FIXTURE.replace("Aqua Synthetic Company,Aqua Synthetic Company","Aqua Synthetic Company,Other"),
            FIXTURE+"\nassets,1,2",FIXTURE.replace("assets,400,500\n",""),
            replace(FIXTURE,"assets",["NaN",500]),replace(FIXTURE,"assets",["1e5",500]),
            replace(FIXTURE,"assets",["=1+1",500]),replace(FIXTURE,"assets",[400,-500]),
            replace(FIXTURE,"assets",[400,"500.001"]),replace(FIXTURE,"assets",[400,""]),
            replace(FIXTURE,"assets",[400,"1,000"]),FIXTURE.replace("assets,400,500","assets,400,500,0"),
            FIXTURE.replace("equity,220,300","equity,220,300\n\n"),
        ]
        for x in values:
            with self.subTest(x=x[:50]),self.assertRaises((ValueError,TypeError)):
                st.parse(x)
        self.assertEqual(self.run_job(values[0])["state"],"failed")

    def test_tamper_verifier_and_source(self):
        data=st.dump(st.parse(FIXTURE)); analysis=st.dump(st.primary(json.loads(data)))
        args={"statement_intake":data,"statement_analyze":analysis}
        verified=st.step("statement_verify",FIXTURE,args)
        altered=json.loads(analysis);altered[1]["metrics"]["net_margin_pct"]="99.99"
        with self.assertRaises(ValueError):
            st.step("statement_verify",FIXTURE,dict(args,statement_analyze=st.dump(altered)))
        changed=json.loads(data);changed["rows"]["revenue"]["line"]=1
        with self.assertRaises(ValueError):
            st.step("statement_verify",FIXTURE,dict(args,statement_intake=st.dump(changed)))
        with self.assertRaises(ValueError):
            st.step("statement_report",FIXTURE,dict(args,statement_analyze=st.dump(altered),statement_verify=verified))
        with patch("statements.primary",return_value=altered):
            r=self.run_job(FIXTURE)
            self.assertEqual(r["state"],"failed")
            self.assertNotIn("result",r)

    def test_denominators_and_prior_invalid(self):
        data=FIXTURE
        for key,values in [("liabilities",[180,500]),("equity",[220,0]),("current_liabilities",[80,0])]:
            data=replace(data,key,values)
        m=st.primary(st.parse(data))[1]["metrics"]
        self.assertIsNone(m["debt_to_equity"]);self.assertIsNone(m["current_ratio"])
        data=replace(FIXTURE,"net_income",[64,95])
        m=st.primary(st.parse(data))[1]["metrics"]
        self.assertNotIn("revenue_growth_pct",m)
        self.assertNotIn("return_on_average_assets_pct",m)

    def test_hypothetical_randomized_oracle(self):
        rng=random.Random(29104)
        for _ in range(100):
            # Construct independent truths with integer cents.
            rev=rng.randint(10000,900000);cost=rng.randrange(rev);gross=rev-cost
            opex=rng.randint(0,rev);op=gross-opex
            interest=rng.randint(0,5000);other=rng.randint(-1000,1000);tax=rng.randint(-1000,9000)
            net=op+other-interest-tax
            opening=rng.randint(30000,100000); cfo=rng.randint(-10000,45000); cfi=-rng.randint(0,10000)
            cff=rng.randint(-5000,10000);fx=rng.randint(-500,500);closing=opening+cfo+cfi+cff+fx
            ca=closing+100000;cl=40000;a=ca+500000;l=cl+100000
            vals=[a,l,a-l,ca,cl,closing,50000,rev,cost,gross,opex,op,other,interest,tax,net,
                opening,cfo,cfi,cff,fx,closing,-cfi]
            line=lambda cents: format(Decimal(cents)/100,".2f")
            src="metric,2025\ncurrency,USD\nscale,units\nentity,Synthetic\n"+"\n".join(k+","+line(x) for k,x in zip(st.FIELDS,vals))
            d=st.parse(src); p=st.primary(d); q=st.independent(d)
            self.assertEqual(p,q); self.assertTrue(p[0]["valid"])
            self.assertEqual(p[0]["metrics"]["working_capital"],line(ca-cl))
            self.assertEqual(p[0]["metrics"]["simplified_free_cash_flow"],line(cfo+cfi))
            bad=replace(src,"net_income",[line(net+1)])
            r=st.primary(st.parse(bad))
            self.assertFalse(r[0]["valid"]);self.assertFalse(r[0]["checks"]["net_income"]["pass"])

    def test_http_local_only(self):
        from providers import ExternalAdapter
        http=server(":memory:",0,adapters=(ExternalAdapter("groq","fixture",["text","reasoning"],"dummy"),))
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            req=urllib.request.Request(base+"/core",json.dumps(dict(op=op,**kw)).encode(),
                {"Authorization":"Bearer "+http.token,"Origin":base,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as r:
                return json.load(r)
        try:
            with patch("network._send",side_effect=AssertionError("External network disallowed")) as send:
                request="statement: "+FIXTURE
                preview=call("preview",request=request,mode="Aqua",external=True)
                self.assertFalse(preview["destination"])
                key=call("start",request=request,mode="Aqua")
                for _ in range(200):
                    r=call("get",id=key)
                    if r["state"]!="running":
                        break
                    time.sleep(.01)
                self.assertEqual(r["state"],"complete",r)
                self.assertEqual(r["model_calls"],0)
                self.assertIn("Fiscal year 2025 · CHECKS AGREE",r["result"])
                send.assert_not_called()
        finally:
            http.shutdown();http.server_close();http.runtime.pool.shutdown()

    def test_help_and_three_year_bound(self):
        h=self.run_job("help")
        self.assertEqual(h["state"],"complete")
        self.assertEqual(len(h["events"]),1)
        self.assertIn("metric,2025",h["result"])
        three="\n".join(line+(","+line.split(",")[-1] if i else ",2026") for i,line in enumerate(FIXTURE.splitlines()))
        three=replace(three,"opening_cash",[50,70,90])
        three=replace(three,"cash_from_financing",[-10,-25,-45])
        r=self.run_job(three)
        self.assertEqual(r["state"],"complete",r)
        self.assertIn("Fiscal year 2026 · CHECKS AGREE",r["result"])
        self.assertLess(len(r["result"]),15000)

if __name__=="__main__":
    unittest.main()
