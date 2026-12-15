"""Local educational financial statement reconciliation. No external data or advice."""
import csv
import hashlib
import json
import re
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction

FIELDS = (
    "assets", "liabilities", "equity", "current_assets", "current_liabilities", "cash_balance", "interest_bearing_debt",
    "revenue", "cogs", "gross_profit", "operating_expenses", "operating_income", "other_income_net",
    "interest_expense", "income_tax", "net_income",
    "opening_cash", "cash_from_operations", "cash_from_investing", "cash_from_financing", "fx_effect",
    "closing_cash", "capex",
)
NONNEG = set(FIELDS) - {"equity","gross_profit","operating_income","other_income_net","income_tax","net_income",
                        "cash_from_operations","cash_from_investing","cash_from_financing","fx_effect"}
CHECKS = {
    "balance": ("assets","liabilities","equity"),
    "current_assets_bound": ("assets","current_assets"),
    "current_liabilities_bound": ("liabilities","current_liabilities"),
    "cash_bound": ("current_assets","cash_balance"),
    "debt_bound": ("liabilities","interest_bearing_debt"),
    "gross_profit": ("revenue","cogs","gross_profit"),
    "operating_income": ("gross_profit","operating_expenses","operating_income"),
    "net_income": ("operating_income","other_income_net","interest_expense","income_tax","net_income"),
    "cash_rollforward": ("opening_cash","cash_from_operations","cash_from_investing","cash_from_financing","fx_effect","closing_cash"),
    "cash_tie": ("closing_cash","cash_balance"),
    "cash_continuity": ("opening_cash","closing_cash"),
}
EQUALITY = {"balance","gross_profit","operating_income","net_income","cash_rollforward","cash_tie","cash_continuity"}
METRICS = {
    "gross_margin_pct": ("gross_profit","revenue"),
    "operating_margin_pct": ("operating_income","revenue"),
    "net_margin_pct": ("net_income","revenue"),
    "current_ratio": ("current_assets","current_liabilities"),
    "debt_to_equity": ("interest_bearing_debt","equity"),
    "debt_to_assets": ("interest_bearing_debt","assets"),
    "operating_cash_margin_pct": ("cash_from_operations","revenue"),
    "working_capital": ("current_assets","current_liabilities"),
    "simplified_free_cash_flow": ("cash_from_operations","capex"),
    "return_on_average_assets_pct": ("net_income","assets"),
    "revenue_growth_pct": ("revenue",),
}
HELP = """Financial statement review · offline educational tool
Use statement: followed by the exact CSV template below, or attach a CSV and type statement.
One company, one accounting basis, consecutive full fiscal years ending in the indicated years.
Use the same currency and scale throughout, without thousands separators or missing values.
COGS, operating expenses, interest expense and capex are positive cost magnitudes.
Income tax expense is positive; a tax benefit is negative. Other income and cash flows are signed.
Cash means unrestricted cash and cash equivalents; all balance sheet cash must be current.
A simplified income statement requires all non-operating items to be included in other_income_net.
fx_effect contains the signed currency effect only; other cash adjustments are not supported by this template.
Debt/equity uses interest-bearing debt, not total liabilities. No automatic line-item mapping, filing retrieval, investment recommendation or audit assurance.
metric,2025
currency,USD
scale,units
entity,Example Company
""" + "\n".join(f"{f},0" for f in FIELDS)

def dump(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"), ensure_ascii=True)

def sha(x):
    return hashlib.sha256(x.encode()).hexdigest()

def parse(body):
    if not isinstance(body,str) or not 1 <= len(body) <= 8000:
        raise ValueError("Statement input limit")
    lines=body.splitlines()
    if not 1 <= len(lines) <= 32 or any(not line.strip() or len(line)>400 or any(ord(c)<32 for c in line) for line in lines):
        raise ValueError("One nonempty CSV record per physical line is required")
    rows=[]
    for line in lines:
        row=next(csv.reader([line],strict=True))
        rows.append(row)
    header=rows[0]
    if not 2 <= len(header) <= 4 or header[0]!="metric" or not all(re.fullmatch(r"20\d{2}",x) for x in header[1:]):
        raise ValueError("Header must be metric followed by 1–3 fiscal years")
    years=list(map(int,header[1:]))
    if years!=list(range(years[0],years[0]+len(years))):
        raise ValueError("Fiscal years must be consecutive and ascending")
    rec={}
    for i,row in enumerate(rows[1:],2):
        if len(row)!=len(header) or row[0] in rec or row[0] not in {"currency","scale","entity",*FIELDS}:
            raise ValueError("Unknown/duplicate metric or wrong number of values")
        rec[row[0]]={"line":i,"values":row[1:]}
    if set(rec)!={"currency","scale","entity",*FIELDS}:
        raise ValueError("Complete template required; missing fields are never treated as zero")
    currency=rec["currency"]["values"][0]
    scale=rec["scale"]["values"][0]
    entity=rec["entity"]["values"][0]
    if not re.fullmatch(r"[A-Z]{3}",currency) or scale not in ("units","thousands","millions") or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .,&()'_-]{0,79}",entity):
        raise ValueError("Use 3-letter currency label, units/thousands/millions scale and plain entity name")
    for k in ("currency","scale","entity"):
        if len(set(rec[k]["values"]))!=1:
            raise ValueError("Mixed entity, currency or scale")
    for name in FIELDS:
        for s in rec[name]["values"]:
            if not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,2})?",s) or (name in NONNEG and Decimal(s)<0):
                raise ValueError("Invalid numeric amount: " + name)
    return {"years":years,"rows":rec,"currency":currency,"scale":scale,"entity":entity,"source_sha256":sha(body)}

