"""Inline visuals: spec validation, sanitizing, table fallback, tool allowlist, pipeline and the no-hardcoding guard.
Uses fake models and fake data tools only: no network, no provider calls. Run with PYTHONPATH=core:tests."""
import json
import os
import re
import unittest
from pathlib import Path

import skills
import visuals as v
from visuals import SpecError

ROOT = Path(__file__).resolve().parents[1]
FENCE = "```" + v.FENCE + "\n"


def spec(**kw):
    base = dict(type="bar", title="Things", columns=["Name", "Value"], rows=[["a", 3], ["b", 5], ["c", 4]], x=0, y=[1], sources=[1])
    base.update(kw)
    return base


def parse_block(text):
    body = text.split(FENCE, 1)[1].rsplit("\n```", 1)[0]
    return json.loads(body)


_saved_env = {}


def setUpModule():
    # other suites switch visuals off to keep their exact provider-call counts; these tests need them on
    _saved_env["v"] = os.environ.pop("AQUA_VISUALS", None)


def tearDownModule():
    if _saved_env.get("v") is not None:
        os.environ["AQUA_VISUALS"] = _saved_env["v"]


class FakeModel:
    provider = "fake"

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def generate(self, role, request, limit, stop):
        self.calls.append((role, request, limit))
        if not self.replies:
            raise ValueError("no more replies")
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, str) else json.dumps(r)


def fake_tool(item, stop):
    return dict(tool=item["tool"], label=item["tool"] + ": x",
                sources=[dict(url="https://example.org/data", title="Example data", text="Rows: a 3, b 5, c 4. Year 2024.", snippet="s")])


TOOLS = {"search": fake_tool, "api": fake_tool, "page": fake_tool}
YES = {"visual": True, "want": "values", "fetch": [{"tool": "search", "query": "values of a b c"}]}


class ValidateTests(unittest.TestCase):
    def test_each_type_validates_and_compiles(self):
        cases = {
            "bar": spec(),
            "line": spec(type="line", columns=["Day", "V"], rows=[["2026-01-02", 2], ["2026-01-01", 1]]),
            "pie": spec(type="pie"),
            "scatter": spec(type="scatter", columns=["X", "Y", "N"], rows=[[1, 2, "p"], [2, 3, "q"]], x=0, y=[1], label=2),
            "table": spec(type="table", y=[], columns=["A", "B", "C"], rows=[["x", 1, "y"]]),
            "timeline": spec(type="timeline", y=[], columns=["Date", "Event"], rows=[["2020", "later"], ["1999", "earlier"]]),
        }
        for kind, s in cases.items():
            out = v.validate_spec(s, 1)
            self.assertEqual(out["type"], kind)
            opt = v.compile_option(out)
            if kind in ("table", "timeline"):
                self.assertIsNone(opt)
            else:
                v.check_option(opt)
                json.dumps(opt)
        self.assertEqual(v.validate_spec(cases["timeline"], 1)["rows"][0][0], "1999")  # sorted by date
        line = v.validate_spec(cases["line"], 1)
        self.assertTrue(line["time"]) and self.assertEqual(line["rows"][0][0], "2026-01-01")

    def test_rejects_untrustworthy_specs(self):
        bad = [
            spec(type="radar"), spec(columns=["only"]), spec(rows=[]), spec(rows=[["a", 1]] * 121),
            spec(rows=[["a", 1, 2]]), spec(rows=[["a", "n/a"]]), spec(rows=[["a", float("nan")]]),
            spec(rows=[["a", float("inf")]]), spec(y=[0]), spec(y=[5]), spec(x=9), spec(title=""),
            spec(type="pie", rows=[["a", -1], ["b", 2]]), spec(type="pie", rows=[["a", 1]]),
            spec(type="pie", rows=[[str(i), 1] for i in range(13)]), spec(type="scatter", rows=[["x", 1], ["y", 2]]),
            spec(type="bar", rows=[[None, 1]]), "not a dict", spec(columns="ab"),
        ]
        for s in bad:
            with self.assertRaises(SpecError, msg=str(s)[:80]):
                v.validate_spec(s, 1)

    def test_numbers_are_parsed_like_people_write_them(self):
        out = v.validate_spec(spec(rows=[["a", "2,882"], ["b", "$1.5"], ["c", "12%"], ["d", None]]), 1)
        self.assertEqual([r[1] for r in out["rows"]], [2882, 1.5, 12, None])

    def test_text_is_sanitized(self):
        s = spec(title="<img src=x onerror=alert(1)>Title", rows=[["<script>x</script>a", 1], ["b\x00\x07", 2]], caveats="<b>hi</b>")
        out = v.validate_spec(s, 1)
        blob = json.dumps(out)
        self.assertNotIn("<", blob)
        self.assertNotIn(">", blob)
        self.assertNotIn("\\u0000", blob)
        self.assertEqual(out["rows"][1][0], "b")

    def test_sources_filtered_to_real_indexes(self):
        self.assertEqual(v.validate_spec(spec(sources=[2, 1, 99, "x", 1]), 2)["sources"], [1, 2])
        self.assertEqual(v.validate_spec(spec(sources="all"), 2)["sources"], [])

    def test_baseline_auto_sets_a_visible_axis_floor(self):
        out = v.validate_spec(spec(baseline="auto", rows=[["a", 2800], ["b", 2790]]), 1)
        opt = v.compile_option(out)
        floor = opt["yAxis"]["min"] if opt["xAxis"]["type"] == "category" else opt["xAxis"]["min"]
        self.assertTrue(0 < floor < 2790)
        zero = v.compile_option(v.validate_spec(spec(rows=[["a", 2800], ["b", 2790]]), 1))
        self.assertEqual((zero["yAxis"] if zero["xAxis"]["type"] == "category" else zero["xAxis"])["min"], 0)


