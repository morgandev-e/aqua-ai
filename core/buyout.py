"""Educational cash-free debt-free buyout model, no external data or financing advice."""
import json
import re
from decimal import Decimal,localcontext
from fractions import Fraction
import portfolio as p
import project_review as pr

SOURCE="https://pages.stern.nyu.edu/~adamodar/pdfiles/country/LBO.pdf"
KEYS={"ebitda","depreciation","capex","change_nwc","mandatory_principal"}
def year(e,principal="5"):return dict(ebitda=e,depreciation="5",capex="7",change_nwc="2",mandatory_principal=principal)
EXAMPLE=dict(currency="USD",scale="millions",entry_ev="100",entry_fees="3",initial_cash="5",minimum_cash="5",initial_debt="60",
             interest_pct="8",tax_pct="25",sweep_pct="100",exit_fee_pct="2",base="Base",exit_multiples=["5","7","9"],
             scenarios=[dict(name="Bear",exit_multiple="5",years=[year("18"),year("17"),year("16")]),
                        dict(name="Base",exit_multiple="7",years=[year("22"),year("25"),year("28")]),
                        dict(name="Bull",exit_multiple="9",years=[year("26"),year("31"),year("36")])])
HELP="""Leveraged buyout · hypothetical transaction
Use leveraged-buyout: followed by JSON, or attach JSON and type leveraged-buyout.
Example: """+json.dumps(EXAMPLE)+"""
All numbers are quoted decimal strings. Entry EV is a cash-free, debt-free purchase price (existing claims settled within that price); uses are entry EV, entry fees and funded opening cash. Sources are new debt and positive sponsor equity plug. One amortizing debt tranche; interest on opening debt and annual principal at year end. Mandatory principal is capped at outstanding debt after prior sweeps. Excess cash above the minimum buffer after mandatory repayment is swept at the supplied percentage, capped at residual debt. EBITDA, depreciation, capex and signed change in noncash working capital are explicit annual amounts. Tax is a simplified percentage of positive EBIT less interest; no tax benefit or carryforward.
Model 1–3 named scenarios over 1–6 annual years. Exit EV uses positive final EBITDA times the supplied exit multiple. Exit fees use exit EV; common equity proceeds equal max(0, EV + cash - debt - exit fees) under a simplified limited-liability sale. MOIC and annualized IRR assume no interim distributions or equity injections. If any modeled endpoint breaches the minimum cash buffer or final EBITDA is nonpositive, return estimates are withheld; no rescue funding is invented. Base exit-multiple sensitivity varies only exit multiple. No actual transaction, live market data, lender terms, refinancing, covenant compliance or investment advice."""

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Buyout contract limit: 7,500 characters.")
    try:d=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON buyout contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLE):raise ValueError("Use exact buyout fields.")
    if not isinstance(d["currency"],str) or not re.fullmatch(r"[A-Z]{3}",d["currency"]) or d["scale"] not in ("units","thousands","millions"):raise ValueError("Specify currency and scale.")
    for k in ("entry_ev","entry_fees","initial_cash","minimum_cash","initial_debt"):p.decimal_str(d[k],"0.000001" if k=="entry_ev" else 0,10**12)
    if Fraction(d["entry_ev"])+Fraction(d["entry_fees"])+Fraction(d["initial_cash"])<=Fraction(d["initial_debt"]):raise ValueError("Positive sponsor equity required.")
    for k in ("interest_pct","tax_pct","sweep_pct","exit_fee_pct"):p.decimal_str(d[k],0,100)
    axis=d["exit_multiples"]
    if not isinstance(axis,list) or not 1<=len(axis)<=7:raise ValueError("Use 1–7 exit multiples.")
    for x in axis:p.decimal_str(x,"0.01",50)
    if list(map(Fraction,axis))!=sorted(set(map(Fraction,axis))):raise ValueError("Exit multiples must increase.")
    ss=d["scenarios"]
    if not isinstance(ss,list) or not 1<=len(ss)<=3:raise ValueError("Use 1–3 scenarios.")
    names=set();horizon=None
    for s in ss:
        if not isinstance(s,dict) or set(s)!={"name","exit_multiple","years"} or not isinstance(s["name"],str) or not p.SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names:raise ValueError("Invalid scenario.")
        names.add(s["name"].casefold());p.decimal_str(s["exit_multiple"],"0.01",50)
        ys=s["years"]
        if not isinstance(ys,list) or not 1<=len(ys)<=6 or horizon not in (None,len(ys)):raise ValueError("Use equal 1–6 year horizons.")
        horizon=len(ys)
        for y in ys:
            if not isinstance(y,dict) or set(y)!=KEYS:raise ValueError("Use exact annual buyout fields.")
            for k in KEYS:p.decimal_str(y[k],-10**12 if k in ("ebitda","change_nwc") else 0,10**12)
    if not isinstance(d["base"],str) or d["base"] not in [s["name"] for s in ss]:raise ValueError("Select an existing base scenario.")
    return d

