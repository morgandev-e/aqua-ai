"""Explicit same-period peer comparison. Educational supplied figures only."""
import json
import re
from datetime import date
from decimal import Decimal,localcontext
from fractions import Fraction
import portfolio as p
import project_review as pr

SOURCE="https://pages.stern.nyu.edu/~adamodar/New_Home_Page/definitions.html"
METRICS={
 "revenue_growth_pct":"Revenue growth (%)","gross_margin_pct":"Gross margin (%)","ebit_margin_pct":"EBIT margin (%)",
 "ebitda_margin_pct":"EBITDA margin (%)","net_margin_pct":"Net margin (%)","return_average_assets_pct":"Return on average assets (%)",
 "return_average_equity_pct":"Return on average equity (%)","current_ratio":"Current ratio (x)","debt_equity":"Interest-bearing debt / book equity (x)",
 "interest_coverage":"EBIT / interest (x)","cfo_margin_pct":"Operating cash margin (%)","fcf_margin_pct":"CFO less capex margin (%)",
 "net_debt_ebitda":"Debt less unrestricted cash / EBITDA (x)","ev_revenue":"EV / revenue (x)","ev_ebitda":"EV / EBITDA (x)",
 "price_earnings":"Market cap / net income (x)","price_book":"Market cap / book equity (x)"}
FIELDS={"revenue","prior_revenue","cogs","ebit","depreciation","net_income","assets","prior_assets","liabilities","equity","prior_equity","current_assets","current_liabilities","cash","debt","interest","cfo","capex","market_cap","preferred_market_value","minority_market_value","nonoperating_cash"}
SIGNED={"ebit","net_income","equity","prior_equity","cfo"}
MARKET={"market_cap","preferred_market_value","minority_market_value","nonoperating_cash"}
META={"name","period_end","valuation_date","industry","basis","currency","scale"}
def company(name,revenue="100",net="10",cap="120"):
    return dict(name=name,period_end="2025-12-31",valuation_date="2025-12-31",industry="Example manufacturing",basis="US GAAP",currency="USD",scale="millions",
        revenue=revenue,prior_revenue="90",cogs="60",ebit="15",depreciation="5",net_income=net,assets="100",prior_assets="90",liabilities="60",equity="40",prior_equity="35",
        current_assets="50",current_liabilities="25",cash="10",debt="30",interest="3",cfo="16",capex="6",market_cap=cap,preferred_market_value="0",minority_market_value="0",nonoperating_cash="10")
EXAMPLE={"peers":[company("Alpha"),company("Beta","120","14","160"),company("Gamma","80","-5","90")]}
HELP="""Peer comparison · supplied historical or hypothetical figures
Use peer-comparison: followed by JSON, or attach JSON and type peer-comparison.
Example: """+json.dumps(EXAMPLE)+"""
Use 2–6 named companies with identical full annual period-end, valuation date (same as or later than period end), reported industry, accounting basis, currency and scale. Provide prior annual revenue, opening assets and equity, current closing balances and annual results. Enter all amounts as quoted decimals. Market cap, preferred value, minority value and nonoperating cash may all be null if unavailable; mixed missing market inputs are rejected. Equity and net income must represent common equity/earnings; where preferred/minority exist, common book equity would not reconcile to total equity, so this simplified contract requires zero preferred/minority value when market figures are supplied. Use consolidated common-only nonfinancial businesses. Assets = liabilities + equity; current assets, cash and debt must fit their closing balances. COGS and capex are positive magnitudes. EV bridge: market cap + debt - nonoperating cash (no other claims). Ratios with nonpositive denominators and negative EV multiples are not meaningful; excluded from medians. No live market data, accounting assurance, ranking or investment advice."""

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Peer contract limit: 7,500 characters.")
    try:d=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON peer contract.") from None
    if not isinstance(d,dict) or set(d)!={"peers"} or not isinstance(d["peers"],list) or not 2<=len(d["peers"])<=6:raise ValueError("Use 2–6 companies.")
    names=set();anchor=None
    for s in d["peers"]:
        if not isinstance(s,dict) or set(s)!=FIELDS|META:raise ValueError("Use exact peer fields.")
        if not isinstance(s["name"],str) or not p.SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names:raise ValueError("Names must be unique simple labels.")
        names.add(s["name"].casefold())
        for key in ("industry","basis"):
            if not isinstance(s[key],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .&/-]{0,63}",s[key]):raise ValueError("Specify industry and accounting basis.")
        for key in ("period_end","valuation_date"):
            if not isinstance(s[key],str) or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}",s[key]):raise ValueError("Use ISO dates.")
            date.fromisoformat(s[key])
        if s["valuation_date"]<s["period_end"]:raise ValueError("Valuation date predates results.")
        if not isinstance(s["currency"],str) or not re.fullmatch(r"[A-Z]{3}",s["currency"]) or s["scale"] not in ("units","thousands","millions"):raise ValueError("Specify currency and scale.")
        signature=tuple(s[k] for k in sorted(META-{"name"}))
        if anchor is None:anchor=signature
        elif signature!=anchor:raise ValueError("Incompatible peer metadata; align periods, industry, basis, currency, scale and valuation date.")
        missing=[s[k] is None for k in MARKET]
        if any(missing) and not all(missing):raise ValueError("Market bridge must be complete or entirely unavailable.")
        for k in FIELDS:
            if k in MARKET and s[k] is None:continue
            p.decimal_str(s[k],-10**12 if k in SIGNED else 0,10**12)
        x={k:Fraction(s[k]) for k in FIELDS if s[k] is not None}
        if x["assets"]!=x["liabilities"]+x["equity"]:raise ValueError("Closing balance sheet does not reconcile.")
        if x["prior_equity"]>x["prior_assets"] or x["current_assets"]>x["assets"] or x["current_liabilities"]>x["liabilities"] or x["cash"]>x["current_assets"] or x["debt"]>x["liabilities"]:raise ValueError("Balance components exceed totals.")
        if "market_cap" in x and (x["market_cap"]<=0 or x["preferred_market_value"] or x["minority_market_value"] or x["nonoperating_cash"]>x["cash"]):raise ValueError("Unsupported market bridge: positive common cap, no other equity claims, and nonoperating cash within cash.")
    return d