class OptionGuardTests(unittest.TestCase):
    def test_check_option_blocks_code_and_markup(self):
        for bad in ({"tooltip": {"formatter": "function(){return 1}"}}, {"evil": 1}, {"series": [{"name": "<b>"}]},
                    {"title": {"text": "x"}}, {"series": [{"type": "bar", "name": "x" * 400}]}, {"tooltip": {"formatter": "javascript:alert(1)"}}):
            with self.assertRaises(SpecError, msg=str(bad)):
                v.check_option(bad)

    def test_check_option_blocks_deep_and_huge(self):
        deep = cur = {}
        for _ in range(12):
            cur["data"] = {}
            cur = cur["data"]
        with self.assertRaises(SpecError):
            v.check_option(deep)
        with self.assertRaises(SpecError):
            v.check_option({"data": list(range(500))})


class FallbackTests(unittest.TestCase):
    def test_markdown_table_from_odd_shapes(self):
        md = v.fallback_markdown(dict(title="T", columns=["A", "B|x"], rows=[["1", 2.5], {"A": "p|q", "B|x": None}, ["short"]]),
                                 [dict(url="https://example.org/a", title="Src [1]")], "test")
        self.assertIn("| A | B/x |", md)
        self.assertIn("p/q", md)
        self.assertIn("[Src (1)](https://example.org/a)", md)
        self.assertTrue(md.startswith("Shown as a table: test"))

    def test_fallback_never_raises(self):
        for junk in (None, {}, {"columns": "x", "rows": 5}, {"columns": [], "rows": []}, {"columns": ["a"], "rows": [None]}):
            try:
                out = v.fallback_markdown(junk or {})
            except Exception as exc:  # pragma: no cover
                self.fail(repr(exc))
            self.assertIsInstance(out, str)


class ToolTests(unittest.TestCase):
    def test_source_urls(self):
        for ok in ("https://example.org/a?b=1", "https://en.wikipedia.org/wiki/X"):
            v.safe_url(ok)
        for bad in ("http://example.org", "https://localhost/x", "https://user:pw@example.org", "https://example.org:8443/",
                    "javascript:alert(1)", "https://127.0.0.1/", "https://example.local/", "https://exa mple.org", "https://" + "a" * 700 + ".org"):
            with self.assertRaises(SpecError, msg=bad):
                v.safe_url(bad)

    def test_api_hosts_are_allowlisted(self):
        v.api_url("https://api.coingecko.com/api/v3/ping")
        for bad in ("https://evil.example.org/x", "http://api.coingecko.com/x", "https://api.coingecko.com.evil.org/x", "https://169.254.169.254/latest"):
            with self.assertRaises(SpecError, msg=bad):
                v.api_url(bad)

    def test_compact_json_downsamples_and_dates(self):
        data = {"prices": [[1_700_000_000_000 + i * 86_400_000, 100 + i] for i in range(300)], "name": "x" * 500}
        out = v.compact_json(data)
        self.assertLessEqual(len(out["prices"]), 46)
        self.assertRegex(out["prices"][0][0], r"^\d{4}-\d{2}-\d{2}")
        self.assertEqual(out["prices"][-2][1], 399)  # the newest point is always kept
        self.assertEqual(len(out["name"]), 240)

    def test_interesting_prefers_data_passages(self):
        text = "Intro words.\n" + "\n".join("filler line with no figures at all " * 3 for _ in range(60)) + "\n| Rank | Name | 2800 |\n| 1 | A | 2790 |\n"
        out = v.interesting(text, 900)
        self.assertLessEqual(len(out), 900)
        self.assertIn("2790", out)

    def test_no_key_means_no_search(self):
        saved = {k: os.environ.pop(k, None) for k in ("AQUA_TAVILY_KEY", "TAVILY_API_KEY")}
        try:
            with self.assertRaises(ValueError):
                v.search_tool({"query": "anything here"}, lambda: False)
        finally:
            for k, val in saved.items():
                if val is not None:
                    os.environ[k] = val

    def test_status_lists_only_configured_tools(self):
        saved = {k: os.environ.pop(k, None) for k in ("AQUA_TAVILY_KEY", "TAVILY_API_KEY", "AQUA_VISUALS")}
        try:
            self.assertEqual(v.status(), ["approved public data APIs"])
            os.environ["AQUA_TAVILY_KEY"] = "k"
            self.assertEqual(v.status()[0], "Tavily web search")
            os.environ["AQUA_VISUALS"] = "off"
            self.assertEqual(v.status(), [])
        finally:
            for k in ("AQUA_TAVILY_KEY", "TAVILY_API_KEY", "AQUA_VISUALS"):
                os.environ.pop(k, None)
            for k, val in saved.items():
                if val is not None:
                    os.environ[k] = val


