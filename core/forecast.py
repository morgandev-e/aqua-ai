"""Hypothetical annual operating and liquidity forecast. All drivers supplied."""
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction
import project_review as pr
import portfolio as p

SOURCE="https://pages.stern.nyu.edu/~adamodar/New_Home_Page/littlebook/cashflows.htm"
DRIVERS={"growth_pct":(-100,100),"ebitda_margin_pct":(-100,100),"depreciation_pct":(0,100),
         "capex_pct":(0,100),"nwc_pct":(-100,100),"tax_pct":(0,100),"interest_pct":(0,100),
         "principal":(0,10**12)}
def example_year(g,m,principal="5"):
    return dict(growth_pct=g,ebitda_margin_pct=m,depreciation_pct="4",capex_pct="6",nwc_pct="15",tax_pct="25",interest_pct="6",principal=principal)
EXAMPLE=dict(currency="USD",scale="millions",opening_revenue="100",opening_cash="15",opening_debt="30",opening_nwc="15",minimum_cash="5",
             scenarios=[dict(name="Bear",years=[example_year("-10","8"),example_year("0","10")]),
                        dict(name="Base",years=[example_year("10","20"),example_year("8","21")]),
                        dict(name="Bull",years=[example_year("20","25"),example_year("15","27")])])
HELP="""Operating and liquidity forecast · hypothetical annual drivers
Use financial-forecast: followed by JSON, or attach JSON and type financial-forecast.
Example: """+json.dumps(EXAMPLE)+"""
Provide opening balances, minimum cash buffer, 1–3 named scenarios, and 1–6 equal-horizon annual driver rows. All numeric fields are quoted decimal strings. Rates are percentages; cash, debt, revenue, working capital and scheduled principal use the supplied currency and scale.
Revenue growth compounds; EBITDA margin and depreciation, capex and ending operating net working capital are percentages of annual revenue. Interest uses opening debt. Principal cannot exceed remaining debt. Simplified cash tax applies only to positive earnings after interest; FCFF uses a separate unlevered tax calculation. No loss carryforwards, new borrowing, equity issuance, payouts, asset sales, PP&E roll-forward or intra-year timing. Negative modeled cash indicates unmet funding, not a real negative bank balance. Year-end shortfall is relative to the supplied minimum buffer; peak shortfall is not a financing commitment. No live inputs, probabilistic forecasts or investment advice."""

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Forecast contract limit: 7,500 characters.")
    try:d=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON forecast contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLE):raise ValueError("Use exact forecast contract fields.")
    if not isinstance(d["currency"],str) or not re.fullmatch(r"[A-Z]{3}",d["currency"]) or d["scale"] not in ("units","thousands","millions"):raise ValueError("Specify currency and scale.")
    for k in ("opening_revenue","opening_cash","opening_debt","minimum_cash"):p.decimal_str(d[k],0,10**12)
    p.decimal_str(d["opening_nwc"],-10**12,10**12)
    if not isinstance(d["scenarios"],list) or not 1<=len(d["scenarios"])<=3:raise ValueError("Use 1–3 scenarios.")
    names=set();horizon=None
    for s in d["scenarios"]:
        if not isinstance(s,dict) or set(s)!={"name","years"} or not isinstance(s["name"],str) or not p.SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names:raise ValueError("Invalid scenario name.")
        names.add(s["name"].casefold());ys=s["years"]
        if not isinstance(ys,list) or not 1<=len(ys)<=6 or horizon not in (None,len(ys)):raise ValueError("Use equal 1–6 year horizons.")
        horizon=len(ys);debt=Fraction(d["opening_debt"])
        for y in ys:
            if not isinstance(y,dict) or set(y)!=set(DRIVERS):raise ValueError("Use exact annual driver fields.")
            for k,(lo,hi) in DRIVERS.items():p.decimal_str(y[k],lo,hi)
            debt-=Fraction(y["principal"])
            if debt<0:raise ValueError("Scheduled principal exceeds remaining debt.")
    return d

