import copy,json,math,random,unittest
from unittest.mock import patch
from runtime import Runtime,Store
from runtime_test import finish
import securities as s

class SecuritiesTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"));self.addCleanup(self.rt.pool.shutdown)
    def run_job(self,kind,d):
        q=kind.replace("_","-")+": "+json.dumps(d)
        self.assertFalse(self.rt.preview(q,"Aqua")["blocked"])
        r=finish(self.rt,self.rt.start(q,"Aqua"))
        self.assertEqual(r["state"],"complete",r)
        self.assertEqual(r["model_calls"],0)
        return r
    def test_bond_golden(self):
        r=self.run_job("bond_valuation",s.BOND);a=json.loads(r["artifacts"]["bond_analyze"])
        self.assertAlmostEqual(a["price"],1044.9129250312,places=8)
        self.assertAlmostEqual(a["ytm_pct"],4,places=6)
        self.assertAlmostEqual(a["modified_duration"],4.4106898476,places=8)
        self.assertAlmostEqual(a["dv01"],.460878683,places=8)
    def test_bond_par_zero_coupon_negative_yield_and_range(self):
        for coupon,yield_,expected in [("5","5",1000),("0","0",1000),("0","4",1000/1.02**10),("0","-2",1000/.99**10)]:
            d=dict(s.BOND,coupon_pct=coupon,yield_pct=yield_,market_price=None)
            a=s.bond(s.parse("bond_valuation",json.dumps(d)));self.assertAlmostEqual(a["price"],expected,places=8);s.verify("bond_valuation",d,a)
        d=dict(s.BOND,market_price="1");self.assertIsNone(s.bond(d)["ytm_pct"])
        for change in ({"periods":0},{"periods":True},{"payments_per_year":3},{"yield_pct":"-100"},{"face":"NaN"}):
            with self.assertRaises(ValueError):s.parse("bond_valuation",json.dumps(dict(s.BOND,**change)))
    def test_option_golden_and_quotes(self):
        d=dict(s.OPTION,quoted_call="10.45",quoted_put="5.57")
        r=self.run_job("options_pricing",d);a=json.loads(r["artifacts"]["option_analyze"])
        self.assertAlmostEqual(a["call"],10.4505835722,places=8)
        self.assertAlmostEqual(a["put"],5.5735260223,places=8)
        self.assertAlmostEqual(a["parity_residual"],0,places=10)
        self.assertIn("Supplied quote parity: passed",r["result"])
    def test_bad_parity_never_prices(self):
        d=dict(s.OPTION,quoted_call="20",quoted_put="5.57");q="options-pricing: "+json.dumps(d)
        with patch.object(s,"options",side_effect=AssertionError("must not price")) as compute:
            self.assertIn("Put-call parity mismatch",self.rt.preview(q,"Aqua")["blocked"])
            r=finish(self.rt,self.rt.start(q,"Aqua"));self.assertEqual(r["state"],"failed")
            self.assertEqual(r["artifacts"],{});self.assertEqual([e["step"] for e in r["events"]],["option_intake"]);compute.assert_not_called()
        for change in ({"style":"American"},{"volatility_pct":"0"},{"years":"0"},{"quoted_call":"10"},{"quoted_call":"110","quoted_put":"105.122942"}):
            with self.assertRaises(ValueError):s.parse("options_pricing",json.dumps(dict(s.OPTION,**change)))
    def test_randomized_options_and_bonds(self):
        rng=random.Random(1717)
        for _ in range(150):
            d=dict(s.OPTION,spot=str(rng.randrange(20,200)),strike=str(rng.randrange(20,200)),years=str(rng.randrange(1,5)),rate_pct=str(rng.randrange(-3,10)),dividend_pct=str(rng.randrange(0,10)),volatility_pct=str(rng.randrange(5,80)))
            a=s.options(d);s.verify("options_pricing",d,a)
            self.assertGreaterEqual(a["gamma"],0);self.assertGreaterEqual(a["vega_per_pct_point"],0)
            b=dict(s.BOND,coupon_pct=str(rng.randrange(0,10)),yield_pct=str(rng.randrange(-3,15)),periods=rng.randrange(1,45),market_price=None)
            a=s.bond(b);s.verify("bond_valuation",b,a)
            self.assertGreater(a["price"],s.bond(dict(b,yield_pct=str(int(b["yield_pct"])+1)))["price"])
    def test_independent_sensitivities_and_tampering(self):
        d=s.BOND;a=s.bond(d);h=.00001
        hi=s.bond(dict(d,yield_pct="4.001"))["price"];lo=s.bond(dict(d,yield_pct="3.999"))["price"]
        self.assertAlmostEqual((lo-hi)/(2*h*a["price"]),a["modified_duration"],places=6)
        self.assertAlmostEqual((hi+lo-2*a["price"])/(h*h*a["price"]),a["convexity"],places=4)
        with self.assertRaises(ValueError):s.verify("bond_valuation",d,dict(a,price=a["price"]+1))
        d=s.OPTION;a=s.options(d);hi=s.options(dict(d,spot="100.01"))["call"];lo=s.options(dict(d,spot="99.99"))["call"]
        self.assertAlmostEqual((hi-lo)/.02,a["call_delta"],places=6)
        self.assertAlmostEqual((hi+lo-2*a["call"])/.0001,a["gamma"],places=6)
        with self.assertRaises(ValueError):s.verify("options_pricing",d,dict(a,put=a["put"]+1))
    def test_help(self):
        for prefix in ("bond-valuation","options-pricing"):
            self.assertIn("JSON",finish(self.rt,self.rt.start(prefix+": help","Aqua"))["result"])
