from pathlib import Path
import threading, sys, shutil, tempfile, time, json, statistics

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from serve import server
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as f, sync_playwright() as pw:
    http = server(Path(f) / "test.db", 0, sys.argv[1] if len(sys.argv) > 1 else None)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    b = pw.chromium.launch(executable_path=shutil.which("chromium"))
    base = "http://" + http.host
    errors = []
    p = b.new_page(viewport=dict(width=1440, height=900))
    p.on("pageerror", lambda err: errors.append(str(err)))

    def route(r):
        if r.request.url.startswith(base + "/"):
            r.continue_()
        else:
            errors.append("external")
            r.abort()

    p.route("**/*", route)
    p.set_default_timeout(15000)
    p.goto(base + "/")
    p.fill(
        "#prompt",
        "/local document: January sales rose by 9 percent.\nFebruary revenue totaled 124 units.\nReview the figures.",
    )
    p.click("#send")
    p.fill(".run-page input", http.token)
    p.click("text=Unlock")
    p.click("text=Run locally")
    p.wait_for_selector(".run-steps")
    expect(p.locator(".run-note")).to_contain_text("complete", timeout=65000)
    assert "124 units" in p.inner_text(".run-body")
    assert p.locator(".run-steps strong").count() == 6
    p.screenshot(path="../pilot/monitor.png")
    p.click("[data-action=events]")
    assert p.locator("#labEvents details").count() == 6
    assert "124 units" not in p.inner_text("#labEvents")
    assert "124 units" not in p.evaluate("JSON.stringify(localStorage)")
    assert http.token not in p.evaluate("JSON.stringify(localStorage)")
    p.click("[data-action=events]")
    p.click("[data-view=flow]")
    p.wait_for_selector(".flow-list")
    assert p.locator(".flow-list button").count() == 8
    p.screenshot(path="../pilot/flow.png")
    p.click("[data-section=agents]")
    expect(p.locator(".cc-metrics")).to_contain_text("Free slots", timeout=65000)
    p.click("[data-section=core]")
    p.click("[data-view=execution]")
    p.reload()
    p.wait_for_selector(".run-page input")
    p.fill(".run-page input", http.token)
    p.click("text=Unlock")
    p.wait_for_selector(".run-steps")
    assert "124 units" in p.inner_text(".run-body")
    p.once("dialog", lambda d: d.accept())
    p.click("button.run-action")
    p.wait_for_selector(".run-steps", state="detached")
    assert http.runtime.snapshot() == []
    for task in ["map: 40,-75; 52,0; -34,151"] + (
        ["Explain why water freezes."] if len(sys.argv) > 1 else []
    ):
        p.click(".back-chat")
        p.fill("#prompt", "/local " + task)
        p.click("#send")
        p.wait_for_selector(".run-page .cc-primary")
        p.click(".run-page .cc-primary")
        expect(p.locator(".run-note")).to_contain_text("complete", timeout=65000)
        if task.startswith("map"):
            assert p.locator(".run-page canvas").count() == 1
            p.screenshot(path="../pilot/coordinates.png")
        else:
            assert "1 local model calls" in p.inner_text(".run-note")
            print("Local GGUF via Chat passed")
    assert not errors, errors
    http.shutdown()
    print("Browser unlock, run, events, privacy, reload and delete passed")
