"""Two real cookie clients over private loopback HTTPS; not physical iPadOS."""
import http.cookiejar,json,ssl,subprocess,tempfile,threading,time,unittest
import urllib.error,urllib.request
from pathlib import Path
from unittest.mock import patch
from device_serve import DeviceServer
from device_preflight import check
from encrypted_store import StorageError
from document_probe_test import pdf

class DeviceDocumentTests(unittest.TestCase):
    def test_document_sync_restart_and_isolated_logout(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);cert=folder/"cert.pem";key=folder/"key.pem";db=folder/"runs.aqdb"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1",
                            "-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
            context=ssl.create_default_context(cafile=str(cert))
            def open_server(port):
                server=DeviceServer("127.0.0.1",port,"127.0.0.1",cert,key,db,"synthetic-device-test-123")
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                return server,thread
            def close(server,thread):
                server.shutdown();server.server_close();thread.join()
            server,thread=open_server(0);port=server.server_port;url="https://"+server.host
            self.assertTrue(check("127.0.0.1","127.0.0.1",port,str(cert))["sync"])
            def client():
                return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            a,b,anonymous=client(),client(),client()
            tags={}
            def call(client,data,path="/core"):
                headers={"Content-Type":"application/json","Origin":url}
                if path=="/core" and client in tags:headers["X-Aqua-Session"]=tags[client]
                request=urllib.request.Request(url+path,json.dumps(data).encode(),headers)
                try:
                    with client.open(request,timeout=5) as response:
                        body=json.loads(response.read())
                        if path=="/pair":tags[client]=body["sessionTag"]
                        return response.status,body
                except urllib.error.HTTPError as error:
                    error.close();return error.code,None
            try:
                for c in (a,b):self.assertEqual(call(c,{"code":server.sessions.issue()},"/pair")[0],200)
                # Inject a transient dispatch error, not an actual corruption.
                with patch("device_serve.dispatch",side_effect=StorageError("synthetic")):
                    self.assertEqual(call(b,{"op":"list"})[0],503)
                self.assertEqual(call(b,{"op":"list"}),(200,[]))
                payload=pdf("revenue expenses","Revenue 125."+" x"*220+" Expenses 85.")
                job={"request":"document: "+payload,"mode":"Surge"}
                self.assertEqual(call(a,{"op":"preview",**job})[0],200)
                with patch("network._send",side_effect=AssertionError("No external network")) as send:
                    status,ident=call(a,{"op":"start",**job});self.assertEqual(status,200)
                    for _ in range(100):
                        status,run=call(b,{"op":"get","id":ident})
                        if run["state"]!="running":break
                        time.sleep(.03)
                    send.assert_not_called()
                self.assertEqual(run["state"],"complete",run)
                self.assertIn("Revenue 125.",run["result"])
                self.assertIn("Expenses 85.",run["result"])
                self.assertIn("DISTRIBUTED MATCHES",run["result"])
                self.assertEqual(run["artifacts"]["search"].count("L1 · Physical PDF page 1"),2)
                self.assertEqual(run["model_calls"],0)
                self.assertEqual(call(anonymous,{"op":"get","id":ident})[0],403)
                self.assertNotIn(b"Revenue 125.",db.read_bytes())
                self.assertNotIn(ident.encode(),db.read_bytes())
            finally:close(server,thread)
            server,thread=open_server(port)
            try:
                self.assertEqual(call(b,{"op":"get","id":ident})[1]["result"],run["result"])
                self.assertEqual(call(a,{"op":"logout"})[0],200)
                self.assertEqual(call(a,{"op":"list"})[0],403)
                self.assertEqual(call(b,{"op":"list"})[0],200)
                self.assertEqual(call(a,{"code":server.sessions.issue()},"/pair")[0],200)
                self.assertEqual(call(a,{"op":"get","id":ident})[1]["result"],run["result"])
                self.assertEqual(call(b,{"op":"delete","id":ident})[0],200)
                self.assertEqual(call(a,{"op":"list"}),(200,[]))
                server.sessions.revoke()
                self.assertEqual(call(a,{"op":"list"})[0],403)
                self.assertEqual(call(b,{"op":"list"})[0],403)
            finally:close(server,thread)
