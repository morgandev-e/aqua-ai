"""Launcher integration with a temporary database. Only --public enables a real Crossref query."""

from pathlib import Path
import io, threading, sys, shutil, tempfile
import os
os.environ.setdefault("AQUA_VISUALS", "off")  # this file counts provider calls exactly; visuals add planning calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from serve import server
from playwright.sync_api import sync_playwright, expect
from reportlab.pdfgen import canvas

out = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
out.mkdir(exist_ok=True, parents=True)
public = "--public" in sys.argv
with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    http = server(Path(folder) / "test.db", 0, web=public)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    b = pw.chromium.launch(executable_path=shutil.which("chromium"))
    base = "http://" + http.host
    errors = []
    p = b.new_page(viewport=dict(width=1366, height=860), reduced_motion="reduce")
    p.on("pageerror", lambda e: errors.append(str(e)))

    def route(r):
        if r.request.url.startswith(base + "/"):
            r.continue_()
        else:
            errors.append("external")
            r.abort()

    p.route("**/*", route)
    p.set_default_timeout(15000)
    p.goto(base + "/")

    def send(q):
        p.fill("#prompt", q)
        p.click("#send")

    def unlock():
        p.fill(".core-dialog input", http.token)
        p.click(".core-dialog button:last-child")

    def result(q):
        expect(p.locator(".message.assistant-message").last).to_contain_text(
            q, timeout=50000 if public else 6000
        )

    send("Could you work out 18 percent of 250?")
    p.wait_for_selector(".core-dialog")
    p.screenshot(path=out / "unlock.png")
    unlock()
    result("45")
    send("All robins are birds. All birds are animals. Are all robins animals?")
    result("robins → birds → animals")
    send("Build and test a dark calculator with design research")
    p.wait_for_selector(".core-dialog")
    p.screenshot(path=out / "plan.png")
    p.click(".core-dialog button:last-child")
    result("offline calculator")
    p.screenshot(path=out / "chat.png")
    with p.expect_download() as dl:
        p.click("text=Download calculator")
    file = Path(folder) / "app.html"
    dl.value.save_as(file)
    calc = b.new_page(viewport=dict(width=420, height=800))
    calc.route(
        "**/*",
        lambda r: r.fulfill(path=file) if r.request.url == base + "/calculator.html" else r.abort(),
    )
    calc.goto(base + "/calculator.html")
    for a, op, c, answer in [
        (8, "+", 5, "13"),
        (2, "−", 6, "-4"),
        (12, "×", 7, "84"),
        (3, "÷", 2, "1.5"),
        (4, "÷", 0, "Undefined result"),
        (19, "×", 23, "437"),
    ]:
        calc.fill("input[name=x]", str(a))
        calc.select_option("select", op)
        calc.fill("input[name=y]", str(c))
        calc.click("button")
        expect(calc.locator("output")).to_have_text(answer)
    calc.screenshot(path=out / "calculator.png")
    p.locator("text=Inspect run").last.click()
    expect(p.locator(".run-steps strong")).to_have_count(7)
    expect(p.frame_locator(".artifact-layout").locator("h1")).to_have_text("Calculator")
    p.screenshot(path=out / "execution.png")
    p.click("[data-view=flow]")
    expect(p.locator(".flow-list button")).to_have_count(9)
    p.screenshot(path=out / "transfers.png")
    p.click(".back-chat")
    pdf = io.BytesIO()
    doc = canvas.Canvas(pdf)
    for line in [
        "Inventory report for the northern warehouse",
        "February sales recorded 124 units of inventory",
    ]:
        doc.drawString(90, 720, line)
        doc.showPage()
    doc.save()
    for name, mime, blob, expected in [
        ("data.csv", "text/csv", b"City,Orders\nNorth,5\nSouth,12", "Orders = 17"),
        ("notes.pdf", "application/pdf", pdf.getvalue(), "124 units"),
    ]:
        p.set_input_files("#fileInput", dict(name=name, mimeType=mime, buffer=blob))
        send(
            "How many units were recorded in February?"
            if name.endswith("pdf")
            else "Analyze the attached file"
        )
        p.click(".core-dialog button:last-child")
        result(expected)
    p.screenshot(path=out / "document.png")
    p.click("text=View page 2")
    expect(p.locator(".core-page canvas")).to_be_visible()
    expect(p.locator(".core-page p")).to_have_count(0)
    p.screenshot(path=out / "page.png")
    p.click(".core-page button")
    assert http.token not in p.evaluate("JSON.stringify(localStorage)")
    if public:
        send("Find research papers about photosynthesis")
        p.click(".core-dialog button:first-child")
        assert not any(r["kind"] == "web" for r in http.runtime.snapshot())
        p.click("#send")
        p.click(".core-dialog button:last-child")
        result("Crossref lookup")
        assert p.locator('.assistant-message a[href^="https://doi.org/"]').count() > 0
        p.screenshot(path=out / "research.png")
        latest = http.runtime.snapshot()[0]
        samples = [
            r for e in http.runtime.snapshot(latest["id"])["events"] for r in e.get("requests", [])
        ]
        assert 2 <= len(samples) <= 4 and all(
            r["host"] == "api.crossref.org" and r["ms"] >= 0 for r in samples
        )
        print("Crossref requests", len(samples), "ms", [r["ms"] for r in samples])
        p.locator("text=Inspect run").last.click()
        expect(p.locator(".run-note")).to_contain_text("crossref")
        p.click("[data-section=agents]")
        expect(p.locator(".cc-destination")).to_contain_text("api.crossref.org")
        p.screenshot(path=out / "agents.png")
        p.click(".back-chat")
    p.set_viewport_size(dict(width=414, height=896))
    expect(p.locator("#openLab")).to_be_hidden()
    p.screenshot(path=out / "phone.png")
    p.set_viewport_size(dict(width=1366, height=860))
    send("Write Python to triple a number. Tests: scale(4) == 12, scale(-1) == -3")
    result("2 supplied examples passed")
    from unittest.mock import patch
    from providers import ExternalAdapter

    http.runtime.adapters = [ExternalAdapter("groq", "fixture", ["text"], "synthetic-key")]
    with patch(
        "network._send",
        return_value={
            "choices": [
                dict(finish_reason="stop", message=dict(content="Adapter boundary verified"))
            ],
            "usage": {"total_tokens": 42},
        },
    ) as transport:
        send("Name a color")
        p.click(".core-dialog button:first-child")
        assert transport.call_count == 0
        p.click("#send")
        p.click(".core-dialog button:last-child")
        result("Adapter boundary verified")
        assert transport.call_count == 1
        payload = transport.call_args.args[2]
        assert (
            len(payload["messages"]) == 2 and payload["messages"][-1]["content"] == "Name a color"
        )
        assert "synthetic-key" not in p.evaluate("JSON.stringify(localStorage)")
        run = http.runtime.snapshot(http.runtime.snapshot()[0]["id"])
        assert run["events"][0]["requests"][0]["tokens"] == 42
    p.set_viewport_size(dict(width=414, height=896))
    p.goto(base + "/#lab")
    expect(p.locator("#lab")).to_be_hidden()
    expect(p.locator("#openLab")).to_be_hidden()

    assert not errors, errors
    print(
        "Chat, approvals, 6 calculator checks, 7 operations, 9 transfers, CSV, PDF, phone gate passed. Crossref:",
        public,
    )
    http.shutdown()
    b.close()