def intake(d):return dict(source_sha256=pr.digest(d),input=d,method="cash-free debt-free LBO / annual cash sweep / no interim sponsor flows")
def fmt(x):return p.fmt(x) if x is not None else None
def record(**kw):return {k:fmt(v) if isinstance(v,(Decimal,Fraction)) else v for k,v in kw.items()}
def root_primary(r,n):
    if not r:return Decimal(0)
    return (Decimal(r.numerator)/Decimal(r.denominator))**(Decimal(1)/Decimal(n))
def root_secondary(r,n):
    if not r:return Decimal(0)
    lo=Decimal(0);hi=max(Decimal(1),r)
    # Monotone bisection, independent of fractional-power routine.
    for _ in range(520):
        mid=(lo+hi)/2
        if mid**n<r:lo=mid
        else:hi=mid
    return (lo+hi)/2
def primary(d):
    with localcontext() as ctx:
        ctx.prec=120
        F=Fraction;entry,fee,opening,buffer,debt0=map(F,(d[k] for k in ("entry_ev","entry_fees","initial_cash","minimum_cash","initial_debt")));uses=entry+fee+opening;equity=uses-debt0
        def returns(ebitda,multiple,cash,debt,first,n):
            if first is not None or ebitda<=0:return dict(exit_ev=None,exit_fees=None,exit_equity_residual=None,sponsor_proceeds=None,moic=None,irr_pct=None)
            ev=ebitda*F(multiple);fees=ev*F(d["exit_fee_pct"])/100;residual=ev+cash-debt-fees;proceeds=max(F(0),residual);moic=proceeds/equity
            return record(exit_ev=ev,exit_fees=fees,exit_equity_residual=residual,sponsor_proceeds=proceeds,moic=moic,irr_pct=(root_primary(moic,n)-1)*100 if moic else None)
        out=[];grid=[]
        for s in d["scenarios"]:
            cash=opening;debt=debt0;first=0 if cash<buffer else None;peak=max(F(0),buffer-cash);rows=[]
            for t,y in enumerate(s["years"],1):
                e,dep,cap,nwc,contract=map(F,(y[k] for k in ("ebitda","depreciation","capex","change_nwc","mandatory_principal")))
                ebit=e-dep;interest=debt*F(d["interest_pct"])/100;tax=max(ebit-interest,0)*F(d["tax_pct"])/100
                available=e-interest-tax-cap-nwc;mandatory=min(contract,debt);cash+=available-mandatory;debt-=mandatory
                sweep=min(debt,max(F(0),cash-buffer)*F(d["sweep_pct"])/100);cash-=sweep;debt-=sweep
                short=max(F(0),buffer-cash);peak=max(peak,short)
                if short and first is None:first=t
                rows.append(record(year=t,ebitda=e,interest=interest,tax=tax,cash_before_principal=available,mandatory_paid=mandatory,sweep=sweep,closing_debt=debt,closing_cash=cash,buffer_shortfall=short))
            metrics=returns(e,s["exit_multiple"],cash,debt,first,len(rows))
            status="funding_shortfall" if first is not None else "nonpositive_exit_ebitda" if e<=0 else "modeled"
            out.append(dict(name=s["name"],status=status,first_buffer_breach=first,peak_buffer_shortfall=fmt(peak),years=rows,**metrics))
            if s["name"]==d["base"]:grid=[dict(exit_multiple=x,**returns(e,x,cash,debt,first,len(rows))) for x in d["exit_multiples"]]
        return dict(sources_uses=record(entry_ev=entry,entry_fees=fee,opening_cash=opening,total_uses=uses,new_debt=debt0,sponsor_equity=equity,total_sources=debt0+equity),scenarios=out,base_sensitivity=grid)
