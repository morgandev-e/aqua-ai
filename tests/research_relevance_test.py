"""Controlled title-matching examples. No live web or model requests."""
import json
import unittest
from unittest.mock import patch
import network
from research_integrity_test import academic
from runtime import Runtime,Store
from runtime_test import finish

# Expected labels represent deliberately simple synthetic topic/title pairs.
CASES=[
 ("solar panels", "Solar panels in tropical regions",True),
 ("solar panels", "Solar cycles and magnetic storms",False),
 ("solar panels", "Composite panels for aircraft",False),
 ("solar panels", "Solar panel efficiency at high temperatures",True),
 ("battery storage", "Batteries and storage capacity",True),
 ("battery storage", "Storage systems for archival media",False),
 ("boxes shipping", "Cardboard box shipping resistance",True),
 ("credit risk models", "Credit risk assessment",True),
 ("credit risk models", "Credit cards and reward programs",False),
 ("credit risk models", "Climate risk in coastal regions",False),
 ("credit risk models", "Credit risk model comparisons",True),
 ("portfolio risk models validation", "Validation of portfolio risk models",True),
 ("portfolio risk models validation", "Portfolio risk estimation",False),
 ("portfolio risk models validation", "Portfolio risk model comparison",True),
 ("neural network", "Neural networks for segmentation",True),
 ("neural network", "Neural signaling in insects",False),
 ("water", "Effects of water on seeds",True),
 ("water", "Drought effects on seeds",False),
 ("the and of", "The history of economics",False),
 ("solar solar panels", "Solar panel manufacturing",True),
]

class ResearchRelevance(unittest.TestCase):
    def test_fixture_matrix(self):
        for topic,title,expected in CASES:
            with self.subTest(topic=topic,title=title):
                result=network.topic_coverage(network.topic_terms(topic),title)
                self.assertEqual(result["passes"],expected)
                self.assertEqual(set(result["matched"])|set(result["missing"]),network.topic_terms(topic))
                self.assertFalse(set(result["matched"])&set(result["missing"]))

    def test_surface_variants_and_unicode(self):
        for topic,title in (("boxes shipping","Box shipping"),("box shipping","Boxes shipping"),
                            ("battery storage","BATTERIES storage"),("batteries storage","Battery storage"),
                            ("ＣＲＥＤＩＴ risk","Credit risk")):
            self.assertTrue(network.topic_coverage(network.topic_terms(topic),title)["passes"],(topic,title))
        self.assertFalse(network.topic_coverage(network.topic_terms("risk"),"brisk demand")["passes"])

    def test_partial_report_and_order(self):
        topic="credit risk models"
        a=academic("10.1234/a","Credit market risk")
        b=academic("10.1234/b","Credit risk models")
        c=academic("10.1234/c","Credit cards for students")
        with patch("network.transfer",side_effect=[{"message":{"items":[a,b,c]}},{"message":a},{"message":b}]) as send:
            raw=network.research("web",topic,{},lambda:False)
            verified=network.research("citations",topic,{"web":raw},lambda:False)
            report=network.research("evidence",topic,{"web":raw,"citations":verified},lambda:False)
        self.assertEqual(send.call_count,3)
        self.assertEqual([x["doi"] for x in json.loads(raw)],["10.1234/a","10.1234/b"])
        self.assertIn("Lexical topic coverage: 2/3; matched: credit, risk; missing: models",report)
        self.assertIn("Lexical topic coverage: 3/3",report)
        self.assertIn("not semantic relevance",report)
        self.assertNotIn("10.1234/c",report)

    def test_weak_saved_record_blocked_before_dispatch(self):
        weak=network.record(academic("10.1234/a","Solar cycles and magnetic storms"))
        with patch("network.transfer") as send:
            with self.assertRaises(ValueError):
                network.research("citations","solar panels",{"web":json.dumps([weak])},lambda:False)
            send.assert_not_called()

    def test_stopword_only_no_request_and_all_weak(self):
        with patch("network.transfer") as send:
            with self.assertRaises(ValueError):
                network.research("web","the and of",{},lambda:False)
            send.assert_not_called()
        with patch("network.transfer",return_value={"message":{"items":[academic("10.1234/a","Solar storms")]}}) as send:
            with self.assertRaisesRegex(ValueError,"lexical topic coverage"):
                network.research("web","solar panels",{},lambda:False)
            self.assertEqual(send.call_count,1)

    def test_runtime_approval_and_request_count(self):
        a=academic("10.1234/a","Solar panel efficiency")
        b=academic("10.1234/b","Solar cycles")
        rt=Runtime(Store(":memory:"),web=True);self.addCleanup(rt.pool.shutdown)
        q="web: solar panels"
        with patch("network._send",side_effect=[{"message":{"items":[a,b]}},{"message":a}]) as send:
            p=rt.preview(q,"Surge")
            self.assertEqual(p["calls"],4)
            send.assert_not_called()
            run=finish(rt,rt.start(q,"Surge",ticket=p["ticket"]))
            self.assertEqual(run["state"],"complete",run)
            self.assertEqual(run["model_calls"],0)
            self.assertEqual(send.call_count,2)
            self.assertIn("Lexical topic coverage: 2/2",run["result"])
            self.assertNotIn("Solar cycles",run["result"])

    def test_markup_and_semantic_limit(self):
        # Matching words alone cannot verify a claim or disambiguate negation.
        r=network.record(academic("10.1234/a","Solar panels do not work: `claim` & ![example]"))
        data=json.dumps([r])
        report=network.research("evidence","solar panels",{"web":data,"citations":data},lambda:False)
        self.assertIn("not semantic relevance",report)
        self.assertIn("Publication metadata only",report)
        self.assertIn(r"\`claim\`",report)
        self.assertIn(r"\!\[example\]",report)
