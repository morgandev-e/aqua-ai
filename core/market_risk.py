"""Illustrative normal-return tail risk and single-curve derivative valuation."""
import json, math, re
from statistics import NormalDist
from portfolio import decimal_str
from project_review import digest, unique_object

EXAMPLES={
 "normal_risk":dict(currency="USD",capital="1000000",mean_daily_pct="0",vol_daily_pct="1",days=1,confidence_pct="99"),
 "forward_valuation":dict(currency="USD",spot="100",delivery_price="102",years="1",rate_pct="5",dividend_pct="2",units="100"),
 "swap_valuation":dict(currency="USD",notional="1000000",fixed_pct="4",payments_per_year=2,discount_factors=["0.98","0.96","0.94","0.92"])
}
PREFIX={"normal_risk":"normal_risk","forward_valuation":"forward","swap_valuation":"swap"}
NOTES={
 "normal_risk":"Linear P&L on constant capital; independent identically distributed normal daily returns, additive mean and square-root time volatility. VaR is the loss quantile; ES is the mean loss beyond it (deterministic limit at zero volatility). Signed losses are not floored. No fat tails, compounding, nonlinear exposures, liquidity or regulatory capital calculation.",
 "forward_valuation":"Equity forward with continuous dividend yield and deterministic continuously compounded interest. Under deterministic rates theoretical futures delivery price equals forward price. Existing long forward PV and opposite short PV; not futures margin/account valuation. No discrete dividends, fees or market quotes.",
 "swap_valuation":"Spot-starting single-currency fixed versus floating interest-rate swap on a reset date, regular accruals, supplied positive discount factors, same projection and discount curve. Notional is not exchanged. Pay-fixed and receive-fixed present values; excludes credit, collateral, multi-curve basis and accrued interest."
}
def parse(kind,body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Input size limit.")
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,RecursionError):raise ValueError("Use a JSON contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLES[kind]):raise ValueError("Use exact contract fields; see help.")
    if not isinstance(d["currency"],str) or not re.fullmatch("[A-Z]{3}",d["currency"]):raise ValueError("Use a three-letter currency.")
    def val(k,lo,hi):decimal_str(d[k],lo,hi)
    if kind=="normal_risk":
        val("capital","0.01",10**12);val("mean_daily_pct",-10,10);val("vol_daily_pct",0,100);val("confidence_pct",90,"99.99")
        if type(d["days"]) is not int or not 1<=d["days"]<=252:raise ValueError("Use 1–252 trading days.")
    elif kind=="forward_valuation":
        for k in ("spot","delivery_price"):val(k,"0.01",10**7)
        val("units","0.000001",10**6);val("years","0.000001",30);val("rate_pct",-10,50);val("dividend_pct",0,50)
    else:
        val("notional","0.01",10**12);val("fixed_pct",-10,100)
        m=d["payments_per_year"];dfs=d["discount_factors"]
        if type(m) is not int or m not in (1,2,4,12) or not isinstance(dfs,list) or not 1<=len(dfs)<=30*m:raise ValueError("Provide regular discount factors over at most 30 years.")
        for df in dfs:decimal_str(df,"0.000001",100)
    return d

def risk(d):
    capital=float(d["capital"]);t=d["days"];c=float(d["confidence_pct"])/100
    mean=capital*float(d["mean_daily_pct"])/100*t
    sd=capital*float(d["vol_daily_pct"])/100*math.sqrt(t)
    z=NormalDist().inv_cdf(c);phi=math.exp(-z*z/2)/math.sqrt(2*math.pi)
    return dict(expected_pnl=mean,pnl_stddev=sd,var=-mean+sd*z,expected_shortfall=-mean+sd*phi/(1-c))

def forward(d):
    s,k,t,r,q,n=(float(d[k]) for k in ("spot","delivery_price","years","rate_pct","dividend_pct","units"))
    r/=100;q/=100
    f=s*math.exp((r-q)*t);pv=n*(s*math.exp(-q*t)-k*math.exp(-r*t))
    return dict(fair_delivery_price=f,theoretical_futures_price=f,long_forward_pv=pv,short_forward_pv=-pv)

def swap(d):
    n=float(d["notional"]);k=float(d["fixed_pct"])/100;m=d["payments_per_year"];dfs=list(map(float,d["discount_factors"]))
    annuity=math.fsum(dfs)/m;floating=n*(1-dfs[-1]);fixed=n*k*annuity
    return dict(annuity=annuity,par_rate_pct=(1-dfs[-1])/annuity*100,fixed_leg_pv=fixed,floating_leg_pv=floating,pay_fixed_pv=floating-fixed,receive_fixed_pv=fixed-floating)

CALC={"normal_risk":risk,"forward_valuation":forward,"swap_valuation":swap}
def reference(kind,d):
    # Independent numerical normal quantile and tail quadrature, or cash-flow replication.
    if kind=="normal_risk":
        c=float(d["confidence_pct"])/100;lo,hi=0.,10.
        for _ in range(80):
            mid=(lo+hi)/2
            if .5*math.erfc(-mid/math.sqrt(2))<c:lo=mid
            else:hi=mid
        z=(lo+hi)/2
        # Simpson integration of z * standard-normal density, truncated at 12
        # (omitted integral < 3e-32). Independent from closed-form density shortcut.
        h=(12-z)/4096
        def f(x):return x*math.exp(-x*x/2)/math.sqrt(2*math.pi)
        integral=h/3*math.fsum((1 if i in (0,4096) else 4 if i%2 else 2)*f(z+i*h) for i in range(4097))
        n=float(d["capital"]);days=d["days"]
        mean=n*float(d["mean_daily_pct"])*days/100;sd=n*math.sqrt(days*(float(d["vol_daily_pct"])/100)**2)
        return dict(expected_pnl=mean,pnl_stddev=sd,var=-mean+sd*z,expected_shortfall=-mean+sd*integral/(1-c))
    if kind=="forward_valuation":
        s,k,t,r,q,n=(float(d[k]) for k in ("spot","delivery_price","years","rate_pct","dividend_pct","units"))
        discount=math.exp(-r*t/100);prepaid=s*math.exp(-q*t/100);f=prepaid/discount;pv=n*discount*(f-k)
        return dict(fair_delivery_price=f,theoretical_futures_price=f,long_forward_pv=pv,short_forward_pv=-pv)
    n=float(d["notional"]);k=float(d["fixed_pct"])/100;m=d["payments_per_year"];dfs=list(map(float,d["discount_factors"]))
    previous=[1.]+dfs[:-1]
    floats=[n*(a-b) for a,b in zip(previous,dfs)]
    fixed=math.fsum(n*k/m*b for b in dfs);floating=math.fsum(floats);annuity=math.fsum(b/m for b in dfs)
    return dict(annuity=annuity,par_rate_pct=100*math.fsum(a-b for a,b in zip(previous,dfs))/annuity,fixed_leg_pv=fixed,floating_leg_pv=floating,pay_fixed_pv=math.fsum(f-n*k/m*b for f,b in zip(floats,dfs)),receive_fixed_pv=math.fsum(n*k/m*b-f for f,b in zip(floats,dfs)))
def verify(kind,d,a):
    ref=reference(kind,d)
    if not isinstance(a,dict) or a.keys()!=ref.keys() or not all(type(a[k]) in (int,float) and math.isfinite(a[k]) and math.isclose(a[k],v,rel_tol=1e-8,abs_tol=1e-5) for k,v in ref.items()):raise ValueError("Independent market risk/valuation check failed.")
    if kind=="normal_risk" and a["expected_shortfall"]<a["var"]-1e-5:raise ValueError("Tail risk ordering failed.")
    return {"status":"verified","input_sha256":digest(d),"analysis_sha256":digest(a)}
def step(kind,name,body,inputs):
    p=PREFIX[kind]
    if name==p+"_report" and body.lower() in ("help","template"):
        return "JSON: "+json.dumps(EXAMPLES[kind])+". All monetary amounts use one currency; percentages are quoted decimal strings. "+NOTES[kind]
    d=parse(kind,body)
    if name==p+"_intake":return json.dumps(d,sort_keys=True)
    if json.loads(inputs[p+"_intake"])!=d:raise ValueError("Intake mismatch.")
    if name==p+"_analyze":return json.dumps(CALC[kind](d),sort_keys=True,allow_nan=False)
    a=json.loads(inputs[p+"_analyze"]);v=verify(kind,d,a)
    if name==p+"_verify":return json.dumps(v,sort_keys=True)
    if name==p+"_report":
        if json.loads(inputs[p+"_verify"])!=v:raise ValueError("Verification mismatch.")
        heading=(f"Normal-return VaR / Expected Shortfall · {d['days']} trading day(s) · {d['confidence_pct']}% confidence" if kind=="normal_risk" else {"forward_valuation":"Equity forward and theoretical futures valuation","swap_valuation":"Single-curve interest-rate swap valuation"}[kind])
        return heading+" · "+d["currency"]+"\nIndependent check: verified\n"+"\n".join(k.replace("_"," ")+f": {x:,.6f}" for k,x in a.items())+"\n"+NOTES[kind]+" Illustrative assumptions only, not investment advice."
    raise ValueError("Unknown operation.")
