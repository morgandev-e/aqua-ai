"""Hypothetical full-year M&A earnings bridge; strict currency and basis matching."""
import json
import re
from datetime import date
from decimal import Decimal,localcontext
from fractions import Fraction
import portfolio as p
import project_review as pr

SOURCE="https://pages.stern.nyu.edu/~adamodar/pdfiles/papers/synergy.pdf"
ENTITY={"name","currency","scale","period_end","basis","net_income","diluted_shares","share_price"}
DRIVERS={"name","cost_savings","incremental_revenue","contribution_margin_pct","dis_synergies","incremental_amortization","integration_cost"}
def entity(name,earnings,shares,price):
    return dict(name=name,currency="USD",scale="millions",period_end="2025-12-31",basis="US GAAP",
                net_income=earnings,diluted_shares=shares,share_price=price)
EXAMPLE=dict(acquirer=entity("Acquirer","100","50","20"),target=entity("Target","20","10","12"),offer_price="15",
    cash_pct="30",debt_pct="30",stock_pct="40",available_cash="60",transaction_fees="3",new_debt_rate_pct="6",cash_yield_pct="3",incremental_tax_pct="25",
    scenarios=[dict(name="Bear",cost_savings="2",incremental_revenue="4",contribution_margin_pct="25",dis_synergies="3",incremental_amortization="4",integration_cost="10"),
               dict(name="Base",cost_savings="8",incremental_revenue="10",contribution_margin_pct="30",dis_synergies="1",incremental_amortization="4",integration_cost="5"),
               dict(name="Bull",cost_savings="12",incremental_revenue="20",contribution_margin_pct="35",dis_synergies="0",incremental_amortization="4",integration_cost="3")])
HELP="""M&A accretion/dilution · full-year illustrative model
Use merger-analysis: followed by JSON, or attach JSON and type merger-analysis.
Example: """+json.dumps(EXAMPLE)+"""
Acquirer and target must have identical currency, unit scale, annual period-end and accounting basis. Currency mismatch is rejected; no FX conversion. Annual common net income and fully diluted shares are expressed in matching units (e.g. millions); share prices and offer price are currency per share. Consideration percentages (cash from existing reserves, new debt, new stock) must total 100. Transaction fees paid from existing cash at closing; available cash must cover cash consideration plus fees. The target's existing financing stays in its standalone earnings. New interest uses full-year new debt; foregone interest uses cash consideration plus fees. New shares = stock consideration / acquirer share price.
Each scenario supplies annual pretax cost savings, incremental revenue and contribution margin, recurring dis-synergies and additional purchase-accounting amortization, plus one-time integration expense. Simplified tax effect at supplied incremental rate on signed earnings changes (assumes tax effects usable); transaction fees are nondeductible in this illustrative model. Recurring EPS excludes integration and transaction expense; first-year EPS includes both. No actual acquisition accounting, valuation of goodwill, full balance sheet, time weighting, conversions, refinancing, tax law or investment advice. Percentage accretion/dilution is withheld when standalone acquirer EPS is nonpositive. Absolute EPS change remains visible."""

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Merger contract limit: 7,500 characters.")
    try:d=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON merger contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLE):raise ValueError("Use exact merger contract fields.")
    a,t=d["acquirer"],d["target"]
    for s in (a,t):
        if not isinstance(s,dict) or set(s)!=ENTITY:raise ValueError("Use exact entity fields.")
        if not isinstance(s["currency"],str) or not re.fullmatch(r"[A-Z]{3}",s["currency"]):raise ValueError("Use a three-letter currency.")
    # Check before any monetary calculation, including consideration.
    if a["currency"]!=t["currency"]:raise ValueError("Currency mismatch: acquirer and target must use the same currency. No FX conversion or deal calculation performed.")
    for s in (a,t):
        if not isinstance(s["name"],str) or not p.SCENARIO.fullmatch(s["name"]):raise ValueError("Use a simple entity label.")
        if s["scale"] not in ("units","thousands","millions"):raise ValueError("Specify unit scale.")
        if not isinstance(s["basis"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .&/-]{0,63}",s["basis"]):raise ValueError("Specify accounting basis.")
        if not isinstance(s["period_end"],str) or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}",s["period_end"]):raise ValueError("Use ISO annual period-end date.")
        date.fromisoformat(s["period_end"])
        p.decimal_str(s["net_income"],-10**12,10**12)
        for k in ("diluted_shares","share_price"):p.decimal_str(s[k],"0.000001",10**12)
    if a["name"].casefold()==t["name"].casefold():raise ValueError("Acquirer and target must be distinct.")
    if any(a[k]!=t[k] for k in ("scale","period_end","basis")):raise ValueError("Incompatible accounting basis, period or unit scale.")
    p.decimal_str(d["offer_price"],"0.000001",10**12)
    for k in ("cash_pct","debt_pct","stock_pct","new_debt_rate_pct","cash_yield_pct","incremental_tax_pct"):p.decimal_str(d[k],0,100)
    for k in ("available_cash","transaction_fees"):p.decimal_str(d[k],0,10**12)
    if sum(Fraction(d[k]) for k in ("cash_pct","debt_pct","stock_pct"))!=100:raise ValueError("Consideration percentages must sum exactly to 100.")
    if Fraction(d["offer_price"])*Fraction(t["diluted_shares"])*Fraction(d["cash_pct"])/100+Fraction(d["transaction_fees"])>Fraction(d["available_cash"]):raise ValueError("Cash consideration and transaction fees exceed supplied available cash.")
    ss=d["scenarios"]
    if not isinstance(ss,list) or not 1<=len(ss)<=3:raise ValueError("Use 1–3 synergy scenarios.")
    names=set()
    for s in ss:
        if not isinstance(s,dict) or set(s)!=DRIVERS or not isinstance(s["name"],str) or not p.SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names:raise ValueError("Invalid synergy scenario.")
        names.add(s["name"].casefold())
        for k in DRIVERS-{"name"}:p.decimal_str(s[k],0,100 if k=="contribution_margin_pct" else 10**12)
    return d
