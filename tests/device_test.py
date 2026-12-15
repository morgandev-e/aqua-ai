"""Real loopback HTTPS with a temporary explicitly trusted fixture certificate."""
import json,ssl,subprocess,tempfile,threading,time,unittest,urllib.request,urllib.error
from pathlib import Path
from device_serve import DeviceServer,Sessions,private_ipv4

class DeviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        cert=Path(cls.folder.name)/"cert.pem";key=Path(cls.folder.name)/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
        cls.http=DeviceServer("127.0.0.1",0,"127.0.0.1",cert,key)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
        cls.url="https://"+cls.http.host
        cls.context=ssl.create_default_context(cafile=str(cert))
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join();cls.folder.cleanup()
    def setUp(self): self.http.sessions.revoke()
    def request(self,path="/core",data=None,token="",origin=None,host=None,context=None):
        headers={"Origin":self.url if origin is None else origin}
        if token: headers["Authorization"]="Bearer "+token
        if data is not None: headers["Content-Type"]="application/json"
        if host: headers["Host"]=host
        request=urllib.request.Request(self.url+path,None if data is None else json.dumps(data).encode(),headers)
        try:
            with urllib.request.urlopen(request,context=context or self.context,timeout=5) as response:
                return response.status,response.read()
        except urllib.error.HTTPError as e: return e.code,e.read()
    def pair(self):
        code=self.http.sessions.issue()
        status,body=self.request("/pair",{"code":code})
        self.assertEqual(status,200)
        return json.loads(body)["token"],code
    def test_tls_and_allowlist(self):
        # The server's own context must require TLS 1.2+ (the client default context's minimum
        # depends on the OS crypto policy, e.g. MINIMUM_SUPPORTED on OpenSSL 3.5, so check the server).
        self.assertEqual(self.http.socket.context.minimum_version,ssl.TLSVersion.TLSv1_2)
        import socket
        with socket.create_connection(("127.0.0.1",self.http.server_port),timeout=5) as raw:
            with self.context.wrap_socket(raw,server_hostname="127.0.0.1") as tls:
                self.assertIn(tls.version(),("TLSv1.2","TLSv1.3"))
        self.assertIn(b'data-remote="1"',self.request("/")[1])
        self.assertEqual(self.request("/core/serve.py")[0],404)
        self.assertEqual(self.request("/",host="evil.example")[0],403)
        with self.assertRaises(urllib.error.URLError):self.request("/",context=ssl.create_default_context())
        for addr in ("0.0.0.0","8.8.8.8","169.254.1.2"):
            with self.assertRaises(ValueError):private_ipv4(addr)
    def test_single_use_and_origin(self):
        self.assertEqual(self.request(data={"op":"health"})[0],403)
        code=self.http.sessions.issue()
        self.assertEqual(self.request("/pair",{"code":code},origin="https://evil.example")[0],403)
        self.assertEqual(self.request("/pair",{"code":"incorrect"})[0],403)
        status,b=self.request("/pair",{"code":code});self.assertEqual(status,200)
        token=json.loads(b)["token"]
        self.assertEqual(self.request("/pair",{"code":code})[0],403)
        self.assertEqual(self.request(data={"op":"health"},token=token,origin="null")[0],403)
        self.assertEqual(self.request(data={"op":"health"},token=token)[0],200)
    def test_two_devices_isolated_finance(self):
        a,_=self.pair();b,_=self.pair()
        job={"request":"calculate: (3+2)*4","mode":"Aqua"}
        status,body=self.request(data={"op":"start",**job},token=a)
        self.assertEqual(status,200);key=json.loads(body)
        for _ in range(100):
            status,body=self.request(data={"op":"get","id":key},token=a)
            run=json.loads(body)
            if run["state"]!="running":break
            time.sleep(.02)
        self.assertEqual(run["state"],"complete");self.assertIn("20",run["result"])
        self.assertEqual(self.request(data={"op":"get","id":key},token=b)[0],400)
        self.assertEqual(json.loads(self.request(data={"op":"list"},token=b)[1]),[])
        self.assertEqual(self.request(data={"op":"delete","id":key},token=b)[0],400) # no access to other device
        self.assertEqual(self.request(data={"op":"get","id":key},token=a)[0],200)
        for q in ("web: research finance","source: app.js","write a python function to add numbers","about quantum cats"):
            p=self.request(data={"op":"preview","request":q,"mode":"Aqua"},token=a)
            self.assertTrue(json.loads(p[1])["blocked"],q)
            self.assertEqual(self.request(data={"op":"start","request":q,"mode":"Aqua"},token=a)[0],400)
        self.http.sessions.revoke()
        self.assertEqual(self.request(data={"op":"health"},token=a)[0],403)
    def test_expiration_and_throttle(self):
        clock=[0];s=Sessions(lambda:clock[0]);self.addCleanup(s.revoke)
        code=s.issue();clock[0]=301;self.assertIsNone(s.pair(code))
        code=s.issue();token=s.pair(code);self.assertIsNotNone(token)
        clock[0]+=7201;s.prune();self.assertNotIn(token,s.sessions)
        code=s.issue()
        for _ in range(12):self.assertIsNone(s.pair("wrong"))
        self.assertIsNone(s.pair(code));clock[0]+=61;self.assertIsNotNone(s.pair(code))
