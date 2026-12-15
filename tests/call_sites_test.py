import unittest
import json
import regression as rg
from regression_test import analyze, pair
from runtime import Runtime, Store
from runtime_test import finish

OLD="def price(qty, tax=0): return qty+tax"
NEW="def price(qty, *, tax): return qty+tax"

class CallSiteTests(unittest.TestCase):
    def compare(self, caller, updated=None, before=OLD, after=NEW):
        *_, r=analyze(pair({"billing.py":before,"main.py":caller},
                          {"billing.py":after,"main.py":updated if updated is not None else caller}))
        return r

    def test_direct_alias_and_module_alias(self):
        src="from billing import price as p\nimport billing as b\nx=p(3)\ny=b.price(3, 1)\nz=p(3, tax=1)"
        r=self.compare(src)
        f=r["call_site_review"]["findings"]
        self.assertEqual([x["after_line"] for x in f],[3,4])
        self.assertEqual([x["reason"] for x in f],["missing required keyword-only argument","too many positional arguments"])
        self.assertEqual(r["call_site_review"]["matched_calls"],3)
        self.assertIn("call_site_regression",next(t for t in r["tests"] if t["path"]=="main.py")["reasons"])

    def test_shifted_and_repaired(self):
        src="from billing import price\nx=price(3)"
        r=self.compare(src,"# shifted\n"+src)
        f=r["call_site_review"]["findings"][0]
        self.assertEqual((f["before_line"],f["after_line"],f["column"]),(2,3,3))
        self.assertFalse(self.compare(src,src.replace("price(3)","price(3,tax=0)"))["call_site_review"]["findings"])
        self.assertFalse(self.compare("from billing import price\nprice()")["call_site_review"]["findings"])
        self.assertFalse(self.compare("from billing import price","from billing import price\nprice(3)")["call_site_review"]["findings"])

    def test_lexical_abstentions(self):
        samples=[
            "from billing import price\nprice=other\nprice(3)",
            "from billing import price\nif condition: price=other\nprice(3)",
            "from billing import price\nprice(*args)",
            "from billing import price\nprice(3, **kwargs)",
            "from billing import price\ndef run(price): return price(3)",
            "from billing import price\nfrom external import *\nprice(3)",
            "import billing as b\nb.price=other\nb.price(3)",
            "price(3)\nfrom billing import price",
        ]
        for src in samples:
            with self.subTest(src=src):
                self.assertFalse(self.compare(src)["call_site_review"]["findings"])
        src="from billing import price\nprice(3)"
        self.assertFalse(self.compare(src,before="@decorate\n"+OLD,after="@decorate\n"+NEW)["call_site_review"]["findings"])
        self.assertFalse(self.compare(src,before=OLD+"\nprice=other",after=NEW+"\nprice=other")["call_site_review"]["findings"])
        self.assertFalse(self.compare(src,before=OLD+"\n"+OLD,after=NEW+"\n"+NEW)["call_site_review"]["findings"])

    def test_relative_package_and_same_module(self):
        old={"pkg/__init__.py":"pass","pkg/billing.py":OLD,
             "pkg/main.py":"from .billing import price as p\np(3)",
             "local.py":OLD+"\nprice(2)"}
        new=dict(old);new["pkg/billing.py"]=NEW;new["local.py"]=NEW+"\nprice(2)"
        *_,r=analyze(pair(old,new))
        self.assertEqual([(f["path"],f["target"]) for f in r["call_site_review"]["findings"]],
                         [("local.py","local.py"),("pkg/main.py","pkg/billing.py")])

    def test_target_change_does_not_match(self):
        old={"billing.py":OLD,"other.py":OLD,"main.py":"from billing import price\nprice(3)"}
        new=dict(old);new["billing.py"]=NEW;new["other.py"]=NEW
        new["main.py"]="from other import price\nprice(3)"
        *_,r=analyze(pair(old,new))
        self.assertFalse(r["call_site_review"]["findings"])

    def test_trusted_execution_oracle(self):
        calls = ["price(3)", "price(3, 1)", "price(3, tax=1)", "price()"]
        def succeeds(definition, call):
            env={}
            exec(definition,env) # Fixed test fixture only.
            try:
                exec(call,env)
            except TypeError:
                return False
            return True
        for call in calls:
            *_,r=analyze(pair({"local.py":OLD+"\n"+call},{"local.py":NEW+"\n"+call}))
            expected=succeeds(OLD,call) and not succeeds(NEW,call)
            self.assertEqual(bool(r["call_site_review"]["findings"]),expected,call)

    def test_runtime_and_tamper(self):
        body=pair({"billing.py":OLD,"main.py":"from billing import price\nprice(3)"},
                  {"billing.py":NEW,"main.py":"from billing import price\nprice(3)"})
        p,d,b,a,r=analyze(body)
        self.assertIn("Potential unchanged caller regression",rg.render(r))
        self.assertEqual(rg.verify(p,d,b,a,r),rg.pr.digest([d,b,a,r]))
        r["call_site_review"]["findings"][0]["after_line"]=999
        with self.assertRaises(ValueError):rg.verify(p,d,b,a,r)
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        run=finish(rt,rt.start("regression-review: "+body,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("Potential unchanged caller regression",run["result"])
        self.assertEqual(len(json.loads(run["artifacts"]["regression_compare"])["call_site_review"]["findings"]),1)

    def test_nested_eager_expression_calls(self):
        src=("from billing import price\n"
             "x=print(price(3))\n"
             "y=[price(2), price(4,tax=0)]\n"
             "z=1+price(5)\n"
             "d={'total':price(7)}\n"
             "e=f'{price(8)}'\n"
             "q=price(9)+price(10)\n")
        result=self.compare(src)
        findings=result["call_site_review"]["findings"]
        self.assertEqual([x["after_line"] for x in findings],[2,3,4,5,6,7,7])
        self.assertEqual(len({(x["after_line"],x["column"]) for x in findings}),7)
        self.assertEqual(result["call_site_review"]["matched_calls"],8)

    def test_scoped_and_conditional_expressions_abstain(self):
        samples=["x=lambda: price(1)", "x=[price(i) for i in range(3)]",
                 "x=False and price(2)", "x=price(3) if flag else 0",
                 "x=((price:=other), price(3))",
                 "x=0 < price(1) < 5", "x=(price(3) for i in items)",
                 "def run(): return print(price(3))"]
        for expr in samples:
            with self.subTest(expr=expr):
                result=self.compare("from billing import price\n"+expr)
                self.assertFalse(result["call_site_review"]["findings"])

    def test_annotation_binding_and_shadowing(self):
        for declaration in ("price: object", "price: int"):
            result=self.compare("from billing import price\n"+declaration+"\nprint(price(2))")
            self.assertEqual(len(result["call_site_review"]["findings"]),1)
        for declaration in ("price: object = other","price = other","price: (price := other)"):
            self.assertFalse(self.compare("from billing import price\n"+declaration+"\nprint(price(2))")["call_site_review"]["findings"])

    def test_nested_call_oracle_and_shift(self):
        import contextlib,io
        for expr in ("print(price(3))","[price(3),price(4,tax=0)]",
                     "4+price(3)","[price(3,tax=1)]"):
            def succeeds(definition):
                env={}
                exec(definition,env) # fixed trusted fixture only
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        eval(expr,env)
                except TypeError:return False
                return True
            src="from billing import price\n"+expr
            result=self.compare(src,"# inserted\n"+src)
            found=result["call_site_review"]["findings"]
            self.assertEqual(bool(found),succeeds(OLD) and not succeeds(NEW),expr)
            for row in found:self.assertEqual((row["before_line"],row["after_line"]),(2,3))

    def test_nested_call_repair_assessment(self):
        from behavior_test import analyze as behavior_analyze, manifest
        raw=json.loads(manifest("def f(a,b): return a-b","def f(a,b): return a+b",
                                [{"args":[2,3],"expected":5}]))
        raw["before"]["files"].update({"billing.py":OLD,"caller.py":"from billing import price\nprint(price(3))"})
        raw["after"]["files"].update({"billing.py":NEW,"caller.py":"from billing import price\nprint(price(3))"})
        *_,r=behavior_analyze(json.dumps(raw))
        gate=r["repair_assessment"]
        self.assertEqual(gate["decision"],"review_static_risk")
        self.assertIn({"path":"caller.py","kind":"call_site_regression"},gate["static"]["examples"])

    def test_literal_unpacking_regression_and_safe_calls(self):
        samples = [
            ("price(*[3])", True),
            ("price(*(3,1))", True),
            ("price(**{'qty':3})", True),
            ("price(*[3], **{'tax':1})", False),
            ("price(*[], **{'qty':3, 'tax':1})", False),
            ("print(price(*[3]))", True),
            ("price(*[*(3,), *()])", True),
            ("price(**{**{'qty':3}, **{}})", True),
            ("price(**{'qty':3, 'qty':4, 'tax':1})", False),
        ]
        for expr, expected in samples:
            with self.subTest(expr=expr):
                r=self.compare("from billing import price\n"+expr)["call_site_review"]
                self.assertEqual(r["matched_calls"],1)
                self.assertEqual(bool(r["findings"]),expected)

    def test_unpacking_unknown_or_invalid_abstains(self):
        for expr in ("price(*args)", "price(*[3,*args])", "price(**kwargs)",
                     "price(**{**kwargs,'qty':3})", "price(**{key:3})",
                     "price(**{1:3})", "price(**{'qty':3}, **{'qty':4})",
                     "price(qty=3, **{'qty':4})", "price(*{3,4})",
                     "price(*'abc')", "price(**dict(qty=3))"):
            with self.subTest(expr=expr):
                r=self.compare("from billing import price\n"+expr)["call_site_review"]
                self.assertEqual(r["matched_calls"],0)
                self.assertFalse(r["findings"])

    def test_literal_dictionary_override_and_duplicate_call(self):
        r=self.compare("from billing import price\nprice(**{'qty':3, **{'qty':4}})")["call_site_review"]
        self.assertEqual(r["findings"][0]["keywords"],["qty"])
        r=self.compare("from billing import price\nprice(*[3], **{'qty':4})")["call_site_review"]
        self.assertEqual(r["matched_calls"],1)
        self.assertFalse(r["findings"]) # already incompatible before the edit

    def test_unpacking_oracle_matrix(self):
        import ast
        import call_sites
        import call_compat
        import inspect
        from itertools import product
        # Only the fixed, trusted test expressions are executed, not user source.
        pos=("*[]","*(3,)","*[3,4]","*[*(3,), *[4]]")
        kw=("**{}", "**{'qty':3}", "**{'tax':1}", "**{'qty':3,'tax':1}",
            "**{**{'qty':3}, 'qty':4}", "**{'unknown':1}")
        checked=0
        for left,right in product(pos,kw):
            expr=f"price({left}, {right})"
            call=ast.parse(expr,mode="eval").body
            shape=call_sites.call_shape(call)
            self.assertIsNotNone(shape)
            for definition in (OLD,NEW,"def price(qty, /, **kwargs): return qty"):
                env={}
                exec(definition,env)
                # Use actual Python argument binding on the trusted expression.
                def bind(*a,**k):
                    return inspect.signature(env["price"]).bind(*a,**k)
                try:
                    eval(expr,{"price":bind})
                    accepts=True
                except TypeError:
                    accepts=False
                # Get the exact project-review signature representation.
                import regression
                snap=regression.analyze({"files":{"local.py":definition},"external":[],"changed":[]})
                signature=snap["public"]["local.py"][0][2]
                self.assertEqual(call_compat.rejection(signature,*shape) is None,accepts,(expr,definition))
                checked+=1
        self.assertEqual(checked,72)

    def test_unpacking_shifted_call_and_changed_call(self):
        src="from billing import price\nresult=price(*[3])"
        r=self.compare(src,"# shift\n"+src)["call_site_review"]
        self.assertEqual((r["findings"][0]["before_line"],r["findings"][0]["after_line"]),(2,3))
        self.assertFalse(self.compare(src,src.replace("*[3]","*[3], tax=0"))["call_site_review"]["findings"])

    def test_unpacking_gate_and_runtime(self):
        from behavior_test import analyze as behavior_analyze, manifest
        caller="from billing import price\nresult=price(*[3])"
        raw=json.loads(manifest("def f(a,b): return a-b","def f(a,b): return a+b",
                                [{"args":[2,3],"expected":5}]))
        raw["before"]["files"].update({"billing.py":OLD,"caller.py":caller})
        raw["after"]["files"].update({"billing.py":NEW,"caller.py":caller})
        *_,r=behavior_analyze(json.dumps(raw))
        self.assertEqual(r["repair_assessment"]["decision"],"review_static_risk")
        body=pair({"billing.py":OLD,"caller.py":caller},{"billing.py":NEW,"caller.py":caller})
        rt=Runtime(Store(":memory:"));self.addCleanup(rt.pool.shutdown)
        run=finish(rt,rt.start("regression-review: "+body,"Aqua"))
        self.assertEqual(run["state"],"complete",run)
        self.assertEqual(run["model_calls"],0)
        self.assertIn("Potential unchanged caller regression",run["result"])

    def test_unpacking_end_to_end_oracle(self):
        from itertools import product
        pos=("*[]","*(3,)","*[3,4]","*[*(3,), *[4]]")
        kw=("**{}", "**{'qty':3}", "**{'tax':1}", "**{'qty':3,'tax':1}",
            "**{**{'qty':3}, 'qty':4}", "**{'unknown':1}")
        def succeeds(definition, expression):
            env={}
            exec(definition,env) # fixed trusted fixtures only
            try:eval(expression,env);return True
            except TypeError:return False
        positives=0
        for left,right in product(pos,kw):
            expr=f"price({left}, {right})"
            expected=succeeds(OLD,expr) and not succeeds(NEW,expr)
            r=self.compare("from billing import price\n"+expr)["call_site_review"]
            self.assertEqual(r["matched_calls"],1)
            self.assertEqual(bool(r["findings"]),expected,expr)
            positives+=expected
        self.assertEqual(positives,5)
