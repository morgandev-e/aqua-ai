"""Exact arithmetic scale conversions and source review regression fixtures."""
import copy
import random
import unittest
from decimal import localcontext
from fractions import Fraction
from unittest.mock import patch

import claim_review as cr
import claim_units as units
from runtime import Runtime,Store
from runtime_test import finish
from claim_review_test import manifest,source,review

class ClaimUnitTest(unittest.TestCase):
    def test_explicit_currency_scales(self):
        for base in ("USD","EUR","GBP","CAD","AUD","JPY","CHF","CNY","count"):
            for suffix,value in (("_thousand","1234.567"),("_million","1.234567"),("_billion","0.001234")):
                if suffix=="_billion":value,expected="0.001234","1234000"
                else:expected="1234567"
                data=manifest(source(1,value,unit=base+suffix))
                data["claim"].update(unit=base,value=expected)
                result=review(data)
                self.assertEqual(result["status"],"consistent")
                self.assertEqual(result["records"][0]["normalized"],{"unit":base,"value":expected})

    def test_percentage_basis_points_fraction(self):
        for unit,value in (("%","1.25"),("percent","1.25"),("bps","125"),("basis_points","125"),("ratio_fraction","0.0125")):
            m=manifest(source(1,value,unit=unit,metric="Margin"))
            m["claim"].update(unit="percent",value="1.25",metric="Margin")
            self.assertEqual(review(m)["status"],"consistent")

    def test_currency_exchange_and_ambiguous_units_refused(self):
        for unit in ("EUR_million","USDm","usd_million","USD_m","million","USD/billion","JPY"):
            m=manifest(source(1,"125",unit=unit))
            m["claim"].update(unit="USD_million")
            r=review(m)
            self.assertEqual(r["status"],"unsupported")
            self.assertEqual(r["records"][0]["differing"],["unit"])
        # Unknown units are only exact-spelling matches, not guessed.
        m=manifest(source(1,"125",unit="widgets"));m["claim"]["unit"]="widgets"
        self.assertEqual(review(m)["status"],"consistent")

    def test_other_dimensions_still_must_match(self):
        for k,value in (("entity","Other Co"),("date","2024-12-31"),("metric","Profit")):
            m=manifest(source(1,"0.125",unit="USD_thousand",**{k:value}))
            r=review(m);self.assertEqual(r["status"],"unsupported")
            self.assertEqual(r["records"][0]["differing"],[k])

    def test_agreement_and_conflict_normalized(self):
        m=manifest(source(1,"0.125",unit="USD_thousand"),
                   source(2,"0.000126",unit="USD_million"),
                   source(3,"125",unit="EUR"))
        r=review(m)
        self.assertEqual(r["status"],"conflicting")
        self.assertEqual([x["status"] for x in r["records"]],["matches","differs","not-comparable"])

    def test_precision_bounds_and_negative_zero(self):
        value="999999999999999.999999"
        with localcontext() as ctx:
            ctx.prec=5
            n=units.normalize("USD_billion",value)
            self.assertEqual(n["value"],"9"*21+"000")
            self.assertEqual(n,units.independently_normalized("USD_billion",value))
            self.assertEqual(units.normalize("USD_million","-0.000000")["value"],"0")
            self.assertEqual(units.normalize("bps","-0.000001")["value"],"-0.00000001")
        m=manifest(source(1,value,unit="USD_billion"));m["claim"].update(unit="USD_billion",value=value)
        self.assertEqual(review(m)["status"],"consistent")

    def test_random_exact_oracle(self):
        rng=random.Random(29029)
        for _ in range(120):
            base=rng.choice(("USD","EUR","count"))
            exponent=rng.choice((0,3,6,9))
            suffix={0:"",3:"_thousand",6:"_million",9:"_billion"}[exponent]
            integer=rng.randrange(-10**11,10**11)
            raw=("-" if integer<0 else "")+str(abs(integer)//1000000)+"."+str(abs(integer)%1000000).zfill(6)
            result=units.normalize(base+suffix,raw)
            self.assertEqual(result["unit"],base)
            self.assertEqual(Fraction(result["value"]),Fraction(integer,10**6)*10**exponent)
            self.assertEqual(result,units.independently_normalized(base+suffix,raw))

    def test_tampering_and_runtime(self):
        data=manifest(source(1,"0.125",unit="USD_thousand"))
        body=cr.dump(data);rows=cr.extract(data);result=cr.compare(data,rows)
        for target in ("claim","record"):
            corrupt=copy.deepcopy(result)
            obj=corrupt["claim_normalized"] if target=="claim" else corrupt["records"][0]["normalized"]
            obj["value"]="999"
            with self.assertRaises(ValueError):cr.verify(body,data,rows,corrupt)
        rt=Runtime(Store(":memory:"))
        try:
            with patch("network._send",side_effect=AssertionError("No network")) as send:
                r=finish(rt,rt.start("claim-review: "+body,"Aqua"))
                self.assertEqual(r["state"],"complete",r)
                self.assertIn("Normalized: 125 USD",r["result"])
                self.assertIn("no foreign exchange",r["result"])
                self.assertEqual(r["model_calls"],0)
                send.assert_not_called()
        finally:rt.pool.shutdown(wait=True);rt.store.db.close()
