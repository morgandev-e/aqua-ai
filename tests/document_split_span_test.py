"""Exact multi-window evidence on long extracted lines."""
import random
import unittest
from unittest.mock import patch
import document_rank as current
import document_rank_checkpoint38 as previous
from document_probe_test import pdf
from specialists import evidence, check_spans, document_coverage, document_lines
from runtime import Runtime, Store
from runtime_test import finish
from skills import work

def benchmark():
    rng=random.Random(39039)
    scores={"separated":[0,0],"three_regions":[0,0],"controls":[0,0]}
    for category in scores:
        for n in range(12):
            pieces=[f"Annual revenue {100+n}.",f"Operating expenses {50+n}."]
            terms=["revenue","expenses"]
            if category=="three_regions":
                pieces.append(f"Interest income {20+n}.");terms.append("interest")
            rng.shuffle(pieces)
            gap=" x"*rng.randint(160,225)+" " if category!="controls" else " "
            source=gap.join(pieces)
            body=pdf(" ".join(terms),source)
            _,rows,pages=document_lines(body)
            limit=len(terms)
            picks,offsets=previous.select(rows,pages,terms,limit)
            old=[(i,offsets.get(i,0),min(len(rows[i]),offsets.get(i,0)+260)) for i in picks]
            old_coverage=previous.coverage(rows,pages,terms,old)
            new_coverage=document_coverage(body,evidence(body,limit))
            for j,result in enumerate((old_coverage,new_coverage)):
                scores[category][j]+=int(not result["not_found"] and not result["not_selected"])
    return scores

class SplitSpanTests(unittest.TestCase):
    def test_distant_matches_on_one_physical_line(self):
        body=pdf("revenue expenses","Revenue 125."+" x"*220+" Expenses 85.")
        quotes=evidence(body,2)
        self.assertIn("Revenue 125.",quotes)
        self.assertIn("Expenses 85.",quotes)
        self.assertEqual(quotes.count("L1 · Physical PDF page 1"),2)
        intervals=check_spans(body,quotes)
        self.assertGreaterEqual(intervals[1][1],intervals[0][2])
        self.assertEqual(document_coverage(body,quotes)["status"],"distributed_matches")
        self.assertEqual(document_coverage(body,evidence(body,1))["status"],"partial_matches")

    def test_multiple_alternates_and_reverse_order(self):
        for terms in ("revenue expenses interest","interest expenses revenue"):
            body=pdf(terms,"Interest 5."+" x"*180+" Revenue 20."+" y"*180+" Expenses 7.")
            quotes=evidence(body,3)
            self.assertEqual(len(check_spans(body,quotes)),3)
            self.assertEqual(document_coverage(body,quotes)["visible"],terms.split())
            self.assertEqual(document_coverage(body,quotes)["status"],"distributed_matches")

    def test_exact_span_tampering(self):
        body=pdf("revenue expenses","Revenue 125."+" x"*220+" Expenses 85.")
        quotes=evidence(body,2);first,second=quotes.splitlines()
        for bad in (first+"\n"+first,second+"\n"+first,
                    first+"\n"+second.replace("85","86"),
                    first+"\n"+second.replace("page 1","page 2")):
            with self.subTest(bad=bad),self.assertRaises(ValueError):check_spans(body,bad)
        _,lines,_=document_lines(body)
        overlap="L1 · Physical PDF page 1 · offset 1 · "+lines[0][1:261]
        with self.assertRaises(ValueError):check_spans(body,first+"\n"+overlap)

    def test_cross_line_gap_not_contiguous(self):
        body=pdf("revenue expenses","Revenue 125."+" x"*220+"\nExpenses 85.")
        spans=evidence(body,2)
        self.assertEqual(document_coverage(body,spans)["status"],"distributed_matches")
        adjacent=pdf("revenue expenses","Revenue 125.\nExpenses 85.")
        self.assertEqual(document_coverage(adjacent,evidence(adjacent,2))["status"],"contiguous_matches")

    def test_runtime_and_report_integrity(self):
        body=pdf("revenue expenses","Revenue 125."+" x"*220+" Expenses 85.")
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network")) as send:
            run=finish(rt,rt.start("document: "+body,"Surge"))
        send.assert_not_called()
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("DISTRIBUTED MATCHES",run["result"])
        self.assertIn("Expenses 85.",run["result"])
        art=run["artifacts"]
        with self.assertRaises(ValueError):
            work("report","document",body,dict(art,search=art["search"].splitlines()[0]),None,"Surge",lambda:False)

    def test_seeded_comparison(self):
        scores=benchmark()
        self.assertEqual(scores,{"separated":[0,12],"three_regions":[0,12],"controls":[12,12]})

if __name__=="__main__":print(benchmark())