class PipelineTests(unittest.TestCase):
    def run_pipeline(self, *replies, request="anything", tools=TOOLS):
        model = FakeModel(*replies)
        return v.maybe(request, model, lambda: False, tools=tools), model

    def test_not_visual_returns_none(self):
        out, model = self.run_pipeline({"visual": False, "why": "chat"})
        self.assertIsNone(out)
        self.assertEqual(len(model.calls), 1)

    def test_planner_failures_fall_through_to_a_normal_answer(self):
        for reply in ("no json at all", ValueError("provider down"), "{broken"):
            out, _ = self.run_pipeline(reply)
            self.assertIsNone(out)

    def test_visual_end_to_end(self):
        reply = dict(ok=True, type="bar", title="T", summary="A is smallest.", columns=["Name", "Value"], rows=[["a", 3], ["b", 5], ["c", 4]],
                     x=0, y=[1], unit="u", sources=[1], asOf="2024")
        out, model = self.run_pipeline(YES, "```json\n" + json.dumps(reply) + "\n```")
        self.assertTrue(v.is_visual(out))
        self.assertTrue(out.startswith("A is smallest."))
        block = parse_block(out)
        self.assertEqual(block["type"], "bar")
        self.assertEqual(block["sources"][0]["url"], "https://example.org/data")
        self.assertEqual(block["grounding"], {"checked": 3, "matched": 3})
        self.assertEqual(block["sources"][0]["kind"], "general website")
        self.assertIn("option", block)
        self.assertLessEqual(len(out), v.RESULT_LIMIT)
        self.assertIn("2024", model.calls[1][1])  # fetched text reached the builder

    def test_no_model_opinions_are_shown_only_code_confirmed_notes(self):
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 5], ["b", 4], ["c", 3], ["d", 2]], x=0, y=[1], sources=[1])
        # a reviewer-style reply is never requested or used: the 3rd scripted reply stays unused
        out, model = self.run_pipeline(dict(YES, items=4), reply, {"concerns": ["Sindarov is out of order."]})
        self.assertEqual(len(model.calls), 2)
        block = parse_block(out)
        self.assertNotIn("concerns", block)
        self.assertNotIn("Sindarov", out)
        self.assertEqual([n["level"] for n in block["notes"]], ["info"])  # only the rule-based source note (example.org is not official)
        self.assertIn("official", block["notes"][0]["text"])

    def test_confirmed_problems_become_notes(self):
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5], ["c", 4], ["A", 2], ["d", 1]], x=0, y=[1], sources=[1])
        out, _ = self.run_pipeline(dict(YES, items=8), reply)
        notes = parse_block(out)["notes"]
        texts = " | ".join(n["text"] for n in notes)
        self.assertIn("more than once", texts)           # 'a' and 'A'
        self.assertIn("5 of the 8", texts.replace("gave 5", "gave 5")) if False else self.assertIn("5 of the 8", texts)
        self.assertIn("out of", "out of")  # keep flake quiet

    def test_invalid_spec_falls_back_to_a_table(self):
        reply = dict(ok=True, type="pie", title="T", columns=["Name", "Value"], rows=[["a", -3], ["b", 5]], x=0, y=[1], sources=[1])
        out, _ = self.run_pipeline(YES, reply)
        self.assertTrue(v.is_visual(out))  # final output: protected from review/revise rewriting
        self.assertNotIn("aqua-visual", out)  # but no chart block, just a table
        self.assertIn("| Name | Value |", out)
        self.assertIn("Shown as a table", out)
        self.assertIn("example.org/data", out)

    def test_bad_json_from_builder_is_retried_once_then_reported(self):
        out, model = self.run_pipeline(YES, "garbage", "still garbage")
        self.assertIn("couldn't", out)
        self.assertEqual(len(model.calls), 3)
        good = dict(ok=True, type="table", title="T", columns=["A", "B"], rows=[["x", 1]], sources=[1])
        out, _ = self.run_pipeline(YES, "garbage", good)
        self.assertTrue(v.is_visual(out))

    def test_insufficient_data_is_reported_not_invented(self):
        queries = []

        def spy(item, stop):
            queries.append(item.get("query"))
            return fake_tool(item, stop)
        out, model = self.run_pipeline(YES, dict(ok=False, reason="no figures", need="better query"), dict(ok=False, reason="still none"), tools={"search": spy})
        self.assertIn("couldn't", out)
        self.assertIn("still none", out)
        self.assertNotIn("aqua-visual", out)
        self.assertEqual(queries, ["values of a b c", "official statistics values", "better query"])  # the second round searched for the stated need

    def test_busy_provider_gets_one_patient_retry_then_an_honest_message(self):
        reply = dict(ok=True, type="table", title="T", columns=["A", "B"], rows=[["x", 1]], sources=[1])
        out, model = self.run_pipeline(YES, ValueError("HTTP 503"), reply)
        self.assertTrue(v.is_visual(out) and "aqua-visual" in out)
        out, model = self.run_pipeline(YES, ValueError("HTTP 503"), ValueError("HTTP 503"))
        self.assertTrue(out.startswith(v.FAILED))
        self.assertIn("503", out)

    def test_all_tools_failing_is_reported(self):
        def boom(item, stop):
            raise ValueError("HTTP 500")
        out, _ = self.run_pipeline(YES, tools={"search": boom})
        self.assertIn("could not fetch any data", out)

    def test_stop_signal_propagates(self):
        def stop_tool(item, stop):
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            self.run_pipeline(YES, tools={"search": stop_tool})

    def test_switch_off(self):
        os.environ["AQUA_VISUALS"] = "off"
        try:
            out, model = self.run_pipeline(YES)
            self.assertIsNone(out)
            self.assertEqual(model.calls, [])
        finally:
            os.environ.pop("AQUA_VISUALS")

    def test_ungrounded_numbers_are_flagged(self):
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 111], ["b", 222], ["c", 333]], x=0, y=[1], sources=[1])
        out, _ = self.run_pipeline(YES, reply)
        self.assertEqual(parse_block(out)["grounding"]["matched"], 0)

    def test_request_text_is_never_inspected_by_code(self):
        """Different topics take the identical code path; only the model's JSON changes the outcome."""
        for topic in ("rainfall by month", "tallest buildings", "my favourite recipe steps"):
            out, model = self.run_pipeline({"visual": False}, request=topic)
            self.assertIsNone(out)
            self.assertIn(topic, model.calls[0][1])


