"""Browser test for the network view switcher (Classic · Flow · Strings) in network-views.js.
Run: python tests/network_views_test.py   (CHROMIUM=/path/to/chrome to override the browser)."""
from pathlib import Path
import os, shutil, sys, tempfile, threading
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from serve import server
from playwright.sync_api import sync_playwright

CHROME = os.environ.get("CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")
START = """async ([tok, req]) => (await fetch('/core', {method:'POST', headers:{'Authorization':'Bearer '+tok,'Content-Type':'application/json'},
  body: JSON.stringify({op:'start', request:req, mode:'Deep'})})).status"""
passed = []

def check(name, cond, detail=""):
    assert cond, name + " " + str(detail)
    passed.append(name)

def vs(p):
    return p.evaluate("window.aquaNetwork.flow.views.stats()")

def wait_for(p, cond, ms=8000):
    for _ in range(ms // 100):
        s = vs(p)
        if cond(s):
            return s
        p.wait_for_timeout(100)
    raise AssertionError("condition not met: " + str(vs(p)))

def pick(p, view):
    p.click(".net-views-seg button[data-view=%s]" % view)
    p.wait_for_timeout(250)

with tempfile.TemporaryDirectory() as f, sync_playwright() as pw:
    http = server(Path(f) / "test.db", 0)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    base = "http://" + http.host
    errors = []
    p = browser.new_page(viewport=dict(width=1440, height=900))
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else (errors.append("external"), r.abort()))
    p.goto(base + "/#lab/network")
    p.wait_for_selector(".net-views")
    # 1. Toggle is present, clearly labelled, and Classic is the default.
    labels = p.locator(".net-views-seg button").all_inner_texts()
    check("toggle labels", [t.strip() for t in labels] == ["Classic", "Flow", "Strings"], labels)
    check("separator dots", p.locator(".net-views-seg .net-views-dot").count() == 2)
    check("default classic", p.get_attribute(".network", "data-net-view") == "classic" and
          p.get_attribute(".net-views-seg button[data-view=classic]", "aria-pressed") == "true")
    check("classic not paused", p.evaluate("window.aquaNetwork.flow.paused") is False)
    check("classic canvas visible", p.locator(".views-canvas").is_hidden() and p.locator(".flow-canvas.static").is_visible())
    # 2. The logo is a vector in the classic canvas, pinned to Aqua Core: no logo image is visible.
    check("hub img hidden", p.evaluate("getComputedStyle(document.querySelector('#lab .network .hub img')).visibility") == "hidden")
    check("no visible logo images", p.evaluate("""[...document.querySelectorAll('#lab .network img')].filter(i=>getComputedStyle(i).visibility!=='hidden'&&i.offsetWidth>0&&/logo|brand|aqua/i.test(i.src)).length""") == 0)
    aqua_px = p.evaluate("""(()=>{const c=document.querySelector('.flow-canvas:not(.static):not(.glow)')||document.querySelector('.flow-canvas');
      const hub=document.querySelector('#lab .network .hub').getBoundingClientRect(),r=c.getBoundingClientRect(),k=c.width/r.width;
      const x=(hub.left+hub.width/2-r.left)*k,y=(hub.top+hub.height/2-r.top)*k,w=hub.width*k;
      const d=c.getContext('2d').getImageData(x-w/2,y-w/2,w,w).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i+2]>150&&d[i+1]>120&&d[i]<140&&d[i+3]>200)n++;return n})()""")
    check("logo drawn at core", aqua_px > 150, aqua_px)
    # 3. No glow: no additive compositing / shadows in the network renderers.
    src = (Path(__file__).resolve().parents[1] / "network-flow.js").read_text() + (Path(__file__).resolve().parents[1] / "network-views.js").read_text()
    check("no additive glow", "'lighter'" not in src and "shadowBlur" not in src)
    # 4. Switching views: aria-pressed, data attribute, classic pauses, the views canvas draws.
    for v in ["flow", "strings"]:
        pick(p, v)
        check(v + " pressed", p.get_attribute(".net-views-seg button[data-view=%s]" % v, "aria-pressed") == "true" and
              p.get_attribute(".net-views-seg button[data-view=classic]", "aria-pressed") == "false")
        check(v + " data attr", p.get_attribute(".network", "data-net-view") == v)
        check(v + " classic paused", p.evaluate("window.aquaNetwork.flow.paused") is True)
        check(v + " canvas", p.locator(".views-canvas").is_visible() and p.locator(".map-world").evaluate("e=>getComputedStyle(e).visibility") == "hidden")
        s = wait_for(p, lambda s: s["view"] == v and s["frames"] > 10 and s["drawn"] > 20)
        check(v + " draws real registry", s["demo"] is False and s["nodes"] >= 12, s)
    # 5. The choice is remembered across a reload.
    p.reload(); p.wait_for_selector(".net-views"); p.wait_for_timeout(300)
    check("remembered", p.get_attribute(".network", "data-net-view") == "strings" and p.evaluate("localStorage.getItem('aqua.network.view')") == "strings")
    # 6. Fractal zoom: wheel zoom, click drill and fit change the camera in each alt view.
    for v in ["flow", "strings"]:
        pick(p, v)
        s0 = wait_for(p, lambda s: s["view"] == v and s["frames"] > 5)
        box = p.locator(".views-canvas").bounding_box()
        p.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        for _ in range(6):
            p.mouse.wheel(0, -240); p.wait_for_timeout(40)
        s1 = wait_for(p, lambda s: s["camera"]["s"] > s0["fit"] * 2.5)
        check(v + " wheel zoom", s1["zoom"] > 2.5, s1)
        p.keyboard.press("Home"); p.locator(".views-canvas").focus(); p.keyboard.press("Home")
        s2 = wait_for(p, lambda s: abs(s["camera"]["s"] / s["fit"] - 1) < .02)
        check(v + " fit", True)
        ok = p.evaluate("window.aquaNetwork.flow.views.flyTo(window.aquaNetwork.flow.office().children('core')[0].id)")
        s3 = wait_for(p, lambda s: s["camera"]["s"] > s2["fit"] * 2)
        check(v + " drill into department", ok is not False, s3)
        p.click(".net-views-zoom button[aria-label='Fit view']")
        wait_for(p, lambda s: abs(s["camera"]["s"] / s["fit"] - 1) < .02)
    # 7. Real run events (same activity journal as Classic) move particles in the alt views.
    p.goto(base + "/")
    p.fill("#prompt", "/local calculate: (3+2)*4")
    p.click("#send")
    p.fill(".run-page input", http.token)
    p.click("text=Unlock")
    p.click("text=Run locally")
    p.wait_for_selector(".run-steps")
    p.evaluate("location.hash='#lab/network'")
    p.wait_for_selector(".net-views")
    for v in ["strings", "flow"]:
        pick(p, v)
        p.wait_for_timeout(600)
        assert p.evaluate(START, [http.token, "debug python: if True"]) == 200
        s = wait_for(p, lambda s: s["particles"] > 0, 10000)
        check(v + " live particles", s["demo"] is False, s)
        check(v + " shared feed", p.evaluate("window.aquaNetwork.flow.stats().realSamples") > 0)
    # 8. Demo: labelled, off by default, 240 departments, Strings merges per room when zoomed out.
    check("demo off by default", p.evaluate("window.aquaNetwork.flow.stats().demo") is False)
    p.click("button[aria-label='Demo load']")
    pick(p, "strings")
    s = wait_for(p, lambda s: s["demo"] is True and s["nodes"] > 240 and s["frames"] > 5)
    check("demo badge visible", p.locator(".flow-demo-badge").is_visible())
    check("demo caption", "DEMO" in p.inner_text(".net-views-caption"))
    check("demo strings merged", s["merged"] > 50 and s["drawn"] < s["nodes"], s)
    s = wait_for(p, lambda s: s["particles"] > 20)
    check("demo particles", True)
    pick(p, "flow")
    s = wait_for(p, lambda s: s["view"] == "flow" and s["demo"] is True and s["merged"] > 0)
    check("demo flow merged", s["drawn"] < s["nodes"], s)
    p.click("button[aria-label='Demo load']")
    s = wait_for(p, lambda s: s["demo"] is False and s["nodes"] < 240)
    check("demo off restores live", True)
    # 9. Back to Classic: it resumes and the alt canvas hides.
    pick(p, "classic")
    check("classic resumes", p.evaluate("window.aquaNetwork.flow.paused") is False and p.locator(".views-canvas").is_hidden())
    check("no page errors", not errors, errors)
    browser.close()
    http.shutdown()
print("network views browser test OK:", len(passed), "checks")
