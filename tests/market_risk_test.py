import json, math, random, unittest
import market_risk as m
from runtime import Runtime, Store
from runtime_test import finish

class MarketRiskTests(unittest.TestCase):
    def test_normal_golden(self):
        # Published standard-normal quantiles and analytic standard-normal tail means,
        # fixed independently of implementation.
        for confidence,var,es in [("95",16448.5362695147,20627.1280750743),("99",23263.4787404084,26652.1422034581),("97.5",19599.6398454005,23378.0279220141)]:
            d=dict(m.EXAMPLES["normal_risk"],confidence_pct=confidence)
            a=m.risk(d);self.assertAlmostEqual(a["var"],var,places=6);self.assertAlmostEqual(a["expected_shortfall"],es,places=6)
            self.assertEqual(m.verify("normal_risk",d,a)["status"],"verified")
    def test_horizon_sign_and_degenerate(self):
        d=dict(m.EXAMPLES["normal_risk"],days=10,mean_daily_pct="0.1")
        a=m.risk(d)
        self.assertAlmostEqual(a["var"],23263.4787404084*math.sqrt(10)-10000,places=6)
        self.assertAlmostEqual(a["expected_shortfall"],26652.1422034581*math.sqrt(10)-10000,places=6)
        d.update(vol_daily_pct="0",mean_daily_pct="1")
        a=m.risk(d);self.assertEqual(a["var"],-100000);self.assertEqual(a["expected_shortfall"],-100000)
        m.verify("normal_risk",d,a)
    def test_seeded_normal_sample(self):
        rng=random.Random(19019);n=200000
        losses=sorted(-rng.gauss(0,10000) for _ in range(n))
        # 99% empirical quantile and mean of worst 1%.
        a=m.risk(m.EXAMPLES["normal_risk"])
        self.assertLess(abs(losses[198000]-a["var"]),300)
        self.assertLess(abs(sum(losses[198000:])/2000-a["expected_shortfall"]),300)
    def test_randomized_normal_risk_reconciliation(self):
        rng=random.Random(17)
        for _ in range(200):
            d=dict(m.EXAMPLES["normal_risk"],confidence_pct=str(round(rng.uniform(90,99.99),5)),capital=str(rng.randint(1,10**12)),mean_daily_pct=str(round(rng.uniform(-10,10),5)),vol_daily_pct=str(round(rng.uniform(0,100),5)),days=rng.randint(1,252))
            d=m.parse("normal_risk",json.dumps(d))
            self.assertEqual(m.verify("normal_risk",d,m.risk(d))["status"],"verified")
    def test_forward_golden_and_zero_carry(self):
        d=m.EXAMPLES["forward_valuation"];a=m.forward(d)
        self.assertAlmostEqual(a["fair_delivery_price"],103.0454533953517,places=10)
        self.assertAlmostEqual(a["long_forward_pv"],99.44660316026983,places=8)
        self.assertEqual(a["short_forward_pv"],-a["long_forward_pv"])
        d=dict(d,rate_pct="2",dividend_pct="2",delivery_price="100")
        a=m.forward(d);self.assertEqual(a["fair_delivery_price"],100);self.assertEqual(a["long_forward_pv"],0)
        m.verify("forward_valuation",d,a)
    def test_swap_golden_par_and_negative_rates(self):
        d=m.EXAMPLES["swap_valuation"];a=m.swap(d)
        self.assertAlmostEqual(a["par_rate_pct"],4.21052631578947,places=10)
        self.assertAlmostEqual(a["pay_fixed_pv"],4000,places=7)
        self.assertAlmostEqual(a["receive_fixed_pv"],-4000,places=7)
        d=dict(d,discount_factors=["1.01","1.02"],fixed_pct="-2")
        a=m.swap(d);self.assertLess(a["par_rate_pct"],0);m.verify("swap_valuation",d,a)
        d=dict(d,discount_factors=["1","1"],fixed_pct="0");self.assertEqual(m.swap(d)["pay_fixed_pv"],0)
    def test_runtime_all_workflows(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        for k,d in m.EXAMPLES.items():
            q=k.replace("_","-")+": "+json.dumps(d)
            self.assertFalse(rt.preview(q,"Aqua")["blocked"])
            r=finish(rt,rt.start(q,"Aqua"));self.assertEqual(r["state"],"complete",r)
            self.assertIn("Independent check: verified",r["result"]);self.assertEqual(r["model_calls"],0)
    def test_invalid_preview(self):
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        d=dict(m.EXAMPLES["normal_risk"],confidence_pct="100")
        self.assertTrue(rt.preview("normal-risk: "+json.dumps(d),"Aqua")["blocked"])
    def test_invalid_and_tampering(self):
        for k,change in [("normal_risk",{"confidence_pct":"100"}),("normal_risk",{"vol_daily_pct":"-1"}),("normal_risk",{"days":True}),("normal_risk",{"capital":"NaN"}),("forward_valuation",{"years":"0"}),("forward_valuation",{"currency":"USD/EUR"}),("swap_valuation",{"discount_factors":["0"]}),("swap_valuation",{"discount_factors":[]}),("swap_valuation",{"payments_per_year":True})]:
            with self.assertRaises(ValueError):m.parse(k,json.dumps(dict(m.EXAMPLES[k],**change)))
        for k,d in m.EXAMPLES.items():
            a=m.CALC[k](d);a[next(iter(a))]+=1
            with self.assertRaises(ValueError):m.verify(k,d,a)
        with self.assertRaises(ValueError):m.parse("normal_risk",'{"currency":"USD","currency":"EUR"}')