def intake(d):return dict(source_sha256=pr.digest(d),input=d,method="annual operating drivers / scheduled debt / no new funding")
def pack(**kwargs):return {k:p.fmt(x) if isinstance(x,(Fraction,Decimal)) else x for k,x in kwargs.items()}
def primary(d):
    with localcontext() as c:
        c.prec=120
        out=[]
        for s in d["scenarios"]:
            revenue,cash,debt,nwc,buffer=map(Fraction,(d[k] for k in ("opening_revenue","opening_cash","opening_debt","opening_nwc","minimum_cash")))
            rows=[];peak=max(Fraction(0),buffer-cash);first=0 if cash<buffer else None
            for t,y in enumerate(s["years"],1):
                x={k:Fraction(v)/100 if k!="principal" else Fraction(v) for k,v in y.items()}
                revenue*=1+x["growth_pct"];ebitda=revenue*x["ebitda_margin_pct"];dep=revenue*x["depreciation_pct"];ebit=ebitda-dep
                interest=debt*x["interest_pct"];pretax=ebit-interest;tax=max(pretax,0)*x["tax_pct"];net=pretax-tax
                end_nwc=revenue*x["nwc_pct"];delta=end_nwc-nwc;nwc=end_nwc;capex=revenue*x["capex_pct"]
                cfo=net+dep-delta;fcff=ebit-max(ebit,0)*x["tax_pct"]+dep-capex-delta
                change=cfo-capex-x["principal"];cash+=change;debt-=x["principal"]
                gap=max(Fraction(0),buffer-cash);peak=max(peak,gap)
                if gap and first is None:first=t
                rows.append(pack(year=t,revenue=revenue,ebitda=ebitda,depreciation=dep,ebit=ebit,interest=interest,pretax=pretax,tax=tax,net_income=net,nwc=nwc,change_nwc=delta,capex=capex,cfo=cfo,fcff=fcff,principal=x["principal"],cash_change=change,closing_cash=cash,closing_debt=debt,buffer_shortfall=gap,interest_coverage=ebit/interest if interest else None))
            out.append(dict(name=s["name"],years=rows,peak_buffer_shortfall=p.fmt(peak),first_buffer_breach=first))
        return dict(scenarios=out)

def secondary(d):
    """Independent cumulative cash/debt roll-forward, separate direct component method."""
    with localcontext() as c:
        c.prec=120
        D=Decimal;out=[]
        initial={k:D(d[k]) for k in ("opening_revenue","opening_cash","opening_debt","opening_nwc","minimum_cash")}
        for s in d["scenarios"]:
            sales=[initial["opening_revenue"]];working=[initial["opening_nwc"]];balances=[initial["opening_cash"]];principal_paid=D(0);cashflows=[];rows=[]
            for t,y in enumerate(s["years"],1):
                v={k:D(z) for k,z in y.items()}
                sales.append(sales[-1]*(100+v["growth_pct"])/100);r=sales[-1]
                operating=r*(v["ebitda_margin_pct"]-v["depreciation_pct"])/100
                depreciation=r*v["depreciation_pct"]/100
                interest=(initial["opening_debt"]-principal_paid)*v["interest_pct"]/100
                pretax=operating-interest;tax=pretax*v["tax_pct"]/100 if pretax>0 else D(0)
                operating_tax=operating*v["tax_pct"]/100 if operating>0 else D(0)
                working.append(r*v["nwc_pct"]/100);delta=working[-1]-working[-2];capex=r*v["capex_pct"]/100
                gross_cash=r*v["ebitda_margin_pct"]/100
                cfo=gross_cash-interest-tax-delta;fcff=gross_cash-operating_tax-capex-delta
                principal_paid+=v["principal"];cashflows.append(gross_cash-interest-tax-delta-capex-v["principal"])
                balances.append(initial["opening_cash"]+sum(cashflows))
                gap=max(D(0),initial["minimum_cash"]-balances[-1])
                rows.append(pack(year=t,revenue=r,ebitda=gross_cash,depreciation=depreciation,ebit=operating,interest=interest,pretax=pretax,tax=tax,net_income=pretax-tax,nwc=working[-1],change_nwc=delta,capex=capex,cfo=cfo,fcff=fcff,principal=v["principal"],cash_change=cashflows[-1],closing_cash=balances[-1],closing_debt=initial["opening_debt"]-principal_paid,buffer_shortfall=gap,interest_coverage=operating/interest if interest else None))
            gaps=[max(D(0),initial["minimum_cash"]-b) for b in balances]
            out.append(dict(name=s["name"],years=rows,peak_buffer_shortfall=p.fmt(max(gaps)),first_buffer_breach=next((i for i,g in enumerate(gaps) if g>0),None)))
        return dict(scenarios=out)

