"""Provider protocol fixtures. Never call a real inference service."""
import copy,json,os,unittest
os.environ.setdefault("AQUA_VISUALS","off")  # this file counts provider calls exactly; visuals add planning calls
from unittest.mock import patch
from providers import ExternalAdapter,ProviderResponseError
from provider_probe import probe
from runtime import Runtime,Store
from runtime_test import finish

def gemini(parts,finish_reason="STOP"):
    return {"candidates":[{"index":0,"finishReason":finish_reason,"content":{"role":"model","parts":parts}}]}
def groq(content="AQUA_OK",finish_reason="stop",**fields):
    return {"choices":[{"index":0,"finish_reason":finish_reason,"message":{"role":"assistant","content":content,**fields}}]}

class ProviderReadinessTests(unittest.TestCase):
    def test_groq_namespaced_model_fixed_destination(self):
        for model in ("openai/gpt-oss-120b","openai/gpt-oss-20b","llama-3.1-8b-instant"):
            out=ExternalAdapter("groq",model,["text"],"synthetic-key")
            with patch("network._send",return_value=groq()) as send:
                self.assertEqual(out.generate("role","request",128,lambda:False),"AQUA_OK")
            url,_,payload,headers=send.call_args.args
            self.assertEqual(url,"https://api.groq.com/openai/v1/chat/completions")
            self.assertEqual(payload["model"],model)
            self.assertEqual(payload["max_completion_tokens"],128)
            self.assertEqual(payload["tool_choice"],"none")
            self.assertNotIn("max_tokens",payload)
            self.assertNotIn("tools",payload)
            self.assertEqual(headers["Authorization"],"Bearer synthetic-key")
            self.assertNotIn("synthetic-key",json.dumps(payload))

    def test_identifier_injection_and_compound_rejected(self):
        for model in ("https://evil.example","a/../b","a/b/c","a/%2f","a/b?x","a/b:free",
                      "a/é","a//b","a/b\n","groq/compound","groq/compound-mini","compound-beta"):
            with self.subTest(model=model),self.assertRaises(ValueError):
                ExternalAdapter("groq",model,["text"],"fixture-key")
        with self.assertRaises(ValueError):ExternalAdapter("gemini","models/foo/bar",["text"],"fixture-key")

    def test_gemini_final_multipart_not_thought(self):
        response=gemini([{"thought":True,"text":"private reflection","thoughtSignature":"opaque"},
                         {"text":"AQUA_"},{"text":"OK"}])
        response["usageMetadata"]={"totalTokenCount":31}
        with patch("network._send",return_value=response) as send:
            r=probe("gemini","fixture-model","fixture-secret",True)
        self.assertEqual(r["status"],"passed");self.assertEqual(r["requests"],1);self.assertEqual(r["tokens"],31)
        url,_,payload,headers=send.call_args.args
        self.assertEqual(url,"https://generativelanguage.googleapis.com/v1beta/models/fixture-model:generateContent")
        self.assertEqual(headers["x-goog-api-key"],"fixture-secret")
        self.assertNotIn("private reflection",json.dumps(r));self.assertNotIn("fixture-secret",json.dumps(r))
        self.assertNotIn("tools",payload)

    def test_gemini_malformed_or_non_text_rejected(self):
        bad=[gemini([{"text":"AQUA_OK"}],"MAX_TOKENS"),
             gemini([{"thought":True,"text":"AQUA_OK"}]),
             gemini([{"text":"AQUA_OK"},{"functionCall":{"name":"run"}}]),
             gemini([{"text":"AQUA_OK","thought":"false"}]),
             gemini([{"text":123}]),gemini([{"inlineData":{}}]),
             dict(gemini([{"text":"AQUA_OK"}]),promptFeedback={"blockReason":"SAFETY"}),
             {"candidates":[]},{"candidates":[{},{}]},[],{"error":{"message":"fixture-secret"}}]
        for fixture in bad:
            with self.subTest(fixture=fixture),patch("network._send",return_value=fixture) as send:
                r=probe("gemini","fixture","fixture-secret",True)
                self.assertEqual(r["status"],"failed")
                self.assertEqual(r["requests"],1);self.assertEqual(send.call_count,1)
                self.assertNotIn("fixture-secret",json.dumps(r))

    def test_groq_final_text_only(self):
        good=groq(reasoning="private material")
        with patch("network._send",return_value=good):
            self.assertEqual(probe("groq","fixture","fixture-secret",True)["status"],"passed")
        for fixture in (groq(finish_reason="length"),groq(tool_calls=[{"id":"x"}]),
                        groq(executed_tools=[{"name":"web"}]),groq(refusal="blocked"),groq(None),
                        groq("fixture-secret"),groq("x"*15001),
                        {"choices":[{"index":True,"finish_reason":"stop","message":{"content":"AQUA_OK"}}]}):
            with self.subTest(fixture=str(fixture)[:100]),patch("network._send",return_value=fixture):
                r=probe("groq","fixture","fixture-secret",True)
                self.assertEqual(r["status"],"failed");self.assertEqual(r["requests"],1)
                self.assertNotIn("fixture-secret",json.dumps(r))

    def test_malformed_usage_does_not_corrupt_valid_text(self):
        for raw in ("bad",[],{"total_tokens":True},{"total_tokens":-1},{"total_tokens":10**10}):
            fixture=groq();fixture["usage"]=raw
            with patch("network._send",return_value=fixture):
                result=probe("groq","fixture","fixture-secret",True)
            self.assertEqual(result["status"],"passed")
            self.assertNotIn("tokens",result)

    def test_runtime_approval_no_retry_or_fallback(self):
        a=ExternalAdapter("groq","openai/gpt-oss-120b",["text","reasoning"],"fixture-secret")
        b=ExternalAdapter("gemini","fixture",["text","reasoning"],"second-secret")
        rt=Runtime(Store(":memory:"),adapters=(a,b));self.addCleanup(rt.pool.shutdown)
        q="Explain a paradox"
        with patch("network._send",return_value=groq("AQUA_OK")) as send:
            self.assertTrue(rt.preview(q,"Surge")["blocked"])
            grant=rt.preview(q,"Surge",True)
            self.assertEqual(grant["destination"],"groq/openai/gpt-oss-120b")
            with self.assertRaises(ValueError):rt.start(q+" changed","Surge",ticket=grant["ticket"])
            send.assert_not_called()
            grant=rt.preview(q,"Surge",True)
            run=finish(rt,rt.start(q,"Surge",ticket=grant["ticket"]))
            self.assertEqual(run["state"],"complete",run)
            self.assertEqual(run["model_calls"],1)
            self.assertEqual(send.call_count,1)
            self.assertNotIn("fixture-secret",json.dumps(run))
        with patch("network._send",return_value=groq(finish_reason="length")) as send:
            grant=rt.preview(q,"Surge",True)
            run=finish(rt,rt.start(q,"Surge",ticket=grant["ticket"]))
            self.assertEqual(run["state"],"failed",run)
            self.assertEqual(send.call_count,1)
            self.assertEqual(send.call_args.args[0],"https://api.groq.com/openai/v1/chat/completions")
            self.assertNotIn("second-secret",json.dumps(run))

    def test_cancelled_before_network_and_default_probe_denied(self):
        adapter=ExternalAdapter("groq","openai/gpt-oss-120b",["text","reasoning"],"fixture-secret")
        with patch("network._send",side_effect=AssertionError("Network forbidden")) as send:
            self.assertEqual(probe("groq","openai/gpt-oss-120b","fixture-secret")["requests"],0)
            with self.assertRaises(InterruptedError):
                adapter.generate("role","request",128,lambda:True)
            send.assert_not_called()
