"""Seeded retrieval comparison against a frozen checkpoint 34 ranker."""
import random
import re
import unittest
from unittest.mock import patch
import document_rank as current
import document_rank_checkpoint34 as previous
from document_probe_test import pdf
from specialists import evidence,check_spans
from runtime import Runtime,Store
from runtime_test import finish

def result(rank,lines,terms,limit):
    picks,offsets=rank.select(lines,list(range(len(lines))),terms,limit)
    return [lines[i][offsets.get(i,0):offsets.get(i,0)+260] for i in picks]

def benchmark():
    rng=random.Random(35035)
    scores={k:[0,0] for k in ("proximity","duplicate","short_number","long_line")}
    for i in range(12):
        a,b=[("annual","revenue"),("operating","expenses"),("interest","income")][i%3]
        distractor=f"{a} {a} {a}: notes on separate items and revisions; {b} {b} {b}."
        target=f"This report reviews the {a} {b} earned by the business over the entire reporting period, amount {125+i}."
        rows=[distractor,target];rng.shuffle(rows)
        for j,m in enumerate((previous,current)):
            scores["proximity"][j]+=int(target in result(m,rows,[a,b],1))
        target=f"{a.title()} {b} were {45+i}."
        rows=[f"{a.title()} {b}"]*3+[target];rng.shuffle(rows)
        for j,m in enumerate((previous,current)):
            scores["duplicate"][j]+=int(target in result(m,rows,[a,b],2))
        # Checkpoint 34's term extraction excluded short numeric terms.
        chosen=rng.randrange(1,5)
        rows=[f"Section {n} annual fee {100+n}" for n in range(1,5)];rng.shuffle(rows)
        target=f"Section {chosen} annual fee {100+chosen}"
        scores["short_number"][0]+=int(target in result(previous,rows,["section","annual","fee"],1))
        scores["short_number"][1]+=int(target in evidence(pdf(f"Section {chosen} annual fee",*rows),1))
        label=f"{a.title()} {b} was {125+i}."
        line=f"{a} "+"x "*45+f"{b} "+"y "*180+label
        for j,m in enumerate((previous,current)):
            scores["long_line"][j]+=int(label in result(m,[line],[a,b],1)[0])
    return scores

class DocumentProximityTests(unittest.TestCase):
    def test_tight_phrase_beats_scattered_repetitions(self):
        b=pdf("annual revenue","Annual annual annual: unrelated information; revenue revenue revenue.",
              "This report discusses the annual revenue over the full fiscal year, reported as 125.")
        x=evidence(b,1)
        self.assertIn("Physical PDF page 2",x);check_spans(b,x)

    def test_repeated_headings_do_not_consume_all_budget(self):
        b=pdf("operating expenses","Operating expenses","Operating expenses","Operating expenses were 45.")
        r=evidence(b,2)
        self.assertIn("were 45.",r);check_spans(b,r)

    def test_numeric_tokens_exact_and_short(self):
        b=pdf("section 2 annual fee","Section 20 annual fee 999","Section 1 annual fee 25","Section 2 annual fee 45")
        r=evidence(b,1)
        self.assertIn("Section 2 annual fee 45",r);check_spans(b,r)
        self.assertNotIn("Section 20",r)

    def test_late_compact_excerpt_offsets(self):
        target="Annual revenue was 125."
        b=pdf("annual revenue","annual "+"x "*45+"revenue "+"y "*180+target)
        r=evidence(b,1)
        self.assertIn(target,r);self.assertNotIn("offset 0",r);check_spans(b,r)

    def test_runtime_and_unchanged_provenance(self):
        b=pdf("Section 2 annual fee", "Section 1 annual fee 25","Section 2 annual fee 45")
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        with patch("network._send",side_effect=AssertionError("No network")) as send:
            run=finish(rt,rt.start("document: "+b,"Surge"))
        self.assertEqual(run["state"],"complete",run)
        self.assertIn("Section 2 annual fee 45",run["result"])
        self.assertEqual(run["model_calls"],0)
        check_spans(b,run["artifacts"]["search"])
        send.assert_not_called()

    def test_seeded_comparison(self):
        scores=benchmark()
        self.assertTrue(all(v[1]==12 for v in scores.values()),scores)
        self.assertGreater(sum(v[1] for v in scores.values()),sum(v[0] for v in scores.values()))
        self.assertTrue(all(b>=a for a,b in scores.values()),scores)

if __name__=="__main__":print(benchmark())
