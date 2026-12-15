"""Illustrative fixed-rate bond and European option valuation, no market feeds."""
import json, math, re
from decimal import Decimal, localcontext
from statistics import NormalDist
from portfolio import decimal_str
from project_review import unique_object, digest

BOND=dict(currency="USD",face="1000",coupon_pct="5",yield_pct="4",periods=10,payments_per_year=2,market_price="1044.912925")
OPTION=dict(currency="USD",style="European",spot="100",strike="100",years="1",rate_pct="5",dividend_pct="0",volatility_pct="20",quoted_call=None,quoted_put=None)
HELP={
 "bond_valuation":"Fixed-rate bullet bond, settlement on coupon date. Enter JSON: "+json.dumps(BOND)+". Coupon and yield are annual nominal percentages, compounded at payments_per_year (1,2,4,12); periods is the number of remaining coupon payments. Market price optional (null). Price is full PV; no accrued interest, credit risk, embedded options, taxes or fees. DV01 is approximate; YTM is solved only within the documented range -10% to 100%.",
 "options_pricing":"European Black-Scholes-Merton, per share. Enter JSON: "+json.dumps(OPTION)+". Rate and continuous dividend yield in annual percentages, volatility annualized percentage; years positive. Quotes must both be null or both supplied for same currency, underlying, strike and expiry. Put-call parity and theoretical bounds use fixed 0.02 currency-unit quote tolerance. No American exercise, discrete dividends, market feed or trade advice."
}
def parse(kind,body):
    if not isinstance(body,str) or not 1<=len(body)<=7500: raise ValueError("Input size limit.")
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (json.JSONDecodeError,RecursionError): raise ValueError("Use a JSON contract.") from None
    example=BOND if kind=="bond_valuation" else OPTION
    if not isinstance(d,dict) or set(d)!=set(example): raise ValueError("Use exact contract fields; see help.")
    if not isinstance(d["currency"],str) or not re.fullmatch("[A-Z]{3}",d["currency"]): raise ValueError("Use a three-letter currency.")
    def val(k,lo,hi): decimal_str(d[k],lo,hi)
    if kind=="bond_valuation":
        val("face","0.01",10**8);val("coupon_pct",0,100);val("yield_pct",-10,100)
        if type(d["periods"]) is not int or not 1<=d["periods"]<=360 or type(d["payments_per_year"]) is not int or d["payments_per_year"] not in (1,2,4,12) or d["periods"]>30*d["payments_per_year"]:raise ValueError("Use 1–30 years of regular coupon periods (maximum 360).")
        if d["market_price"] is not None:val("market_price","0.01",10**10)
    else:
        if d["style"]!="European":raise ValueError("Only European options with matching terms are supported.")
        for k in ("spot","strike"):val(k,"0.01",10**7)
        val("years","0.000001",30);val("rate_pct",-10,50);val("dividend_pct",0,50);val("volatility_pct","0.01",300)
        c,p=d["quoted_call"],d["quoted_put"]
        if (c is None)!=(p is None):raise ValueError("Provide both quoted premiums or neither.")
        if c is not None:
            val("quoted_call",0,10**9);val("quoted_put",0,10**9)
            s,k,t,r,q,v=option_terms(d);a=s*math.exp(-q*t);b=k*math.exp(-r*t);c,p=float(c),float(p)
            if abs((c-p)-(a-b))>0.020000001:raise ValueError("Put-call parity mismatch: supplied quotes inconsistent with matched terms (0.02 tolerance). No model price calculated.")
            if c<max(0,a-b)-.02 or c>a+.02 or p<max(0,b-a)-.02 or p>b+.02:raise ValueError("Option quote violates theoretical bounds. No model price calculated.")
    return d
def bond(d):
    with localcontext() as ctx:
        ctx.prec=45;D=Decimal;f=D(d["face"]);m=d["payments_per_year"];n=d["periods"];c=f*D(d["coupon_pct"])/100/m;y=D(d["yield_pct"])/100
        def pv(rate):return sum((c+(f if i==n else 0))/(1+rate/m)**i for i in range(1,n+1))
        flows=[(c+(f if i==n else 0))/(1+y/m)**i for i in range(1,n+1)]
        price=sum(flows);mac=sum(D(i)/m*x for i,x in enumerate(flows,1))/price;mod=mac/(1+y/m)
        convex=sum(D(i*(i+1))/m**2*x for i,x in enumerate(flows,1))/price/(1+y/m)**2
        ytm=None
        if d["market_price"] is not None:
            target=D(d["market_price"]);lo,hi=D("-.1"),D("1")
            if pv(hi)<=target<=pv(lo):
                for _ in range(130):
                    mid=(lo+hi)/2
                    if pv(mid)>target:lo=mid
                    else:hi=mid
                ytm=(lo+hi)/2*100
        out=dict(price=price,macaulay_years=mac,modified_duration=mod,convexity=convex,dv01=price*mod/D(10000),ytm_pct=ytm)
        return {k:None if v is None else float(v) for k,v in out.items()}
