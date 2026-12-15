"""Contextual numeric evidence; manufactured sources only."""
import copy
import itertools
import unittest
from unittest.mock import patch
import claim_review as cr
from claim_review_test import CLAIM,review
from runtime import Runtime, Store
from runtime_test import finish

CONTEXT={"period_start":"2025-01-01","scope":"Consolidated","basis":"GAAP","status":"actual"}

def row(i,value="125",context=CONTEXT,unit="USD"):
    m=dict(CLAIM,value=value,unit=unit)
    parts=[m[k] for k in cr.FIELDS]
    if context is not None:parts.extend(context[k] for k in cr.CONTEXT)
    quote=" | ".join(parts)
    return {"id":"source-"+str(i),"publisher":"Synthetic publisher","quote":quote,"text":"Synthetic context fixture\n"+quote}

def request(*sources,context=CONTEXT):
    claim=dict(CLAIM)
    if context is not None:claim["context"]=dict(context)
    return {"claim":claim,"sources":list(sources)}

class ClaimContextTests(unittest.TestCase):
    def test_same_number_wrong_context(self):
        variants={"period_start":"2025-10-01","scope":"Division A","basis":"Adjusted","status":"forecast"}
        for k,v in variants.items():
            with self.subTest(k=k):
                m=request(row(1,context=dict(CONTEXT,**{k:v})))
                r=review(m)
                self.assertEqual(r["status"],"unsupported")
                self.assertEqual(r["records"][0]["differing"],[k])

    def test_qualified_and_unqualified_abstain(self):
        for m in (request(row(1,context=None)),request(row(1),context=None)):
            r=review(m)
            self.assertEqual(r["status"],"unsupported")
            self.assertEqual(r["records"][0]["differing"],["context-presence"])
        m=request(row(1,context=None),context=None)
        self.assertEqual(review(m)["status"],"consistent")
        self.assertIn("Unqualified claim",cr.render(m,cr.extract(m),review(m)))

    def test_context_and_unit_combined(self):
        m=request(row(1,"0.125",unit="USD_thousand"),
                  row(2,"126",context=dict(CONTEXT,status="target")),
                  row(3,"999",unit="EUR",context=dict(CONTEXT,basis="Adjusted")))
        r=review(m)
        self.assertEqual(r["status"],"consistent")
        self.assertEqual([x["status"] for x in r["records"]],["matches","not-comparable","not-comparable"])
        self.assertEqual(r["records"][2]["differing"],["unit","basis"])
        m["sources"].append(row(4,"0.126",unit="USD_thousand"))
        self.assertEqual(review(m)["status"],"conflicting")

    def test_context_oracle_matrix(self):
        # Independent explicit equality oracle across 16 qualifier masks.
        alternatives=dict(period_start="instant",scope="Segment",basis="Adjusted",status="estimate")
        for mask in itertools.product((False,True),repeat=4):
            keys=[k for k,on in zip(cr.CONTEXT,mask) if on]
            context=dict(CONTEXT,**{k:alternatives[k] for k in keys})
            for value in ("125","126"):
                r=review(request(row(1,value,context=context)))
                self.assertEqual(r["records"][0]["differing"],keys)
                self.assertEqual(r["status"],"unsupported" if keys else "consistent" if value=="125" else "contradicted")

    def test_validation(self):
        bad=[dict(CONTEXT,period_start="2026-01-01"),dict(CONTEXT,period_start="2025-02-29"),
             dict(CONTEXT,status="maybe"),dict(CONTEXT,scope=" Consolidated"),dict(CONTEXT,basis="")]
        for c in bad:
            with self.assertRaises(ValueError):cr.parse(cr.dump(request(row(1),context=c)))
            with self.assertRaises(ValueError):cr.parse(cr.dump(request(row(1,context=c))))
        m=request(row(1));del m["claim"]["context"]["basis"]
        with self.assertRaises(ValueError):cr.parse(cr.dump(m))
        m=request(row(1));m["sources"][0]["quote"]=" | ".join(m["sources"][0]["quote"].split(" | ")[:-1])
        m["sources"][0]["text"]=m["sources"][0]["quote"]
        with self.assertRaises(ValueError):cr.parse(cr.dump(m))

    def test_exact_context_and_tampered_report(self):
        m=request(row(1,context=dict(CONTEXT,status="forecast")))
        body=cr.dump(m);rows=cr.extract(m);r=cr.compare(m,rows)
        changed=copy.deepcopy(rows);changed[0]["fields"]["context"]["status"]="actual"
        with self.assertRaises(ValueError):cr.verify(body,m,changed,r)
        corrupt=copy.deepcopy(r);corrupt["status"]="consistent"
        inp={"claim_intake":body,"claim_extract":cr.dump(rows),"claim_compare":cr.dump(corrupt),
             "claim_verify":cr.sha(cr.dump([m,rows,corrupt]))}
        with self.assertRaises(ValueError):cr.step("claim_report",body,inp)

    def test_runtime(self):
        m=request(row(1),row(2,"125",context=dict(CONTEXT,status="forecast")))
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network")) as send:
            run=finish(rt,rt.start("claim-review: "+cr.dump(m),"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("Claim context:",run["result"])
        self.assertIn("not-comparable · different status",run["result"])
        send.assert_not_called()
