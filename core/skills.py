import ast
import os
import collections
import hashlib
import json
import math
import operator
import re
from decimal import Decimal, localcontext
from fractions import Fraction
from html.parser import HTMLParser

import coding
import specialists
import knowledge
import statements
import statement_source
import claim_review
import code_review
import code_repair
import project_review
import regression
import behavior
import portfolio
import valuation
import forecast
import peers
import buyout
import merger
import release_check
import securities
import monte_carlo
import market_risk
import portfolio_quant
import portfolio_lab
import validation_lab
import strategy_lab
import capabilities
import handoff
import live_data
import visuals
from router import capability, classify, validate

from catalog import AGENCY, RECORDS, ROOT

# Registry is the authority. Every entry is a narrow function, never an imported prompt.
MODEL_STEPS = {"answer", "review", "revise", "implement", "repair"}
ROLES = {
    "compose": ("engineering.backend", "Arithmetic function writer"),
    "check_formula": ("quality.code", "Example verifier"),
    "contract": ("engineering.system", "Function contract designer"),
    "examples": ("quality.code", "Example collector"),
    "implement": ("engineering.backend", "Python function writer"),
    "evaluate": ("quality.code", "Arithmetic contract checker"),
    "repair": ("debug.patch", "Function repair"),
    "retest": ("quality.integration", "Regression verifier"),
    "logic": ("intelligence.dependencies", "Deduction analyst"),
    "table": ("documents.tables", "Table reconciler"),
    "brief": ("intelligence.plan", "Requirements planner"),
    "design": ("design.systems", "Interface designer"),
    "patterns": ("research.ui", "Design reference researcher"),
    "build": ("engineering.frontend", "Calculator builder"),
    "tests": ("quality.integration", "Artifact contract tester"),
    "package": ("creation.export", "Offline HTML packager"),
    "recheck": ("quality.code", "Syntax regression checker"),
    "claim_intake": ("research.sources", "Claim evidence intake"),
    "claim_extract": ("research.sources", "Exact numeric source extraction"),
    "claim_compare": ("research.validation", "Comparable claim analysis"),
    "claim_verify": ("quality.evidence", "Claim comparison verifier"),
    "claim_report": ("creation.reports", "Claim evidence report"),
    "public_search": ("research.sources", "Public web discovery"),
    "public_validate": ("research.validation", "Discovery record validator"),
    "public_report": ("research.citations", "Source discovery report"),
    "web": ("research.academic", "Crossref researcher"),
    "citations": ("research.validation", "DOI metadata checker"),
    "evidence": ("research.citations", "Citation editor"),
    "plan": ("intelligence.plan", "Bounded planner"),
    "search": ("research.sources", "Source locator"),
    "access": ("design.access", "Accessibility reviewer"),
    "syntax": ("engineering.backend", "Python analyst"),
    "diagnose": ("debug.reproduce", "Reproduction triage"),
    "verify": ("quality.evidence", "Independent checker"),
    "lookup": ("knowledge.index", "Catalog researcher"),
    "document": ("documents.intake", "Document analyst"),
    "math": ("documents.math", "Calculator"),
    "graph": ("creation.charts", "Chart editor"),
    "report": ("creation.reports", "Report composer"),
    "map": ("tools.registry", "Coordinate plotter"),
    "policy": ("security.permissions", "Scope reviewer"),
    "manifest": ("operations.projects", "Architecture guide"),
    "knowledge": ("knowledge.index", "Knowledge librarian"),
    "finance": ("documents.math", "Financial scenario calculator"),
    "statement_intake": ("documents.intake", "Financial statement intake"),
    "statement_analyze": ("documents.math", "Financial statement analyst"),
    "statement_verify": ("quality.evidence", "Financial reconciliation verifier"),
    "statement_report": ("creation.reports", "Financial statement report"),
    "source_extract": ("documents.intake", "Financial source extractor"),
    "source_verify": ("quality.evidence", "Financial source verifier"),
    "source_report": ("research.citations", "Source candidate reviewer"),
    "source_bind": ("documents.tables", "Approved source mapper"),
    "code_scan": ("engineering.backend", "Python static reviewer"),
    "code_review_verify": ("quality.code", "Static finding checker"),
    "code_review_report": ("creation.reports", "Code review report"),
    "repair_intake": ("engineering.system", "Repair contract intake"),
    "repair_baseline": ("debug.reproduce", "Behavioral reproduction"),
    "repair_search": ("debug.patch", "Bounded repair search"),
    "repair_verify": ("quality.code", "Independent repair verifier"),
    "repair_report": ("creation.reports", "Patch report"),
    "project_inventory": ("engineering.system", "Project inventory analyst"),
    "project_scan": ("debug.reproduce", "Multi-file static reviewer"),
    "project_dependencies": ("engineering.system", "Dependency and impact analyst"),
    "project_verify": ("quality.integration", "Graph integrity verifier"),
    "project_report": ("creation.reports", "Project review composer"),
    "regression_intake": ("engineering.system", "Snapshot change classifier"),
    "regression_before": ("debug.reproduce", "Baseline snapshot analyst"),
    "regression_after": ("engineering.backend", "Candidate snapshot analyst"),
    "regression_compare": ("debug.patch", "Regression triage specialist"),
    "regression_verify": ("quality.integration", "Change evidence verifier"),
    "regression_report": ("quality.code", "Regression test planner"),
    "behavior_intake": ("engineering.system", "Behavior contract intake"),
    "behavior_before": ("debug.reproduce", "Baseline behavior evaluator"),
    "behavior_after": ("engineering.backend", "Candidate behavior evaluator"),
    "behavior_verify": ("quality.integration", "Independent behavior verifier"),
    "behavior_report": ("quality.code", "Behavioral regression reporter"),
    "normal_risk_intake": ("documents.intake", "Normal-return tail risk intake"),
    "normal_risk_analyze": ("documents.math", "Normal-return tail risk analyst"),
    "normal_risk_verify": ("quality.evidence", "Normal-return tail risk verifier"),
    "normal_risk_report": ("creation.reports", "Normal-return tail risk reporter"),
    "forward_intake": ("documents.intake", "Forward and futures intake"),
    "forward_analyze": ("documents.math", "Forward and futures analyst"),
    "forward_verify": ("quality.evidence", "Forward and futures verifier"),
    "forward_report": ("creation.reports", "Forward and futures reporter"),
    "swap_intake": ("documents.intake", "Interest-rate swap intake"),
    "swap_analyze": ("documents.math", "Interest-rate swap analyst"),
    "swap_verify": ("quality.evidence", "Interest-rate swap verifier"),
    "swap_report": ("creation.reports", "Interest-rate swap reporter"),
    "correlated_mc_intake": ("documents.intake", "Correlated Monte Carlo intake"),
    "correlated_mc_analyze": ("documents.math", "Correlated Monte Carlo analyst"),
    "correlated_mc_verify": ("quality.evidence", "Correlated Monte Carlo verifier"),
    "correlated_mc_report": ("creation.reports", "Correlated Monte Carlo reporter"),
    "frontier_intake": ("documents.intake", "Efficient frontier intake"),
    "frontier_analyze": ("documents.math", "Efficient frontier analyst"),
    "frontier_verify": ("quality.evidence", "Efficient frontier verifier"),
    "frontier_report": ("creation.reports", "Efficient frontier reporter"),
    "attribution_intake": ("documents.intake", "Euler risk attribution intake"),
    "attribution_analyze": ("documents.math", "Euler risk attribution analyst"),
    "attribution_verify": ("quality.evidence", "Euler risk attribution verifier"),
    "attribution_report": ("creation.reports", "Euler risk attribution reporter"),
    "stress_intake": ("documents.intake", "Portfolio stress regime intake"),
    "stress_analyze": ("documents.math", "Portfolio stress regime analyst"),
    "stress_verify": ("quality.evidence", "Portfolio stress regime verifier"),
    "stress_report": ("creation.reports", "Portfolio stress regime reporter"),
    "gbm_intake": ("documents.intake", "Geometric Brownian price simulation intake"),
    "gbm_analyze": ("documents.math", "Geometric Brownian price simulation analyst"),
    "gbm_verify": ("quality.evidence", "Geometric Brownian price simulation verifier"),
    "gbm_report": ("creation.reports", "Geometric Brownian price simulation reporter"),
    "ratio_opt_intake": ("documents.intake", "Sharpe and Sortino grid optimization intake"),
    "ratio_opt_analyze": ("documents.math", "Sharpe and Sortino grid optimization analyst"),
    "ratio_opt_verify": ("quality.evidence", "Sharpe and Sortino grid optimization verifier"),
    "ratio_opt_report": ("creation.reports", "Sharpe and Sortino grid optimization reporter"),
    "backtest_intake": ("documents.intake", "Chronological portfolio backtest intake"),
    "backtest_analyze": ("documents.math", "Chronological portfolio backtest analyst"),
    "backtest_verify": ("quality.evidence", "Chronological portfolio backtest verifier"),
    "backtest_report": ("creation.reports", "Chronological portfolio backtest reporter"),
    "capm_intake": ("documents.intake", "CAPM regression intake"),
    "capm_analyze": ("documents.math", "CAPM regression analyst"),
    "capm_verify": ("quality.evidence", "CAPM regression verifier"),
    "capm_report": ("creation.reports", "CAPM regression reporter"),
    "cost_optimizer_intake": ("documents.intake", "Cost Optimizer intake"),
    "cost_optimizer_analyze": ("documents.math", "Cost Optimizer analyze"),
    "cost_optimizer_verify": ("quality.evidence", "Cost Optimizer verify"),
    "cost_optimizer_report": ("creation.reports", "Cost Optimizer report"),
    "robust_covariance_intake": ("documents.intake", "Robust Covariance intake"),
    "robust_covariance_analyze": ("documents.math", "Robust Covariance analyze"),
    "robust_covariance_verify": ("quality.evidence", "Robust Covariance verify"),
    "robust_covariance_report": ("creation.reports", "Robust Covariance report"),
    "threshold_rebalance_intake": ("documents.intake", "Threshold Rebalance intake"),
    "threshold_rebalance_analyze": ("documents.math", "Threshold Rebalance analyze"),
    "threshold_rebalance_verify": ("quality.evidence", "Threshold Rebalance verify"),
    "threshold_rebalance_report": ("creation.reports", "Threshold Rebalance report"),
    "regime_diagnostics_intake": ("documents.intake", "Regime Diagnostics intake"),
    "regime_diagnostics_analyze": ("documents.math", "Regime Diagnostics analyze"),
    "regime_diagnostics_verify": ("quality.evidence", "Regime Diagnostics verify"),
    "regime_diagnostics_report": ("creation.reports", "Regime Diagnostics report"),
    "strategy_compare_intake": ("documents.intake", "Strategy Compare intake"),
    "strategy_compare_analyze": ("documents.math", "Strategy Compare analyze"),
    "strategy_compare_verify": ("quality.evidence", "Strategy Compare verify"),
    "strategy_compare_report": ("creation.reports", "Strategy Compare report"),
    "walk_forward_intake": ("documents.intake", "Walk Forward intake"),
    "walk_forward_analyze": ("documents.math", "Walk Forward analyze"),
    "walk_forward_verify": ("quality.evidence", "Walk Forward verify"),
    "walk_forward_report": ("creation.reports", "Walk Forward report"),
    "backtest_bootstrap_intake": ("documents.intake", "Backtest Bootstrap intake"),
    "backtest_bootstrap_analyze": ("documents.math", "Backtest Bootstrap analyze"),
    "backtest_bootstrap_verify": ("quality.evidence", "Backtest Bootstrap verify"),
    "backtest_bootstrap_report": ("creation.reports", "Backtest Bootstrap report"),
    "multi_factor_intake": ("documents.intake", "Multi Factor intake"),
    "multi_factor_analyze": ("documents.math", "Multi Factor analyze"),
    "multi_factor_verify": ("quality.evidence", "Multi Factor verify"),
    "multi_factor_report": ("creation.reports", "Multi Factor report"),
    "bond_portfolio_intake": ("documents.intake", "Bond Portfolio intake"),
    "bond_portfolio_analyze": ("documents.math", "Bond Portfolio analyze"),
    "bond_portfolio_verify": ("quality.evidence", "Bond Portfolio verify"),
    "bond_portfolio_report": ("creation.reports", "Bond Portfolio report"),
    "drawdown_recovery_intake": ("documents.intake", "Drawdown Recovery intake"),
    "drawdown_recovery_analyze": ("documents.math", "Drawdown Recovery analyze"),
    "drawdown_recovery_verify": ("quality.evidence", "Drawdown Recovery verify"),
    "drawdown_recovery_report": ("creation.reports", "Drawdown Recovery report"),
    "risk_parity_intake": ("documents.intake", "Risk parity allocation intake"),
    "risk_parity_analyze": ("documents.math", "Risk parity allocation analyst"),
    "risk_parity_verify": ("quality.evidence", "Risk parity allocation verifier"),
    "risk_parity_report": ("creation.reports", "Risk parity allocation reporter"),
    "mc_intake": ("documents.intake","Simulation assumptions validator"),
    "mc_simulate": ("documents.math","Risk-neutral Monte Carlo simulator"),
    "mc_verify": ("quality.evidence","Independent simulation replay verifier"),
    "mc_report": ("creation.reports","Convergence and uncertainty reporter"),
    "bond_intake": ("documents.intake", "Bond input validator"),
    "bond_analyze": ("documents.math", "Bond valuation analyst"),
    "bond_verify": ("quality.evidence", "Bond independent pricing verifier"),
    "bond_report": ("creation.reports", "Bond valuation reporter"),
    "option_intake": ("documents.intake", "Option input validator"),
    "option_analyze": ("documents.math", "Option valuation analyst"),
    "option_verify": ("quality.evidence", "Option independent pricing verifier"),
    "option_report": ("creation.reports", "Option valuation reporter"),
    "release_scan": ("operations.projects", "Release asset inventory"),
    "release_verify": ("quality.integration", "Release integrity and finance smoke verifier"),
    "release_report": ("creation.reports", "Device readiness reporter"),
    "merger_intake": ("documents.intake", "Merger currency and financing validator"),
    "merger_analyze": ("documents.math", "M&A earnings and synergy analyst"),
    "merger_verify": ("quality.evidence", "Independent merger EPS verifier"),
    "merger_report": ("creation.reports", "Accretion and dilution report"),
    "buyout_intake": ("documents.intake", "Transaction financing validator"),
    "buyout_analyze": ("documents.math", "Private equity buyout analyst"),
    "buyout_verify": ("quality.evidence", "Independent debt and return verifier"),
    "buyout_report": ("creation.reports", "Leveraged buyout scenario report"),
    "peers_intake": ("documents.intake", "Peer comparability validator"),
    "peers_analyze": ("documents.math", "Company peer analyst"),
    "peers_verify": ("quality.evidence", "Independent peer ratio verifier"),
    "peers_report": ("creation.reports", "Comparable company report"),
    "forecast_intake": ("documents.intake", "Forecast driver validator"),
    "forecast_analyze": ("documents.math", "Operating and liquidity analyst"),
    "forecast_verify": ("quality.evidence", "Independent forecast reconciliation"),
    "forecast_report": ("creation.reports", "Financial scenario report"),
    "valuation_intake": ("documents.intake", "DCF assumptions validator"),
    "valuation_analyze": ("documents.math", "Corporate valuation analyst"),
    "valuation_verify": ("quality.evidence", "Independent valuation verifier"),
    "valuation_report": ("creation.reports", "Scenario valuation report"),
    "portfolio_intake": ("documents.intake", "Portfolio data validator"),
    "portfolio_analyze": ("documents.math", "Quantitative portfolio analyst"),
    "portfolio_verify": ("quality.evidence", "Independent portfolio risk verifier"),
    "portfolio_report": ("creation.reports", "Portfolio risk report"),
    "capabilities": ("operations.projects", "Capability registry inspector"),
    "source": ("engineering.system", "Source reader"),
    "answer": ("intelligence.synthesis", "Local responder"),
    "review": ("quality.baseline", "Local critic"),
    "revise": ("intelligence.synthesis", "Revision editor"),
}
capabilities.validate_registry(ROLES, MODEL_STEPS)