def intake(d):return dict(source_sha256=pr.digest(d),input=d,method="full-year common EPS bridge with recurring and first-year transaction adjustments")
def fmt(x):return p.fmt(x) if x is not None else None
def fields(**kw):return {k:fmt(v) if isinstance(v,(Fraction,Decimal)) else v for k,v in kw.items()}
def primary(d):
    with localcontext() as ctx:
        ctx.prec=120;F=Fraction;a,t=d["acquirer"],d["target"];aearn=F(a["net_income"]);tearn=F(t["net_income"]);ash=F(a["diluted_shares"])
        price=F(d["offer_price"]);purchase=price*F(t["diluted_shares"]);cash=purchase*F(d["cash_pct"])/100;debt=purchase*F(d["debt_pct"])/100;stock=purchase*F(d["stock_pct"])/100
        fee=F(d["transaction_fees"]);issued=stock/F(a["share_price"]);shares=ash+issued;standalone=aearn/ash;tax=F(d["incremental_tax_pct"])/100
        interest=debt*F(d["new_debt_rate_pct"])/100;foregone=(cash+fee)*F(d["cash_yield_pct"])/100
        deal=fields(purchase_equity_value=purchase,cash_consideration=cash,new_debt=debt,stock_consideration=stock,transaction_fees=fee,closing_cash_use=cash+fee,
                    remaining_available_cash=F(d["available_cash"])-cash-fee,new_shares=issued,combined_shares=shares,offer_premium_pct=(price/F(t["share_price"])-1)*100,
                    standalone_eps=standalone,incremental_interest=interest,foregone_interest=foregone)
        rows=[]
        def eps_metrics(earn):
            eps=earn/shares;delta=eps-standalone
            return fields(net_income=earn,eps=eps,eps_change=delta,accretion_pct=100*delta/standalone if standalone>0 else None,
                          direction="increase" if delta>0 else "decrease" if delta<0 else "unchanged")
        for s in d["scenarios"]:
            revenue=F(s["incremental_revenue"])*F(s["contribution_margin_pct"])/100
            synergies=F(s["cost_savings"])+revenue-F(s["dis_synergies"]);amort=F(s["incremental_amortization"]);integration=F(s["integration_cost"])
            adjustment=(synergies-amort-interest-foregone)*(1-tax);rec=aearn+tearn+adjustment
            first=rec-integration*(1-tax)-fee
            threshold=(standalone*shares-aearn-tearn)/(1-tax)+amort+interest+foregone if tax!=1 else None
            rows.append(dict(name=s["name"],**fields(revenue_profit=revenue,net_operating_synergy=synergies,recurring_after_tax_adjustment=adjustment,
                   break_even_net_synergy=threshold,synergy_surplus_vs_break_even=synergies-threshold if threshold is not None else None),
                   recurring=eps_metrics(rec),first_year=eps_metrics(first)))
        return dict(deal=deal,scenarios=rows)
