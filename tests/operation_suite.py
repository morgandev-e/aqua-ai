"""Run regression tests and require actual successful runtime dispatch of all operations.
Model and Crossref tests use controlled fixtures, never paid calls.
Run with PYTHONPATH=core:tests python tests/operation_suite.py.
"""
import unittest, runtime, skills, collections
seen=collections.Counter()
original=skills.work
def observe(*args,**kw):
    result=original(*args,**kw)
    seen[args[0]]+=1
    return result
runtime.Runtime.__init__.__defaults__=(None,observe,False,())
skills.work=observe
original_research=runtime.research
def research(*args,**kw):
    result=original_research(*args,**kw)
    seen[args[0]]+=1
    return result
runtime.research=research
modules='knowledge_test knowledge_http runtime_test advanced intelligence2_test evidence_test document_probe_test provider_readiness_test public_web_test public_relevance_test research_integrity_test research_relevance_test flow_check_test document_context_test document_proximity_test document_coverage_test document_split_span_test document_budget_test document_page_audit_test claim_review_test claim_units_test claim_context_test claim_selection_test statements_test statement_source_test engineering_test repair_properties_test project_review_test regression_test engineering_compat_test call_sites_test call_alias_test call_reexport_test behavior_test repair_gate_test portfolio_test valuation_test forecast_test peers_test buyout_test merger_test securities_test monte_carlo_test market_risk_test portfolio_quant_test portfolio_lab_test validation_lab_test strategy_lab_test encryption_test release_test device_test sync_test device_document_test device_page_session_test network_activity_test brand_test run_limit_test visuals_test fixes_test fallback_test network_views_static_test public_api_test live_data_test'.split()
suite=unittest.defaultTestLoader.loadTestsFromNames(modules)
r=unittest.TextTestRunner(verbosity=1).run(suite)
print('Observed successful dispatches:',len(seen),'Missing:',sorted(set(skills.ROLES)-seen.keys()))
missing=set(skills.ROLES)-seen.keys()
for name in sorted(skills.ROLES): print(f"{name}: {seen[name]} successful observed dispatch(es)")
raise SystemExit(not r.wasSuccessful() or bool(missing))
