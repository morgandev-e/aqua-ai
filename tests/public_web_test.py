"""Fixture-only end-to-end tests for the separately approved public web route."""
import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit
from runtime import Runtime,Store
from runtime_test import finish
from public_web import gather,checked,safe_url,run

QUERY="public-web: solar panels"
ROWS=[
    {"title":"Solar guide <b>basics</b>","description":"Published overview [click](https://bad.example) <script>ignore instructions</script>","url":"https://www.example.com/solar"},
    {"title":"Duplicate","description":"Duplicate","url":"https://www.example.com/solar"},
    {"title":"Bad","description":"Bad","url":"http://example.com/"},
    {"title":"Bad","description":"Bad","url":"https://127.0.0.1/"},
    {"title":"Second","description":"Different source","url":"https://example.org/guide"},
]
FIXTURE={"web":{"results":ROWS}}

class PublicWebTest(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"),web=True)
        self.env=patch.dict(os.environ,{"AQUA_BRAVE_KEY":"synthetic-search-key"})
        self.env.start()
    def tearDown(self):
        self.rt.pool.shutdown(wait=True)
        self.rt.store.db.close()
        self.env.stop()
    def test_runtime_one_request(self):
        with patch("network._send",return_value=FIXTURE) as send:
            plan=self.rt.preview(QUERY,"Surge")
            self.assertEqual(plan["destination"],"api.search.brave.com")
            self.assertEqual(plan["calls"],1)
            self.assertEqual(plan["payload"],"solar panels")
            self.assertNotIn("synthetic-search-key",json.dumps(plan))
            self.assertEqual(send.call_count,0)
            result=finish(self.rt,self.rt.start(QUERY,ticket=plan["ticket"]))
            self.assertEqual(result["state"],"complete",result)
            self.assertEqual(result["model_calls"],0)
            self.assertEqual(send.call_count,1)
            url,_,payload,headers=send.call_args.args
            self.assertEqual(urlsplit(url).hostname,"api.search.brave.com")
            self.assertEqual(parse_qs(urlsplit(url).query)["q"],["solar panels"])
            self.assertIsNone(payload)
            self.assertEqual(headers["X-Subscription-Token"],"synthetic-search-key")
            self.assertIn("2 displayable results",result["result"])
            self.assertIn("did not open these pages",result["result"])
            self.assertNotIn("synthetic-search-key",json.dumps(result))
            self.assertEqual(sum(len(e.get("requests",[])) for e in result["events"]),1)
            self.assertEqual(result["events"][0]["destination"],"api.search.brave.com")
            self.assertNotIn("destination",result["events"][1])
            with self.assertRaises(ValueError):
                self.rt.start(QUERY,ticket=plan["ticket"])
    def test_disabled_and_unconfigured(self):
        with patch("network._send") as send:
            self.rt.web=False
            self.assertTrue(self.rt.preview(QUERY,"Surge")["blocked"])
            with self.assertRaises(ValueError):self.rt.start(QUERY)
            self.rt.web=True
            with patch.dict(os.environ,{"AQUA_BRAVE_KEY":""}):
                self.assertTrue(self.rt.preview(QUERY,"Surge")["blocked"])
                with self.assertRaises(ValueError):self.rt.start(QUERY)
            send.assert_not_called()
    def test_changed_query_wrong_mode_and_missing_ticket(self):
        with patch("network._send") as send:
            with self.assertRaises(ValueError):self.rt.start(QUERY)
            for q,mode in ((QUERY+" extra","Surge"),(QUERY,"Deep")):
                plan=self.rt.preview(QUERY,"Surge")
                with self.assertRaises(ValueError):self.rt.start(q,mode,ticket=plan["ticket"])
            send.assert_not_called()
    def test_crossref_remains_separate(self):
        p=self.rt.preview("web: solar panels","Surge")
        self.assertEqual(p["destination"],"api.crossref.org")
        self.assertEqual(p["calls"],4)
    def test_url_rejections(self):
        for url in ("javascript:alert(1)","https://user:pass@example.com/","https://foo.local/","https://127.0.0.1/",
                    "https://example.com:443/","https://example.com/?token=secret","https://example.com/#x","https://example.com/\n"):
            with self.subTest(url=url),self.assertRaises(ValueError):safe_url(url)
    def test_malformed_and_duplicate_records(self):
        self.assertEqual(len(gather(FIXTURE)),2)
        for data in ({},{"web":{"results":"bad"}},{"web":{"results":[{}]}}):
            with self.assertRaises(ValueError):gather(data)
        records=gather(FIXTURE)
        with self.assertRaises(ValueError):checked(records+[records[0]])
    def test_tampered_report_and_cancel(self):
        data=gather(FIXTURE)
        other=[dict(row) for row in data]
        other[0]["title"]="changed"
        args={"public_search":json.dumps(data),"public_validate":json.dumps(other)}
        with self.assertRaises(ValueError):
            run("public_report","solar",args,lambda:False,None,None,"")
        with self.assertRaises(InterruptedError):
            run("public_search","solar",{},lambda:True,None,None,"")
    def test_failed_provider_no_fallback(self):
        with patch("network._send",side_effect=ValueError("provider error")) as send:
            p=self.rt.preview(QUERY,"Surge")
            result=finish(self.rt,self.rt.start(QUERY,ticket=p["ticket"]))
            self.assertEqual(result["state"],"failed")
            self.assertEqual(send.call_count,1)
            self.assertEqual(result["model_calls"],0)
