"""Browser test for the live Network view (network-flow.js).
Run: python tests/network_browser.py   (CHROMIUM=/path/to/chrome to override the browser)."""
from pathlib import Path
import os, shutil, sys, tempfile, threading
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from serve import server
from playwright.sync_api import sync_playwright

CHROME = os.environ.get("CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")
START = """async ([tok, req]) => (await fetch('/core', {method:'POST', headers:{'Authorization':'Bearer '+tok,'Content-Type':'application/json'},
  body: JSON.stringify({op:'start', request:req, mode:'Deep'})})).status"""

def stats(p):
    return p.evaluate("window.aquaNetwork.flow.stats()")

def wait_for(p, cond, ms=8000):
    for _ in range(ms // 100):
        s = stats(p)
        if cond(s):
            return s
        p.wait_for_timeout(100)
    raise AssertionError("condition not met: " + str(stats(p)))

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
    p.wait_for_selector(".flow-canvas.static")
    # 1. Live mode, no events (locked session): structure renders, nothing moves.
    p.wait_for_timeout(3000)
    s = stats(p)
    assert s["demo"] is False and s["particles"] == 0 and s["residents"] == 0 and s["litThreads"] == 0 and s["realSamples"] == 0, s
    assert p.locator(".flow-demo-badge").is_hidden()
    lit = p.evaluate("""(()=>{const c=document.querySelector('.flow-canvas.static');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      let n=0;for(let i=0;i<d.length;i+=16)if(d[i]+d[i+1]+d[i+2]>90)n++;return n})()""")
    assert lit > 500, lit
    # 2. Unlock with a real local run, then go back to the network view.
    p.goto(base + "/")
    p.fill("#prompt", "/local calculate: (3+2)*4")
    p.click("#send")
    p.fill(".run-page input", http.token)
    p.click("text=Unlock")
    p.click("text=Run locally")
    p.wait_for_selector(".run-steps")
    p.evaluate("location.hash='#lab/network'")
    s = wait_for(p, lambda s: s["realSamples"] > 0 and s["feed"] == "live")
    # 3. A real run spawns particles and console lines from its events.
    assert p.evaluate(START, [http.token, "debug python: if True"]) == 200
    s = wait_for(p, lambda s: s["particles"] > 0)
    assert p.locator(".flow-line:not(.demo)").count() > 0
    for _ in range(80):
        text = p.inner_text(".flow-lines")
        if "Debugging/" in text:
            break
        p.wait_for_timeout(100)
    assert "agent " in text and "Debugging/" in text, text[-300:]
    # 4. When the run is over and no events arrive, live mode goes still: zero particles.
    s = wait_for(p, lambda s: s["particles"] == 0, 12000)
    seen = s["realSamples"]
    p.wait_for_timeout(2500)
    s = stats(p)
    assert s["particles"] == 0 and s["residents"] == 0 and s["realSamples"] == seen, s
    # 5. Demo mode: labelled, heavy, never mixed with live data.
    p.click("button[aria-label='Demo load']")
    assert p.locator(".flow-demo-badge").is_visible()
    s = wait_for(p, lambda s: s["particles"] > 60)
    assert p.locator(".flow-line:not(.demo)").count() == 0
    assert "SIMULATED" in p.inner_text(".flow-hud.tl")
    p.click("button[aria-label='Demo load']")
    s = stats(p)
    assert s["particles"] == 0 and s["residents"] == 0 and not s["demo"], s
    assert p.locator(".flow-line.demo").count() == 0
    # 6. Focus mode on a department and Esc to exit.
    p.click('[data-node="engineering"]')
    p.wait_for_selector(".flow-focus:not([hidden])")
    assert stats(p)["focus"] == "engineering"
    p.keyboard.press("Escape")
    assert stats(p)["focus"] is None
    assert not errors, errors
    browser.close()
    http.shutdown(); http.server_close()
print("Network view: static render, real-event particles, zero idle motion, labelled demo isolation and focus passed")