def secondary(d):
    with localcontext() as ctx:
        ctx.prec=120;D=Decimal
        entry=D(d["entry_ev"]);fee=D(d["entry_fees"]);opening=D(d["initial_cash"]);floor=D(d["minimum_cash"]);debt0=D(d["initial_debt"])
        equity=entry-debt0+opening+fee
        def calc_exit(e,multiple,cash,debt,first,n):
            if first is not None or e<=0:return dict(exit_ev=None,exit_fees=None,exit_equity_residual=None,sponsor_proceeds=None,moic=None,irr_pct=None)
            ev=e*D(multiple);fee=ev*D(d["exit_fee_pct"])/100;residual=ev-fee-(debt-cash);paid=residual if residual>0 else D(0)
            ratio=paid/equity;return record(exit_ev=ev,exit_fees=fee,exit_equity_residual=residual,sponsor_proceeds=paid,moic=ratio,irr_pct=100*(root_secondary(ratio,n)-1) if ratio else None)
        out=[];grid=[]
        for s in d["scenarios"]:
            retired=D(0);movements=[];balances=[opening];rows=[]
            for t,y in enumerate(s["years"],1):
                v={k:D(z) for k,z in y.items()};e=v["ebitda"];interest=(debt0-retired)*D(d["interest_pct"])/100
                taxable=e-v["depreciation"]-interest;tax=taxable*D(d["tax_pct"])/100 if taxable>0 else D(0)
                free=e-v["capex"]-v["change_nwc"]-interest-tax
                mandatory=min(v["mandatory_principal"],debt0-retired)
                before=opening+sum(movements)+free-mandatory
                sweep=min(debt0-retired-mandatory,max(D(0),before-floor)*D(d["sweep_pct"])/100)
                retired+=mandatory+sweep;movements.append(free-mandatory-sweep);balances.append(opening+sum(movements))
                rows.append(record(year=t,ebitda=e,interest=interest,tax=tax,cash_before_principal=free,mandatory_paid=mandatory,sweep=sweep,closing_debt=debt0-retired,closing_cash=balances[-1],buffer_shortfall=max(D(0),floor-balances[-1])))
            gaps=[max(D(0),floor-b) for b in balances];first=next((idx for idx,g in enumerate(gaps) if g),None);status="funding_shortfall" if first is not None else "nonpositive_exit_ebitda" if e<=0 else "modeled"
            out.append(dict(name=s["name"],status=status,first_buffer_breach=first,peak_buffer_shortfall=fmt(max(gaps)),years=rows,**calc_exit(e,s["exit_multiple"],balances[-1],debt0-retired,first,len(rows))))
            if s["name"]==d["base"]:grid=[dict(exit_multiple=x,**calc_exit(e,x,balances[-1],debt0-retired,first,len(rows))) for x in d["exit_multiples"]]
        return dict(sources_uses=record(entry_ev=entry,entry_fees=fee,opening_cash=opening,total_uses=entry+fee+opening,new_debt=debt0,sponsor_equity=equity,total_sources=debt0+equity),scenarios=out,base_sensitivity=grid)
