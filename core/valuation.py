"""Bounded educational FCFF valuation, with two independent calculation paths."""
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction
import portfolio as p
import project_review as pr

SOURCE="https://pages.stern.nyu.edu/adamodar/pdfiles/eqnotes/dcfallA.pdf"
EXAMPLE={"currency":"USD","scale":"millions","cash":"20","debt":"50","shares":"10","base":"Base",
 "scenarios":[{"name":"Bear","fcff":["8","9","10"],"wacc_pct":"12","growth_pct":"1"},
 {"name":"Base","fcff":["10","12","14"],"wacc_pct":"10","growth_pct":"2"},
 {"name":"Bull","fcff":["12","15","18"],"wacc_pct":"9","growth_pct":"3"}],
 "sensitivity":{"wacc_pct":["8","10","12"],"growth_pct":["1","2","3"]}}
HELP="""DCF valuation · explicit hypothetical assumptions
Use dcf-valuation: followed by JSON, or attach a JSON file and type dcf-valuation.
Example: """+json.dumps(EXAMPLE)+"""
All amounts, percentages and shares are quoted decimal strings. Supply currency, scale (units/thousands/millions), nonoperating cash, market-value debt, positive fully diluted shares in matching scale, named base scenario, 1–5 scenarios with 1–8 equal annual end-of-year FCFF values, WACC and perpetual growth. Each scenario must have positive final FCFF, WACC > growth by at least 0.01 percentage points. Sensitivity uses base FCFF and same bridge with up to 7 ordered rates on each axis; invalid cells are omitted. Cash and debt are assumed the only adjustments; other claims/assets are excluded. Negative residuals indicate a modeled deficit, not a negative stock price. No live prices, forecast validation or investment advice."""

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("DCF contract limit: 7,500 characters.")
    try:d=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON DCF contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLE):raise ValueError("Use the exact DCF contract fields.")
    if not isinstance(d["currency"],str) or not re.fullmatch(r"[A-Z]{3}",d["currency"]) or d["scale"] not in ("units","thousands","millions"):raise ValueError("Specify currency and scale.")
    for key in ("cash","debt"):p.decimal_str(d[key],0,10**12)
    p.decimal_str(d["shares"],"0.000001",10**12)
    scenarios=d["scenarios"]
    if not isinstance(scenarios,list) or not 1<=len(scenarios)<=5:raise ValueError("Use 1–5 scenarios.")
    names=set();horizon=None
    for s in scenarios:
        if not isinstance(s,dict) or set(s)!={"name","fcff","wacc_pct","growth_pct"} or not isinstance(s["name"],str) or not p.SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names:raise ValueError("Invalid or duplicate scenario.")
        names.add(s["name"].casefold())
        f=s["fcff"]
        if not isinstance(f,list) or not 1<=len(f)<=8 or horizon not in (None,len(f)):raise ValueError("Use equal 1–8 year forecast horizons.")
        horizon=len(f)
        for x in f:p.decimal_str(x,-10**12,10**12)
        if Fraction(f[-1])<=0:raise ValueError("Final FCFF must be positive.")
        p.decimal_str(s["wacc_pct"],"0.01",100);p.decimal_str(s["growth_pct"],-50,50)
        if Fraction(s["wacc_pct"])-Fraction(s["growth_pct"])<Fraction(1,100):raise ValueError("Discount rate must exceed growth by at least 0.01 percentage points.")
    if not isinstance(d["base"],str) or d["base"] not in [s["name"] for s in scenarios]:raise ValueError("Name a supplied base scenario.")
    grid=d["sensitivity"]
    if not isinstance(grid,dict) or set(grid)!={"wacc_pct","growth_pct"}:raise ValueError("Supply sensitivity axes.")
    for key,lo,hi in [("wacc_pct","0.01",100),("growth_pct",-50,50)]:
        axis=grid[key]
        if not isinstance(axis,list) or not 1<=len(axis)<=7:raise ValueError("Use 1–7 rates per axis.")
        for x in axis:p.decimal_str(x,lo,hi)
        if list(map(Fraction,axis))!=sorted(set(map(Fraction,axis))):raise ValueError("Axes must be strictly increasing.")
    return d

def intake(d):
    return dict(source_sha256=pr.digest(d),input=d,method="annual end-of-year FCFF / Gordon growth")