def verify(d,i,a):
    if pr.dump(i)!=pr.dump(intake(d)) or pr.dump(a)!=pr.dump(primary(d)):raise ValueError("Forecast source or analysis changed.")
    b=secondary(d);p.compare(a,b)
    return dict(status="verified",source_sha256=i["source_sha256"],analysis_sha256=pr.digest(a),verification_sha256=pr.digest([i,a,b]),precision="0.000001 displayed units",method_reference=SOURCE)
def render(d,a,v):
    out=["Operating and liquidity forecast · hypothetical annual assumptions",f"{d['currency']} {d['scale']} · minimum cash buffer {d['minimum_cash']}",f"Opening cash {d['opening_cash']} · revenue {d['opening_revenue']} · debt {d['opening_debt']} · operating NWC {d['opening_nwc']}","Independent arithmetic check: verified",f"Source digest: {v['source_sha256']}"]
    for s in a["scenarios"]:
        out.extend(["",s["name"],"Year | Revenue | EBITDA | EBIT | Net income | CFO | FCFF | Cash | Debt | Buffer shortfall"])
        for y in s["years"]:
            out.append(" | ".join(str(y[k]) for k in ("year","revenue","ebitda","ebit","net_income","cfo","fcff","closing_cash","closing_debt","buffer_shortfall")))
        first=s["first_buffer_breach"];out.append("First buffer breach: "+("none at modeled endpoints" if first is None else "opening balance" if first==0 else "year "+str(first))+"; peak unfunded buffer shortfall: "+s["peak_buffer_shortfall"])
        out.append("FCFF sequence (for separate valuation assumptions): "+", ".join(y["fcff"] for y in s["years"]))
    out.extend(["","Simplifications: annual cash movements only; no intra-year liquidity visibility. Revenue-driven depreciation is an assumption, not an audited asset schedule. Debt interest on opening debt; annual principal at year end. No new funding, payouts, asset sales or tax-loss carryforward. Cash taxes on positive pretax earnings; FCFF uses unlevered operating tax. Negative cash is a modeled unfunded deficit. The peak gap is an endpoint requirement under these assumptions, not a borrowing recommendation or actual funding commitment. This is not a balanced three-statement model, live forecast or investment advice.","FCFF method reference: "+SOURCE])
    return "\n".join(out)
def step(name,body,inputs):
    if name=="forecast_report" and body.strip().lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="forecast_intake":return pr.dump(intake(d))
    i=json.loads(inputs["forecast_intake"])
    if i!=intake(d):raise ValueError("Forecast intake mismatch.")
    if name=="forecast_analyze":return pr.dump(primary(d))
    a=json.loads(inputs["forecast_analyze"])
    if name=="forecast_verify":return pr.dump(verify(d,i,a))
    if name=="forecast_report":
        v=json.loads(inputs["forecast_verify"])
        if v!=verify(d,i,a):raise ValueError("Forecast verification changed.")
        return render(d,a,v)
    raise ValueError("Unknown forecast step.")
