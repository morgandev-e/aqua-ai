"""Real HTTPS clients, shared workspace, restart, cookie auth and revocation."""
import json,ssl,subprocess,tempfile,threading,time,unittest,urllib.request,urllib.error,http.cookiejar
from pathlib import Path
from device_serve import DeviceServer
from device_preflight import check
import market_risk
import portfolio_quant
import portfolio_lab
import validation_lab
import strategy_lab

class SyncTests(unittest.TestCase):
    def test_pair_sync_restart_logout_revoke(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);cert=folder/"cert.pem";key=folder/"key.pem";db=folder/"runs.aqdb"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
            context=ssl.create_default_context(cafile=str(cert));port=0
            def launch(port):
                server=DeviceServer("127.0.0.1",port,"127.0.0.1",cert,key,db,"synthetic-test-passphrase-123")
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                return server,thread
            def close(server,thread):server.shutdown();server.server_close();thread.join()
            server,thread=launch(port);port=server.server_port;url="https://"+server.host
            self.assertTrue(check("127.0.0.1","127.0.0.1",port,str(cert))["sync"])
            with self.assertRaises(ssl.SSLCertVerificationError):check("127.0.0.1","localhost",port,str(cert))
            def client():return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            a,b,anonymous=client(),client(),client()
            tags={}
            def call(client,data,path="/core",origin=None):
                headers={"Content-Type":"application/json","Origin":origin or url}
                if path=="/core" and client in tags:headers["X-Aqua-Session"]=tags[client]
                req=urllib.request.Request(url+path,json.dumps(data).encode(),headers)
                try:
                    with client.open(req,timeout=5) as res:
                        body=json.loads(res.read())
                        if path=="/pair":tags[client]=body["sessionTag"]
                        return res.status,body,res.headers
                except urllib.error.HTTPError as exc:return exc.code,None,exc.headers
            try:
                self.assertEqual(call(anonymous,{"op":"list"})[0],403)
                for c in (a,b):
                    code=server.sessions.issue();status,body,headers=call(c,{"code":code},"/pair")
                    self.assertEqual(status,200);self.assertNotIn("token",body)
                    cookie=headers["Set-Cookie"]
                    for term in ("__Host-AquaSync=","HttpOnly","Secure","SameSite=Strict","Path=/"):self.assertIn(term,cookie)
                    self.assertEqual(call(c,{"code":code},"/pair")[0],403)
                self.assertEqual(call(a,{"op":"list"},origin="https://wrong.example")[0],403)
                self.assertEqual(call(a,{"op":"start","request":"calculate: 3*4","mode":"Aqua","temporary":True})[0],400)
                status,run_id,_=call(a,{"op":"start","request":"calculate: 3*4","mode":"Aqua"});self.assertEqual(status,200)
                for _ in range(100):
                    status,run,_=call(b,{"op":"get","id":run_id})
                    if run["state"]!="running":break
                    time.sleep(.03)
                self.assertEqual(run["state"],"complete");self.assertIn("12",run["result"])
                self.assertEqual(call(anonymous,{"op":"get","id":run_id})[0],403)
                self.assertEqual(len(call(b,{"op":"list"})[1]),1)
                status,risk_id,_=call(a,{"op":"start","request":"normal-risk: "+json.dumps(market_risk.EXAMPLES["normal_risk"]),"mode":"Aqua"})
                self.assertEqual(status,200)
                for _ in range(100):
                    status,risk_run,_=call(b,{"op":"get","id":risk_id})
                    if risk_run["state"]!="running":break
                    time.sleep(.03)
                self.assertEqual(risk_run["state"],"complete",risk_run)
                self.assertIn("23,263.478740",risk_run["result"])
                self.assertIn("26,652.142203",risk_run["result"])
                self.assertEqual(risk_run["model_calls"],0)
                status,frontier_id,_=call(a,{"op":"start","request":"efficient-frontier: "+json.dumps(portfolio_quant.EXAMPLES["efficient_frontier"]),"mode":"Aqua"})
                self.assertEqual(status,200)
                for _ in range(100):
                    status,frontier_run,_=call(b,{"op":"get","id":frontier_id})
                    if frontier_run["state"]!="running":break
                    time.sleep(.03)
                self.assertEqual(frontier_run["state"],"complete",frontier_run)
                self.assertEqual(json.loads(frontier_run["artifacts"]["frontier_analyze"])["global_minimum"]["weights_pct"],[87.5,12.5])
                self.assertEqual(frontier_run["model_calls"],0)
                status,backtest_id,_=call(a,{"op":"start","request":"portfolio-backtest: "+json.dumps(portfolio_lab.EXAMPLES["portfolio_backtest"]),"mode":"Aqua"})
                self.assertEqual(status,200)
                for _ in range(100):
                    status,backtest_run,_=call(b,{"op":"get","id":backtest_id})
                    if backtest_run["state"]!="running":break
                    time.sleep(.03)
                self.assertEqual(backtest_run["state"],"complete",backtest_run)
                self.assertIn("104,896.959394",backtest_run["result"])
                self.assertEqual(backtest_run["model_calls"],0)
                status,boot_id,_=call(a,{"op":"start","request":"backtest-bootstrap: "+json.dumps(validation_lab.EXAMPLES["backtest_bootstrap"]),"mode":"Aqua"})
                self.assertEqual(status,200)
                for _ in range(100):
                    status,boot_run,_=call(b,{"op":"get","id":boot_id})
                    if boot_run["state"]!="running":break
                    time.sleep(.03)
                self.assertEqual(boot_run["state"],"complete",boot_run)
                self.assertEqual(boot_run["model_calls"],0)
                self.assertEqual(json.loads(boot_run["artifacts"]["backtest_bootstrap_analyze"])["observations"],6)
                status,strategy_id,_=call(a,{"op":"start","request":"strategy-compare: "+json.dumps(strategy_lab.EXAMPLES["strategy_compare"]),"mode":"Aqua"})
                self.assertEqual(status,200)
                for _ in range(100):
                    status,strategy_run,_=call(b,{"op":"get","id":strategy_id})
                    if strategy_run["state"]!="running":break
                    time.sleep(.03)
                self.assertEqual(strategy_run["state"],"complete",strategy_run)
                self.assertEqual(strategy_run["model_calls"],0)
                self.assertEqual(json.loads(strategy_run["artifacts"]["strategy_compare_analyze"])["test_observations"],6)
                with server.sessions.rt.lock:
                    stored=server.sessions.rt.store.db.execute("SELECT digest FROM device_sessions").fetchall()
                self.assertTrue(all(len(row[0])==64 for row in stored))
                ciphertext=db.read_bytes()
                self.assertNotIn(run_id.encode(),ciphertext)
                self.assertNotIn(risk_id.encode(),ciphertext)
                self.assertNotIn(frontier_id.encode(),ciphertext)
                self.assertNotIn(backtest_id.encode(),ciphertext)
                self.assertNotIn(boot_id.encode(),ciphertext)
                self.assertNotIn(strategy_id.encode(),ciphertext)
                self.assertNotIn(b"strategy-compare",ciphertext)
                self.assertNotIn(b"backtest-bootstrap",ciphertext)
                self.assertNotIn(b"104,896.959394",ciphertext)
                self.assertNotIn(b"Global minimum variance",ciphertext)
                self.assertNotIn(b"26,652.142203",ciphertext)
                self.assertNotIn(b"SQLite format 3",ciphertext)
                for row in stored:self.assertNotIn(row[0].encode(),ciphertext)
                self.assertFalse((folder/"runs.db").exists())
            finally:close(server,thread)
            server,thread=launch(port)
            try:
                self.assertEqual(call(a,{"op":"get","id":run_id})[1]["result"],run["result"])
                self.assertEqual({x["id"] for x in call(b,{"op":"list"})[1]},{run_id,risk_id,frontier_id,backtest_id,boot_id,strategy_id})
                self.assertEqual(call(b,{"op":"get","id":backtest_id})[1]["result"],backtest_run["result"])
                self.assertEqual(call(b,{"op":"get","id":boot_id})[1]["result"],boot_run["result"])
                self.assertEqual(call(b,{"op":"get","id":strategy_id})[1]["result"],strategy_run["result"])
                self.assertEqual(call(b,{"op":"delete","id":strategy_id})[0],200)
                self.assertEqual(call(b,{"op":"delete","id":boot_id})[0],200)
                self.assertEqual(call(b,{"op":"delete","id":backtest_id})[0],200)
                self.assertEqual(call(b,{"op":"get","id":frontier_id})[1]["result"],frontier_run["result"])
                self.assertEqual(call(b,{"op":"delete","id":frontier_id})[0],200)
                self.assertEqual(call(b,{"op":"get","id":risk_id})[1]["result"],risk_run["result"])
                self.assertEqual(call(b,{"op":"delete","id":risk_id})[0],200)
                self.assertEqual(call(a,{"op":"logout"})[0],200)
                self.assertEqual(call(a,{"op":"list"})[0],403)
                self.assertEqual(call(b,{"op":"delete","id":run_id})[0],200)
                self.assertEqual(call(b,{"op":"list"})[1],[])
                with server.sessions.rt.lock,server.sessions.rt.store.db:
                    server.sessions.rt.store.db.execute("UPDATE device_sessions SET expiry=0")
                self.assertEqual(call(b,{"op":"list"})[0],403)
                code=server.sessions.issue();self.assertEqual(call(b,{"code":code},"/pair")[0],200)
                server.sessions.revoke()
                self.assertEqual(call(b,{"op":"list"})[0],403)
            finally:close(server,thread)
