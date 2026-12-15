"""Adversarial selected-quote review, using manufactured source manifests."""
import copy
import random
import unittest
from unittest.mock import patch
import claim_review as cr
from claim_review_test import source,manifest,review
from claim_context_test import row,request,CONTEXT
from runtime import Runtime,Store
from runtime_test import finish

def append(s,*quotes):
    return dict(s,text=s["text"]+"\n"+"\n".join(quotes))

class ClaimSelectionTests(unittest.TestCase):
    def test_hidden_disagreement(self):
        one=source(1)
        hidden=source(2,"126")["quote"]
        m=manifest(append(one,hidden))
        r=review(m);a=r["supplied_audit"]
        self.assertEqual(r["status"],"consistent")
        self.assertEqual(a["status"],"conflicting")
        self.assertEqual(a["distinct_values"],2)
        self.assertEqual(a["sources"][0]["unselected_differs"],1)
        sample=a["samples"][0]
        self.assertEqual((sample["line"],sample["start"],sample["quote"]),(3,len(one["text"])+1,hidden))
        self.assertIn("WARNING",cr.render(m,cr.extract(m),r))

    def test_hidden_match_and_multiple_disagreements(self):
        r=review(manifest(append(source(1,"126"),source(2)["quote"])))
        self.assertEqual(r["status"],"contradicted")
        self.assertEqual(r["supplied_audit"]["status"],"conflicting")
        r=review(manifest(append(source(1,"126"),source(2,"127")["quote"])))
        self.assertEqual(r["supplied_audit"]["status"],"contradicted")
        self.assertEqual(r["supplied_audit"]["distinct_values"],2)

    def test_unit_and_context_abstention(self):
        m=request(append(row(1),row(2,"0.125",unit="USD_thousand")["quote"],
                         row(3,"999",context=dict(CONTEXT,status="forecast"))["quote"],
                         row(4,"99",unit="EUR")["quote"],row(5,"99",context=None)["quote"],
                         "Revenue may be 999","Example | invalid"))
        a=review(m)["supplied_audit"]
        self.assertEqual(a["status"],"consistent")
        self.assertEqual(a["distinct_values"],1)
        counts=a["sources"][0]
        self.assertEqual((counts["matches"],counts["differs"],counts["not_comparable"],counts["invalid_structured"],counts["unstructured"]),(2,0,3,1,2))
        self.assertEqual(a["samples"][0]["normalized"],{"unit":"USD","value":"125"})

    def test_distinct_quotes_and_source_texts(self):
        r=review(manifest(source(1),source(2)))
        self.assertEqual(r["distinct_texts"],2)
        self.assertEqual(r["distinct_selected_quotes"],1)
        self.assertEqual(r["supplied_audit"]["distinct_comparable_quotes"],1)
        self.assertEqual(r["supplied_audit"]["distinct_values"],1)

    def test_sample_cap_prioritizes_disagreements(self):
        s=append(source(1),*[source(2,str(v))["quote"] for v in range(126,139)])
        self.assertLessEqual(len(s["text"]),1000)
        a=review(manifest(s))["supplied_audit"]
        self.assertEqual(a["sources"][0]["unselected_comparable"],13)
        self.assertEqual(a["omitted_samples"],7)
        self.assertEqual(len(a["samples"]),6)
        self.assertTrue(all(x["status"]=="differs" for x in a["samples"]))

    def test_audit_tampering_and_runtime(self):
        m=manifest(append(source(1),source(2,"126")["quote"]))
        body=cr.dump(m);rows=cr.extract(m);r=cr.compare(m,rows)
        for mutate in (lambda a:a.update(status="consistent"),
                       lambda a:a["samples"][0].update(start=0),
                       lambda a:a["sources"][0].update(unselected_differs=0),
                       lambda a:a.update(samples=[])):
            changed=copy.deepcopy(r);mutate(changed["supplied_audit"])
            with self.assertRaises(ValueError):cr.verify(body,m,rows,changed)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network allowed")) as send:
            run=finish(rt,rt.start("claim-review: "+body,"Aqua"))
        send.assert_not_called()
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("All supplied structured rows: CONFLICTING",run["result"])
        self.assertIn("Unselected differs",run["result"])

    def test_seeded_selected_vs_full_oracle(self):
        rng=random.Random(40040);old=0;new=0
        for i in range(36):
            selected=rng.choice([125,126])
            extra=(126 if selected==125 else 125) if i<24 else selected
            # Keep the selected row unique by expressing the alternate
            # amount at another explicitly equivalent scale.
            s=append(source(1,str(selected)),source(2,str(extra/1000),unit="USD_thousand")["quote"])
            expected="conflicting" if selected!=extra else "consistent" if selected==125 else "contradicted"
            r=review(manifest(s))
            old+=int(r["status"]==expected)
            new+=int(r["supplied_audit"]["status"]==expected)
        self.assertEqual((old,new),(12,36))
