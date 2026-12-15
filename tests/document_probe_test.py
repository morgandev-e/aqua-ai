import json
import unittest
from unittest.mock import patch
from specialists import evidence,check_spans
from provider_probe import probe

def pdf(question,*pages):
    return "AQUA-PDF\n"+json.dumps(dict(question=question,total=len(pages),
        pages=[dict(physical=i,label=None,text=text) for i,text in enumerate(pages,1)]))

class DocumentRetrievalTest(unittest.TestCase):
    def test_distinct_terms_outrank_repetition(self):
        body=pdf("What are operating expenses?", "Expenses "*35, "Operating expenses were 45.")
        span=evidence(body,1)
        self.assertIn("Physical PDF page 2",span)
        check_spans(body,span)

    def test_inflection_late_offset(self):
        body=pdf("What investments?", "x "*260+"The fund invested 70.")
        span=evidence(body,1)
        self.assertIn("fund invested 70",span)
        check_spans(body,span)

    def test_marker_collision(self):
        body=pdf("revenue", "\ue000 "+ "x "*260+"Revenue 45.")
        span=evidence(body,1)
        self.assertIn("Revenue 45",span)
        check_spans(body,span)

    def test_no_match(self):
        with self.assertRaises(ValueError):
            evidence(pdf("zebras","Revenue 45."),1)

class ProbeTest(unittest.TestCase):
    def test_default_off(self):
        with patch("providers.transfer",side_effect=AssertionError):
            self.assertEqual(probe("groq","model","key")["reason"],"network-not-authorized")
            self.assertEqual(probe("gemini","model","",True)["reason"],"missing-config")
        with self.assertRaises(ValueError):
            probe("openrouter","model","key",True)

    def test_fixed_payloads(self):
        fixtures={
            "groq":{"choices":[{"finish_reason":"stop","message":{"content":"AQUA_OK"}}]},
            "gemini":{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"AQUA_OK"}]}}]},
        }
        for name,response in fixtures.items():
            with self.subTest(provider=name),patch("network._send",return_value=response) as call:
                result=probe(name,"model","secret-key",True)
                self.assertEqual(result["status"],"passed")
                self.assertEqual(call.call_count,1)
                self.assertEqual(result["requests"],1)
                url,_,payload,headers=call.call_args.args
                self.assertIn("Reply AQUA_OK",json.dumps(payload))
                self.assertNotIn("secret-key",json.dumps(payload))
                self.assertNotIn("secret-key",json.dumps(result))
                self.assertTrue(url.startswith("https://"))
    def test_redacted_failure(self):
        with patch("providers.transfer",side_effect=ValueError("secret-key")):
            result=probe("groq","model","secret-key",True)
            self.assertEqual(result["status"],"failed")
            self.assertNotIn("secret-key",json.dumps(result))

class EngineeringReviewTest(unittest.TestCase):
    def test_sentinel_raise_and_shadowing(self):
        from code_review import inspect,verify
        code="def f():\n    raise NotImplemented\n"
        report=inspect(code)
        self.assertEqual(report["findings"][0]["rule"],"raise_notimplemented")
        verify(code,report)
        for code in ("def f():\n    raise NotImplementedError\n",
                     "def f():\n    return NotImplemented\n",
                     "def f(NotImplemented):\n    raise NotImplemented\n"):
            self.assertNotIn("raise_notimplemented",[x["rule"] for x in inspect(code)["findings"]])
