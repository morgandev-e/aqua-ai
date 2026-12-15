"""Structured supplied evidence checks; all sources are manufactured fixtures."""
import copy
import itertools
import json
import unittest
from unittest.mock import patch
import claim_review as cr
from runtime import Runtime,Store
from runtime_test import finish

CLAIM=cr.EXAMPLE["claim"]
def source(i,value="125",**change):
    row=dict(CLAIM,value=value,**change) if "value" not in change else dict(CLAIM,**change)
    quote=" | ".join(row[k] for k in cr.FIELDS)
    return dict(id="source-"+str(i),publisher="Publisher "+str(i),text="Synthetic source "+str(i)+"\n"+quote,quote=quote)
def manifest(*sources):
    return {"claim":dict(CLAIM),"sources":list(sources)}
def review(m):
    body=cr.dump(m);data=cr.parse(body);rows=cr.extract(data);result=cr.compare(data,rows)
    cr.verify(body,data,rows,result)
    return result

class ClaimReviewTest(unittest.TestCase):
    def test_four_classifications(self):
        for case,want in [(manifest(source(1)),"consistent"),
                          (manifest(source(1,"120")),"contradicted"),
                          (manifest(source(1),source(2,"120")),"conflicting"),
                          (manifest(source(1,"125",unit="EUR")),"unsupported")]:
            with self.subTest(want=want):self.assertEqual(review(case)["status"],want)

    def test_mismatched_dimensions_never_conflict(self):
        for k,v in [("entity","Other Co"),("metric","Net profit"),("unit","EUR"),("date","2024-12-31")]:
            r=review(manifest(source(1),source(2,"1",**{k:v})))
            self.assertEqual(r["status"],"consistent")
            self.assertEqual(r["records"][1]["differing"],[k])
            self.assertEqual(r["records"][1]["status"],"not-comparable")

    def test_decimal_not_float(self):
        self.assertEqual(review(manifest(source(1,"125.000000")))["status"],"consistent")
        self.assertEqual(review(manifest(source(1,"125.000001")))["status"],"contradicted")

    def test_duplicate_text_not_independent(self):
        one=source(1);copy_row=dict(one,id="source-2",publisher="Different label")
        r=review(manifest(one,copy_row))
        self.assertEqual(r["distinct_texts"],1)
        self.assertTrue(r["records"][1]["duplicate_text"])

    def test_exact_line_and_ambiguous_quote_rejected(self):
        for s in (dict(source(1),text="Prefix "+source(1)["quote"]),
                  dict(source(1),text=source(1)["quote"]+"\n"+source(1)["quote"]),
                  dict(source(1),quote=source(1)["quote"]+"0")):
            with self.assertRaises(ValueError):cr.parse(cr.dump(manifest(s)))

    def test_strict_contract(self):
        malformed=[manifest(source(1,"NaN")),manifest(source(1,"1e6")),
                   manifest(source(1,date="2025-02-29")),manifest(source(1),source(1)),
                   manifest(dict(source(1),url="https://example.com")),manifest(),
                   manifest(*[source(i) for i in range(7)])]
        for m in malformed:
            with self.subTest(m=m),self.assertRaises(ValueError):cr.parse(cr.dump(m))
        with self.assertRaises(ValueError):cr.parse('{"claim":{},"claim":{},"sources":[]}')

    def test_tamper_extraction_and_comparison(self):
        m=manifest(source(1),source(2,"126"));body=cr.dump(m);rows=cr.extract(m);result=cr.compare(m,rows)
        self.assertEqual(rows[0]["line"],2)
        for field,value in (("start",0),("line",1),("source_hash","bad"),("quote_hash","bad"),("fields",dict(CLAIM,value="99"))):
            changed=copy.deepcopy(rows);changed[0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):cr.verify(body,m,changed,result)
        changed=copy.deepcopy(result);changed["status"]="consistent"
        with self.assertRaises(ValueError):cr.verify(body,m,rows,changed)

    def test_matrix_against_independent_status_oracle(self):
        states=("equal","different","other-unit")
        for a,b,c in itertools.product(states,repeat=3):
            flags=(a,b,c)
            rows=[source(i,"125" if flag=="equal" else "126",**({"unit":"EUR"} if flag=="other-unit" else {})) for i,flag in enumerate(flags)]
            want=("conflicting" if "equal" in flags and "different" in flags else
                  "consistent" if "equal" in flags else "contradicted" if "different" in flags else "unsupported")
            self.assertEqual(review(manifest(*rows))["status"],want)

    def test_runtime_all_steps_and_explicit_help(self):
        rt=Runtime(Store(":memory:"))
        try:
            with patch("network._send",side_effect=AssertionError("No network allowed")) as send:
                req="claim-review: "+cr.dump(manifest(source(1),source(2,"126")))
                plan=rt.preview(req,"Aqua",external=True)
                self.assertEqual(plan["calls"],0);self.assertFalse(plan["destination"]);self.assertFalse(plan["usesModel"])
                run=finish(rt,rt.start(req,"Aqua"))
                self.assertEqual(run["state"],"complete",run);self.assertEqual(run["model_calls"],0)
                self.assertEqual([e["step"] for e in run["events"]],["claim_intake","claim_extract","claim_compare","claim_verify","claim_report"])
                self.assertIn("CONFLICTING",run["result"])
                self.assertIn("No source authentication",run["result"])
                self.assertIn("Publisher 1",run["result"])
                self.assertTrue(rt.preview("claim-review: {}", "Aqua")["blocked"])
                help_=finish(rt,rt.start("claim-review: help","Surge"))
                self.assertIn("JSON manifest",help_["result"])
                send.assert_not_called()
        finally:rt.pool.shutdown(wait=True);rt.store.db.close()

    def test_registry_directory_remains_complete_under_budget(self):
        from skills import ROLES
        from capabilities import describe
        text=describe("all",ROLES)
        self.assertLess(len(text),15000)
        listing=[line.split(": ",1)[1].split(", ") for line in text.splitlines()[1:-1]]
        names=[name for group in listing for name in group]
        self.assertEqual(len(names),len(ROLES))
        self.assertEqual(set(names),set(ROLES))
