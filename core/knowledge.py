"""Bounded read-only, offline knowledge pack. No network, model, or user file access."""
import csv
import json
import re
from pathlib import Path
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction

PACK = Path(__file__).resolve().parents[1] / "knowledge"
IDENTITY = json.loads((PACK / "identity.json").read_text())
SOURCES = json.loads((PACK / "sources.json").read_text())

def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", s.lower()))

def load():
    cards = []
    with (PACK / "cards.tsv").open(newline="") as f:
        for domain, title, tags, note, sources in csv.reader(f, delimiter="\t"):
            ids = sources.split(",")
            if not all(i in SOURCES for i in ids):
                raise ValueError("Unknown source pointer.")
            cards.append(dict(domain=domain, title=title, tags=tags, note=note, sources=ids))
    if len({norm(c["title"]) for c in cards}) != len(cards):
        raise ValueError("Duplicate knowledge title.")
    return tuple(cards)

CARDS = load()
DOMAINS = tuple(dict.fromkeys(c["domain"] for c in CARDS))

def exact_topic(question):
    """Conservative normal Chat auto-routing: only a complete known title.
    Questions about current prices, legislation, personal advice etc. never match.
    """
    m = re.fullmatch(r"(?:what (?:is|are)|explain|define|teach me about)\s+(.+?)[?.!]*", question.strip(), re.I)
    if not m:
        return None
    term = norm(m[1])
    for c in CARDS:
        if term == norm(c["title"]):
            return c["title"]
    return None

def find(query, limit=3):
    q = norm(query)
    if not q or len(query) > 240:
        raise ValueError("Enter a topic of 1–240 characters.")
    terms = set(q.split()) - {"a", "an", "the", "of", "and", "to", "for", "what", "is", "about"}
    if not terms:
        return []
    exact = [c for c in CARDS if norm(c["title"]) == q]
    if exact:
        return exact
    ranked = []
    for c in CARDS:
        title = set(norm(c["title"]).split())
        tags = set(norm(c["tags"]).split())
        shared = terms & (title | tags)
        # Require every meaningful term. Do not guess from one superficial overlap.
        if shared == terms:
            ranked.append((len(terms & title) * 3 + len(terms & tags), c["title"], c))
    return [c for _, _, c in sorted(ranked, key=lambda v: (-v[0], v[1]))[:limit]]

def library(query):
    q = norm(query)
    if q in {"subjects", "curriculum", "domains", "all subjects"}:
        return "Aqua knowledge curriculum · local index\n" + "\n".join(
            f"{d.title()} · {sum(c['domain']==d for c in CARDS)} notes" for d in DOMAINS
        ) + "\nUse knowledge: <topic> or knowledge: <subject>. Coverage is a seed, not complete."
    if q in DOMAINS:
        return q.title() + " · local educational topics\n" + "\n".join(
            "• " + c["title"].title() for c in CARDS if c["domain"] == q
        ) + "\nAsk knowledge: <topic> for a note and reading links."
    matches = find(query)
    if not matches:
        return "No matching local note. I have not researched this question live. Refine the topic or use an approved research/model workflow."
    out = ["Local educational notes · no live research or model call"]
    for c in matches:
        out.append(c["title"].title() + " (" + c["domain"] + ")\n" + c["note"] +
                   "\nFurther reading: " + "; ".join(SOURCES[x]["name"] + " — " + SOURCES[x]["url"] for x in c["sources"]))
    return "\n\n".join(out) + "\n\nThese are concise study notes, not individualized financial, legal or medical advice. Source links are reference pointers; no live data was fetched."

def profile():
    return (f"{IDENTITY['name']} Core · owned by {IDENTITY['owner']} (local identity record).\n"
            f"Primary specialty: {IDENTITY['primary_specialty']}.\n"
            f"Knowledge seed: {len(CARDS)} notes in {len(DOMAINS)} domains.\n"
            f"{IDENTITY['voice']}\n"
            "Learning foundation: searchable local notes; no background retraining or live internet mirror.")

# Fixed educational financial tools. All inputs hypothetical and user supplied.
# Rational results are independently checked using decimal arithmetic.
FORMATS = {
    "compound": "compound <principal> <annual percent> <whole years> <periods per year>",
    "simple": "simple <principal> <annual percent> <years>",
    "present": "present <future value> <annual percent> <whole years>",
    "margin": "margin <revenue> <profit>",
    "npv": "npv <discount percent> <time-zero cash flow> <year-1 cash flow> [year-2 ...]",
    "working-capital": "working-capital <current assets> <current liabilities>",
    "current-ratio": "current-ratio <current assets> <current liabilities>",
    "debt-equity": "debt-equity <debt> <positive equity>",
    "real-return": "real-return <nominal return percent> <inflation percent>",
    "total-return": "total-return <starting value> <ending value> <cash distributions>",
    "wacc": "wacc <equity weight percent> <debt weight percent> <cost of equity percent> <cost of debt percent> <tax percent>",
    "break-even": "break-even <fixed costs> <unit price> <variable cost per unit>",
    "return-assets": "return-assets <profit> <average assets>",
    "portfolio-return": "portfolio-return <weight percent> <expected return percent> [weight return ...]",
}
def tokens(query):
    parts = query.lower().split()
    if not parts or parts[0] not in FORMATS:
        raise ValueError("Unknown finance operation. Use finance: help for the list.")
    op, args = parts[0], parts[1:]
    if len(args) > 32 or not all(re.fullmatch(r"-?\d{1,12}(?:\.\d{1,6})?", v) for v in args):
        raise ValueError("Use up to 32 bounded numeric inputs; rates are percentages.")
    counts = {"compound":4,"simple":3,"present":3,"margin":2,"working-capital":2, "current-ratio":2, "debt-equity":2, "real-return":2, "total-return":3, "wacc":5, "break-even":3, "return-assets":2}
    if (op in counts and len(args) != counts[op]) or (op == "npv" and len(args) < 3):
        raise ValueError(FORMATS[op])
    if op == "portfolio-return" and (len(args) < 2 or len(args)%2):
        raise ValueError(FORMATS[op])
    return op, args

