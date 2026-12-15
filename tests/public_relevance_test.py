"""Fixed public-search fixtures. No external requests, page fetches or models."""
import json
import os
import unittest
from unittest.mock import patch
import public_web as web
import public_web_checkpoint47 as prior
import network
from runtime import Runtime,Store
from runtime_test import finish

TOPICS=[
    ("solar panels","Solar panel efficiency","Solar flares"),
    ("credit risk models","Credit risk model evaluation","Credit cards"),
    ("battery storage","Batteries and storage","Battery toys"),
    ("water quality testing","Water quality tests and testing","Water parks"),
    ("portfolio risk forecasting","Portfolio risk forecasting","Portfolio design"),
    ("neural network compression","Neural network compression","Neural pathways"),
    ("supply chain resilience","Supply chain resilience","Supply stores"),
    ("urban housing affordability","Urban housing affordability","Urban gardening"),
    ("soil moisture sensors","Soil moisture sensors","Soil nutrients"),
    ("electric vehicle charging","Electric vehicle charging","Electric guitars"),
    ("heat pump efficiency","Heat pump efficiency","Heat waves"),
    ("wind turbine maintenance","Wind turbine maintenance","Wind instruments"),
    ("public transit accessibility","Public transit accessibility","Public parks"),
    ("water filtration membranes","Water filtration membranes","Water sports"),
    ("marine habitat restoration","Marine habitat restoration","Marine tourism"),
    ("data encryption performance","Data encryption performance","Data entry"),
]

def row(i,title,snippet="Overview and background."):
    return dict(url=f"https://example.org/page{i}",title=title,description=snippet)

def fixture(rows):
    return {"web":{"results":rows}}

class PublicRelevanceTests(unittest.TestCase):
    def test_rank_benchmark(self):
        before=after=0
        for i,(query,good,weak) in enumerate(TOPICS):
            # Four relevant-first controls, twelve deliberately weak-first sets.
            rows=[row(1,weak),row(2,"Unrelated introduction"),row(3,"Background"),row(4,"General news")]
            rows.insert(0 if i%4==0 else 1+i%4,row(0,good))
            data=fixture(rows)
            base=prior.gather(data)
            ranked=web.ranked_discovery(web.gather(data),query)
            before+=base[0]["url"].endswith("/page0")
            after+=ranked[0]["row"]["url"].endswith("/page0")
            self.assertCountEqual([r["row"] for r in ranked],base)
        self.assertEqual((before,after),(4,16))

    def test_title_tie_and_provider_order(self):
        rows=web.gather(fixture([row(1,"Overview","Solar panels"),row(2,"Solar panels"),
                                 row(3,"Solar panels"),row(4,"Solar cycles")]))
        ranked=web.ranked_discovery(rows,"solar panels")
        self.assertEqual([x["rank"] for x in ranked],[2,3,1,4])
        self.assertEqual(len(ranked[2]["combined"]["matched"]),2)
        self.assertEqual(len(ranked[2]["title"]["matched"]),0)

    def test_combined_title_snippet_and_word_boundary(self):
        rows=web.gather(fixture([row(1,"Credit","Risk models"),row(2,"Brisk markets","Credit cards"),
                                 row(3,"Risky lending","Models")]))
        ranked=web.ranked_discovery(rows,"credit risk models")
        self.assertEqual(ranked[0]["combined"]["matched"],["credit","models","risk"])
        self.assertEqual(ranked[1]["combined"]["missing"],["models","risk"])
        self.assertFalse(ranked[1]["combined"]["passes"])

    def test_no_terms_and_synonym_retained(self):
        rows=web.gather(fixture([row(1,"Photovoltaic cells"),row(2,"Solar panels")]))
        self.assertEqual([r["rank"] for r in web.ranked_discovery(rows,"the and of")],[1,2])
        self.assertEqual(len(web.ranked_discovery(rows,"solar panels")),2)

    def test_repeat_detection(self):
        rows=web.gather(fixture([row(1,"First","Ｓｏｌａｒ PANELS"),row(2,"Second","solar   panels"),row(3,"Third","solar panel efficiency")]))
        ranked=web.ranked_discovery(rows,"solar panels")
        self.assertEqual({r["rank"] for r in ranked if r["repeated_snippet"]},{1,2})

    def test_runtime_report_order_and_request_limit(self):
        data=fixture([row(1,"Solar cycles"),row(2,"Solar panel efficiency","Solar panels"),row(3,"Alternative","Solar panels")])
        rt=Runtime(Store(":memory:"),web=True)
        self.addCleanup(rt.store.db.close)
        self.addCleanup(rt.pool.shutdown)
        query="public-web: solar panels"
        with patch.dict(os.environ,{"AQUA_BRAVE_KEY":"synthetic-search-key"}):
            with patch("network._send",return_value=data) as send:
                plan=rt.preview(query,"Surge")
                send.assert_not_called()
                result=finish(rt,rt.start(query,ticket=plan["ticket"]))
                self.assertEqual(send.call_count,1)
        self.assertEqual(result["state"],"complete",result)
        self.assertEqual(result["model_calls"],0)
        text=result["result"]
        self.assertLess(text.index("Solar panel efficiency"),text.index("Solar cycles"))
        self.assertIn("low lexical coverage",text)
        self.assertIn("Repeated normalized snippet; not independent support",text)
        self.assertIn("not semantic relevance, credibility or fact verification",text)
        self.assertIn("did not open these pages",text)

    def test_report_mismatch_and_query_binding(self):
        data=fixture([row(1,"Solar panels")])
        with patch("network.transfer",return_value=data):
            with patch.dict(os.environ,{"AQUA_BRAVE_KEY":"synthetic-search-key"}):
                raw=network.research("public_search","solar panels",{},lambda:False)
        args={"public_search":raw,"public_validate":raw}
        changed=json.loads(raw);changed["rows"][0]["snippet"]="changed"
        with self.assertRaises(ValueError):
            network.research("public_report","solar panels",dict(args,public_validate=json.dumps(changed)),lambda:False)
        with self.assertRaises(ValueError):
            network.research("public_report","wind turbines",args,lambda:False)

    def test_matching_negation_not_claim_verification(self):
        rows=web.gather(fixture([row(1,"Solar panels do not work"),row(2,"Solar panels work")]))
        ranked=web.ranked_discovery(rows,"solar panels")
        self.assertTrue(all(r["combined"]["passes"] for r in ranked))
        self.assertEqual([r["rank"] for r in ranked],[1,2])

if __name__=="__main__": unittest.main()
