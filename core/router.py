"""Similarity proposes a capability. Parsers check inputs. Routing grants no permissions."""

import math
from knowledge import exact_topic
import re
from collections import Counter

EXAMPLES = {
    "document": [
        "summarize these meeting notes",
        "extract evidence from this document",
        "give me the key points from this text",
        "review this passage",
        "what does this file say",
    ],
    "syntax": [
        "why is this python code broken",
        "check my python snippet for syntax errors",
        "debug this function",
        "what's wrong with this code",
    ],
    "access": [
        "audit accessibility of this html",
        "check markup for missing alt text",
        "review my html",
    ],
    "manifest": [
        "what can you do",
        "which tools are available",
        "describe your architecture",
        "how does aqua work",
        "your capabilities and limitations",
        "what models are loaded",
        "what is your operational status",
        "who are you",
        "how are specialists selected",
    ],
    "table": [
        "total each column in this csv",
        "reconcile the numbers in this spreadsheet",
        "add up these rows",
        "summarize this table",
    ],
    "graph": [
        "draw a bar chart of",
        "graph these values",
        "plot this series",
        "visualize the numbers",
    ],
    "map": [
        "map these coordinates",
        "plot these points on a map",
        "distance between",
        "how far is it from",
    ],
    "web": [
        "find research papers about",
        "cite studies on",
        "search the web for",
        "look up publications on",
        "find scholarly sources for",
        "research online",
    ],
    "project": [
        "build a calculator",
        "design and test a calculator",
        "make a working calculator app",
    ],
    "answer": [
        "tell me about",
        "what is",
        "explain the difference",
        "help me write",
        "why is",
        "how do i",
        "describe your logo",
        "what does your logo look like",
        "what are the aqua brand colors",
        "explain the aqua brand and wordmark",
        "describe the aqua logo",
    ],
}