def verify(d,i,a):
    if pr.dump(i)!=pr.dump(intake(d)) or pr.dump(a)!=pr.dump(primary(d)):raise ValueError("Buyout source or analysis changed.")
    b=secondary(d);p.compare(a,b)
    return dict(status="verified",source_sha256=i["source_sha256"],analysis_sha256=pr.digest(a),verification_sha256=pr.digest([i,a,b]),precision="0.000001 displayed units",method_reference=SOURCE)
def render(d,a,v):
    su=a["sources_uses"];out=["Leveraged buyout · supplied hypothetical assumptions",f"{d['currency']} {d['scale']} · annual periods · minimum cash {d['minimum_cash']}","Independent arithmetic check: verified",f"Source digest: {v['source_sha256']}",
    f"Uses: entry EV {su['entry_ev']} + fees {su['entry_fees']} + opening cash {su['opening_cash']} = {su['total_uses']}",
    f"Sources: new debt {su['new_debt']} + sponsor equity {su['sponsor_equity']} = {su['total_sources']}"]
    for s in a["scenarios"]:
        out.extend(["",s["name"]+" · "+s["status"],"Year | EBITDA | Interest | Tax | Cash before principal | Mandatory paid | Sweep | Ending debt | Ending cash | Buffer gap"])
        for y in s["years"]:out.append(" | ".join(str(y[k]) for k in ("year","ebitda","interest","tax","cash_before_principal","mandatory_paid","sweep","closing_debt","closing_cash","buffer_shortfall")))
        out.append(f"First buffer breach: {s['first_buffer_breach'] if s['first_buffer_breach'] is not None else 'none'} (0 = opening) · peak gap {s['peak_buffer_shortfall']}")
        if s["status"]=="modeled":out.append(f"Exit EV {s['exit_ev']} · exit fees {s['exit_fees']} · equity residual {s['exit_equity_residual']} · sponsor proceeds {s['sponsor_proceeds']} · MOIC {s['moic']}x · annualized IRR {s['irr_pct']+'%' if s['irr_pct'] is not None else 'undefined (zero proceeds)'}")
        else:out.append("Exit and sponsor returns withheld: unmet cash buffer or nonpositive exit EBITDA; no rescue financing assumed.")
    out.extend(["",f"{d['base']} exit sensitivity · multiple | sponsor proceeds | MOIC | IRR"])
    for x in a["base_sensitivity"]:out.append(" | ".join(x[k] if x[k] is not None else "withheld" for k in ("exit_multiple","sponsor_proceeds","moic","irr_pct")))
    out.extend(["","Simplifications: annual endpoint cash only, one debt tranche, opening-debt interest, capped mandatory repayments, optional excess cash sweep, no interim shareholder cash flows, no new financing, no other claims, no tax loss carryforward or sponsor/fund compensation. Positive exit EBITDA required; a negative residual is floored at zero sponsor proceeds under the limited-liability assumption. Annualized IRR is the terminal multiple's annual root less one (zero proceeds imply total loss; conventional IRR is undefined and withheld). No lender covenant or intra-year liquidity check. Not an actual deal, recommendation, prediction or audit.","Method reference: "+SOURCE])
    return "\n".join(out)
def step(name,body,inputs):
    if name=="buyout_report" and body.strip().lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="buyout_intake":return pr.dump(intake(d))
    i=json.loads(inputs["buyout_intake"])
    if i!=intake(d):raise ValueError("Buyout intake mismatch.")
    if name=="buyout_analyze":return pr.dump(primary(d))
    a=json.loads(inputs["buyout_analyze"])
    if name=="buyout_verify":return pr.dump(verify(d,i,a))
    if name=="buyout_report":
        v=json.loads(inputs["buyout_verify"])
        if v!=verify(d,i,a):raise ValueError("Buyout verification changed.")
        return render(d,a,v)
    raise ValueError("Unknown buyout step.")
