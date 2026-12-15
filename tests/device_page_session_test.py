"""Real HTTPS regression for browser tabs sharing an HttpOnly cookie."""
import json,ssl,subprocess,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from device_serve import DeviceServer,session_tag

class PageSessionTests(unittest.TestCase):
    def test_cross_tab_repair_and_capacity(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); cert=root/"cert.pem";key=root/"key.pem"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1",
                            "-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
            context=ssl.create_default_context(cafile=str(cert))
            server=DeviceServer("127.0.0.1",0,"127.0.0.1",cert,key,root/"runs.aqdb","synthetic-page-session-test")
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url="https://"+server.host
            def call(data,cookie=None,tag=None,path="/core"):
                headers={"Content-Type":"application/json","Origin":url}
                if cookie:headers["Cookie"]=cookie
                if tag is not None:headers["X-Aqua-Session"]=tag
                req=urllib.request.Request(url+path,json.dumps(data).encode(),headers)
                try:
                    with urllib.request.urlopen(req,context=context,timeout=5) as res:
                        return res.status,json.loads(res.read()),res.headers
                except urllib.error.HTTPError as exc:
                    status=exc.code;headers=exc.headers;exc.close()
                    return status,None,headers
            def pair(cookie=None):
                status,body,headers=call({"code":server.sessions.issue()},cookie,path="/pair")
                self.assertEqual(status,200)
                self.assertNotIn("token",body)
                fresh=headers["Set-Cookie"].split(";",1)[0]
                tag=body["sessionTag"]
                self.assertRegex(tag,r"^[0-9a-f]{32}$")
                self.assertNotIn(tag,fresh)
                return fresh,tag
            try:
                old,oldtag=pair()
                other,othertag=pair()
                pair();pair() # fill all four session slots
                self.assertEqual(call({"op":"health"},old)[1]["sessionTag"],oldtag)
                self.assertEqual(call({"op":"list"},old)[0],403)
                self.assertEqual(call({"op":"list"},tag=oldtag)[0],403)
                self.assertEqual(call({"op":"list"},old,oldtag)[0],200)
                fresh,freshtag=pair(old) # replace instead of leaking a fifth slot
                self.assertNotEqual(freshtag,oldtag)
                self.assertEqual(call({"op":"list"},old,oldtag)[0],403)
                self.assertEqual(call({"op":"health"},fresh)[1]["sessionTag"],freshtag)
                # Old tab now has the new cookie but still holds its old page tag.
                for op in ("health","list","preview","start","delete","cancel","logout"):
                    data={"op":op,"request":"calculate: 2+2","mode":"Surge","id":"0"*32}
                    status,_,headers=call(data,fresh,oldtag)
                    self.assertEqual(status,403,op)
                    self.assertIsNone(headers.get("Set-Cookie"))
                self.assertEqual(call({"op":"list"},fresh,freshtag)[1],[])
                self.assertEqual(call({"op":"list"},other,othertag)[0],200)
                status,_,headers=call({"op":"logout"},fresh,freshtag)
                self.assertEqual(status,200)
                self.assertIsNone(headers.get("Set-Cookie"))
                self.assertEqual(call({"op":"health"},fresh)[0],403)
                self.assertEqual(call({"op":"list"},other,othertag)[0],200)
                with server.sessions.rt.lock:
                    self.assertEqual(server.sessions.rt.store.db.execute("SELECT COUNT(*) FROM device_sessions").fetchone()[0],3)
            finally:server.shutdown();server.server_close();thread.join()

    def test_binding_is_not_stored_credential_digest(self):
        import hashlib
        token="a"*43
        self.assertNotEqual(session_tag(token),session_tag("b"*43))
        self.assertNotIn(session_tag(token),hashlib.sha256(token.encode()).hexdigest())
        self.assertEqual(session_tag(token),session_tag(token))