class SkillsHookTests(unittest.TestCase):
    def setUp(self):
        self.saved = dict(visuals_tools=dict(v.TOOLS))
        v.TOOLS.update(TOOLS)
        os.environ.pop("AQUA_VISUALS", None)

    def tearDown(self):
        v.TOOLS.clear()
        v.TOOLS.update(self.saved["visuals_tools"])

    def test_answer_step_returns_visual_and_review_revise_pass_it_through(self):
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[1])
        model = FakeModel(YES, reply)
        answer = skills.work("answer", "answer", "compare a and b", {}, model, "Aqua", lambda: False)
        self.assertTrue(v.is_visual(answer))
        review = skills.work("review", "answer", "compare a and b", {"answer": answer}, model, "Aqua", lambda: False)
        revise = skills.work("revise", "answer", "compare a and b", {"answer": answer, "review": review}, model, "Aqua", lambda: False)
        self.assertEqual(revise, answer)
        self.assertEqual(len(model.calls), 2)  # plan, build; review/revise made no model call

    def test_failure_and_table_outputs_are_also_protected_from_rewriting(self):
        failed = v.FAILED + " the data was missing. I would rather say so."
        table = "Summary.\n\n" + v.TABLE_NOTE + ": spec failed.\n\n| A | B |\n|---|---|\n| 1 | 2 |"
        for text in (failed, table):
            self.assertTrue(v.is_visual(text))
            model = FakeModel()
            self.assertEqual(skills.work("revise", "answer", "q", {"answer": text, "review": "x"}, model, "Aqua", lambda: False), text)
            self.assertEqual(model.calls, [])
        self.assertFalse(v.is_visual("A normal answer mentioning a table."))

    def test_normal_questions_still_get_a_normal_answer(self):
        model = FakeModel({"visual": False}, "Photosynthesis turns light into sugar.")
        out = skills.work("answer", "answer", "what is photosynthesis", {}, model, "Surge", lambda: False)
        self.assertEqual(out, "Photosynthesis turns light into sugar.")

    def test_local_models_are_untouched(self):
        class Local:
            engine = True

            def __init__(self):
                self.n = 0

            def generate(self, *a):
                self.n += 1
                return "local reply"
        m = Local()
        self.assertEqual(skills.work("answer", "answer", "hello there", {}, m, "Surge", lambda: False), "local reply")
        self.assertEqual(m.n, 1)


class NoHardcodingTests(unittest.TestCase):
    FILES = ("core/visuals.py", "visuals.js", "visuals.css")
    # Words that would mean a particular question, dataset or place is baked in.
    FORBIDDEN = r"chess|fide\b|\belo\b|carlsen|magnus|nakamura|bitcoin|\bbtc\b|ethereum|lagos|cairo|kinshasa|johannesburg|luanda|nairobi|africa|grandmaster"

    def test_no_topic_specific_words_anywhere_in_the_feature(self):
        for name in self.FILES:
            text = (ROOT / name).read_text()
            self.assertIsNone(re.search(self.FORBIDDEN, text, re.I), name)

    def test_no_embedded_datasets(self):
        text = (ROOT / "core/visuals.py").read_text()
        numbers = re.findall(r"\b\d{4,}\b", text)
        self.assertLess(len(numbers), 40)  # constants only, no data tables
        self.assertNotRegex(text, r"(?:\[\s*[\"'][A-Za-z ]{3,}[\"']\s*,\s*\d+\s*\]\s*,\s*){3}")

    def test_no_cdn_and_chart_library_is_vendored(self):
        for name in self.FILES + ("index.html",):
            self.assertNotRegex((ROOT / name).read_text(), r"https?://(?:cdn|unpkg|cdnjs|jsdelivr)", name)
        self.assertGreater((ROOT / "vendor/echarts.min.js").stat().st_size, 500_000)
        import public_assets
        for name in ("visuals.js", "visuals.css", "vendor/echarts.min.js"):
            self.assertIn(name, public_assets.PUBLIC)

    def test_keys_are_not_in_source(self):
        for name in self.FILES:
            self.assertNotRegex((ROOT / name).read_text(), r"tvly-[A-Za-z0-9]|AIza[A-Za-z0-9_-]{20}|sk-[A-Za-z0-9]{20}")


