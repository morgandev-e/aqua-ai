"""Evidence coverage, crop and report-integrity tests on owned documents."""
import unittest
from unittest.mock import patch
from document_probe_test import pdf
from specialists import evidence,document_coverage,coverage_report
from skills import work
from runtime import Runtime,Store
from runtime_test import finish

class DocumentCoverageTests(unittest.TestCase):
    def test_partial_reports_missing_term(self):
        body=pdf("revenue forecast","Revenue 125.")
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["status"],"partial_matches")
        self.assertEqual(v["visible"],["revenue"])
        self.assertEqual(v["not_found"],["forecast"])
        self.assertIn("Not matched in extracted text: forecast",coverage_report(v))

    def test_present_but_not_selected(self):
        body=pdf("annual revenue","Annual report.","Revenue 125.")
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["status"],"partial_matches")
        self.assertEqual(len(v["not_selected"]),1)
        self.assertEqual(v["not_found"],[])

    def test_distributed_not_contiguous(self):
        for body in (pdf("annual revenue","Annual report.","Revenue 125."),
                     pdf("annual revenue","Annual report.\n\nRevenue 125.")):
            v=document_coverage(body,evidence(body,2))
            self.assertEqual(v["status"],"distributed_matches")
            self.assertEqual(v["visible"],["annual","revenue"])
            self.assertIn("separate passages",coverage_report(v))
        body=pdf("annual revenue","Annual report.\nRevenue 125.")
        self.assertEqual(document_coverage(body,evidence(body,2))["status"],"contiguous_matches")

    def test_no_metadata_or_crop_token_hallucination(self):
        # Exact quote "revenue" is a suffix of a different original token.
        body=pdf("revenue page 2","nonrevenue","Unrelated")
        spans="L1 · Physical PDF page 1 · offset 3 · revenue"
        v=document_coverage(body,spans)
        self.assertEqual(v["visible"],[])
        self.assertEqual(v["not_found"],["revenue","page","2"])
        body=pdf("section 2","Section 20 annual fee 15.")
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["not_found"],["2"])

    def test_long_query_and_overview(self):
        terms="alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november"
        body=pdf(terms,terms)
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["omitted_terms"],2)
        self.assertIn("additional tokens not evaluated",coverage_report(v))
        body=pdf("what is this pdf","Revenue 125.")
        self.assertEqual(document_coverage(body,evidence(body,1))["status"],"overview_only")

    def test_report_tamper_and_runtime(self):
        body=pdf("revenue forecast","Revenue 125.")
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network")) as send:
            run=finish(rt,rt.start("document: "+body,"Surge"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("PARTIAL MATCHES",run["result"])
        self.assertIn("not a synthesized answer",run["result"])
        art={k:run["artifacts"][k] for k in ("document","search","verify")}
        for k,v in (("search",art["search"].replace("125","999")),("document","Fabricated summary"),("verify","fake")):
            with self.subTest(k=k),self.assertRaises(ValueError):
                work("report","document",body,dict(art,**{k:v}),None,"Surge",lambda:False)
        send.assert_not_called()

    def test_stemming_matches_but_not_semantics(self):
        body=pdf("investments","The fund invested 70.")
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["visible"],["investments"])
        self.assertIn("not entailment",coverage_report(v))