def display(v):
    if v is None:
        return None
    if isinstance(v,Fraction):
        with localcontext() as c:
            c.prec=80
            v=Decimal(v.numerator)/Decimal(v.denominator)
    with localcontext() as c:
        c.prec=80
        return format(v.quantize(Decimal("0.01"),rounding=ROUND_HALF_EVEN),"f")

def primary(data):
    # Exact rational arithmetic (including decimal amounts as fractions).
    results=[]
    last=None
    for i,year in enumerate(data["years"]):
        v={k:Fraction(data["rows"][k]["values"][i]) for k in FIELDS}
        d={
            "balance":v["assets"]-v["liabilities"]-v["equity"],
            "current_assets_bound":v["assets"]-v["current_assets"],
            "current_liabilities_bound":v["liabilities"]-v["current_liabilities"],
            "cash_bound":v["current_assets"]-v["cash_balance"],
            "debt_bound":v["liabilities"]-v["interest_bearing_debt"],
            "gross_profit":v["revenue"]-v["cogs"]-v["gross_profit"],
            "operating_income":v["gross_profit"]-v["operating_expenses"]-v["operating_income"],
            "net_income":v["operating_income"]+v["other_income_net"]-v["interest_expense"]-v["income_tax"]-v["net_income"],
            "cash_rollforward":v["opening_cash"]+sum(v[k] for k in ("cash_from_operations","cash_from_investing","cash_from_financing","fx_effect"))-v["closing_cash"],
            "cash_tie":v["closing_cash"]-v["cash_balance"],
        }
        if last is not None:
            d["cash_continuity"]=v["opening_cash"]-last["closing_cash"]
        checks={k:{"pass":x==0 if k in EQUALITY else x>=0,"difference":display(x)} for k,x in d.items()}
        valid=all(c["pass"] for c in checks.values())
        m={}
        if valid:
            def divide(n,den,f=1):
                return f*n/den if den>0 else None
            m={
                "gross_margin_pct":divide(v["gross_profit"],v["revenue"],100),
                "operating_margin_pct":divide(v["operating_income"],v["revenue"],100),
                "net_margin_pct":divide(v["net_income"],v["revenue"],100),
                "current_ratio":divide(v["current_assets"],v["current_liabilities"]),
                "debt_to_equity":divide(v["interest_bearing_debt"],v["equity"]),
                "debt_to_assets":divide(v["interest_bearing_debt"],v["assets"]),
                "operating_cash_margin_pct":divide(v["cash_from_operations"],v["revenue"],100),
                "working_capital":v["current_assets"]-v["current_liabilities"],
                "simplified_free_cash_flow":v["cash_from_operations"]-v["capex"],
            }
            if last is not None and results[-1]["valid"]:
                m["return_on_average_assets_pct"]=divide(v["net_income"],(v["assets"]+last["assets"])/2,100)
                m["revenue_growth_pct"]=divide(v["revenue"]-last["revenue"],last["revenue"],100)
        results.append({"year":year,"valid":valid,"checks":checks,"metrics":{k:display(x) for k,x in m.items()}})
        last=v
    return results