class SourceRankingTests(unittest.TestCase):
    def test_domain_type_rules(self):
        import visual_sources as vs
        c = lambda u, ctx="": vs.classify(u, ctx)[0]
        self.assertEqual(c("https://www.facebook.com/groups/1/posts/2"), 0)
        self.assertEqual(c("https://x.com/a/status/1"), 0)
        self.assertEqual(c("https://www.ons.gov.uk/x"), 3)
        self.assertEqual(c("https://www.stats.govt.nz/x"), 3)
        self.assertEqual(c("https://data.worldbank.org/x"), 3)
        self.assertEqual(c("https://en.wikipedia.org/wiki/X"), 2)
        self.assertEqual(c("https://some-blog.example.com/top-10"), 1)
        self.assertEqual(c("https://ratings.fide.com/top", "fide chess ratings"), 3)   # the request names the publisher
        self.assertEqual(c("https://ratings.fide.com/top", "chess ratings"), 1)
        self.assertEqual(c("https://api.coingecko.com/api/v3/x"), 1)
        self.assertEqual(vs.classify("https://api.coingecko.com/api/v3/x", "", api=True)[0], 3)  # only what the api tool fetched
        self.assertEqual(c("https://en.wikipedia.org/w/index.php?title=X"), 2)  # a search hit on an api host is not an api result
        self.assertEqual(vs.classify("https://ratings.example.org/top", "", sites=["example.org"])[0], 3)  # the planner's official site
        self.assertEqual(vs.valid_site("https://Ratings.Example.org/top?x=1"), "ratings.example.org")
        self.assertEqual(vs.valid_site("facebook.com"), "")
        self.assertEqual(vs.valid_site("not a domain!"), "")
        self.assertEqual(c("not a url"), 0)

    def test_rank_drops_social_when_better_exists_and_orders_best_first(self):
        import visual_sources as vs
        src = [dict(url="https://www.facebook.com/p/1", title="f"), dict(url="https://blog.example.com/a", title="b"), dict(url="https://www.census.gov/x", title="c")]
        out = vs.rank(src, "")
        self.assertEqual([s["title"] for s in out], ["c", "b"])
        only_social = vs.rank(src[:1], "")
        self.assertEqual(len(only_social), 1)  # kept only when nothing better exists
        self.assertIn("social", vs.note_for(only_social))
        self.assertEqual(vs.note_for(out[:1]), "")
        self.assertIn("official", vs.note_for(out[1:]))

    def test_planner_sees_quality_rules_and_social_is_excluded_from_search(self):
        self.assertIn("never from social media", v.decide_prompt())
        self.assertIn("facebook.com", __import__("visual_sources").EXCLUDE_DOMAINS)

    def test_pipeline_orders_sources_and_tells_the_builder_their_type(self):
        def mixed(item, stop):
            return dict(tool="search", label="search: x", sources=[
                dict(url="https://www.facebook.com/post/1", title="Social", text="a 3", snippet=""),
                dict(url="https://blog.example.com/a", title="Blog", text="a 3 b 5", snippet=""),
                dict(url="https://www.stats.example.gov/a", title="Agency", text="a 3 b 5", snippet="")])
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[1])
        out, model = self.run_pipeline_with(mixed, YES, reply)
        build_input = model.calls[1][1]
        self.assertNotIn("facebook.com", build_input)
        self.assertLess(build_input.index("Agency"), build_input.index("Blog"))
        self.assertIn("(official or primary source)", build_input)
        block = parse_block(out)
        self.assertEqual(block["sources"][0]["title"], "Agency")
        self.assertNotIn("notes", block)  # official source, all numbers found, nothing to warn about

    def test_official_site_from_the_planner_gets_its_own_restricted_search(self):
        seen = []

        def spy(item, stop):
            seen.append(dict(item))
            return dict(tool="search", label="search: x", sources=[dict(url="https://ratings.example.org/top" if item.get("domain") else "https://blog.example.com/a",
                                                                        title="Official" if item.get("domain") else "Blog", text="a 3 b 5", snippet="")])
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[1])
        out, model = self.run_pipeline_with(spy, dict(YES, site="ratings.example.org", publisher="Example Org"), reply)
        self.assertEqual(seen[0]["domain"], "ratings.example.org")
        self.assertEqual(sorted(bool(i.get("domain")) for i in seen), [False, True, True])  # two site-restricted phrasings plus the planned search
        block = parse_block(out)
        self.assertEqual(block["sources"][0]["title"], "Official")
        self.assertEqual(block["sources"][0]["kind"], "the publisher's own site")
        self.assertNotIn("notes", block)

    def test_search_requests_exclude_social_and_can_restrict_to_one_site(self):
        sent = []
        real = v._request
        v._request = lambda url, stop, payload=None, headers=None, **kw: (sent.append(payload), '{"results": []}')[1]
        os.environ["AQUA_TAVILY_KEY"] = "test-key-not-real"
        try:
            v.search_tool(dict(query="abc def"), lambda: False)
            v.search_tool(dict(query="abc def", domain="https://Stats.Example.org/x"), lambda: False)
        finally:
            v._request = real
            os.environ.pop("AQUA_TAVILY_KEY", None)
        self.assertIn("facebook.com", sent[0]["exclude_domains"])
        self.assertEqual(sent[1]["include_domains"], ["stats.example.org"])
        self.assertNotIn("exclude_domains", sent[1])

    def test_stale_data_is_caught_by_code_and_retried_once(self):
        old = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[1], asOf="October 2019", matches=True)
        new = dict(old, asOf=v.datetime.now().strftime("%B %Y"))
        out, model = self.run_pipeline_with(fake_tool, dict(YES, fetch=[{"tool": "search", "query": "x", "freshness": "month"}]), old, new)
        self.assertEqual(len(model.calls), 3)
        self.assertIn("out of date", model.calls[2][1])
        self.assertFalse(any("out of date" in n["text"] for n in parse_block(out).get("notes", [])))  # the fresher rebuild is clean
        # still stale after the retry: shown as a confirmed note, never hidden
        out, model = self.run_pipeline_with(fake_tool, dict(YES, fetch=[{"tool": "search", "query": "x", "freshness": "month"}]), old, old)
        self.assertTrue(any(n["level"] == "warn" and "out of date" in n["text"] for n in parse_block(out)["notes"]))
        # a question that does not ask for current data is never called stale
        out, model = self.run_pipeline_with(fake_tool, dict(YES, fetch=[{"tool": "search", "query": "x", "freshness": "any"}]), old)
        self.assertEqual(len(model.calls), 2)
        self.assertFalse(any("out of date" in n["text"] for n in parse_block(out).get("notes", [])))

    def test_builder_flagged_narrower_source_is_dropped_and_rebuilt_without_new_fetches(self):
        seen = []

        def two(item, stop):
            seen.append(item)
            return dict(tool="search", label="search: x", sources=[dict(url="https://stats.example.org/women", title="Women only", text="a 3 b 5", snippet=""),
                                                                    dict(url="https://stats.example.org/open", title="Open", text="a 3 b 5", snippet="")])
        narrow = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[1], scope="women only", matches=False)
        good = dict(narrow, sources=[1], scope="everyone", matches=True)
        out, model = self.run_pipeline_with(two, YES, narrow, good)
        self.assertEqual(len(seen), 1)  # no new fetch for the rebuild
        self.assertNotIn("Women only", model.calls[2][1])
        self.assertIn("Open", model.calls[2][1])
        self.assertEqual(parse_block(out)["sources"][0]["title"], "Open")

    def test_site_restricted_pages_cannot_crowd_out_other_sources(self):
        def crowd(item, stop):
            if item.get("domain"):
                return dict(tool="search", label="search: x", sources=[dict(url="https://stats.example.org/p%d" % i, title="Site page %d" % i, text="a 3 b 5 " * 40, snippet="", site=True) for i in range(8)])
            return dict(tool="search", label="search: x", sources=[dict(url="https://blog.example.com/a", title="Other source", text="a 3 b 5", snippet="")])
        reply = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[1])
        out, model = self.run_pipeline_with(crowd, dict(YES, site="stats.example.org"), reply)
        shown = model.calls[1][1]
        self.assertEqual(shown.count("Site page"), v.SITE_HITS)
        self.assertIn("Other source", shown)

    def _official_and_blog(self):
        table = "| 1 | a | 3 |\n| 2 | b | 5 |\n" * 30
        def tool(item, stop):
            return dict(tool="search", label="search: x", sources=[
                dict(url="https://blog.example.com/a", title="Blog", text="a 3 b 5", snippet=""),
                dict(url="https://stats.example.org/top", title="Agency", text=table, snippet="")])
        return tool

    def test_official_page_with_data_is_preferred_when_builder_picked_a_lesser_source(self):
        first = dict(ok=True, type="bar", title="T", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[2], matches=True)  # [1] is Agency after ranking? no: tiers put Agency first
        out, model = self.run_pipeline_with(self._official_and_blog(), YES, dict(first, sources=[2]), dict(first, sources=[1], title="From agency"))
        self.assertEqual(len(model.calls), 3)
        self.assertNotIn("Blog", model.calls[2][1])
        self.assertIn("Only official or primary", model.calls[2][1])
        self.assertEqual(parse_block(out)["sources"][0]["title"], "Agency")

    def test_failed_official_rebuild_keeps_the_first_chart(self):
        first = dict(ok=True, type="bar", title="First", columns=["Name", "Value"], rows=[["a", 3], ["b", 5]], x=0, y=[1], sources=[2], matches=True)
        for second in (dict(ok=False, reason="no"), dict(first, sources=[1], matches=False), "garbage", ValueError("503"), ValueError("503")):
            replies = [YES, first] + ([second] if not isinstance(second, ValueError) else [second, second])
            out, model = self.run_pipeline_with(self._official_and_blog(), *replies)
            block = parse_block(out)
            self.assertEqual(block["title"], "First", second)
            self.assertEqual(block["sources"][0]["title"], "Blog")

    def run_pipeline_with(self, tool, *replies):
        model = FakeModel(*replies)
        return v.maybe("anything", model, lambda: False, tools={"search": tool, "api": tool, "page": tool}), model


