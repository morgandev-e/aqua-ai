"""Free-only retry and provider switching (15 Dec 2026). All calls are fixtures (network._send patched)."""
import json, os, unittest
from unittest.mock import patch
import providers
from network import RemoteError
from providers import (COOLDOWNS, Approved, Chain, ExternalAdapter, NotFreeError, ProviderError, classify,
                       is_free, short_reason)
from runtime import Runtime, Store
from runtime_test import finish
from provider_readiness_test import groq
from public_web_test import QUERY

OK_GEMINI = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "from gemini"}]}}]}
BUSY = lambda: RemoteError("HTTP 503 Service Unavailable: the model is overloaded", 503, None)
DAILY = lambda: RemoteError("HTTP 429 Too Many Requests: Rate limit reached for model on requests per day (RPD): Limit 100, Used 100. Please try again in 14m23.5s", 429, None)
PERMIN = lambda: RemoteError("HTTP 429 Too Many Requests: rate limit, requests per minute", 429, "0")
STOP = lambda: False


def gem(model="gemini-3.5-flash-lite"):
    return ExternalAdapter("gemini", model, ["text", "reasoning"], "synthetic-a")


def grq(model="openai/gpt-oss-120b"):
    return ExternalAdapter("groq", model, ["text", "reasoning"], "synthetic-b")


def orr(model="nvidia/nemotron-3.5-super-vl:free"):
    return ExternalAdapter("openrouter", model, ["text", "reasoning"], "synthetic-c")


