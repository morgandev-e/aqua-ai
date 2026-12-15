"""Static + HTTP checks for the network view switcher (Classic · Flow · Strings). The browser behaviour is covered by
tests/network_views_test.py; this part runs inside the operation suite."""
from pathlib import Path
import json, re, shutil, subprocess, sys, tempfile, threading, unittest, urllib.request
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))
import public_assets

class NetworkViewsStatic(unittest.TestCase):
    def test_scripts_load_in_order(self):
        html = (ROOT / "index.html").read_text()
        i, j, k = (html.index('src="%s"' % n) for n in ("aqua-logo.js", "network-flow.js", "network-views.js"))
        self.assertTrue(i < j < k)
        self.assertLess(k, html.index('src="lab.js"'))

    def test_files_are_public(self):
        for n in ("aqua-logo.js", "network-views.js", "network-flow.js"):
            self.assertIn(n, public_assets.PUBLIC)
            self.assertTrue((ROOT / n).is_file())

    def test_toggle_labels_default_and_memory(self):
        src = (ROOT / "network-views.js").read_text()
        self.assertIn("[['classic','Classic'],['flow','Flow'],['strings','Strings']]", src)
        self.assertIn("'aqua.network.view'", src)
        self.assertRegex(src, r"function stored\(\)\{[^}]*'classic'")
        self.assertNotIn("direction-c", src.lower())

    def test_calm_no_glow(self):
        for n in ("network-flow.js", "network-views.js", "aqua-logo.js"):
            src = (ROOT / n).read_text()
            self.assertNotIn("'lighter'", src, n)
            self.assertNotIn("shadowBlur", src, n)
        flow = (ROOT / "network-flow.js").read_text()
        self.assertIn("const par=0", flow)          # no parallax drift between logo, strings and nodes
        self.assertIn("AquaLogo.draw(ctx,X(geo.core.x,0),Y(geo.core.y,0)", flow)  # vector logo pinned to Aqua Core
        self.assertIn("visibility:hidden", (ROOT / "lab.css").read_text().split("Network v3")[1])

    def test_logo_is_vector(self):
        src = (ROOT / "aqua-logo.js").read_text()
        self.assertIn("Path2D", src)
        self.assertNotRegex(src, r"\.png|\.jpg|drawImage")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_syntax(self):
        for n in ("aqua-logo.js", "network-flow.js", "network-views.js", "map.js"):
            subprocess.run(["node", "--check", str(ROOT / n)], check=True, capture_output=True)

    def test_served_by_core(self):
        from serve import server
        with tempfile.TemporaryDirectory() as f:
            http = server(Path(f) / "t.db", 0)
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                for n in ("aqua-logo.js", "network-views.js"):
                    with urllib.request.urlopen("http://%s/%s" % (http.host, n), timeout=10) as r:
                        self.assertEqual(r.status, 200)
                        self.assertIn(b"Aqua", r.read())
            finally:
                http.shutdown()

if __name__ == "__main__":
    unittest.main()