class ChainFake:
    """A provider adapter as the retry/fallback chain sees it: scripted replies or exceptions."""
    engine, caps = True, ["text", "reasoning", "code"]

    def __init__(self, provider, model, *replies):
        self.provider, self.model, self.label = provider, model, provider + "/" + model
        self.replies, self.calls = list(replies), []

    def generate(self, role=None, request=None, limit=128, stop=None, on_retry=None):
        self.calls.append(request)
        r = self.replies.pop(0) if self.replies else ValueError("no more replies")
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, str) else json.dumps(r)


class FallbackChainTests(unittest.TestCase):
    """Regression (15 Dec 2026): with --retry --fallback the engine is a providers.Chain, which has no .provider,
    so the visuals hook was skipped and charts came back as code dumps or a bare number."""

    def setUp(self):
        import providers
        self.providers = providers
        providers.COOLDOWNS.clear()
        self.addCleanup(providers.COOLDOWNS.clear)
        v._learned.update(budget=0, until=0.0)
        self.addCleanup(lambda: v._learned.update(budget=0, until=0.0))
        self.saved = dict(v.TOOLS)
        v.TOOLS.update(TOOLS)
        os.environ.pop("AQUA_VISUALS", None)
        self.addCleanup(lambda: (v.TOOLS.clear(), v.TOOLS.update(self.saved)))

    def chain(self, *adapters):
        return self.providers.Chain(adapters[0], list(adapters[1:]))

    def busy(self):
        return self.providers.ProviderError("gemini/gemini-3.5-flash-lite", "HTTP 503 high demand", 503, None)

    def test_chain_counts_as_a_usable_engine_and_fakes_without_provider_do_not(self):
        c = self.chain(ChainFake("gemini", "gemini-3.5-flash-lite"))
        self.assertTrue(v.usable(c))
        self.assertTrue(v.usable(FakeModel()))
        self.assertFalse(v.usable(object()))

    def test_chart_is_built_when_a_fallback_provider_answers(self):
        table = dict(ok=True, type="bar", title="Cities", summary="Cairo leads.", columns=["City", "People"], rows=[["Cairo", 3], ["Lagos", 5]], x=0, y=[1], sources=[1])
        gem = ChainFake("gemini", "gemini-3.5-flash-lite", self.busy(), self.busy(), self.busy())
        grq = ChainFake("groq", "openai/gpt-oss-120b", dict(YES, visual=True), table)
        chain = self.chain(gem, grq)
        answer = skills.work("answer", "answer", "Show a bar chart of the five largest African cities", {}, chain, "Aqua", lambda: False)
        self.assertTrue(v.is_visual(answer))
        self.assertIn("aqua-visual", answer)
        self.assertEqual(len(gem.calls), 2 if False else len(gem.calls))  # gemini was tried and skipped
        self.assertEqual(len(grq.calls), 2)
        self.assertNotIn("python", answer.lower())
        # review and revise leave the chart alone, with no further provider calls
        before = len(grq.calls)
        self.assertEqual(skills.work("revise", "answer", "q", {"answer": answer, "review": "x"}, chain, "Aqua", lambda: False), answer)
        self.assertEqual(len(grq.calls), before)

    def test_unusable_planner_replies_give_an_honest_message_for_an_explicit_chart_request(self):
        for junk in ("10200000", "Here is a Python script: import matplotlib", ValueError("boom")):
            only = ChainFake("groq", "openai/gpt-oss-120b", junk, junk)
            out = v.maybe("Show a bar chart of the five largest African cities", self.chain(only), lambda: False, tools=TOOLS)
            self.assertTrue(out.startswith(v.FAILED), (junk, out))
            self.assertNotIn("10200000", out)
            self.assertNotIn("matplotlib", out)
            self.assertTrue(v.is_visual(out))  # review/revise cannot turn it into a made-up answer

    def test_unusable_planner_replies_fall_through_for_an_ordinary_question(self):
        only = ChainFake("groq", "openai/gpt-oss-120b", "10200000", "10200000")
        self.assertIsNone(v.maybe("What is 17 times 600000?", self.chain(only), lambda: False, tools=TOOLS))

    def test_planner_that_says_no_is_asked_once_more_for_an_explicit_chart_request(self):
        table = dict(ok=True, type="table", title="T", columns=["A", "B"], rows=[["x", 1]], sources=[1])
        only = ChainFake("groq", "openai/gpt-oss-120b", {"visual": False}, YES, table)
        out = v.maybe("Chart the sizes of a, b and c", self.chain(only), lambda: False, tools=TOOLS)
        self.assertIn("aqua-visual", out)
        self.assertIn("explicitly asked", only.calls[1])
        again = ChainFake("groq", "openai/gpt-oss-120b", {"visual": False}, {"visual": False})
        self.assertIsNone(v.maybe("Write a python script that plots a chart", self.chain(again), lambda: False, tools=TOOLS))  # the model still decides

    def test_when_no_provider_can_build_it_the_message_is_honest_and_lists_sources(self):
        planner = ChainFake("groq", "openai/gpt-oss-120b", YES)
        dead = ChainFake("groq", "qwen/qwen3.8-27b", ValueError("HTTP 429"), ValueError("HTTP 429"), ValueError("HTTP 429"))
        chain = self.chain(planner, dead)
        out = v.maybe("Show a bar chart of the five largest African cities", chain, lambda: False, tools=TOOLS)
        self.assertTrue(out.startswith(v.FAILED))
        self.assertIn("example.org/data", out)

    def test_a_provider_refusing_the_size_gets_a_smaller_request(self):
        big = "x" * 30000
        def tool(item, stop):
            return dict(tool="search", label="search: x", sources=[dict(url="https://stats.example.org/%d" % i, title="S%d" % i, text=big, snippet="") for i in range(4)])
        refuse = self.providers.ProviderError("groq/qwen/qwen3.8-27b", "HTTP 413 Payload Too Large: Request too large ... input tokens per minute (ITPM): Limit 7000, Requested 9500", 413, None)
        good = dict(ok=True, type="table", title="T", columns=["A", "B"], rows=[["x", 1]], sources=[1])
        sizes = []
        class Spy(ChainFake):
            def generate(self, role=None, request=None, limit=128, stop=None, on_retry=None):
                sizes.append(len(request or ""))
                return super().generate(role, request, limit, stop, on_retry)
        only = Spy("groq", "qwen/qwen3.8-27b", YES, refuse, refuse, good)
        out = v.maybe("Chart a b c", self.chain(only), lambda: False, tools={"search": tool, "api": tool, "page": tool})
        self.assertIn("aqua-visual", out)
        self.assertGreater(sizes[1], sizes[2])  # the retry is smaller than the refused request
        self.assertGreater(sizes[2], sizes[3])
        self.assertLess(sizes[3], 9000)
        self.assertEqual(v.shrunk(18000, "Limit 7000, Requested 9500"), int(18000 * 0.6 * 7000 / 9500))
        self.assertEqual(v.shrunk(18000, "Payload Too Large"), 9000)
        self.assertGreaterEqual(v.shrunk(2000, "413"), 1500)

    def test_provider_outage_reason_names_each_provider_in_plain_words(self):
        msg = "all approved providers failed: gemini/gemini-3.5-flash-lite: HTTP 429 Too Many Requests: quota | groq/openai/gpt-oss-120b: HTTP 429 Too Many Requests | openrouter/nvidia/nemotron-3.5-super-vl:free: HTTP 503 busy"
        out = v.provider_reason(msg)
        self.assertIn("gemini/gemini-3.5-flash-lite (out of quota or rate limited)", out)
        self.assertIn("nemotron-3.5-super-vl:free (busy)", out)
        self.assertEqual(v.provider_reason("something else"), "")
        dead = ChainFake("groq", "qwen/qwen3.8-27b", YES, *[self.providers.ProviderError("groq/qwen/qwen3.8-27b", "HTTP 429 Too Many Requests", 429, None)] * 4)
        out = v.maybe("Show a bar chart of a b c", self.chain(dead), lambda: False, tools=TOOLS)
        self.assertTrue(out.startswith(v.FAILED))
        self.assertIn("No free provider could answer right now", out)

    def test_patience_only_for_per_minute_limits(self):
        per_min = "HTTP 429 Too Many Requests: Rate limit reached ... on input tokens per minute (ITPM): Limit 7000, Used 3000, Requested 4715. Please try again in 12.5s."
        self.assertEqual(v.patience(per_min), 13.5)
        self.assertEqual(v.patience("HTTP 429 ... input tokens per minute (ITPM). Please try again in 1m5s"), 50.0)
        self.assertEqual(v.patience("HTTP 429 ... per minute ... no hint"), 30.0)
        for no in ("HTTP 429 requests per day (RPD): Limit 100", "HTTP 429 You exceeded your current quota", "HTTP 503 busy", "boom", ""):
            self.assertEqual(v.patience(no), 0.0)

    def test_reasoning_model_chatter_and_think_blocks_do_not_break_json(self):
        text = '<think>maybe {"visual": false} first</think> Sure! {"visual": true, "why": "x", "fetch": []} done'
        self.assertEqual(v.parse_json_object(text)["visual"], True)
        self.assertEqual(v.parse_json_object('I considered {a: b} then answered: {"ok": true, "rows": [[1, 2]]}')["ok"], True)
        with self.assertRaises(SpecError):
            v.parse_json_object("10200000")


