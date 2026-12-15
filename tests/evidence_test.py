"""Evidence storage, source-span adversarial fixtures, and authenticated integration."""
import datetime as dt
import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from evidence import Vault
from runtime_test import server
from specialists import evidence, check_spans


def note(**kw):
    return dict(dict(title="Synthetic balance sheet", publisher="Test author",
        url="", rights="own", rights_note="Original synthetic fixture",
        observed=dt.date.today().isoformat(), expires_days=30,
        source_text="Private preamble not retained\nAssets were 300 and liabilities were 150.\nClosing text",
        quote="Assets were 300 and liabilities were 150.", interpretation="This demonstrates a ratio."), **kw)


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.v = Vault(self.db)
    def tearDown(self):
        self.db.close()
    def save(self, **kw):
        return self.v.save(self.v.preview(note(**kw))["ticket"], True)
    def test_preview_and_approval(self):
        pre = self.v.preview(note())
        self.assertEqual(self.v.list(), [])
        self.assertEqual(pre["record"]["line"], 2)
        self.assertNotIn("Private preamble", json.dumps(pre))
        with self.assertRaises(ValueError):
            self.v.save(pre["ticket"], False)
        out = self.v.save(pre["ticket"], True)
        self.assertEqual(out["revision"], 1)
        self.assertEqual(len(self.v.list("liabilities ratio")), 1)
        self.assertEqual(self.v.list("unrelated"), [])
        self.assertNotIn("Private preamble", self.db.execute("SELECT record FROM vault_notes").fetchone()[0])
        with self.assertRaises(ValueError):
            self.v.save(pre["ticket"], True)
    def test_reject_invalid_sources(self):
        for kw in [dict(quote="made up"),dict(source_text="exact exact",quote="exact"),
            dict(source_text="aaa",quote="aa"),dict(rights="unknown"),dict(rights="licensed"),
            dict(url="https://user:secret@example.com"),dict(url="https://example.com/?token=secret"),
            dict(url="javascript:alert(1)"),dict(expires_days=True),
            dict(observed="2099-01-01"),dict(quote=""),dict(source_text="x"*12001)]:
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.v.preview(note(**kw))
    def test_expiry_and_duplicate(self):
        out = self.save()
        with self.assertRaises(ValueError):
            self.save()
        pre = self.v.preview(note(quote="Closing text"))
        _, record = self.v.tickets[pre["ticket"]]
        self.v.tickets[pre["ticket"]] = (0, record)
        with self.assertRaises(ValueError):
            self.v.save(pre["ticket"],True)
        out["expires"] = "2000-01-01"
        self.db.execute("UPDATE vault_notes SET record=?", (json.dumps(out),))
        self.assertFalse(self.v.list())
        self.assertTrue(self.v.list(include_expired=True)[0]["expired"])
    def test_revision_delete_and_recovery(self):
        out = self.save()
        edit = note(id=out["id"],revision=1,interpretation="Corrected")
        a = self.v.preview(edit)
        b = self.v.preview(edit)
        revised = self.v.save(a["ticket"],True)
        self.assertEqual(revised["revision"], 2)
        with self.assertRaises(ValueError):
            self.v.save(b["ticket"],True)
        pending = self.v.preview(note(id=out["id"],revision=2))
        with self.assertRaises(ValueError):
            self.v.remove(out["id"],1,True)
        self.assertEqual(self.v.remove(out["id"],2,True),{"deleted":True})
        with self.assertRaises(ValueError):
            self.v.save(pending["ticket"],True)
        self.assertEqual(self.v.list(), [])
    def test_file_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"db"
            db=sqlite3.connect(p); v=Vault(db)
            out=v.save(v.preview(note())["ticket"],True); db.close()
            db=sqlite3.connect(p)
            self.assertEqual(Vault(db).get(out["id"]),out)
            db.close()
    def test_physical_page_and_spoofed_marker(self):
        body = "AQUA-PDF\n"+json.dumps(dict(question="Where is revenue?",total=4,pages=[
            dict(physical=1,label="i",text="Cover"),
            dict(physical=2,label="ii",text="Contents"),
            dict(physical=3,label="1",text="Page 99\nRevenue is 125."),
            dict(physical=4,label="2",text="Methodology")]))
        result=evidence(body,1)
        self.assertIn("Physical PDF page 3",result)
        self.assertIn("Revenue is 125.",result)
        check_spans(body,result)
        with self.assertRaises(ValueError):
            check_spans(body,"")
        with self.assertRaises(ValueError):
            check_spans(body,result.replace("page 3","page 99"))
        with self.assertRaises(ValueError):
            check_spans(body,result.replace("125","999"))
        raw="AQUA-DOC\nWhere is revenue?\nPage 99\nRevenue is 125."
        self.assertNotIn("PDF page",evidence(raw,1))
        bad=json.loads(body.split("\n",1)[1]);bad["pages"][2]["physical"]=99
        with self.assertRaises(ValueError):
            evidence("AQUA-PDF\n"+json.dumps(bad),1)
    def test_authenticated_api(self):
        http=server(":memory:",0)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base="http://"+http.host
        def call(op, auth=True, **kw):
            req=urllib.request.Request(base+"/core",json.dumps(dict(op=op,**kw)).encode(),
                {"Authorization":"Bearer "+(http.token if auth else "wrong"),"Origin":base,"Content-Type":"application/json"})
            with urllib.request.urlopen(req, timeout=3) as res:
                return json.load(res)
        try:
            with self.assertRaises(urllib.error.HTTPError) as e:
                call("vault_list",auth=False)
            self.assertEqual(e.exception.code,403)
            p=call("vault_preview",note=note())
            self.assertEqual(call("vault_list"),[])
            out=call("vault_save",ticket=p["ticket"],approve=True)
            self.assertEqual(call("vault_list",query="assets")[0]["id"],out["id"])
            self.assertEqual(call("vault_delete",id=out["id"],revision=1,approve=True),{"deleted":True})
            self.assertEqual(call("vault_list"),[])
        finally:
            http.shutdown();http.server_close()

if __name__=="__main__":
    unittest.main()
