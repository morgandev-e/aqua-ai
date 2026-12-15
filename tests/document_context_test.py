"""Local document-context evidence and integrity fixtures."""
import json
import random
import re
import sqlite3
import unittest
from unittest.mock import patch
from document_probe_test import pdf
from specialists import evidence,check_spans,document_lines
from runtime import Runtime,Store
from runtime_test import finish
from skills import work

class DocumentContextTest(unittest.TestCase):
    def test_complete_split_phrase_outranks_single_matches(self):
        body=pdf("operating expenses", "operating "*10, "operating\nexpenses were 45.", "expenses "*10)
        span=evidence(body,2)
        self.assertEqual(span.count("Physical PDF page 2"),2)
        check_spans(body,span)

    def test_numeric_continuation(self):
        body=pdf("annual fee","Annual fee:\nUSD 250","Annual fee information.")
        result=evidence(body,2)
        self.assertIn("Annual fee:",result);self.assertIn("USD 250",result)
        self.assertNotIn("Physical PDF page 2",result)
        check_spans(body,result)

    def test_never_join_across_page_or_blank(self):
        for body in (pdf("fee","Fee:","250"),pdf("fee","Fee:\n\n250")):
            with self.subTest(body=body):
                result=evidence(body,2)
                self.assertNotIn("250",result)
                check_spans(body,result)

    def test_long_excerpt_visible_coverage(self):
        body=pdf("operating expenses","Operating "+"X "*300+"Expenses.", "Operating expenses 45.")
        result=evidence(body,1)
        self.assertIn("Operating expenses 45.",result)
        self.assertIn("Physical PDF page 2",result)

    def test_multi_line_plain_text(self):
        body="AQUA-DOC\ninterest rate\nInterest\nrate is 5%\nUnrelated"
        result=evidence(body,2)
        self.assertIn("rate is 5%",result)
        self.assertNotIn("PDF page",result)
        self.assertNotIn("Unrelated",result)
        check_spans(body,result)

    def test_tamper_duplicate_order_and_shortening(self):
        body=pdf("annual fee","Annual fee:\nUSD 250")
        original=evidence(body,2)
        for bad in (original.replace("250","999"),original.replace("250","25"),
                    original+"\n"+original.splitlines()[0],
                    "\n".join(reversed(original.splitlines())),
                    original.replace("offset 0","offset 1",1)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):check_spans(body,bad)

    def test_selection_not_just_valid_quote(self):
        body=pdf("fee","Fee: 10","An unrelated statement.")
        # True original passage, but not selected by the question.
        irrelevant="L2 · Physical PDF page 2 · offset 0 · An unrelated statement."
        check_spans(body,irrelevant)
        with self.assertRaises(ValueError):
            work("verify","document",body,{"document":"word count","search":irrelevant},None,"Surge",lambda:False)

    def test_runtime_modes_and_local_only(self):
        body=pdf("annual fee","Annual fee:\nUSD 250","Unrelated text")
        rt=Runtime(Store(":memory:"))
        try:
            with patch("network._send",side_effect=AssertionError("No network permitted")) as send:
                for mode in ("Surge","Deep","Aqua"):
                    r=finish(rt,rt.start("document: "+body,mode))
                    self.assertEqual(r["state"],"complete",r)
                    self.assertIn("USD 250",r["result"])
                    self.assertIn("not a synthesized answer",r["result"])
                    self.assertEqual(r["model_calls"],0)
                    self.assertEqual(r["artifacts"]["search"],evidence(body,{"Surge":3,"Deep":5,"Aqua":8}[mode]))
                send.assert_not_called()
        finally:
            rt.pool.shutdown(wait=True);rt.store.db.close()

def baseline(lines,terms,limit):
    """Checkpoint 26 line ranking, without context expansion."""
    db=sqlite3.connect(":memory:")
    try:
        db.execute("create virtual table spans using fts5(line, tokenize='porter unicode61')")
        db.executemany("insert into spans(line) values (?)",[(s,) for s in lines])
        query=" OR ".join('"'+t+'"' for t in terms)
        rows=[i for i, in db.execute("select rowid-1 from spans where spans match ? order by rank,rowid",(query,))]
        coverage={}
        for t in terms:
            for idx, in db.execute("select rowid-1 from spans where spans match ?",('"'+t+'"',)):
                coverage[idx]=coverage.get(idx,0)+1
        return set(sorted(rows,key=lambda i:-coverage[i])[:limit])
    finally:db.close()

def stress():
    rng=random.Random(27027)
    scores={"split":[0,0],"numeric":[0,0],"single":[0,0]}
    for category in scores:
        for case in range(12):
            first,second=("operating","expenses") if case%2 else ("annual","revenue")
            terms=[first,second]
            if category=="split":target=first+"\n"+second+" were "+str(100+case)+"."
            elif category=="numeric":target=first+" "+second+":\nUSD "+str(100+case)
            else:target=first+" "+second+" were "+str(100+case)+"."
            pages=[first+" indicators",second+" indicators","Unrelated methodology",target]
            rng.shuffle(pages)
            body=pdf(" ".join(terms),*pages)
            _,lines,page_map=document_lines(body)
            label="Physical PDF page "+str(pages.index(target)+1)
            want={i for i,p in enumerate(page_map) if p==label}
            old=baseline(lines,terms,2)
            current={int(m)-1 for m in re.findall(r"^L(\d+) ·",evidence(body,2),re.M)}
            scores[category][0]+=int(want<=old)
            scores[category][1]+=int(want<=current)
    return scores

class DocumentStressTest(unittest.TestCase):
    def test_controlled_context_experiment(self):
        scores=stress()
        self.assertEqual(scores["split"][1],12)
        self.assertEqual(scores["numeric"][1],12)
        self.assertEqual(scores["single"][1],12)
        self.assertGreater(sum(s[1] for s in scores.values()),sum(s[0] for s in scores.values()))

if __name__=="__main__":
    print(json.dumps(stress()))