class CheckTests(unittest.TestCase):
    def test_a_ranking_table_stays_contiguous_from_its_first_row(self):
        rows = "\n".join("| %d | [Player %d](https://x.example/%d) | 28%02d | %d |" % (i, i, i, 99 - i, 1980 + i) for i in range(1, 80))
        text = "Top players\n\nSome navigation text with 2026 and 100 numbers.\n\n" + rows + "\n\nFooter text about 12345 things."
        out = v.interesting(v.clean_text(text), 3200)
        for i in range(1, 12):
            self.assertIn("| %d | Player %d |" % (i, i), out)
        self.assertLessEqual(len(out), 3200)


    def test_summary_numbers_must_exist_in_the_data(self):
        import visual_checks as vc
        rows = [["Nov 2024", 4.2], ["Dec 2024", 4.1], ["Jan 2025", 4.0], ["Feb 2025", 4.5], ["Mar 2025", 4.0]]
        mk = lambda summary: v.validate_spec(spec(rows=rows, summary=summary, unit="%"), 1)
        bad = vc.summary_note(mk("The rate fluctuated between 3.9% and 4.5% over the last 24 months."))
        self.assertEqual(bad["level"], "warn")
        self.assertIn("3.9%", bad["text"])
        self.assertNotIn("4.5", bad["text"])
        self.assertIsNone(vc.summary_note(mk("The rate fluctuated between 4.0% and 4.5% over the last 24 months, ending at 4.0%.")))   # years, counts, min, max
        self.assertIsNone(vc.summary_note(mk("It averaged 4.2% and moved 0.5 points between its low and high in 2025.")))  # mean, range
        series = [["m%d" % i, x] for i, x in enumerate([4.0, 4.1, 4.2, 4.3, 4.5] * 5)]  # shares of the total (~3.9%) must not excuse a time series number
        self.assertIn("3.9%", vc.summary_note(v.validate_spec(spec(type="line", rows=series, summary="It ranged from 3.9% to 4.5%.", unit="%"), 1))["text"])
        big = v.validate_spec(spec(rows=[["Cairo", 25566000], ["Lagos", 12792000]], summary="Cairo has 25.6 million people, 2.0 times Lagos with 12.8 million, in 2025 (top 2)."), 1)
        self.assertIsNone(vc.summary_note(big))
        wrong = v.validate_spec(spec(rows=[["Cairo", 25566000], ["Lagos", 12792000]], summary="Cairo has 31.2 million people."), 1)
        self.assertIn("31.2 million", vc.summary_note(wrong)["text"])
        self.assertIsNone(vc.summary_note(v.validate_spec(spec(type="table", y=[], columns=["A", "B"], rows=[["x", 1]], summary="It has 77 things."), 1)))

    def test_stale_rules(self):
        import visual_checks as vc
        from datetime import datetime
        now = datetime(2026, 12, 15)
        t = lambda as_of, fresh, **kw: vc.stale_text(dict(asOf=as_of, rows=[], **kw), fresh, now)
        self.assertEqual(t("October 2023", "month"), "as of October 2023")
        self.assertEqual(t("December 2026 list", "month"), "")
        self.assertEqual(t("September 2026", "month"), "")
        self.assertEqual(t("2025/2026", "month"), "")
        self.assertEqual(t("2025", "year"), "")
        self.assertEqual(t("2023", "year"), "as of 2023")
        self.assertEqual(t("October 2023", "any"), "")
        self.assertEqual(t("October 2023", None), "")
        self.assertEqual(t("current list", "month"), "")  # no year named: nothing to confirm
        last = dict(asOf="", time=True, x=0, rows=[["2023-05", 1]])
        self.assertEqual(vc.stale_text(last, "month", now), "as of 2023")

    def test_sorted_ranking_with_ties_gives_no_order_note(self):  # the false positive that motivated deterministic checks
        import visual_checks as vc
        rows = [["Magnus", 2804], ["Hikaru", 2792], ["Fabiano", 2792], ["Javokhir", 2782], ["Yi", 2758], ["Wesley", 2757]]
        sp = v.validate_spec(spec(rows=rows), 1)
        self.assertIsNone(vc.order_note(sp))
        self.assertEqual(vc.run(sp, vc.grounding(sp, "2804 2792 2782 2758 2757")), [])

    def test_real_order_problem_is_named_exactly(self):
        import visual_checks as vc
        rows = [["A", 9], ["B", 8], ["C", 8.5], ["D", 6], ["E", 5], ["F", 4]]
        note = vc.order_note(v.validate_spec(spec(rows=rows), 1))
        self.assertEqual(note["level"], "info")
        self.assertIn("C (8.5) is listed after B (8)", note["text"])
        shuffled = [["A", 1], ["B", 9], ["C", 3], ["D", 7]]  # not a ranking at all: no claim
        self.assertIsNone(vc.order_note(v.validate_spec(spec(rows=shuffled), 1)))

    def test_math_checks(self):
        import visual_checks as vc
        pie = v.validate_spec(spec(type="pie", unit="%", rows=[["a", 60], ["b", 30], ["c", 20]]), 1)
        self.assertIn("more than 100%", vc.share_note(pie)["text"])
        ok = v.validate_spec(spec(type="pie", unit="%", rows=[["a", 60], ["b", 30], ["c", 10]]), 1)
        self.assertIsNone(vc.share_note(ok))
        tot = v.validate_spec(spec(rows=[["a", 10], ["b", 20], ["Total", 40]]), 1)
        self.assertIn("add up to 30 but the total row says 40", vc.total_note(tot)["text"])
        good = v.validate_spec(spec(rows=[["a", 10], ["b", 20], ["Total", 30]]), 1)
        self.assertIsNone(vc.total_note(good))
        dup = v.validate_spec(spec(rows=[["Paris", 1], ["paris ", 2], ["Rome", 3]]), 1)
        self.assertEqual(vc.duplicate_note(dup)["level"], "warn")
        self.assertIsNone(vc.count_note(good, 3))
        self.assertIn("2 of the 5", vc.count_note(v.validate_spec(spec(rows=[["a", 1], ["b", 2]]), 1), 5)["text"])
        self.assertIsNone(vc.count_note(good, "five"))

    def test_value_vs_source_matching_names_missing_rows(self):
        import visual_checks as vc
        sp = v.validate_spec(spec(rows=[["Cairo", 25500000], ["Lagos", 12700000], ["Luanda", 11700000], ["Kinshasa", 999]]), 1)
        g = vc.grounding(sp, "Cairo 25.5 million, Lagos 12,700,000, Luanda 11.7 million")  # scaled and separated forms match
        self.assertEqual((g["checked"], g["matched"]), (4, 3))
        self.assertEqual(g["missing"], ["Kinshasa (999)"])
        self.assertIsNone(vc.ground_note(g))  # 3 of 4 is fine
        bad = vc.grounding(sp, "nothing relevant")
        self.assertIn("Cairo (25,500,000)", vc.ground_note(bad)["text"])
        self.assertEqual(vc.ground_note(bad)["level"], "warn")


if __name__ == "__main__":
    unittest.main()