FILES = [
    "core/capabilities.py",
    "core/knowledge.py",
    "core/statements.py",
    "core/statement_source.py",
    "core/code_review.py",
    "core/flow_check.py",
    "core/code_repair.py",
    "core/project_review.py",
    "core/regression.py",
    "core/call_compat.py",
    "core/call_sites.py",
    "core/repair_gate.py",
    "core/behavior.py",
    "core/portfolio.py",
    "core/valuation.py",
    "core/forecast.py",
    "core/peers.py",
    "core/buyout.py",
    "core/merger.py",
    "core/release_check.py",
    "core/securities.py",
    "core/monte_carlo.py",
    "core/market_risk.py",
    "core/portfolio_quant.py",
    "core/portfolio_lab.py",
    "core/validation_lab.py",
    "core/strategy_lab.py",
    "core/device_preflight.py",
    "core/encrypted_store.py",
    "core/device_serve.py",
    "core/evidence.py",
    "core/coding.py",
    "core/network.py",
    "core/public_web.py",
    "core/claim_review.py",
    "core/claim_units.py",
    "core/router.py",
    "core/specialists.py",
    "core/document_rank.py",
    "local.js",
    "core/serve.py",
    "chat-core.js",
    "app.js",
    "lab.js",
    "office.js",
    "map.js",
    "center.js",
    "project-files.js",
    "core/skills.py",
    "core/runtime.py",
    "core/providers.py",
]
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def arithmetic(expr, check=False):
    if len(expr) > 180 or not re.fullmatch(r"[0-9 .()+*/-]+", expr):
        raise ValueError("Use numbers and + - * / ( ) only.")
    tree = ast.parse(expr, mode="eval")

    def visit(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            s = ast.get_source_segment(expr, n)
            return Decimal(s) if check else Fraction(s)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -visit(n.operand) if isinstance(n.op, ast.USub) else visit(n.operand)
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](visit(n.left), visit(n.right))
        raise ValueError("Unsupported expression.")

    with localcontext() as c:
        c.prec = 200
        v = visit(tree.body)
        if not check:
            v = Decimal(v.numerator) / Decimal(v.denominator)
        return (
            str(v.normalize())
            if abs(v) > 10**30
            else format(v.normalize(), "f")
            if v == int(v)
            else format(v.normalize(), ".15g")
        )


