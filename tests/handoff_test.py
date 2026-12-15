"""AQUA_HANDOFF.md is loaded at startup and reaches the model only for plan/status questions.
Run with PYTHONPATH=core:tests python -m unittest handoff_test. No network or model calls.
"""
import re
import tempfile
import unittest
from pathlib import Path

import handoff
import skills


class Capture:
    engine = True

    def __init__(self):
        self.roles = []
        self.limits = []

    def generate(self, role, request, limit, stop):
        self.roles.append(role)
        self.limits.append(limit)
        return "ok"


class HandoffTests(unittest.TestCase):
    def setUp(self):
        handoff.load()

    def test_file_loaded_at_import(self):
        self.assertTrue(handoff.PATH.is_file())
        self.assertGreaterEqual(len(handoff.SECTIONS), 6)
        self.assertIn("Next, in order", handoff.BRIEF)
        titles = [t.lower() for t, _ in handoff.SECTIONS]
        for needed in ("quick brief", "morgan's vision", "what's built", "work order (what's next)",
                       "research catalog", "morgan's preferences", "firebase and keys"):
            self.assertIn(needed, titles)

    def test_plan_question_gets_brief_in_role(self):
        m = Capture()
        skills.work("answer", "answer", "what's my plan and what's next?", {}, m, "Aqua", lambda: False)
        self.assertIn("AQUA_HANDOFF.md", m.roles[0])
        self.assertIn("Next, in order", m.roles[0])
        self.assertTrue(m.roles[0].startswith("You are Aqua"))
        self.assertGreaterEqual(m.limits[0], 400)

    def test_unrelated_question_unchanged(self):
        m = Capture()
        skills.work("answer", "answer", "Explain compound interest simply", {}, m, "Surge", lambda: False)
        self.assertNotIn("AQUA_HANDOFF", m.roles[0])
        self.assertEqual(m.limits[0], 512)  # Surge answer cap (fixes phase)
        self.assertEqual(handoff.context("2+2"), "")

    def test_no_secret_values_in_handoff(self):
        text = handoff.PATH.read_text()
        for pattern in (r"AIza[0-9A-Za-z_-]{20,}", r"gsk_[0-9A-Za-z]{20,}", r"sk-or-[0-9A-Za-z-]{20,}",
                        r"tvly-[0-9A-Za-z-]{10,}", r"BEGIN [A-Z ]*PRIVATE KEY", r'"private_key"'):
            self.assertIsNone(re.search(pattern, text), pattern)

    def test_missing_file_is_harmless(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(handoff.load(Path(d) / "nope.md"), 0)
            self.assertEqual(handoff.context("what's my plan?"), "")
        self.assertGreater(handoff.load(), 0)


if __name__ == "__main__":
    unittest.main()