class FreeOnlyTests(unittest.TestCase):
    def setUp(self):
        COOLDOWNS.clear()
        self.addCleanup(COOLDOWNS.clear)

    def rt(self, *adapters, **kw):
        rt = Runtime(Store(":memory:"), adapters=adapters, **kw)
        self.addCleanup(rt.pool.shutdown)
        return rt

    # ---- the free-only guard -------------------------------------------------------------
    def test_allow_list(self):
        for provider, model in (("gemini", "gemini-3.5-flash-lite"), ("groq", "openai/gpt-oss-120b"),
                                ("groq", "qwen/qwen3.8-27b"), ("openrouter", "nvidia/nemotron-3.5-super-vl:free")):
            self.assertTrue(is_free(provider, model), model)
        for provider, model in (("gemini", "gemini-3.1-pro-preview"), ("gemini", "gemini-pro-latest"), ("gemini", ""),
                                ("groq", "llama-3.3-70b-versatile"), ("groq", "some/unknown-model"),
                                ("openrouter", "nvidia/nemotron-3.5-super-vl"), ("openrouter", "openai/gpt-5"),
                                ("openrouter", "x/y:free-but-not"), ("other", "gemini-3.5-flash-lite")):
            self.assertFalse(is_free(provider, model), provider + "/" + model)

    def test_paid_fallback_target_is_refused_and_never_sent(self):
        paid = gem("gemini-3.1-pro-preview")  # configured, but not free
        chain = Chain(Approved(grq(), 2), [Approved(paid, 2)])
        with patch("network._send", side_effect=[BUSY(), BUSY(), BUSY()]) as send, patch("providers._pause"):
            with self.assertRaises(ProviderError) as cm:
                chain.generate("r", "q", 64, STOP)
        self.assertIn("refused (not free)", str(cm.exception))
        urls = [c.args[0] for c in send.call_args_list]
        self.assertEqual(len(urls), 3)  # groq only (1 try + 2 retries): the paid Gemini model got nothing
        self.assertTrue(all("groq.com" in u for u in urls), urls)

    def test_paid_primary_is_not_retried_or_switched(self):
        chain = Chain(Approved(gem("gemini-3.1-pro-preview"), 2), [Approved(grq(), 2)])
        with patch("network._send", return_value=groq("x")) as send:
            with self.assertRaises(NotFreeError):
                chain.generate("r", "q", 64, STOP)
        self.assertEqual(send.call_count, 0)

    def test_runtime_never_offers_or_builds_paid_routes(self):
        paid = gem("gemini-3.1-pro-preview")
        rt = self.rt(paid, grq(), orr(), fallback=True, retry=True)
        grant = rt.preview("Explain a paradox", "Surge", True)
        self.assertNotIn("fallbacks", grant)  # paid first provider: sent once, no switching
        self.assertNotIn("retries", grant)
        rt2 = self.rt(grq(), gem("gemini-3.1-pro-preview"), orr(), fallback=True, retry=True)
        grant = rt2.preview("Explain a paradox", "Surge", True)
        self.assertEqual(grant["fallbacks"], ["openrouter/nvidia/nemotron-3.5-super-vl:free"])  # the paid one is not offered

    def test_openrouter_non_free_id_cannot_even_be_configured(self):
        with self.assertRaises(ValueError):
            ExternalAdapter("openrouter", "nvidia/nemotron-3.5-super-vl", ["text"], "k")

    # ---- approval-gated calls are sent once ------------------------------------------------
    def test_approval_gated_web_search_is_sent_once(self):
        with patch.dict(os.environ, {"AQUA_BRAVE_KEY": "synthetic-search-key"}):
            rt = self.rt(grq(), gem(), orr(), web=True, fallback=True, retry=True)
            plan = rt.preview(QUERY, "Surge")
            self.assertEqual(plan["destination"], "api.search.brave.com")
            self.assertNotIn("fallbacks", plan)
            self.assertNotIn("retries", plan)
            with patch("network._send", side_effect=BUSY()) as send, patch("providers._pause"):
                run = finish(rt, rt.start(QUERY, ticket=plan["ticket"]))
            self.assertEqual(run["state"], "failed")
            self.assertEqual(send.call_count, 1)  # no retry, no switch
            self.assertNotIn("answered_by", run)

    def test_flags_off_means_one_send_and_no_note(self):
        rt = self.rt(grq(), gem())
        grant = rt.preview("Explain a paradox", "Surge", True)
        self.assertNotIn("fallbacks", grant)
        with patch("network._send", side_effect=BUSY()) as send:
            run = finish(rt, rt.start("Explain a paradox", "Surge", ticket=grant["ticket"]))
        self.assertEqual((run["state"], send.call_count), ("failed", 1))

    # ---- cooldown --------------------------------------------------------------------------
    def test_classify(self):
        self.assertEqual(classify(DAILY()), (14 * 60 + 23.5, "daily"))
        self.assertEqual(classify(PERMIN())[1], "rate")
        self.assertEqual(classify(BUSY())[1], "busy")
        self.assertEqual(classify(RemoteError("HTTP 404 model not found", 404, None)), (0.0, ""))

    def test_daily_limit_skips_provider_for_a_cooldown(self):
        chain = Chain(Approved(grq(), 2), [Approved(grq("qwen/qwen3.8-27b"), 2), Approved(gem(), 2)])
        # call 1: gpt-oss is out of daily quota (no pointless retries), qwen answers
        with patch("network._send", side_effect=[DAILY(), groq("from qwen")]) as send:
            self.assertEqual(chain.generate("r", "q", 64, STOP), "from qwen")
        self.assertEqual(send.call_count, 2)
        # call 2 (same run, a moment later): gpt-oss is skipped entirely, not hammered
        with patch("network._send", return_value=groq("again qwen")) as send:
            self.assertEqual(chain.generate("r", "q", 64, STOP), "again qwen")
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.args[2]["model"], "qwen/qwen3.8-27b")
        left = COOLDOWNS.get("groq/openai/gpt-oss-120b")
        self.assertTrue(left and 13 * 60 < left[0] <= 15 * 60 and left[1] == "daily", left)
        # a new chain (another run) also skips it; when the cooldown ends it is used again
        other = Chain(Approved(grq(), 2), [Approved(gem(), 2)])
        with patch("network._send", return_value=OK_GEMINI) as send:
            self.assertEqual(other.generate("r", "q", 64, STOP), "from gemini")
        self.assertEqual(send.call_count, 1)
        with patch("providers.time.monotonic", return_value=providers.time.monotonic() + 20 * 60):
            self.assertIsNone(COOLDOWNS.get("groq/openai/gpt-oss-120b"))

    def test_all_daily_limits_refuses_without_sending(self):
        COOLDOWNS.set("groq/openai/gpt-oss-120b", 600, "daily")
        COOLDOWNS.set("gemini/gemini-3.5-flash-lite", 600, "daily")
        chain = Chain(Approved(gem(), 2), [Approved(grq(), 2)])
        with patch("network._send") as send:
            with self.assertRaises(ProviderError) as cm:
                chain.generate("r", "q", 64, STOP)
        self.assertEqual(send.call_count, 0)
        self.assertIn("cooling down", str(cm.exception))

    # ---- attribution -----------------------------------------------------------------------
    def test_attribution_line_and_run_record(self):
        rt = self.rt(gem(), grq(), fallback=True, retry=True)
        grant = rt.preview("Explain a paradox", "Surge", True)
        with patch("network._send", side_effect=[BUSY(), BUSY(), BUSY()] + [groq("from groq")] * 6), patch("providers._pause"):
            run = finish(rt, rt.start("Explain a paradox", "Surge", ticket=grant["ticket"]))
        self.assertEqual(run["state"], "complete", run)
        self.assertIn("from groq", run["result"])
        note = run["answered_by"]
        self.assertEqual(note["text"], "Answered by Groq · openai/gpt-oss-120b (Gemini was busy: 503)")
        self.assertEqual(note["answered"], ["groq/openai/gpt-oss-120b"])

    def test_no_note_when_first_provider_answers_cleanly(self):
        rt = self.rt(gem(), grq(), fallback=True, retry=True)
        grant = rt.preview("Explain a paradox", "Surge", True)
        with patch("network._send", return_value=OK_GEMINI):
            run = finish(rt, rt.start("Explain a paradox", "Surge", ticket=grant["ticket"]))
        self.assertEqual(run["state"], "complete", run)
        self.assertNotIn("answered_by", run)

    def test_retry_only_note(self):
        chain = Chain(Approved(gem(), 2), [])
        with patch("network._send", side_effect=[BUSY(), OK_GEMINI]), patch("providers._pause"):
            self.assertEqual(chain.generate("r", "q", 64, STOP), "from gemini")
        self.assertEqual(chain.attribution()["text"], "Answered by Gemini · gemini-3.5-flash-lite (Gemini retried after busy: 503)")

    def test_short_reason_words(self):
        self.assertEqual(short_reason(ProviderError("g", "x", 503)), "was busy: 503")
        self.assertEqual(short_reason(ProviderError("g", "requests per day", 429)), "hit its daily limit: 429")
        self.assertEqual(short_reason(ProviderError("g", "HTTP 404 not found", 404)), "failed: HTTP 404")


if __name__ == "__main__":
    unittest.main()
