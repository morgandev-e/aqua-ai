"""Physical-page coverage and exact excerpt attribution, synthetic manifests."""
import json
import random
import unittest
from unittest.mock import patch
from document_probe_test import pdf
from specialists import evidence,document_coverage,coverage_report
from runtime import Runtime,Store
from runtime_test import finish
from skills import work

class PageAuditTests(unittest.TestCase):
    def test_period_context(self):
        body=pdf("2025 revenue","2024 Revenue 500.","2025 annual report.","2025 Revenue 600.")
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["page_audit"],dict(matching_pages=3,
            full_pages=["Physical PDF page 3"],selected_full_pages=["Physical PDF page 3"],
            unrepresented_full_pages=[]))
        self.assertEqual(v["excerpt_matches"][0]["terms"],["2025","revenue"])

    def test_full_page_not_selected(self):
        body=pdf("annual revenue","Annual overview.\nRevenue 5.","Annual revenue 6.")
        v=document_coverage(body,evidence(body,1))
        self.assertEqual(v["page_audit"]["full_pages"],["Physical PDF page 1","Physical PDF page 2"])
        self.assertEqual(v["page_audit"]["selected_full_pages"],["Physical PDF page 2"])
        self.assertEqual(v["page_audit"]["unrepresented_full_pages"],["Physical PDF page 1"])
        self.assertIn("Full-token pages without full excerpt coverage: 1",coverage_report(v))

    def test_separate_pages_not_combined(self):
        body=pdf("2025 revenue","2025 report.","Revenue 5.")
        v=document_coverage(body,evidence(body,2))
        self.assertEqual(v["status"],"distributed_matches")
        self.assertEqual(v["page_audit"]["full_pages"],[])
        self.assertEqual(v["page_audit"]["matching_pages"],2)
        self.assertEqual([x["terms"] for x in v["excerpt_matches"]],[["2025"],["revenue"]])

    def test_distant_same_page_not_contiguous(self):
        body=pdf("annual revenue","Annual report.\n\nRevenue 5.")
        v=document_coverage(body,evidence(body,2))
        self.assertEqual(v["status"],"distributed_matches")
        self.assertEqual(v["page_audit"]["selected_full_pages"],["Physical PDF page 1"])
        self.assertIn("not necessarily together",coverage_report(v))

    def test_offset_context_and_no_printed_page(self):
        body=pdf("revenue","nonrevenue","Revenue:\n125.")
        v=document_coverage(body,evidence(body,2))
        self.assertEqual(v["page_audit"]["matching_pages"],1)
        self.assertEqual(v["excerpt_matches"][-1]["terms"],[])
        self.assertIn("none (context only)",coverage_report(v))
        plain="AQUA-DOC\nannual revenue\nPage 1 Annual report.\nPage 2 Revenue 5."
        v=document_coverage(plain,evidence(plain,2))
        self.assertIsNone(v["page_audit"])
        self.assertNotIn("Physical PDF page audit",coverage_report(v))
        # Printed PDF labels are untrusted metadata, not matching text.
        raw=json.loads(body.split("\n",1)[1]);raw["pages"][0]["label"]="Revenue"
        b="AQUA-PDF\n"+json.dumps(raw)
        self.assertEqual(document_coverage(b,evidence(b,2))["page_audit"]["matching_pages"],1)

    def test_bounded_display_numeric_order(self):
        body=pdf("revenue",*["Revenue 5."]*15)
        v=document_coverage(body,evidence(body,1))
        audit=v["page_audit"]
        self.assertEqual(len(audit["unrepresented_full_pages"]),14)
        self.assertEqual(audit["full_pages"][9],"Physical PDF page 10")
        self.assertIn("(+6 more)",coverage_report(v))

    def test_seeded_page_oracle(self):
        rng=random.Random(49049);terms=["revenue","forecast","2025"]
        for i in range(36):
            pages=[];expected=[]
            for j in range(5):
                words=[t for t in terms if rng.choice((True,False))]
                text="\n\n".join(words) or "unrelated"
                pages.append(text)
                if set(words)==set(terms):expected.append(f"Physical PDF page {j+1}")
            if not any(t in " ".join(pages) for t in terms):pages[0]="revenue"
            body=pdf(" ".join(terms),*pages)
            v=document_coverage(body,evidence(body,1+i%3))
            self.assertEqual(v["page_audit"]["full_pages"],expected)
            self.assertCountEqual(v["page_audit"]["selected_full_pages"]+v["page_audit"]["unrepresented_full_pages"],expected)

    def test_runtime_and_tampering(self):
        body=pdf("2025 revenue","2024 revenue","2025 report","2025 Revenue 6.")
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network")) as send:
            run=finish(rt,rt.start("document: "+body,"Surge"))
        send.assert_not_called()
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("Physical PDF page audit",run["result"])
        self.assertIn("Visible tokens by verified excerpt",run["result"])
        art=run["artifacts"]
        with self.assertRaises(ValueError):
            work("report","document",body,dict(art,search=art["search"].replace("Physical PDF page 3","Physical PDF page 2")),None,"Surge",lambda:False)

if __name__=="__main__":unittest.main()