class Accessibility(HTMLParser):
    def __init__(self):
        super().__init__()
        self.issues = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "img" and "alt" not in d or tag == "html" and not d.get("lang"):
            self.issues.append(
                f"Line {self.getpos()[0]} · {tag} missing " + ("alt" if tag == "img" else "lang")
            )


def plan(request, mode):
    kind, body, extra = classify(request)
    head = request.lower()
    if not body:
        raise ValueError("Add input after the colon.")
    tasks = {}

    def add(name, *deps):
        tasks[name] = list(deps)

    if (
        kind == "syntax"
        and not re.match(r"^(?:python|debug|syntax):", request, re.I)
        and not coding.requested(request)
        and re.match(r"\s*(?:please\s+)?(?:write|create|implement|build|make|generate|fix|refactor|rewrite|improve)\b", request, re.I)
        and re.search(r"\b(?:function|class|script|program|method)\b", request, re.I)
        and not re.search(r"\b(?:syntax|indent\w*)\b", request, re.I)  # syntax repairs stay local
    ):
        # asking for new or fixed code is a model task, not the local syntax checker (fixes phase)
        kind, body = "answer", request
    if (
        kind in ("syntax", "answer")
        and not re.match(r"^(?:python|debug|syntax):", request, re.I)
        and coding.requested(request)
    ):
        body = request
        if len(body) > 400:
            raise ValueError("Use up to 400 characters for a function with examples.")
        kind = "coding"
        tasks = {
            "contract": [],
            "examples": [],
            "implement": ["contract"],
            "evaluate": ["examples", "implement"],
        }
        if coding.formula(body):
            kind = "formula"
            tasks = {
                "contract": [],
                "examples": [],
                "compose": ["contract"],
                "check_formula": ["examples", "compose"],
            }
    elif kind in strategy_lab.EXAMPLES:
        prefix=strategy_lab.PREFIX[kind]
        if body.lower() in ("help","template"):add(prefix+"_report")
        else:
            add(prefix+"_intake")
            add(prefix+"_analyze",prefix+"_intake")
            add(prefix+"_verify",prefix+"_intake",prefix+"_analyze")
            add(prefix+"_report",prefix+"_intake",prefix+"_analyze",prefix+"_verify")
    elif kind in validation_lab.EXAMPLES:
        prefix=validation_lab.PREFIX[kind]
        if body.lower() in ("help","template"):add(prefix+"_report")
        else:
            add(prefix+"_intake")
            add(prefix+"_analyze",prefix+"_intake")
            add(prefix+"_verify",prefix+"_intake",prefix+"_analyze")
            add(prefix+"_report",prefix+"_intake",prefix+"_analyze",prefix+"_verify")
    elif kind in portfolio_lab.EXAMPLES:
        prefix=portfolio_lab.PREFIX[kind]
        if body.lower() in ("help","template"):add(prefix+"_report")
        else:
            add(prefix+"_intake")
            add(prefix+"_analyze",prefix+"_intake")
            add(prefix+"_verify",prefix+"_intake",prefix+"_analyze")
            add(prefix+"_report",prefix+"_intake",prefix+"_analyze",prefix+"_verify")
    elif kind in portfolio_quant.EXAMPLES:
        prefix=portfolio_quant.PREFIX[kind]
        if body.lower() in ("help","template"):add(prefix+"_report")
        else:
            add(prefix+"_intake")
            add(prefix+"_analyze",prefix+"_intake")
            add(prefix+"_verify",prefix+"_intake",prefix+"_analyze")
            add(prefix+"_report",prefix+"_intake",prefix+"_analyze",prefix+"_verify")
    elif kind in market_risk.EXAMPLES:
        prefix=market_risk.PREFIX[kind]
        if body.lower() in ("help","template"):add(prefix+"_report")
        else:
            add(prefix+"_intake")
            add(prefix+"_analyze",prefix+"_intake")
            add(prefix+"_verify",prefix+"_intake",prefix+"_analyze")
            add(prefix+"_report",prefix+"_intake",prefix+"_analyze",prefix+"_verify")
    elif kind == "monte_carlo":
        if body.lower() in ("help","template"):add("mc_report")
        else:
            add("mc_intake")
            add("mc_simulate","mc_intake")
            add("mc_verify","mc_intake","mc_simulate")
            add("mc_report","mc_intake","mc_simulate","mc_verify")
    elif kind in ("bond_valuation","options_pricing"):
        prefix="bond" if kind=="bond_valuation" else "option"
        if body.lower() in ("help","template"): add(prefix+"_report")
        else:
            add(prefix+"_intake")
            add(prefix+"_analyze",prefix+"_intake")
            add(prefix+"_verify",prefix+"_intake",prefix+"_analyze")
            add(prefix+"_report",prefix+"_intake",prefix+"_analyze",prefix+"_verify")
    elif kind == "release_check":
        if body.lower() != "run": raise ValueError("Use bond-valuation: help and options-pricing: help for hypothetical security valuation. Use release-check: run.")
        add("release_scan")
        add("release_verify", "release_scan")
        add("release_report", "release_scan", "release_verify")
    elif kind == "merger_analysis":
        if body.strip().lower() in ("help","template"):
            add("merger_report")
        else:
            add("merger_intake")
            add("merger_analyze","merger_intake")
            add("merger_verify","merger_intake","merger_analyze")
            add("merger_report","merger_intake","merger_analyze","merger_verify")
    elif kind == "leveraged_buyout":
        if body.strip().lower() in ("help","template"):
            add("buyout_report")
        else:
            add("buyout_intake")
            add("buyout_analyze","buyout_intake")
            add("buyout_verify","buyout_intake","buyout_analyze")
            add("buyout_report","buyout_intake","buyout_analyze","buyout_verify")
    elif kind == "peer_comparison":
        if body.strip().lower() in ("help","template"):
            add("peers_report")
        else:
            add("peers_intake")
            add("peers_analyze","peers_intake")
            add("peers_verify","peers_intake","peers_analyze")
            add("peers_report","peers_intake","peers_analyze","peers_verify")
    elif kind == "financial_forecast":
        if body.strip().lower() in ("help","template"):
            add("forecast_report")
        else:
            add("forecast_intake")
            add("forecast_analyze","forecast_intake")
            add("forecast_verify","forecast_intake","forecast_analyze")
            add("forecast_report","forecast_intake","forecast_analyze","forecast_verify")
    elif kind == "dcf_valuation":
        if body.strip().lower() in ("help","template"):
            add("valuation_report")
        else:
            add("valuation_intake")
            add("valuation_analyze","valuation_intake")
            add("valuation_verify","valuation_intake","valuation_analyze")
            add("valuation_report","valuation_intake","valuation_analyze","valuation_verify")
    elif kind == "portfolio_risk":
        if body.strip().lower() in ("help","template"):
            add("portfolio_report")
        else:
            add("portfolio_intake")
            add("portfolio_analyze","portfolio_intake")
            add("portfolio_verify","portfolio_intake","portfolio_analyze")
            add("portfolio_report","portfolio_intake","portfolio_analyze","portfolio_verify")
    elif kind == "behavior_review":
        if body.strip().lower() in ("help","template"):
            add("behavior_report")
        else:
            add("behavior_intake")
            add("behavior_before","behavior_intake")
            add("behavior_after","behavior_intake")
            add("behavior_verify","behavior_intake","behavior_before","behavior_after")
            add("behavior_report","behavior_intake","behavior_before","behavior_after","behavior_verify")
    elif kind == "regression_review":
        if body.strip().lower() in ("help","template"):
            add("regression_report")
        else:
            add("regression_intake")
            add("regression_before","regression_intake")
            add("regression_after","regression_intake")
            add("regression_compare","regression_intake","regression_before","regression_after")
            add("regression_verify","regression_intake","regression_before","regression_after","regression_compare")
            add("regression_report","regression_intake","regression_before","regression_after","regression_compare","regression_verify")
    elif kind == "project_review":
        if body.strip().lower() in ("help","template"):
            add("project_report")
        else:
            add("project_inventory")
            add("project_scan","project_inventory")
            add("project_dependencies","project_inventory")
            add("project_verify","project_inventory","project_scan","project_dependencies")
            add("project_report","project_inventory","project_scan","project_dependencies","project_verify")
    elif kind == "code_review":
        if body.strip().lower() in ("help","template"):
            add("code_review_report")
        else:
            add("code_scan")
            add("code_review_verify","code_scan")
            add("code_review_report","code_scan","code_review_verify")
    elif kind == "code_repair":
        if body.strip().lower() in ("help","template"):
            add("repair_report")
        else:
            add("repair_intake")
            add("repair_baseline","repair_intake")
            add("repair_search","repair_intake","repair_baseline")
            add("repair_verify","repair_intake","repair_baseline","repair_search")
            add("repair_report","repair_verify")
    elif kind == "statement_source":
        if body.strip().lower() in ("help","template"):
            add("source_report")
        else:
            add("source_extract")
            add("source_verify","source_extract")
            add("source_report","source_extract","source_verify")
    elif kind == "statement_reviewed":
        add("source_bind")
        add("statement_intake","source_bind")
        add("statement_analyze","statement_intake")
        add("statement_verify","source_bind","statement_intake","statement_analyze")
        add("statement_report","source_bind","statement_intake","statement_analyze","statement_verify")
    elif kind == "statement":
        if body.strip().lower() in ("help","template"):
            add("statement_report")
        else:
            add("statement_intake")
            add("statement_analyze", "statement_intake")
            add("statement_verify", "statement_intake", "statement_analyze")
            add("statement_report", "statement_intake", "statement_analyze", "statement_verify")
    elif kind == "answer":
        if len(body) > 650:
            raise ValueError("Use up to 650 characters for a model request.")
        add("answer")
        if mode != "Surge" and (len(body) > 120 or capability(body) != "text" or "review" in head):
            add("review", "answer")
            add("revise", "answer", "review")
    elif kind == "project":
        tasks = {"brief": [], "design": ["brief"]}
        if re.search(r"\b(research|references|sources|evidence)\b", body, re.I):
            tasks["patterns"] = ["brief"]
        tasks["build"] = [k for k in tasks if k != "brief"]
        tasks.update(access=["build"], tests=["build"], package=["build", "access", "tests"])
    elif kind == "claim_review":
        if body.strip().lower() in ("help","template"):
            add("claim_report")
        else:
            add("claim_intake")
            add("claim_extract","claim_intake")
            add("claim_compare","claim_intake","claim_extract")
            add("claim_verify","claim_intake","claim_extract","claim_compare")
            add("claim_report","claim_intake","claim_extract","claim_compare","claim_verify")
    elif kind == "public_web":
        tasks = {"public_search": [], "public_validate": ["public_search"], "public_report": ["public_search", "public_validate"]}
    elif kind == "web":
        tasks = {"web": [], "citations": ["web"], "evidence": ["web", "citations"]}
    elif kind in ("document", "lookup") or extra:
        add("policy")
        add("plan", "policy")
        add(kind, "plan")
        if kind == "document":
            add("search", "plan")
        if kind == "lookup":
            add("search", "lookup")
        add("verify", *([kind, "search"] if "search" in tasks else [kind]))
        add("report", kind, "verify", *(["search"] if "search" in tasks else []))
    else:
        add(kind)
        if kind in ("math", "logic", "graph", "map", "table"):
            add("verify", kind)
    return kind, body, validate(tasks, ROLES)