def features(text):
    words = re.findall("[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 1} | set(zip(words, words[1:]))


CORPUS = [(key, features(s)) for key, rows in EXAMPLES.items() for s in rows]
DF = Counter(t for _, row in CORPUS for t in row)
IDF = {t: math.log((len(CORPUS) + 1) / (n + 1)) ** 2 for t, n in DF.items()}


def rank(text):
    terms = features(text[:300])

    def weight(tokens):
        return sum(IDF.get(t, 8) for t in tokens) or 0.0001

    scores = {}
    for label, row in CORPUS:
        shared = terms & row
        score = weight(shared) / math.sqrt(weight(terms) * weight(row)) if shared else 0
        scores[label] = max(scores.get(label, 0), score)
    return sorted(scores.items(), key=lambda x: (-x[1], x[0]))


def classify(request):
    s = re.sub(
        r"^(?:(?:can|could|would) you |please |hey aqua[, ]+|aqua[, ]+)*", "", request, flags=re.I
    ).strip()
    head, sep, body = s.partition(":")
    fence = chr(96) * 3
    if fence in s and not (
        sep and head.strip().lower() in ("document", "csv", "python", "html", "web", "public-web", "claim-review", "statement", "statement-source", "statement-reviewed", "code-review", "code-repair", "project-review", "regression-review", "behavior-review", "portfolio-risk", "dcf-valuation", "financial-forecast", "peer-comparison", "leveraged-buyout", "merger-analysis", "bond-valuation", "options-pricing", "monte-carlo", "normal-risk", "forward-valuation", "swap-valuation", "correlated-mc", "efficient-frontier", "portfolio-attribution", "portfolio-stress", "gbm-simulation", "ratio-optimizer", "portfolio-backtest", "capm-analysis", "risk-parity", "walk-forward", "backtest-bootstrap", "multi-factor", "bond-portfolio", "drawdown-recovery", "cost-optimizer", "robust-covariance", "threshold-rebalance", "regime-diagnostics", "strategy-compare")
    ):
        head, sep, block = s.partition(fence)
        lang, _, body = block.partition("\n")
        head += " " + lang
        body = body.partition(fence)[0]
    elif "\n" in s and (not sep or "\n" in head):
        head, sep, body = s.partition("\n")
    body = body.strip()
    h = head.lower().strip(" ?!.")
    if sep and h in ("knowledge", "curriculum", "finance", "capabilities", "specialist"):
        return ({"finance":"finance","capabilities":"capabilities","specialist":"capabilities"}.get(h,"knowledge")), body, False
    if sep:
        aliases = {
            "calculate": "math",
            "summarize": "document",
            "analyse": "document",
            "analyze": "document",
            "chart": "graph",
            "debug": "syntax",
            "python": "syntax",
            "html": "access",
            "research": "lookup",
            "public-web": "public_web",
            "claim-review": "claim_review",
            "catalog": "lookup",
            "about": "manifest",
            "csv": "table",
            "statement-source": "statement_source",
            "statement-reviewed": "statement_reviewed",
            "code-review": "code_review",
            "code-repair": "code_repair",
            "project-review": "project_review",
            "regression-review": "regression_review",
            "behavior-review": "behavior_review",
            "portfolio-risk": "portfolio_risk",
            "dcf-valuation": "dcf_valuation",
            "financial-forecast": "financial_forecast",
            "peer-comparison": "peer_comparison",
            "leveraged-buyout": "leveraged_buyout",
            "merger-analysis": "merger_analysis",
            "release-check": "release_check",
            "bond-valuation": "bond_valuation",
            "options-pricing": "options_pricing",
            "monte-carlo": "monte_carlo",
            "normal-risk": "normal_risk",
            "forward-valuation": "forward_valuation",
            "swap-valuation": "swap_valuation",
            "correlated-mc": "correlated_mc",
            "efficient-frontier": "efficient_frontier",
            "portfolio-attribution": "portfolio_attribution",
            "portfolio-stress": "portfolio_stress",
            "gbm-simulation": "gbm_simulation",
            "ratio-optimizer": "ratio_optimizer",
            "portfolio-backtest": "portfolio_backtest",
            "capm-analysis": "capm_analysis",
            "risk-parity": "risk_parity",
            "walk-forward": "walk_forward",
            "backtest-bootstrap": "backtest_bootstrap",
            "multi-factor": "multi_factor",
            "bond-portfolio": "bond_portfolio",
            "drawdown-recovery": "drawdown_recovery",
            "cost-optimizer": "cost_optimizer",
            "robust-covariance": "robust_covariance",
            "threshold-rebalance": "threshold_rebalance",
            "regime-diagnostics": "regime_diagnostics",
            "strategy-compare": "strategy_compare",


            "report": "document",
        }
        key = h.removesuffix(" report")
        label = aliases.get(key, key)
        if label in (
            "math",
            "map",
            "graph",
            "syntax",
            "access",
            "lookup",
            "source",
            "document",
            "table",
            "web",
            "public_web",
            "claim_review",
            "manifest",
            "statement",
            "statement_source",
            "statement_reviewed",
            "code_review",
            "code_repair",
            "project_review",
            "regression_review",
            "behavior_review",
            "portfolio_risk",
            "dcf_valuation",
            "financial_forecast",
            "peer_comparison",
            "leveraged_buyout",
            "merger_analysis",
            "release_check",
            "bond_valuation",
            "options_pricing",
            "monte_carlo",
            "normal_risk",
            "forward_valuation",
            "swap_valuation",
            "correlated_mc",
            "efficient_frontier",
            "portfolio_attribution",
            "portfolio_stress",
            "gbm_simulation",
            "ratio_optimizer",
            "portfolio_backtest",
            "capm_analysis",
            "risk_parity",
            "walk_forward",
            "backtest_bootstrap",
            "multi_factor",
            "bond_portfolio",
            "drawdown_recovery",
            "cost_optimizer",
            "robust_covariance",
            "threshold_rebalance",
            "regime_diagnostics",
            "strategy_compare",


        ):
            return (
                label,
                body,
                h.endswith("report") and label in ("math", "map", "graph", "document", "lookup"),
            )
    topic = exact_topic(s)
    if topic:
        return "knowledge", topic, False
    q = s.lower().rstrip(" ?!")
    expr = re.sub(
        r"^(?:what(?: is|'s|’s)|calculate|compute|solve|work out|evaluate|tell me|how much is)\s+",
        "",
        q,
    )
    expr = re.sub(r"\s*(?:percent|%)\s+of\s+", " / 100 * ", expr)
    for op, word in [
        ("+", "plus"),
        ("-", "minus"),
        ("*", "times|multiplied by"),
        ("/", "divided by|over"),
    ]:
        expr = re.sub(r"\s+(?:" + word + r")\s+", " " + op + " ", expr)
    expr = expr.replace("×", "*").replace("÷", "/").replace("−", "-").rstrip(".")
    if re.fullmatch(r"[0-9 .()+*/-]+", expr) and re.search(r"\d", expr):
        return "math", expr, False
    if re.fullmatch(r"all \w+ are \w+\..{1,600}\?", s, re.I):
        return "logic", s, False
    if h in (
        "hi",
        "hello",
        "hey",
        "about",
        "manifest",
        "what is aqua",
        "what can aqua do",
        "how does aqua work",
        "what can you do",
        "who are you",
        "aqua core",
        "aqua profile",
    ):
        return "manifest", request, False
    if re.search(r"\b(don't|do not|never|without|avoid)\b", h) or h.startswith(
        ("how do i", "how to", "explain how")
    ):
        return "answer", request, False
    (label, score), (_, second) = rank(h)[:2]
    confident = score >= 0.29 and score - second > 0.045
    if sep:
        if re.search(r"\bhtml\b", h):
            return "access", body, False
        if re.search(r"\bpython\b", h):
            return "syntax", body, False
        if re.search(r"\b(csv|spreadsheet)\b", h):
            return "table", body, False
        if confident and label in ("syntax", "access", "document", "table", "graph", "map", "web"):
            return label, body, False
        if re.search(r"\b(document|summari[sz]e|key points|notes)\b", h):
            return "document", body, False
    if "catalog" in h or "librar" in h:
        hit = re.fullmatch(
            r"(?:find|search|look up|which|show|look for).*?(?:catalog|libraries|library)(?: entries)?(?: for| mention| about)?\s+(.+)",
            h,
        )
        if not hit:
            hit = re.fullmatch(r"(?:find|search|look up) (.+?) in (?:the |our )?catalog", h)
        if hit:
            return "lookup", hit[1], False
    file = re.search(r"(?<![\w./])((?:core/)?[\w-]+\.(?:js|py))\b(?:\s+(?:for )?([\w.]+))?", s)
    if file and re.search(r"\b(source|file|show|read|inspect|find)\b", h):
        return "source", (file[1] + " " + (file[2] or "")).strip(), False
    if re.search(r"\bcalculator\b", h) and re.search(
        r"\b(build|design|create|make|develop|code)\b", h
    ):
        return "project", request, False
    if re.search(r"\b(papers|studies|publications|scholarly|web|online|crossref)\b", h):
        hit = re.search(r"\b(?:on|about|for|online|crossref)\s+(.+)", h)
        if hit and (label == "web" or re.match("find|research|search|cite|look up", h)):
            return "web", hit[1], False
    coords = re.search(r"[-+]?(?:\d|\.\d).*", q)
    if coords:
        data = re.sub(r"\b(?:and|to)\b", " ", coords[0]).rstrip(".")
        if re.fullmatch(r"[-+.,; \d]+", data):
            if re.search(r"\b(map|coordinates|distance|how far)\b", h):
                return "map", data, False
            if re.search(r"\b(plot|chart|graph|visualize)\b", h):
                return "graph", data, False
    if confident and label == "manifest" and score > 0.4:
        return label, request, False
    return "answer", request, False


def capability(body):
    if re.search(r"\b(code|debug|program|function|python|javascript|refactor|sql)\b", body, re.I):
        return "code"
    if re.search(
        r"\b(prove|reason|compare|derive|why|plan|design|analy[sz]e|explain)\b", body, re.I
    ):
        return "reasoning"
    return "text"


def validate(tasks, registry):
    if not isinstance(tasks, dict) or not 1 <= len(tasks) <= 12:
        raise ValueError("Invalid plan size.")
    done = set()
    for step, deps in tasks.items():
        if (
            step not in registry
            or not isinstance(deps, list)
            or len(set(deps)) != len(deps)
            or not set(deps) <= done
        ):
            raise ValueError("Unknown, duplicate or out-of-order dependency.")
        done.add(step)
    leaves = done - {d for deps in tasks.values() for d in deps}
    if len(leaves) != 1:
        raise ValueError("Expected a single final output.")
    return tasks
