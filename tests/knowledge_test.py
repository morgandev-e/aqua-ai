"""Offline acceptance tests: actual runtime dispatch, no paid calls, no model."""
import unittest
import random
from decimal import Decimal
from unittest.mock import patch
from runtime_test import finish
from runtime import Runtime, Store
from skills import plan, ROLES, work
import knowledge
from providers import ExternalAdapter

class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.rt=Runtime(Store(":memory:"))
        self.addCleanup(self.rt.pool.shutdown)
    def run_job(self, q, mode="Aqua"):
        p=self.rt.preview(q,mode,external=True)
        self.assertFalse(p["usesModel"])
        self.assertFalse(p["destination"])
        self.assertEqual(p["calls"],0)
        r=finish(self.rt,self.rt.start(q,mode))
        self.assertEqual(r["state"],"complete",r)
        self.assertEqual(r["model_calls"],0)
        self.assertEqual(len(r["events"]),1)
        return r["result"]

    def test_every_knowledge_card_retrievable(self):
        for card in knowledge.CARDS:
            with self.subTest(topic=card["title"]):
                out=knowledge.library(card["title"])
                self.assertIn(card["note"],out)
                for src in card["sources"]:
                    self.assertIn(knowledge.SOURCES[src]["url"],out)
                self.assertEqual(plan("What is "+card["title"]+"?","Surge")[0],"knowledge")
    def test_broad_curriculum_and_finance(self):
        self.assertGreaterEqual(len(knowledge.CARDS),80)
        self.assertGreaterEqual(len(knowledge.DOMAINS),20)
        self.assertGreaterEqual(sum(c["domain"]=="finance" for c in knowledge.CARDS),35)
        self.assertIn("Physics",self.run_job("knowledge: subjects"))
        self.assertIn("Hedge Funds",self.run_job("knowledge: finance"))
        self.assertIn("P(1+r/m)",self.run_job("What is compound interest?"))
        self.assertIn("no live research",self.run_job("What is plate tectonics?"))
        self.assertIn("No matching local note",self.run_job("knowledge: obscure nonsensical topic"))
    def test_identity(self):
        x=self.run_job("Who are you?")
        self.assertIn("Morgan",x)
        self.assertIn("Primary specialty: Finance",x)
        self.assertIn("221 notes",x)
        self.assertIn("not loaded",x)
        self.assertIn("2 local worker slots",x)
        self.assertIn("Finance",self.run_job("Hello"))
    def test_do_not_capture_complex_or_live_requests(self):
        for q in ["What is the current price of Apple stock?","Explain whether I should buy stocks today","What is the current rate of inflation?","What are my legal rights?","What is the best hedge fund this year?","Don't tell me about compound interest"]:
            self.assertEqual(plan(q,"Deep")[0],"answer")
    def test_finance_tool(self):
        cases=[
            ("compound 1000 5 10 1","1,628.89"),
            ("compound 1000 0 10 12","1,000.00"),
            ("simple 1200 5 2","1,320.00"),
            ("present 121 10 2","100.00"),
            ("margin 200 50","25.00%"),
            ("npv 10 -100 110","0.00"),
            ("working-capital 900 350","550.00")]
        for command, expected in cases:
            with self.subTest(command=command):
                self.assertIn(expected,self.run_job("finance: "+command))
        self.assertIn("No market data",self.run_job("finance: help"))
    def test_finance_known_answers_randomized(self):
        rng=random.Random(1832)
        for _ in range(150):
            revenue=rng.randint(1,10000)*100
            percent=rng.randint(-90,90)
            profit=revenue*percent//100
            self.assertIn(f"{Decimal(percent):,.2f}%",knowledge.finance(f"margin {revenue} {profit}"))
            p=rng.randint(1,10000)
            n=rng.randint(1,30)
            self.assertIn(f"{Decimal(p):,.2f} currency units",knowledge.finance(f"compound {p} 0 {n} 12"))
    def test_invalid_finance_input(self):
        for q in ["margin 0 1","compound 1 5 500 1","compound 1 5 100 365","compound 1 5 1 0","present 100 -100 3","npv 10 -1","simple 1 NaN 2","margin 10 2;bad","shell ls"]:
            with self.subTest(q=q),self.assertRaises(ValueError):
                knowledge.finance(q)
    def testNoNetwork(self):
        a=ExternalAdapter("groq","fixture",["text","reasoning"],"synthetic-secret")
        self.rt.adapters=[a]
        with patch("providers.transfer",side_effect=AssertionError("no egress")),patch("network.transfer",side_effect=AssertionError("no egress")):
            self.run_job("knowledge: stocks")
            self.run_job("finance: margin 100 20")
    def test_model_persona_no_owner(self):
        class Fake:
            def generate(self,role,request,limit,stop):
                assert "Aqua" in role and "Morgan" not in role
                assert "knowledge seed" not in role.lower()
                return "I can explain that."
        self.assertEqual(work("answer","answer","Hello",{},Fake(),"Surge",None),"I can explain that.")
if __name__=="__main__":
    unittest.main()
