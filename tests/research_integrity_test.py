"""Controlled discovery and citation metadata fixtures; no live services."""
import copy
import json
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
import network
import public_web as pw
from runtime import Runtime,Store
from runtime_test import finish

def academic(doi,title="Solar panel research",year=2025):
    row={"DOI":doi,"title":[title]}
    if year is not None:row["issued"]={"date-parts":[[year]]}
    return row

def discovery(url, title="Solar discovery",desc="Synthetic summary"):
    return dict(url=url,title=title,description=desc)

class ResearchIntegrityTests(unittest.TestCase):
    def test_public_url_and_root_identity(self):
        for url in ("https://example.com:0/","https://example.com:/","https://example.com/%zz","https://example.com/%"):
            with self.assertRaises(ValueError):pw.safe_url(url)
        self.assertEqual(pw.link_identity("https://EXAMPLE.com"),pw.link_identity("https://example.com/"))
        self.assertNotEqual(pw.link_identity("https://example.com/A"),pw.link_identity("https://example.com/a"))

    def test_discovery_counts_and_unverified_relationships(self):
        rows=[discovery("https://EXAMPLE.com"),discovery("https://example.com/"),
              discovery("https://example.org/"),discovery("https://example.com:0/"),
              {},discovery("https://other.org/")]
        fixture={"web":{"results":rows}}
        summary=pw.collect(fixture)
        self.assertEqual((summary["inspected"],summary["invalid"],summary["duplicates"],summary["uninspected"]),(5,2,1,1))
        self.assertEqual(len(summary["rows"]),2)
        with patch("network._send",return_value=fixture) as send:
            with patch.dict("os.environ",{"AQUA_BRAVE_KEY":"test-only-key"}):
                raw=network.research("public_search","solar",{},lambda:False)
                verified=network.research("public_validate","solar",{"public_search":raw},lambda:False)
                report=network.research("public_report","solar",{"public_search":raw,"public_validate":verified},lambda:False)
        self.assertEqual(send.call_count,1)
        self.assertIn("2 distinct hostnames and 1 distinct normalized snippets",report)
        self.assertIn("do not establish independent sources",report)
        self.assertIn("2 invalid and 1 duplicate",report)

    def test_public_query_and_count_validation(self):
        fixture={"web":{"results":[discovery("https://example.com/")]}}
        raw=pw.run("public_search","solar",{},lambda:False,lambda *a,**k:fixture,lambda q:q,"test-only-key")
        with self.assertRaises(ValueError):pw.run("public_validate","wind",{"public_search":raw},lambda:False,None,None,"")
        for k,v in (("inspected",True),("duplicates",1),("uninspected",3),("invalid",-1)):
            d=json.loads(raw);d[k]=v
            with self.assertRaises(ValueError):pw.run("public_validate","solar",{"public_search":json.dumps(d)},lambda:False,None,None,"")

    def test_academic_malformed_and_budget_prevent_requests(self):
        good=network.record(academic("10.1234/a"))
        bad=[dict(good,doi="10.1234/../a"),dict(good,doi="10.1234/a//b"),
             dict(good,year=True),dict(good,title="Completely unrelated"),dict(good,title="Solar\u202e spoof"),
             dict(good,extra="x")]
        with patch("network.transfer",side_effect=AssertionError("No transfer permitted")) as send:
            for rows in [[r] for r in bad]+[[good]*4,[good,good]]:
                with self.subTest(rows=rows),self.assertRaises(ValueError):
                    network.research("citations","solar",{"web":json.dumps(rows)},lambda:False)
            send.assert_not_called()
        for x in (academic("10.1234/a",year=True),academic("10.1234/a",year=10000),
                  dict(academic("10.1234/a"),title="Solar"),academic("10.1234/a/..")):
            with self.assertRaises(ValueError):network.record(x)

    def test_conflicting_doi_records_discarded(self):
        items=[academic("10.1234/a"),academic("10.1234/A",title="Solar conflicting title"),academic("10.1234/b")]
        with patch("network.transfer",return_value={"message":{"items":items}}) as send:
            raw=network.research("web","solar",{},lambda:False)
        self.assertEqual(json.loads(raw),[network.record(items[2])])
        self.assertEqual(send.call_count,1)

    def test_second_lookup_mismatch_and_report_validation(self):
        a,b=academic("10.1234/a"),academic("10.1234/b")
        original=json.dumps([network.record(a),network.record(b)])
        with patch("network.transfer",side_effect=[{"message":dict(a,title=["Solar mismatched title"])},{"message":b}]) as send:
            verified=network.research("citations","solar",{"web":original},lambda:False)
        self.assertEqual(json.loads(verified),[network.record(b)])
        self.assertEqual(send.call_count,2)
        report=network.research("evidence","solar",{"web":original,"citations":verified},lambda:False)
        self.assertIn("1 of 2",report);self.assertIn("Publication metadata only",report)
        self.assertNotIn("10.1234/a",report)
        with self.assertRaises(ValueError):
            network.research("evidence","solar",{"web":original,"citations":json.dumps(list(reversed(json.loads(original))))},lambda:False)

    def test_actual_runtime_request_bound(self):
        items=[academic("10.1234/"+str(i)) for i in range(3)]
        rt=Runtime(Store(":memory:"),web=True);self.addCleanup(rt.pool.shutdown)
        q="web: solar"
        with patch("network._send",side_effect=[{"message":{"items":items}}]+[{"message":i} for i in items]) as send:
            preview=rt.preview(q,"Surge")
            self.assertEqual(preview["calls"],4)
            run=finish(rt,rt.start(q,"Surge",ticket=preview["ticket"]))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(send.call_count,4)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("3 of 3",run["result"])
        self.assertTrue(all(urlsplit(c.args[0]).hostname=="api.crossref.org" for c in send.call_args_list))

    def test_malformed_search_envelope_fails_cleanly(self):
        for response in (None, [], {}, {"message":None}, {"message":{"items":"bad"}}, {"message":{"items":{}}}):
            with self.subTest(response=response),patch("network.transfer",return_value=response) as send:
                with self.assertRaisesRegex(ValueError,"Invalid publication result list"):
                    network.research("web","solar",{},lambda:False)
                self.assertEqual(send.call_count,1)

    def test_partial_lookup_discloses_exclusions_without_claim(self):
        items=[academic("10.1234/"+str(i)) for i in range(3)]
        raw=json.dumps([network.record(x) for x in items])
        with patch("network.transfer",side_effect=[ValueError("fixture failure"),{"message":None},{"message":items[2]}]) as send:
            verified=network.research("citations","solar",{"web":raw},lambda:False)
        self.assertEqual(send.call_count,3)
        report=network.research("evidence","solar",{"web":raw,"citations":verified},lambda:False)
        self.assertIn("1 of 3",report)
        self.assertIn("2 candidate(s) excluded",report)
        self.assertIn("no conclusion",report)
        self.assertNotIn("fixture failure",report)

    def test_citation_interruption_not_swallowed(self):
        raw=json.dumps([network.record(academic("10.1234/a")),network.record(academic("10.1234/b"))])
        with patch("network.transfer",side_effect=InterruptedError) as send:
            with self.assertRaises(InterruptedError):
                network.research("citations","solar",{"web":raw},lambda:False)
        self.assertEqual(send.call_count,1)