def option_terms(d):
    return (float(d["spot"]),float(d["strike"]),float(d["years"]),float(d["rate_pct"])/100,float(d["dividend_pct"])/100,float(d["volatility_pct"])/100)
def options(d):
    s,k,t,r,q,v=option_terms(d);rt=math.sqrt(t);a=s*math.exp(-q*t);b=k*math.exp(-r*t)
    d1=(math.log(s/k)+(r-q+v*v/2)*t)/(v*rt);d2=d1-v*rt
    N=lambda x: .5*math.erfc(-x/math.sqrt(2))
    call=max(0,a*N(d1)-b*N(d2));put=max(0,b*N(-d2)-a*N(-d1))
    density=math.exp(-d1*d1/2)/math.sqrt(2*math.pi)
    return dict(call=call,put=put,parity_residual=call-put-a+b,call_delta=math.exp(-q*t)*N(d1),put_delta=-math.exp(-q*t)*N(-d1),gamma=math.exp(-q*t)*density/(s*v*rt),vega_per_pct_point=a*density*rt/100)
def verify(kind,d,a):
    close=lambda x,y: math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-7)
    if kind=="bond_valuation":
        with localcontext() as ctx:
            ctx.prec=45;D=Decimal;f=D(d["face"]);m=d["payments_per_year"];n=d["periods"];c=f*D(d["coupon_pct"])/100/m;rate=D(d["yield_pct"])/100/m
            disc=(1+rate)**(-n);price=c*n+f if not rate else c*(1-disc)/rate+f*disc
            if not close(a["price"],float(price)):raise ValueError("Bond PV verification failed.")
            if a["ytm_pct"] is not None:
                y=D(str(a["ytm_pct"]))/100/m;disc=(1+y)**(-n);price=c*n+f if not y else c*(1-disc)/y+f*disc
                if not close(float(price),float(d["market_price"])):raise ValueError("Yield verification failed.")
            if not close(a["dv01"],a["price"]*a["modified_duration"]/10000) or a["modified_duration"]<=0:raise ValueError("Duration identity failed.")
    else:
        s,k,t,r,q,v=option_terms(d);a0=s*math.exp(-q*t);b0=k*math.exp(-r*t);z=(math.log(a0/b0)+v*v*t/2)/(v*math.sqrt(t));cdf=NormalDist().cdf
        call=a0*cdf(z)-b0*cdf(z-v*math.sqrt(t));put=b0*cdf(-z+v*math.sqrt(t))-a0*cdf(-z)
        if not all((close(a["call"],max(0,call)),close(a["put"],max(0,put)),close(a["call"]-a["put"],a0-b0),close(a["parity_residual"],0),max(0,a0-b0)-1e-7<=a["call"]<=a0+1e-7,max(0,b0-a0)-1e-7<=a["put"]<=b0+1e-7)):
            raise ValueError("Independent pricing or put-call parity verification failed.")
    return {"status":"verified","input_sha256":digest(d),"analysis_sha256":digest(a)}
def step(kind,name,body,inputs):
    prefix="bond" if kind=="bond_valuation" else "option"
    if name==prefix+"_report" and body.lower() in ("help","template"):return HELP[kind]
    d=parse(kind,body)
    if name==prefix+"_intake":return json.dumps(d,sort_keys=True)
    if json.loads(inputs[prefix+"_intake"])!=d:raise ValueError("Intake mismatch.")
    if name==prefix+"_analyze":return json.dumps((bond if prefix=="bond" else options)(d),sort_keys=True,allow_nan=False)
    a=json.loads(inputs[prefix+"_analyze"]);verified=verify(kind,d,a)
    if name==prefix+"_verify":return json.dumps(verified,sort_keys=True)
    if name==prefix+"_report":
        if json.loads(inputs[prefix+"_verify"])!=verified:raise ValueError("Verification mismatch.")
        return (("Bond valuation" if prefix=="bond" else "European Black-Scholes-Merton")+" · "+d["currency"]+"\nIndependent check: verified\n"+
          "\n".join(k.replace("_"," ")+": "+("unavailable / outside supported bracket" if x is None else f"{x:.6f}") for k,x in a.items())+
          ("\nSupplied quote parity: "+("not supplied" if d["quoted_call"] is None else "passed") if prefix=="option" else "")+
          "\nIllustrative estimates only; assumptions are supplied, not verified market data. "+HELP[kind].split(". Enter JSON:")[0]+".")
    raise ValueError("Unknown operation.")
