"""Fixes phase (15 Dec 2026): real error causes, opt-in approved retries/fallback, token caps, key mapping.
All calls are fixtures (network._send patched); no real provider traffic."""
import json, os, unittest
from unittest.mock import patch
import network, skills
from network import RemoteError, redact
from providers import ExternalAdapter, ProviderError, ProviderResponseError, configured, DEFAULTS
from runtime import Runtime, Store
from runtime_test import finish
from provider_readiness_test import groq

RATE = lambda: RemoteError("HTTP 429 Too Many Requests: Rate limit reached for model (key gsk_" + "A" * 30 + ")", 429, "0")
FAKE = "fixture-secret"


class FixesTests(unittest.TestCase):
    def rt(self, *adapters, **kw):
        rt = Runtime(Store(":memory:"), adapters=adapters, **kw)
        self.addCleanup(rt.pool.shutdown)
        return rt

    def test_redact_hides_key_like_text(self):
        text = redact("bad key AIza" + "x" * 35 + " and sk-or-v1-" + "a" * 40 + " and gsk_" + "b" * 40)
        self.assertNotIn("AIza" + "x" * 35, text)
        self.assertNotIn("a" * 40, text)
        self.assertNotIn("b" * 40, text)

    def test_http_error_names_provider_status_and_reason_without_retry(self):
        a = ExternalAdapter("groq", "qwen/qwen3.8-27b", ["text"], FAKE)
        with patch("network._send", side_effect=RATE()) as send:
            with self.assertRaises(ProviderError) as cm:
                a.generate("role", "request", 512, lambda: False)
        msg = str(cm.exception)
        self.assertIn("groq/qwen/qwen3.8-27b", msg)
        self.assertIn("HTTP 429", msg)
        self.assertNotIn("A" * 30, msg)
        self.assertEqual(send.call_count, 1)  # default: approved calls are sent once, never retried

    def test_retry_only_when_asked(self):
        a = ExternalAdapter("openrouter", "z-ai/glm-5.3:free", ["text"], FAKE)
        with patch("network._send", side_effect=[RATE(), groq("fine")]) as send:
            self.assertEqual(a.generate("r", "q", 512, lambda: False, retries=2), "fine")
        self.assertEqual(send.call_count, 2)

    def test_truncation_is_explained_and_not_retried(self):
        a = ExternalAdapter("groq", "qwen/qwen3.8-27b", ["text"], FAKE)
        with patch("network._send", return_value=groq("half", finish_reason="length")) as send:
            with self.assertRaises(ProviderResponseError) as cm:
                a.generate("r", "q", 512, lambda: False, retries=2)
        self.assertIn("cut off at the 512-token limit", str(cm.exception))
        self.assertEqual(send.call_count, 1)

    def test_openrouter_uses_validated_reader_and_strips_thinking(self):
        a = ExternalAdapter("openrouter", "z-ai/glm-5.3:free", ["text"], FAKE)
        with patch("network._send", return_value=groq("<think>hmm</think>Answer", reasoning="long")):
            self.assertEqual(a.generate("r", "q", 512, lambda: False), "Answer")

    def test_runtime_shows_real_cause_not_step_failed(self):
        a = ExternalAdapter("groq", "qwen/qwen3.8-27b", ["text", "reasoning"], FAKE)
        rt = self.rt(a)
        grant = rt.preview("Explain a paradox", "Surge", True)
        self.assertNotIn("retries", grant)
        self.assertNotIn("fallbacks", grant)
        with patch("network._send", side_effect=RATE()) as send:
            run = finish(rt, rt.start("Explain a paradox", "Surge", ticket=grant["ticket"]))
        self.assertEqual(run["state"], "failed")
        self.assertIn("HTTP 429", run["error"])
        self.assertIn("groq/qwen/qwen3.8-27b", run["error"])
        self.assertNotIn("Step failed", run["error"])
        self.assertNotIn(FAKE, json.dumps(run))
        self.assertEqual(send.call_count, 1)

    def test_approved_retry_and_fallback_are_opt_in_and_disclosed(self):
        a = ExternalAdapter("groq", "qwen/qwen3.8-27b", ["text", "reasoning"], FAKE)
        b = ExternalAdapter("gemini", "gemini-3.5-flash-lite", ["text", "reasoning"], "second")
        rt = self.rt(a, b, fallback=True, retry=True)
        grant = rt.preview("Explain a paradox", "Surge", True)
        self.assertEqual(grant["fallbacks"], ["gemini/gemini-3.5-flash-lite"])
        self.assertEqual(grant["retries"], 2)
        ok = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "from gemini"}]}}]}
        with patch("network._send", side_effect=[RATE(), RATE(), RATE(), ok]) as send:
            run = finish(rt, rt.start("Explain a paradox", "Surge", ticket=grant["ticket"]))
        self.assertEqual(run["state"], "complete", run)
        self.assertIn("from gemini", run["result"])
        self.assertEqual(send.call_count, 4)

    def test_token_caps_and_full_draft_context(self):
        class Capture:
            engine = True
            def __init__(self): self.calls = []
            def generate(self, role, request, limit, stop): self.calls.append((role, request, limit)); return "x"
        for mode, cap in (("Surge", 512), ("Deep", 1024), ("Aqua", 2048)):
            m = Capture()
            skills.work("answer", "answer", "Tell me about tides", {}, m, mode, lambda: False)
            self.assertEqual(m.calls[0][2], cap)
        m = Capture()
        draft = "D" * 3000
        skills.work("revise", "answer", "Q" * 1000, {"answer": draft, "review": "NO ISSUES"}, m, "Aqua", lambda: False)
        self.assertIn(draft, m.calls[0][1])

    def test_defaults_and_key_mapping(self):
        os.environ["AQUA_GROQ_KEY"] = FAKE
        try:
            a = configured(["groq"])[0]
            self.assertEqual(a.label, "groq/" + DEFAULTS["groq"])
            self.assertEqual(set(a.caps), {"text", "reasoning", "code"})
        finally:
            del os.environ["AQUA_GROQ_KEY"]
        import serve
        env = {"TAVILY_API_KEY": "t", "ODDS_API_KEY": "o"}
        self.assertEqual(serve.map_keys(env), ["TAVILY", "ODDS"])
        self.assertEqual(env["AQUA_TAVILY_KEY"], "t")


if __name__ == "__main__":
    unittest.main()
