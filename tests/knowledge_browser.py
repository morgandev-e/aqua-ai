"""Headless desktop ordinary-Chat smoke test, isolated database and external traffic denied."""
from pathlib import Path
import shutil
import sys
import threading
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"core"))
from serve import server

http=server(":memory:",0)
threading.Thread(target=http.serve_forever,daemon=True).start()
base="http://"+http.host
errors=[]
external=[]
try:
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which("chromium"),args=["--no-sandbox"])
        p=b.new_page(viewport={"width":1366,"height":860})
        p.on("pageerror",lambda error:errors.append(str(error)))
        def route(r):
            if r.request.url.startswith(base+"/"):
                r.continue_()
            else:
                external.append(r.request.url.split("?")[0])
                r.abort()
        p.route("**/*",route)
        p.goto(base+"/")
        p.set_default_timeout(15000)
        def send(q,expectation,unlock=False):
            p.fill("#prompt",q)
            p.click("#send")
            if unlock:
                p.wait_for_selector(".core-dialog input")
                p.fill(".core-dialog input",http.token)
                p.click(".core-dialog button:last-child")
            expect(p.locator(".message.assistant-message").last).to_contain_text(expectation,timeout=12000)
            print("PASS",q)
        send("What is compound interest?","Local educational notes",True)
        send("finance: compound 1000 5 10 1","1,628.89")
        send("knowledge: subjects","Finance")
        send("Who are you?","221 notes")
        assert p.request.get(base+"/knowledge/identity.json").status==404
        assert not errors, errors
        assert not external, external
        for job in http.runtime.store.all():
            assert job["state"]=="complete" and not job["model_calls"] and not job["destination"]
        b.close()
    print("PASS: 4 ordinary Chat workflows, no external requests; identity file HTTP access denied.")
finally:
    http.shutdown()
    http.server_close()