def evaluate(query, numeric):
    op, args = tokens(query)
    v = list(map(numeric, args))
    hundred = numeric(100)
    def rate(r):
        if not -99 <= r <= 100:
            raise ValueError("Rate must be between -99% and 100%.")
        return r / hundred
    def years(n):
        if n != int(n) or not 0 <= n <= 100:
            raise ValueError("Use 0–100 whole years.")
        return int(n)
    if op == "compound":
        p, r, t, m = v
        if p < 0 or m != int(m) or not 1 <= m <= 365:
            raise ValueError("Use nonnegative principal and 1–365 periods per year.")
        periods = years(t) * int(m)
        if periods > 4000:
            raise ValueError("Use at most 4000 compounding periods.")
        return op, p * (1 + rate(r) / m) ** periods
    if op == "simple":
        p, r, t = v
        if p < 0 or not 0 <= t <= 100:
            raise ValueError("Use nonnegative principal and 0–100 years.")
        return op, p * (1 + rate(r) * t)
    if op == "present":
        p, r, t = v
        if p < 0:
            raise ValueError("Use a nonnegative future amount.")
        return op, p / (1 + rate(r)) ** years(t)
    if op == "margin":
        revenue, profit = v
        if revenue <= 0:
            raise ValueError("Revenue must be positive.")
        return op, profit / revenue * hundred
    if op == "working-capital":
        a, b = v
        if min(a,b) < 0:
            raise ValueError("Use nonnegative asset and liability totals.")
        return op, a-b
    if op in ("current-ratio", "debt-equity"):
        a,b=v
        if a < 0 or b <= 0:
            raise ValueError("Use a nonnegative numerator and positive denominator.")
        return op,a/b
    if op == "real-return":
        nominal,inflation = v
        if nominal < -100 or nominal > 1000 or inflation <= -100 or inflation > 1000:
            raise ValueError("Use nominal return -100% to 1000% and inflation above -100% to 1000%.")
        return op, ((1+nominal/hundred)/(1+inflation/hundred)-1)*hundred
    if op == "total-return":
        start,end,distributions=v
        if start <= 0 or end < 0 or distributions < 0:
            raise ValueError("Use positive starting value and nonnegative ending value/distributions.")
        return op, (end+distributions-start)/start*hundred
    if op == "wacc":
        ew,dw,ec,dc,tax=v
        if min(ew,dw)<0 or ew+dw!=hundred or not 0<=tax<=100 or not 0<=dc<=100 or not 0<=ec<=100:
            raise ValueError("Weights must sum to 100%; rates and taxes must be 0–100%.")
        return op, ew/hundred*ec + dw/hundred*dc*(1-tax/hundred)
    if op == "break-even":
        fixed,price,variable=v
        if min(v)<0 or price<=variable:
            raise ValueError("Use nonnegative costs and price greater than unit variable cost.")
        return op,fixed/(price-variable)
    if op == "return-assets":
        profit,assets=v
        if assets<=0:
            raise ValueError("Average assets must be positive.")
        return op,profit/assets*hundred
    if op == "portfolio-return":
        weights,returns=v[::2],v[1::2]
        if min(weights)<0 or sum(weights)!=hundred or any(x < -100 or x > 1000 for x in returns):
            raise ValueError("Nonnegative weights must total 100%; returns must be -100% to 1000%.")
        return op,sum(w*r/hundred for w,r in zip(weights,returns))
    r, *cash = v
    return op, sum(c / (1 + rate(r)) ** i for i, c in enumerate(cash))

def rounded(value):
    if isinstance(value, Fraction):
        value = Decimal(value.numerator) / Decimal(value.denominator)
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)

def finance(query):
    if norm(query) in {"help", "tools"}:
        return "Educational finance calculators · offline\n" + "\n".join(FORMATS.values()) + "\nUse finance: <operation> <inputs>. No market data or trades."
    with localcontext() as ctx:
        ctx.prec = 180
        op, rational = evaluate(query, Fraction)
        _, decimal = evaluate(query, Decimal)
        answer = rounded(rational)
        if answer != rounded(decimal):
            raise ValueError("Independent arithmetic check disagreed.")
    unit = ("%"
        if op in {"margin","real-return","total-return","wacc","return-assets","portfolio-return"} else
        "×" if op in {"current-ratio","debt-equity"} else
        " units (continuous threshold; round UP if whole units must be sold)" if op=="break-even" else " currency units")
    # Do not let a rounded-down display imply that the next whole unit is sufficient.
    extra = ""
    if op=="break-even":
        whole = -(-rational.numerator // rational.denominator)
        extra = f"\nMinimum whole units under these assumptions: {whole:,}."

    return f"{op}: {answer:,.2f}{unit}\nHypothetical inputs: {query}{extra}\nFraction and Decimal checks agree at two decimal places. Educational scenario only; not live pricing, individualized advice or a guaranteed outcome."

