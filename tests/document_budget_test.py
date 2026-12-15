"""Controlled bounded set-coverage recovery, no external calls."""
import random
import unittest
from unittest.mock import patch
import document_rank as current
import document_rank_checkpoint45 as previous
from document_probe_test import pdf
from specialists import document_lines, evidence, document_coverage,check_spans
from runtime import Runtime,Store
from runtime_test import finish
from skills import work

TERMS="alpha bravo charlie delta echo foxtrot golf hotel".split()
ROWS=["alpha bravo charlie delta","alpha bravo echo","charlie delta foxtrot","golf hotel"]

def baseline(body,limit):
    question,lines,pages=document_lines(body)
    picks=previous.select(lines,pages,question.split(),limit,multiple=True)
    spans=[(i,a,min(len(lines[i]),a+260)) for i,a in picks]
    return previous.coverage(lines,pages,question.split(),spans)

def benchmark():
    rng=random.Random(46046);scores={"greedy_trap":[0,0],"compact_control":[0,0],"missing_control":[0,0]}
    for group in scores:
        for _ in range(12):
            words=TERMS[:];rng.shuffle(words);a,b,c,d,e,f,g,h=words
            rows=[" ".join((a,b,c,d))," ".join((a,b,e))," ".join((c,d,f))," ".join((g,h))]
            if group=="compact_control":rows.append(" ".join(words))
            if group=="missing_control":rows=[r.replace(h,"unrelated") for r in rows]
            rng.shuffle(rows);body=pdf(" ".join(words),*rows)
            old=baseline(body,3);new=document_coverage(body,evidence(body,3))
            for j,cov in enumerate((old,new)):
                scores[group][j]+=int(not cov["not_selected"] and not cov["not_found"])
            if group=="missing_control":
                assert old["not_found"]==new["not_found"]==[h]
            assert set(old["visible"])<=set(new["visible"])
    return scores

class DocumentBudgetTests(unittest.TestCase):
    def test_greedy_trap_recovery(self):
        body=pdf(" ".join(TERMS),*ROWS)
        old=baseline(body,3);picked=evidence(body,3);new=document_coverage(body,picked)
        self.assertEqual(len(old["visible"]),7)
        self.assertEqual(new["visible"],TERMS)
        self.assertEqual(len(check_spans(body,picked)),3)
        self.assertEqual(new["status"],"distributed_matches")

    def test_seeded_comparison(self):
        self.assertEqual(benchmark(),{"greedy_trap":[0,12],"compact_control":[12,12],"missing_control":[0,0]})

    def test_budget_and_exact_source(self):
        for limit in range(1,9):
            body=pdf(" ".join(TERMS),*ROWS)
            old=baseline(body,limit);picked=evidence(body,limit)
            self.assertLessEqual(len(check_spans(body,picked)),limit)
            self.assertTrue(set(old["visible"])<=set(document_coverage(body,picked)["visible"]))

    def test_greedy_complete_keeps_numeric_context(self):
        body=pdf("revenue","Revenue:\n125.")
        _,lines,pages=document_lines(body)
        self.assertEqual(current.select(lines,pages,["revenue"],2,multiple=True),
                         previous.select(lines,pages,["revenue"],2,multiple=True))
        self.assertIn("125.",evidence(body,2))

    def test_candidate_cap_retains_original(self):
        terms=list("abcdefghijkl")
        candidates=[]
        for mask in range(1,66):
            covered=frozenset(t for j,t in enumerate(terms) if mask&(1<<j))
            candidates.append((((mask,0),),covered,False,len(covered),mask,5,("fixture",)))
        chosen={(1,0)}
        self.assertEqual(current.recover_coverage(candidates,terms,3,chosen,{"a"}),chosen)

    def test_runtime_and_tamper(self):
        body=pdf(" ".join(TERMS),*ROWS)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network")) as send:
            run=finish(rt,rt.start("document: "+body,"Surge"))
        send.assert_not_called()
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("8/8",run["result"])
        self.assertIn("DISTRIBUTED MATCHES",run["result"])
        art=run["artifacts"]
        with self.assertRaises(ValueError):
            work("report","document",body,dict(art,search=art["search"].splitlines()[0]),None,"Surge",lambda:False)

if __name__=="__main__":print(benchmark())