def independent(data):
    # Separate integer-cent arithmetic for reconciliation; Decimal ratios.
    # Equality is assessed at exact supplied precision, no silently accepted rounding tolerance.
    out=[]
    prev=None
    for i,y in enumerate(data["years"]):
        def cents(k):
            s=data["rows"][k]["values"][i]
            negative=s.startswith("-")
            a,_,b=s.lstrip("-").partition(".")
            return (-1 if negative else 1)*(int(a)*100+int((b+"00")[:2]))
        a,l,e,ca,cl,cash,debt=(cents(k) for k in FIELDS[:7])
        rev,cost,gross,opex,op,other,interest,tax,net=(cents(k) for k in FIELDS[7:16])
        opening,cfo,cfi,cff,fx,closing,capex=(cents(k) for k in FIELDS[16:])
        delta={
            "balance":a-(e+l),"current_assets_bound":a-ca,"current_liabilities_bound":l-cl,
            "cash_bound":ca-cash,"debt_bound":l-debt,"gross_profit":rev-(gross+cost),
            "operating_income":gross-(op+opex),"net_income":op-(net-other+interest+tax),
            "cash_rollforward":(cfo+cfi+cff+fx)-(closing-opening),"cash_tie":closing-cash,
        }
        if prev is not None:
            delta["cash_continuity"]=opening-prev[2]
        checks={k:{"pass":x==0 if k in EQUALITY else x>=0,"difference":display(Decimal(x)/100)} for k,x in delta.items()}
        valid=all(t["pass"] for t in checks.values()); metrics={}
        if valid:
            with localcontext() as ctx:
                ctx.prec=80
                def ratio(num,den,f=1):
                    return display(Decimal(num*f)/Decimal(den)) if den>0 else None
                metrics={
                    "gross_margin_pct":ratio(gross,rev,100),
                    "operating_margin_pct":ratio(op,rev,100),
                    "net_margin_pct":ratio(net,rev,100),
                    "current_ratio":ratio(ca,cl),"debt_to_equity":ratio(debt,e),"debt_to_assets":ratio(debt,a),
                    "operating_cash_margin_pct":ratio(cfo,rev,100),
                    "working_capital":display(Decimal(ca-cl)/100),
                    "simplified_free_cash_flow":display(Decimal(cfo-capex)/100),
                }
                if prev is not None and out[-1]["valid"]:
                    metrics["return_on_average_assets_pct"]=ratio(net,a+prev[0],200)
                    metrics["revenue_growth_pct"]=ratio(rev-prev[1],prev[1],100)
        out.append({"year":y,"valid":valid,"checks":checks,"metrics":metrics})
        prev=(a,rev,closing)
    return out

def render(data,analysis):
    refs=lambda keys: ", ".join(f"L{data['rows'][k]['line']} {k}" for k in keys)
    rows=[f"Financial statement review · {data['entity']}",
        f"Reported scale: {data['currency']} {data['scale']} · user-supplied annual statement values",
        "Exact reconciliation; differences may reflect rounding, scope or transcription errors, not fraud.",
        f"Input SHA-256: {data['source_sha256']}"]
    for year in analysis:
        rows.append(f"\nFiscal year {year['year']} · "+("CHECKS AGREE" if year["valid"] else "RECONCILIATION FLAGGED"))
        for key,check in year["checks"].items():
            rows.append(f"{'PASS' if check['pass'] else 'FLAG'} {key}: difference {check['difference']} · {refs(CHECKS[key])}"+(" (opening current year vs closing prior year)" if key=="cash_continuity" else ""))
        if not year["valid"]:
            rows.append("Ratios withheld for this year pending reconciliation.")
            continue
        for key,value in year["metrics"].items():
            suffix="%" if key.endswith("_pct") else "×" if key in ("current_ratio","debt_to_equity","debt_to_assets") else " "+data["currency"]+" "+data["scale"]
            rows.append(f"{key}: "+("undefined (nonpositive denominator)" if value is None else value+suffix)+" · "+refs(METRICS[key])+(" (current and previous year)" if key in ("return_on_average_assets_pct","revenue_growth_pct") else ""))
    rows.append("\nIndependent integer-cent/Decimal checks agree with rational calculations. This is a limited consistency screen, not an audit, valuation, authenticated filing or investment recommendation. No live data or model call.")
    return "\n".join(rows)

def step(name,body,inputs):
    if body.strip().lower() in ("help","template"):
        return HELP
    if name=="statement_intake":
        return dump(parse(body))
    if name=="statement_analyze":
        return dump(primary(json.loads(inputs["statement_intake"])))
    if name=="statement_verify":
        data=parse(body)
        if dump(data)!=inputs["statement_intake"] or dump(independent(data))!=inputs["statement_analyze"]:
            raise ValueError("Independent statement check disagreement; no report produced.")
        return sha(inputs["statement_intake"]+"\n"+inputs["statement_analyze"])
    if name=="statement_report":
        if inputs["statement_verify"]!=sha(inputs["statement_intake"]+"\n"+inputs["statement_analyze"]):
            raise ValueError("Unverified analysis")
        return render(json.loads(inputs["statement_intake"]),json.loads(inputs["statement_analyze"]))
    raise ValueError("Unrecognized statement operation")
