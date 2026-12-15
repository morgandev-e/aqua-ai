"""Optional Chromium touch/viewport emulation against actual encrypted loopback HTTPS.
Not WebKit, not physical iOS. No network except disposable local server."""
import base64,hashlib,json,os,shutil,subprocess,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from device_serve import DeviceServer
import validation_lab as v
def main():
    with tempfile.TemporaryDirectory() as temp:
        f=Path(temp);cert=f/"cert.pem";key=f/"key.pem";db=f/"test.aqdb"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
        pub=subprocess.check_output(["openssl","x509","-in",str(cert),"-pubkey","-noout"])
        der=subprocess.check_output(["openssl","pkey","-pubin","-outform","DER"],input=pub)
        pin=base64.b64encode(hashlib.sha256(der).digest()).decode()
        server=DeviceServer("127.0.0.1",0,"127.0.0.1",cert,key,db,"synthetic-mobile-passphrase-123")
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url="https://"+server.host
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM",shutil.which("chromium")),args=["--disable-background-networking","--ignore-certificate-errors-spki-list="+pin])
                errors=[];pages=[]
                for name,width,height in [("phone",414,896),("tablet",820,1180)]:
                    ctx=browser.new_context(viewport=dict(width=width,height=height),has_touch=True,is_mobile=True,reduced_motion="reduce")
                    page=ctx.new_page();pages.append(page);page.on("pageerror",lambda e:errors.append(str(e)))
                    def route(r):
                        if r.request.url.startswith(url+"/"):r.continue_()
                        else:errors.append("unexpected network request");r.abort()
                    page.route("**/*",route);page.goto(url+"/");page.wait_for_selector("#prompt");page.set_default_timeout(10000)
                    page.fill("#prompt","calculate: (3+2)*4");page.click("#send")
                    page.locator('input[aria-label="One-time pairing code"]').fill(server.sessions.issue())
                    page.get_by_role("button",name="Pair device",exact=True).click()
                    page.get_by_role("button",name="Run and save",exact=True).click()
                    page.wait_for_function("pending.size===0 && document.querySelectorAll('.assistant-message').length>0")
                    assert "20" in page.locator(".assistant-message").last.inner_text()
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    print(name,"pair + actual calculation + viewport: pass",flush=True)
                a,b=pages
                path=Path(__file__).parent/"fixtures/validation-lab/backtest-bootstrap.json"
                a.set_input_files("#fileInput",str(path));a.wait_for_function("files.length===1");a.fill("#prompt","backtest-bootstrap");a.click("#send")
                a.get_by_role("button",name="Run and save",exact=True).click()
                a.wait_for_function("pending.size===0 && document.querySelectorAll('.assistant-message').length>=2")
                assert "Independent check: verified" in a.locator(".assistant-message").last.inner_text()
                # Pairing/auth and sync UI; real encrypted backend, no request mocks.
                b.reload();b.wait_for_selector("#prompt");b.get_by_role("button",name="Open synced runs",exact=True).click()
                b.get_by_role("button",name="View run",exact=True).first.wait_for()
                assert "backtest bootstrap" in b.locator("dialog").inner_text().lower()
                print("phone attachment -> tablet reload/list: pass",flush=True)
                assert not errors,errors
                browser.close()
        finally:server.shutdown();server.server_close();thread.join()
if __name__=="__main__":main()