def calculate(d,converter,independent):
    with localcontext() as ctx:
        ctx.prec=120
        c=converter;diff=c("0.01");cash=c(d["cash"]);debt=c(d["debt"]);shares=c(d["shares"])
        def value(s,wacc,growth):
            w,g=c(wacc),c(growth)
            if w-g<diff:return None
            r=w/100;g=g/100
            flows=list(map(c,s["fcff"]));n=len(flows);factor=1+r
            if independent:
                # Discount recursively; derive terminal PV from the geometric series.
                discount=c(1);pv=[]
                for f in flows:
                    discount/=factor;pv.append(f*discount)
                ratio=(1+g)/factor
                terminal_pv=flows[-1]*discount*ratio/(1-ratio)
                terminal=terminal_pv/discount
            else:
                pv=[f/factor**t for t,f in enumerate(flows,1)]
                terminal=flows[-1]*(1+g)/(r-g)
                terminal_pv=terminal/factor**n
            ev=sum(pv)+terminal_pv;equity=ev+cash-debt
            return dict(pv_fcff=[p.fmt(x) for x in pv],pv_explicit=p.fmt(sum(pv)),terminal=p.fmt(terminal),pv_terminal=p.fmt(terminal_pv),operating_value=p.fmt(ev),
                equity_residual=p.fmt(equity),per_share=p.fmt(equity/shares) if equity>=0 else None,
                terminal_share_pct=p.fmt(100*terminal_pv/ev) if ev>0 else None)
        scenarios=[dict(name=s["name"],**value(s,s["wacc_pct"],s["growth_pct"])) for s in d["scenarios"]]
        base=next(s for s in d["scenarios"] if s["name"]==d["base"]);axes=d["sensitivity"]
        grid=[]
        for w in axes["wacc_pct"]:
            row=[]
            for g in axes["growth_pct"]:
                result=value(base,w,g)
                row.append(None if result is None else result["equity_residual"])
            grid.append(row)
        return dict(scenarios=scenarios,sensitivity_equity=grid)
def primary(d):return calculate(d,Fraction,False)
def secondary(d):return calculate(d,Decimal,True)
def verify(d,i,a):
    if pr.dump(i)!=pr.dump(intake(d)) or pr.dump(a)!=pr.dump(primary(d)):raise ValueError("DCF source or analysis changed.")
    check=secondary(d);p.compare(a,check)
    return dict(status="verified",source_sha256=i["source_sha256"],analysis_sha256=pr.digest(a),
                verification_sha256=pr.digest([i,a,check]),precision="0.000001 displayed units",method_reference=SOURCE)
def render(d,a,v):
    out=["DCF valuation · hypothetical inputs",f"Currency: {d['currency']} · amounts in {d['scale']} · per-share in currency units",f"Cash {d['cash']} · debt {d['debt']} · diluted shares {d['shares']} ({d['scale']})",
         "Independent arithmetic check: verified",f"Source digest: {v['source_sha256']}"]
    for s,x in zip(d["scenarios"],a["scenarios"]):
        out.extend(["",f"{s['name']} · WACC {s['wacc_pct']}% · growth {s['growth_pct']}%",
          "Forecast FCFF: "+", ".join(s["fcff"]),"Discounted FCFF: "+", ".join(x["pv_fcff"]),
          f"PV explicit cash flows: {x['pv_explicit']}",f"Terminal value: {x['terminal']} · PV terminal: {x['pv_terminal']}",
          f"Operating enterprise value: {x['operating_value']}",f"Equity residual (EV + cash − debt): {x['equity_residual']}",
          "Per-share estimate: "+(x["per_share"] if x["per_share"] is not None else "not meaningful; modeled residual deficit"),
          "PV terminal / operating value: "+(x["terminal_share_pct"]+"%" if x["terminal_share_pct"] is not None else "undefined")])
    out.extend(["",f"Base sensitivity: {d['base']} · equity residual in {d['currency']} {d['scale']}","WACC / growth: "+ " | ".join(g+"%" for g in d["sensitivity"]["growth_pct"])])
    for w,row in zip(d["sensitivity"]["wacc_pct"],a["sensitivity_equity"]):
        out.append(w+"%: "+" | ".join(x if x is not None else "invalid" for x in row))
    out.extend(["","Assumptions: annual end-of-year unlevered cash flows, same currency and nominal/real basis as WACC, perpetual constant growth, positive final cash flow, fixed cash/debt/share bridge. Excludes other nonoperating assets, claims, dilution changes and distress optionality. Terminal-heavy estimates are sensitive; no inputs or scenario probabilities have been independently validated. Negative residual is not a negative stock price. This is educational arithmetic, not a live valuation, price target, forecast or investment recommendation.",
    "Method reference: "+SOURCE])
    return "\n".join(out)
def step(name,body,inputs):
    if name=="valuation_report" and body.strip().lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="valuation_intake":return pr.dump(intake(d))
    i=json.loads(inputs["valuation_intake"])
    if i!=intake(d):raise ValueError("DCF intake mismatch.")
    if name=="valuation_analyze":return pr.dump(primary(d))
    a=json.loads(inputs["valuation_analyze"])
    if name=="valuation_verify":return pr.dump(verify(d,i,a))
    if name=="valuation_report":
        v=json.loads(inputs["valuation_verify"])
        if v!=verify(d,i,a):raise ValueError("DCF verification changed.")
        return render(d,a,v)
    raise ValueError("Unknown valuation step.")