def secondary(d):
    with localcontext() as ctx:
        ctx.prec=120;D=Decimal;a,t=d["acquirer"],d["target"];ain=D(a["net_income"]);tin=D(t["net_income"]);shares0=D(a["diluted_shares"])
        price=D(d["offer_price"]);targetshares=D(t["diluted_shares"]);purchase=targetshares*price
        funding={k:targetshares*(price*D(d[k+"_pct"])/100) for k in ("cash","debt","stock")}
        cash,debt,stock=(funding[k] for k in ("cash","debt","stock"));fee=D(d["transaction_fees"])
        issued=targetshares*(price/D(a["share_price"]))*D(d["stock_pct"])/100;shares=shares0+issued;eps0=ain/shares0
        taxfactor=(100-D(d["incremental_tax_pct"]))/100
        interest=debt*D(d["new_debt_rate_pct"])/100;foregone=cash*D(d["cash_yield_pct"])/100+fee*D(d["cash_yield_pct"])/100
        deal=fields(purchase_equity_value=purchase,cash_consideration=cash,new_debt=debt,stock_consideration=stock,transaction_fees=fee,closing_cash_use=cash+fee,
                    remaining_available_cash=D(d["available_cash"])-cash-fee,new_shares=issued,combined_shares=shares,
                    offer_premium_pct=100*(price-D(t["share_price"]))/D(t["share_price"]),standalone_eps=eps0,incremental_interest=interest,foregone_interest=foregone)
        out=[]
        for s in d["scenarios"]:
            x={k:D(s[k]) for k in DRIVERS-{"name"}};profit=x["incremental_revenue"]*x["contribution_margin_pct"]/100;synergy=x["cost_savings"]+profit-x["dis_synergies"]
            net=ain+tin+synergy*taxfactor-x["incremental_amortization"]*taxfactor-interest*taxfactor-foregone*taxfactor
            first=net-fee-x["integration_cost"]*taxfactor
            # Compare cash earnings bridge to dilution cost using cross products,
            # avoiding near-zero subtraction in EPS classification.
            def metrics(n):
                numerator=n*shares0-ain*shares
                delta=numerator/(shares*shares0)
                # Decimal repeating divisions can leave tiny residuals at exact equality.
                direction="unchanged" if abs(numerator)<D("1e-70") else "increase" if numerator>0 else "decrease"
                return fields(net_income=n,eps=n/shares,eps_change=delta,accretion_pct=100*numerator/(ain*shares) if ain>0 else None,direction=direction)
            threshold=(eps0*issued-tin)/taxfactor+x["incremental_amortization"]+interest+foregone if taxfactor else None
            out.append(dict(name=s["name"],**fields(revenue_profit=profit,net_operating_synergy=synergy,recurring_after_tax_adjustment=(synergy-x["incremental_amortization"]-interest-foregone)*taxfactor,
               break_even_net_synergy=threshold,synergy_surplus_vs_break_even=synergy-threshold if threshold is not None else None),recurring=metrics(net),first_year=metrics(first)))
        return dict(deal=deal,scenarios=out)