def work(name, kind, body, inputs, model, mode, stop):
    if kind == "claim_review":
        if stop():raise InterruptedError
        return claim_review.step(name,body,inputs)
    if kind in strategy_lab.EXAMPLES:
        return strategy_lab.step(kind,name,body,inputs,stop)
    if kind in validation_lab.EXAMPLES:
        return validation_lab.step(kind,name,body,inputs,stop)
    if kind in portfolio_lab.EXAMPLES:
        return portfolio_lab.step(kind,name,body,inputs,stop)
    if kind in portfolio_quant.EXAMPLES:
        return portfolio_quant.step(kind,name,body,inputs,stop)
    if kind in market_risk.EXAMPLES:
        return market_risk.step(kind,name,body,inputs)
    if kind=="monte_carlo":
        return monte_carlo.step(name,body,inputs,stop)
    if kind in ("bond_valuation","options_pricing"):
        return securities.step(kind,name,body,inputs)
    if kind == "release_check":
        return release_check.step(name,body,inputs)
    if kind == "merger_analysis":
        return merger.step(name,body,inputs)
    if kind == "leveraged_buyout":
        return buyout.step(name,body,inputs)
    if kind == "peer_comparison":
        return peers.step(name,body,inputs)
    if kind == "financial_forecast":
        return forecast.step(name,body,inputs)
    if kind == "dcf_valuation":
        return valuation.step(name,body,inputs)
    if kind == "portfolio_risk":
        return portfolio.step(name,body,inputs)
    if kind == "behavior_review":
        return behavior.step(name,body,inputs)
    if kind == "regression_review":
        return regression.step(name,body,inputs)
    if kind == "project_review":
        return project_review.step(name,body,inputs)
    if kind == "code_review":
        return code_review.step(name,body,inputs)
    if kind == "code_repair":
        return code_repair.step(name,body,inputs)
    if kind == "statement_source":
        return statement_source.step(name, body, inputs)
    if kind == "statement_reviewed":
        if name=="source_bind":
            return statement_source.bind(json.loads(body))
        csv_body=inputs.get("source_bind","")
        result=statements.step(name,csv_body,inputs)
        if name=="statement_report":
            result+=statement_source.reviewed_report(json.loads(body))
        return result
    if kind == "statement":
        return statements.step(name, body, inputs)
    if kind in ("coding", "formula"):
        return coding.step(name, body, inputs, model, stop)
    if kind == "project":
        if name != "access":
            return specialists.project(name, body, inputs)
        body = inputs["build"]
    if name == "logic":
        return specialists.infer(body)
    if name == "table":
        return specialists.reconcile(body)
    if name == "recheck":
        candidate = inputs["diagnose"].split("\n", 1)[1]
        ast.parse(candidate)
        return (
            "Suggested repair · syntax rechecked, code not run.\n"
            + chr(96) * 3
            + "python\n"
            + candidate
            + "\n"
            + chr(96) * 3
        )
    if name == "policy":
        if kind not in ("math", "map", "graph", "document", "lookup") or len(body) > 8000:
            raise PermissionError("Outside local report scope.")
        return json.dumps(
            dict(scope=kind, network=False, limit={"Surge": 3, "Deep": 5, "Aqua": 8}[mode])
        )
    if name == "plan":
        grant = json.loads(inputs["policy"])
        if grant["network"] or grant["scope"] != kind:
            raise PermissionError
        return json.dumps(
            dict(
                task=kind,
                max_items=grant["limit"],
                evidence="line references"
                if kind == "document"
                else "source records"
                if kind == "lookup"
                else "numeric output",
            )
        )
    limit = 5
    if "plan" in inputs:
        assignment = json.loads(inputs["plan"])
        if assignment["task"] != kind:
            raise PermissionError
        limit = assignment["max_items"]
    if name == "math":
        return arithmetic(body)
    if name == "capabilities":
        return capabilities.describe(body, ROLES)
    if name == "knowledge":
        return knowledge.library(body)
    if name == "finance":
        return knowledge.finance(body)
    if name == "manifest":
        if body.strip(" .!?").lower() in ("hi", "hello", "hey"):
            return "Hi, I’m Aqua. Finance is my main specialty. I can explain local study topics, check a calculation, find evidence in a file or build an offline calculator."
        return (
            knowledge.profile() + "\nAqua Core · C.2 + Core Merger 15\n12 departments · "
            + str(len(RECORDS))
            + " catalog entries · "
            + str(len(AGENCY))
            + " reference profiles.\n" + str(len(ROLES)) + " callable operations, not independent models.\nChat → local intent matching and input validation → dependency plan → two worker slots → SQLite checkpoints.\nTools: arithmetic, basic deduction, document excerpts, CSV totals, catalog, graph, coordinate distance, Python syntax repair, model-assisted arithmetic functions with examples, HTML checks, calculator generation and source lookup, local knowledge lookup and educational finance calculation. Financial statement review: statement: help for a strict CSV template; independent reconciliation before ratios. Use statement-source: help for source-to-figure review. Use code-review: help for Python static findings and code-repair: help for bounded test-driven repairs. Use project-review: help for static multi-file Python dependency and impact analysis. Use regression-review: help for static before/after comparison and a focused test plan. Use behavior-review: help for explicit before/after restricted function acceptance tests. Use portfolio-risk: help for supplied-return risk, drawdown and stress calculations. Use dcf-valuation: help for hypothetical FCFF valuation and sensitivity. Use financial-forecast: help for driver-based operating and liquidity scenarios. Use peer-comparison: help for comparable company ratios and group medians. Use leveraged-buyout: help for hypothetical acquisition sources, debt sweep and exit returns. Use merger-analysis: help for hypothetical M&A EPS and synergy scenarios. Use bond-valuation: help and options-pricing: help for hypothetical security valuation. Use monte-carlo: help for seeded European option simulation. Use normal-risk: help for analytical VaR and Expected Shortfall; forward-valuation: help and swap-valuation: help for hypothetical derivatives. Use correlated-mc: help for correlated normal simulations; efficient-frontier: help for long-only optimization; portfolio-attribution: help for Euler risk; portfolio-stress: help for stressed risk. Use gbm-simulation: help for price simulations; ratio-optimizer: help for Sharpe/Sortino grid search; portfolio-backtest: help for chronological testing; capm-analysis: help and risk-parity: help for factor analysis and risk budgets. Use cost-optimizer: help, robust-covariance: help, threshold-rebalance: help, regime-diagnostics: help and strategy-compare: help for cost-aware portfolio experiments. Use release-check: run for local asset and finance smoke readiness. Use capabilities: all to inspect callable operations. Use claim-review: help for local numeric claim and evidence comparison. Use public-web: topic for separately approved Brave search discovery when configured; web: topic remains Crossref publication metadata.\nResearch vault: local-only evidence notebook in Headquarters → Execution; stored excerpts are not automatically used in Chat or verified online. PDF references use physical page indexes from browser extraction.\n"
            "Model: "
            + ("local GGUF" if model.engine else "not loaded")
            + ". No arbitrary code execution, deployment or full-text web crawling.\nReadable files: "
            + ", ".join(FILES)
        )
    if name == "source":
        path, _, term = body.partition(" ")
        if path not in FILES or (ROOT / path).resolve() != ROOT / path:
            raise ValueError("Choose a source file listed by about.")
        data = (ROOT / path).read_text()
        return (
            "\n".join(
                f"{i}: {line[:180]}"
                for i, line in enumerate(data.splitlines(), 1)
                if term.lower() in line.lower()
            )[:3600]
            or "No matching lines."
        )
    if name == "syntax":
        try:
            if body.count("+") + body.count("-") > 350:
                raise ValueError("Shorten this snippet.")
            tree = ast.parse(body)
            return f"Parsed Python · {sum(isinstance(n, ast.FunctionDef) for n in ast.walk(tree))} functions"
        except SyntaxError as e:
            return f"Line {e.lineno} · {e.msg}"
    if name == "diagnose":
        s = inputs["syntax"]
        if s.startswith("Parsed"):
            return s + ". Syntax only. No code executed."
        line = int(s.split()[1])
        lines = body.splitlines()
        if "expected ':'" in s and 0 < line <= len(lines):
            lines[line - 1] = lines[line - 1].rstrip() + ":"
            candidate = "\n".join(lines)
            try:
                ast.parse(candidate)
            except SyntaxError:
                pass
            else:
                return "Suggested repair · missing colon\n" + candidate
        return (
            s
            + "\n"
            + body.splitlines()[line - 1][:160]
            + (
                "\nCheck for a missing colon."
                if ":" in s
                else "\nCheck delimiters and indentation near this line."
            )
        )
    if name == "access":
        parser = Accessibility()
        parser.feed(body)
        parser.close()
        return (
            "\n".join(parser.issues[:25])
            or "No missing image alt or document language attributes detected."
        )
    if name == "lookup":
        terms = set(re.findall(r"[a-z0-9]+", body.lower()))

        def score(r):
            return sum(
                4
                if t in r["name"].lower()
                else int(t in r.get("purpose", r.get("description", "")).lower())
                for t in terms
            )

        rows = sorted(RECORDS + AGENCY, key=score, reverse=True)
        return (
            "\n".join(r["id"] + " · " + r["name"] for r in rows[:limit] if score(r)) or "No matches"
        )
    if name == "document":
        body = specialists.unpack(body)[1]
        words = re.findall(r"\b[\w'-]+\b", body.lower())
        return f"{len(words)} words · {len(body.splitlines())} lines\nKey terms: " + ", ".join(
            k for k, v in collections.Counter(w for w in words if len(w) > 3).most_common(limit)
        )
    if name == "search":
        if kind == "lookup":
            return (
                "\n".join(
                    r.get("sources", r.get("url", ""))
                    for r in RECORDS + AGENCY
                    if r["id"] in {l.split(" · ")[0] for l in inputs["lookup"].splitlines()}
                )
                or "No sources"
            )
        return specialists.evidence(body, limit)
    if name in ("graph", "map"):
        nums = [float(t) for t in re.split("[,;\\s]+", body) if t]
        if not nums:
            raise ValueError("Add numeric values.")
        if len(nums) > 48 or any(not math.isfinite(n) or abs(n) > 1e12 for n in nums):
            raise ValueError("Use up to 48 finite values.")
        if name == "map":
            if len(nums) % 2 or any(abs(n) > (180 if i % 2 else 90) for i, n in enumerate(nums)):
                raise ValueError("Expected latitude, longitude pairs.")
            return (
                "Coordinates · north to south"
                + (
                    f" · {specialists.distance(nums):.2f} km great-circle distance"
                    if len(nums) == 4
                    else ""
                )
                + "\n"
                + "\n".join(
                    " " * round((lon + 180) / 9) + f"● {lat:g}, {lon:g}"
                    for lat, lon in sorted(zip(nums[::2], nums[1::2]), reverse=True)
                )
            )
        peak = max(map(abs, nums)) or 1
        return "\n".join(
            f"{n:g} " + ("−" if n < 0 else "") + "█" * round(30 * abs(n) / peak) for n in nums
        )
    if name == "verify":
        out = inputs[kind]
        if kind in ("table", "logic", "map", "graph"):
            return specialists.verify(kind, body, out)
        if kind == "math" and Decimal(out) != Decimal(arithmetic(body, True)):
            raise ValueError("Arithmetic cross-check disagreed.")
        if kind == "document":
            specialists.check_spans(body, inputs["search"])
            if specialists.evidence(body, {"Surge":3,"Deep":5,"Aqua":8}[mode]) != inputs["search"]:
                raise ValueError("Selected document evidence changed.")
        if kind == "lookup" and out != "No matches":
            refs = {r["id"]: r.get("sources", r.get("url", "")) for r in RECORDS + AGENCY}
            for row in out.splitlines():
                source = refs[row.split(" · ", 1)[0]]
                if not source or source not in inputs["search"]:
                    raise ValueError("Missing source.")
        if not out.strip():
            raise ValueError("Empty output.")
        return {
            "math": "Decimal cross-check passed",
            "document": "Line excerpts matched input",
            "lookup": "Source field checked locally"
            if out != "No matches"
            else "No catalog match to verify",
        }[kind]
    if name == "report":
        if kind == "document":
            # A saved report cannot bypass citation and selection checks.
            if inputs["verify"]!="Line excerpts matched input" or specialists.evidence(body, {"Surge":3,"Deep":5,"Aqua":8}[mode])!=inputs["search"]:
                raise ValueError("Unverified document report.")
            coverage=specialists.document_coverage(body,inputs["search"])
            expected_summary=work("document",kind,body,{"plan":json.dumps({"task":"document","max_items":{"Surge":3,"Deep":5,"Aqua":8}[mode]})},model,mode,stop)
            if inputs["document"]!=expected_summary:
                raise ValueError("Document summary changed.")
            return (
                inputs["document"]
                + "\n\n"+specialists.coverage_report(coverage)
                + "\n\nSource excerpts (matching passages and adjacent context; not a synthesized answer)\n"
                + inputs["search"]
                + "\n\n"
                + inputs["verify"]
            )
        return (
            "# Aqua · "
            + kind.title()
            + " report\n\n"
            + "\n\n".join(inputs.values())
            + "\n\nInput SHA-256 · "
            + hashlib.sha256(body.encode()).hexdigest()
        )
    # Inline visuals (core/visuals.py): the model decides if a chart/table/timeline answers better; a validated
    # visual is returned as-is and review/revise must not rewrite it.
    if name in ("review", "revise") and visuals.is_visual(inputs.get("answer", "")):
        return visuals.passthrough(name, inputs)
    # Public deploy only (AQUA_LIVE_TOOLS=1): one live lookup (quote, odds or web search) grounds the answer.
    live = live_data.context(body) if name == "answer" and kind == "answer" and not inputs else ""
    if name == "answer" and kind == "answer" and not inputs and not live and visuals.usable(model) and not handoff.context(body):
        shown = visuals.maybe(body, model, stop)
        if shown:
            return shown
    roles = {
        "answer": "You are Aqua, a warm, professional feminine AI assistant. Give honest, complete help: short for simple questions, thorough for explanations, plans and code (finish every code block). Finance is a specialty; acknowledge uncertainty. When asked for a source or citation, name at least one specific real source with its URL (for example the relevant Wikipedia, encyclopedia, agency or publisher page) and never invent one. For arithmetic return only the number.",
        "review": "You are Aqua's verifier. Check the draft against the question: list up to 5 concrete errors, omissions, unsupported claims or cut-off parts. If it is correct and complete, reply exactly: NO ISSUES. Do not invent evidence.",
        "revise": "As Aqua, write the final answer to the question. Keep what is right in the draft, fix every issue in the critique (if it says NO ISSUES, return the draft as is), keep any sources it cites, and be explicit about uncertainty. Return only the final answer; for arithmetic return only the number.",
    }
    context = (
        body
        if not inputs
        else body[:4000] + "\n" + "\n".join(k + ": " + v[:6000] for k, v in inputs.items())  # review/revise see the whole draft
    )
    role = roles[name]
    if live:
        role += "\n\n" + live + "\n\n" + live_data.INSTRUCTION
    brief = handoff.context(body)
    if brief:
        # Morgan's plan/status questions are answered from the handoff loaded at startup.
        role += "\n\n" + brief + "\n\n" + handoff.instruction(body)
    # answer token caps per mode; override with AQUA_TOKENS_SURGE / _DEEP / _AQUA
    limit = int(os.environ.get("AQUA_TOKENS_" + mode.upper(), {"Surge": 512, "Deep": 1024, "Aqua": 2048}[mode]))
    if brief:
        limit = max(limit, 400)  # room for a grounded plan summary
    return model.generate(role, context, limit, stop)
