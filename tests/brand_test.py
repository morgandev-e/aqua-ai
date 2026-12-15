"""Brand self-knowledge: hex colors in the handoff match aqua.svg, brand questions reach the model role,
the reference assets exist and are served, and the stdlib color check works.
Run with PYTHONPATH=core:tests python -m unittest brand_test. No network or model calls.
"""
import json
import re
import unittest
from pathlib import Path

import brand
import handoff
import public_assets
import router
import skills

ROOT = Path(__file__).resolve().parents[1]


class Capture:
    engine = True

    def __init__(self):
        self.roles = []
        self.limits = []

    def generate(self, role, request, limit, stop):
        self.roles.append(role)
        self.limits.append(limit)
        return "ok"


class BrandTests(unittest.TestCase):
    def setUp(self):
        handoff.load()

    def test_palette_parsed_from_svg(self):
        pal = brand.palette()
        self.assertEqual(set(pal), {"left-ribbon", "right-ribbon", "wave", "core"})
        self.assertEqual(pal["left-ribbon"][0], "#a2edf9")
        self.assertEqual(pal["right-ribbon"][0], "#006780")
        self.assertEqual(pal["core"], ["#00f0f3", "#00d6e3"])

    def test_every_svg_color_is_in_handoff_and_spec(self):
        section = handoff.brand_section().lower()
        self.assertTrue(section)
        spec = brand.spec().lower()
        for stops in brand.palette().values():
            for color in stops:
                self.assertIn(color.lower(), section, color)
                self.assertIn(color.lower(), spec, color)
        for word in ("wordmark", "lowercase", "wave", "core dot", "left leg", "right leg", "dark background",
                     "recolor", "clear space"):
            self.assertIn(word, section.replace("backgrounds", "background"), word)

    def test_handoff_has_no_stray_hex_colors(self):
        known = {c.lower() for s in brand.palette().values() for c in s} | {brand.BACKGROUND, brand.WORDMARK}
        found = set(re.findall(r"#[0-9a-fA-F]{6}\b", handoff.brand_section().lower()))
        self.assertLessEqual(found, known)

    def test_logo_question_gets_brand_section_not_plan(self):
        for q in ("describe your logo", "What does the Aqua brand look like?", "what are your colors", "wordmark font?"):
            m = Capture()
            skills.work("answer", "answer", q, {}, m, "Aqua", lambda: False)
            self.assertIn("Brand and logo", m.roles[0], q)
            self.assertIn("#a2edf9", m.roles[0])
            self.assertIn("logo or brand", m.roles[0])
            self.assertNotIn("Next, in order", m.roles[0])
            self.assertGreaterEqual(m.limits[0], 400)

    def test_plan_question_still_gets_plan_instruction(self):
        m = Capture()
        skills.work("answer", "answer", "what's my plan and what's next?", {}, m, "Aqua", lambda: False)
        self.assertIn("Next, in order", m.roles[0])
        self.assertIn("at most 90 words", m.roles[0])

    def test_unrelated_question_unchanged(self):
        self.assertEqual(handoff.context("Explain compound interest simply"), "")
        self.assertFalse(handoff.is_brand("what is the capital of France"))

    def test_logo_questions_route_to_model_not_architecture_guide(self):
        for q in ("describe your logo", "What does the Aqua logo look like?", "tell me your brand colors"):
            self.assertEqual(router.classify(q)[0], "answer", q)
        for q in ("describe your architecture", "who are you", "what can you do"):
            self.assertEqual(router.classify(q)[0], "manifest", q)

    def test_assets_exist_and_are_public(self):
        for name in ("assets/brand/aqua-logo-official.png", "assets/brand/aqua.svg", "assets/brand/aqua-lockup-512.png",
                     "assets/brand/favicon-32.png", "assets/brand/apple-touch-icon.png", "aqua.svg"):
            self.assertTrue((ROOT / name).is_file(), name)
        for name in ("aqua.svg", "assets/brand/aqua-lockup-512.png", "assets/brand/favicon-32.png",
                     "assets/brand/apple-touch-icon.png"):
            self.assertIn(name, public_assets.PUBLIC)
        self.assertEqual((ROOT / "assets/brand/aqua.svg").read_bytes(), (ROOT / "aqua.svg").read_bytes())
        self.assertTrue(brand.reference_path().endswith("aqua-logo-official.png"))
        html = (ROOT / "index.html").read_text()
        self.assertIn('href="aqua.svg" type="image/svg+xml"', html)
        self.assertIn("assets/brand/favicon-32.png", html)

    def test_identity_self_map_has_brand(self):
        ident = json.loads((ROOT / "knowledge/identity.json").read_text())
        self.assertIn("#010819", ident["brand"]["summary"])
        self.assertEqual(ident["brand"]["reference"], "assets/brand/aqua-logo-official.png")

    def test_compare_image_recognizes_official_logo(self):
        r = brand.compare_image(brand.reference_path())
        self.assertTrue(r["background_is_navy"])
        self.assertEqual(r["matched_parts"], ["core", "left-ribbon", "right-ribbon", "wave"])
        self.assertEqual(r["verdict"], "palette matches the Aqua logo")

    def test_compare_image_rejects_unrelated_png(self):
        import struct
        import tempfile
        import zlib
        w = h = 8
        raw = b"".join(b"\x00" + b"\xff\x80\x00" * w for _ in range(h))
        def chunk(k, d):
            return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d) & 0xFFFFFFFF)
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
            chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "orange.png"
            p.write_bytes(png)
            r = brand.compare_image(p, step=1)
        self.assertFalse(r["background_is_navy"])
        self.assertEqual(r["verdict"], "palette does not clearly match")


if __name__ == "__main__":
    unittest.main()