def verify(d,i,a):
    if pr.dump(i)!=pr.dump(intake(d)) or pr.dump(a)!=pr.dump(primary(d)):raise ValueError("Merger source or analysis changed.")
    b=secondary(d);p.compare(a,b)
    return dict(status="verified",source_sha256=i["source_sha256"],analysis_sha256=pr.digest(a),verification_sha256=pr.digest([i,a,b]),precision="0.000001 displayed units",method_reference=SOURCE)
def render(d,a,v):
    deal=a["deal"];out=["M&A accretion/dilution · hypothetical full-year model",f"{d['acquirer']['name']} acquiring {d['target']['name']} · {d['acquirer']['currency']} {d['acquirer']['scale']} (EPS and prices per share)",
    "Independent arithmetic check: verified",f"Source digest: {v['source_sha256']}",
    f"Equity purchase value {deal['purchase_equity_value']} · offer premium {deal['offer_premium_pct']}%",
    f"Consideration: cash {deal['cash_consideration']} · new debt {deal['new_debt']} · stock {deal['stock_consideration']}",
    f"Transaction fees {deal['transaction_fees']} · remaining available cash {deal['remaining_available_cash']} · issued shares {deal['new_shares']} · combined shares {deal['combined_shares']}",
    f"Standalone EPS {deal['standalone_eps']} · incremental interest {deal['incremental_interest']} · foregone interest {deal['foregone_interest']}"]
    for s in a["scenarios"]:
        out.extend(["",s["name"],f"Incremental revenue contribution {s['revenue_profit']} · net pretax operating synergy {s['net_operating_synergy']} · recurring after-tax adjustment {s['recurring_after_tax_adjustment']}",
                   f"Recurring break-even pretax net synergy: {s['break_even_net_synergy'] if s['break_even_net_synergy'] is not None else 'undefined (100% tax assumption)'}",
                   "Period | Common net income | EPS | EPS change | Accretion/dilution (%) | Direction"])
        for key in ("recurring","first_year"):
            x=s[key];out.append(" | ".join([key,x["net_income"],x["eps"],x["eps_change"],x["accretion_pct"] if x["accretion_pct"] is not None else "N/M",x["direction"]]))
    out.extend(["","Assumptions: matched user-attested currency, scale, annual period and accounting basis. 100% common equity buyout, full-year share issuance, existing target financing remains in target standalone earnings, no refinancing. Simplified incremental tax effect assumes losses/deductions are usable; transaction fees treated as nondeductible and paid from existing cash. No time weighting, purchase price allocation, balance-sheet, legal/tax analysis, synergy cash-flow valuation or integration feasibility check. N/M = percentage change undefined for nonpositive standalone EPS; absolute EPS change is still reported. Negative break-even synergy means recurring EPS could tolerate modeled net dis-synergies. EPS accretion is not proof of value creation or investment quality.","Method reference: "+SOURCE])
    return "\n".join(out)
def step(name,body,inputs):
    if name=="merger_report" and body.strip().lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="merger_intake":return pr.dump(intake(d))
    i=json.loads(inputs["merger_intake"])
    if i!=intake(d):raise ValueError("Merger intake mismatch.")
    if name=="merger_analyze":return pr.dump(primary(d))
    a=json.loads(inputs["merger_analyze"])
    if name=="merger_verify":return pr.dump(verify(d,i,a))
    if name=="merger_report":
        v=json.loads(inputs["merger_verify"])
        if v!=verify(d,i,a):raise ValueError("Merger verification changed.")
        return render(d,a,v)
    raise ValueError("Unknown merger step.")