def intake(d):return dict(source_sha256=pr.digest(d),input=d,method="same-basis peer ratios, exact unweighted group median")
def primary(d):
    with localcontext() as ctx:
        ctx.prec=120
        rows=[];raw=[]
        for co in d["peers"]:
            x={k:Fraction(co[k]) for k in FIELDS if co[k] is not None};n=x["revenue"];prior=x["prior_revenue"];ebitda=x["ebit"]+x["depreciation"]
            ev=x["market_cap"]+x["debt"]-x["nonoperating_cash"] if "market_cap" in x else None
            def rat(a,b,m=1):return a*m/b if a is not None and b>0 else None
            ev_ok=ev if ev is not None and ev>=0 else None
            mc=x.get("market_cap")
            vals=dict(revenue_growth_pct=rat(n-prior,prior,100),gross_margin_pct=rat(n-x["cogs"],n,100),
                 ebit_margin_pct=rat(x["ebit"],n,100),ebitda_margin_pct=rat(ebitda,n,100),net_margin_pct=rat(x["net_income"],n,100),
                 return_average_assets_pct=rat(x["net_income"],(x["assets"]+x["prior_assets"])/2,100),
                 return_average_equity_pct=rat(x["net_income"],(x["equity"]+x["prior_equity"])/2,100) if x["equity"]>0 and x["prior_equity"]>0 else None,
                 current_ratio=rat(x["current_assets"],x["current_liabilities"]),debt_equity=rat(x["debt"],x["equity"]),interest_coverage=rat(x["ebit"],x["interest"]),
                 cfo_margin_pct=rat(x["cfo"],n,100),fcf_margin_pct=rat(x["cfo"]-x["capex"],n,100),net_debt_ebitda=rat(x["debt"]-x["cash"],ebitda),
                 ev_revenue=rat(ev_ok,n),ev_ebitda=rat(ev_ok,ebitda),price_earnings=rat(mc,x["net_income"]),price_book=rat(mc,x["equity"]))
            raw.append(vals);rows.append(dict(name=co["name"],enterprise_value=p.fmt(ev) if ev is not None else None,metrics={k:p.fmt(v) if v is not None else None for k,v in vals.items()}))
        med={}
        for k in METRICS:
            a=sorted(v[k] for v in raw if v[k] is not None);n=len(a);mid=(a[(n-1)//2]+a[n//2])/2 if n else None
            med[k]=dict(valid=n,median=p.fmt(mid) if mid is not None else None)
        return dict(companies=rows,group=med)
def secondary(d):
    # Independently express ratios as numerator/denominator pairs and use Decimal.
    with localcontext() as ctx:
        ctx.prec=120
        rows=[];raw=[]
        for co in d["peers"]:
            x={k:Decimal(co[k]) for k in FIELDS if co[k] is not None}
            revenue=x["revenue"];earn=x["net_income"];ebit=x["ebit"];ebitda=ebit+x["depreciation"]
            ev=None if "market_cap" not in x else x["market_cap"]-(x["nonoperating_cash"]-x["debt"])
            mc=x.get("market_cap");eligible_ev=ev if ev is not None and ev>=0 else None
            pairs={
              "revenue_growth_pct":(100*revenue-100*x["prior_revenue"],x["prior_revenue"]),
              "gross_margin_pct":(100*(revenue-x["cogs"]),revenue),"ebit_margin_pct":(100*ebit,revenue),
              "ebitda_margin_pct":(100*ebitda,revenue),"net_margin_pct":(100*earn,revenue),
              "return_average_assets_pct":(200*earn,x["assets"]+x["prior_assets"]),
              "return_average_equity_pct":(200*earn,x["equity"]+x["prior_equity"] if min(x["equity"],x["prior_equity"])>0 else Decimal(0)),
              "current_ratio":(x["current_assets"],x["current_liabilities"]),"debt_equity":(x["debt"],x["equity"]),
              "interest_coverage":(ebit,x["interest"]),"cfo_margin_pct":(100*x["cfo"],revenue),
              "fcf_margin_pct":(100*x["cfo"]-100*x["capex"],revenue),"net_debt_ebitda":(x["debt"]-x["cash"],ebitda),
              "ev_revenue":(eligible_ev,revenue),"ev_ebitda":(eligible_ev,ebitda),"price_earnings":(mc,earn),"price_book":(mc,x["equity"])}
            vals={k:a/b if a is not None and b>0 else None for k,(a,b) in pairs.items()}
            raw.append(vals);rows.append(dict(name=co["name"],enterprise_value=p.fmt(ev) if ev is not None else None,metrics={k:p.fmt(v) if v is not None else None for k,v in vals.items()}))
        import statistics
        group={}
        for k in METRICS:
            data=[v[k] for v in raw if v[k] is not None];group[k]=dict(valid=len(data),median=p.fmt(statistics.median(data)) if data else None)
        return dict(companies=rows,group=group)
def verify(d,i,a):
    if pr.dump(i)!=pr.dump(intake(d)) or pr.dump(a)!=pr.dump(primary(d)):raise ValueError("Peer source or analysis changed.")
    b=secondary(d);p.compare(a,b)
    return dict(status="verified",source_sha256=i["source_sha256"],analysis_sha256=pr.digest(a),verification_sha256=pr.digest([i,a,b]),precision="0.000001 displayed units",method_reference=SOURCE)
def render(d,a,v):
    first=d["peers"][0];out=["Company peer comparison · supplied figures only",
     f"{first['industry']} · {first['basis']} · annual period {first['period_end']} · market date {first['valuation_date']} · {first['currency']} {first['scale']}",
     "Independent arithmetic check: verified",f"Source digest: {v['source_sha256']}",
     "Metric | "+" | ".join(s["name"] for s in a["companies"])+" | Group median | Valid count"]
    for k,label in METRICS.items():
        g=a["group"][k];out.append(" | ".join([label]+[s["metrics"][k] if s["metrics"][k] is not None else "N/M" for s in a["companies"]]+[g["median"] if g["median"] is not None else "N/M",str(g["valid"])]))
    out.append("EV (supplied market bridge): "+" | ".join(s["name"]+": "+(s["enterprise_value"] or "unavailable") for s in a["companies"]))
    out.extend(["","N/M = unavailable or not meaningful under this contract. Nonpositive denominators are excluded; P/E excludes nonpositive net income; EV multiples exclude negative EV; ROE excludes nonpositive opening or closing equity. Net debt/EBITDA may be negative for net cash. Negative EBIT coverage indicates an operating loss, not a payment capacity guarantee. A median with only one observation is that observation, not a robust benchmark.",
                "Group medians are unweighted, include every eligible supplied peer, and use unrounded values. Same metadata is user-attested; classification, accounting choices, one-off items, capital structures, size, risk and growth may differ. EV combines supplied valuation-date equity with period-end debt/cash; it excludes other claims and nonoperating items. CFO less capex is not FCFF. This is not a price target, ranking, audited statement or investing recommendation.","Method reference: "+SOURCE])
    return "\n".join(out)
def step(name,body,inputs):
    if name=="peers_report" and body.strip().lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="peers_intake":return pr.dump(intake(d))
    i=json.loads(inputs["peers_intake"])
    if i!=intake(d):raise ValueError("Peer intake mismatch.")
    if name=="peers_analyze":return pr.dump(primary(d))
    a=json.loads(inputs["peers_analyze"])
    if name=="peers_verify":return pr.dump(verify(d,i,a))
    if name=="peers_report":
        v=json.loads(inputs["peers_verify"])
        if v!=verify(d,i,a):raise ValueError("Peer verification changed.")
        return render(d,a,v)
    raise ValueError("Unknown peer step.")
