"""Exercise the same authenticated API path ordinary Chat uses, without browser binary."""
import json, threading, time, unittest, urllib.request, urllib.error
from runtime_test import server

class KnowledgeHTTP(unittest.TestCase):
    def test_chat_contract(self):
        http=server(":memory:",0)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op,**kw):
            r=urllib.request.Request(base+"/core",json.dumps(dict(op=op,**kw)).encode(),
                {"Authorization":"Bearer "+http.token,"Origin":base,"Content-Type":"application/json"})
            with urllib.request.urlopen(r,timeout=3) as res:
                return json.load(res)
        try:
            for q, expected in [
                ("What is compound interest?","Local educational notes"),
                ("finance: compound 1000 5 10 1","1,628.89"),
                ("knowledge: subjects","Finance"),
                ("Who are you?","221 notes")]:
                info=call("preview",request=q,mode="Aqua",external=True)
                self.assertEqual(info["calls"],0)
                self.assertFalse(info["usesModel"])
                self.assertFalse(info["destination"])
                key=call("start",request=q,mode="Aqua")
                for _ in range(200):
                    run=call("get",id=key)
                    if run["state"]!="running":
                        break
                    time.sleep(.01)
                self.assertEqual(run["state"],"complete",run)
                self.assertEqual(run["model_calls"],0)
                self.assertIn(expected,run["result"])
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base+"/knowledge/identity.json",timeout=3)
            self.assertEqual(e.exception.code,404)
        finally:
            http.shutdown()
            http.server_close()
if __name__=="__main__":
    unittest.main()
