"""Bounded out-of-sample portfolio evaluation and numerical diagnostics."""
import json, math, random, statistics
from fractions import Fraction as F
import portfolio_lab as p
import portfolio_quant as q
import securities as s
from portfolio import decimal_str, LABEL
from project_review import unique_object,digest

BASE=p.EXAMPLES["portfolio_backtest"]
EXAMPLES={
 "walk_forward":dict(backtest=BASE,lookbacks=[4,6],inner_periods=2),
 "backtest_bootstrap":dict(backtest=BASE,block_lengths=[1,2,3],draws=10000,seed=22022,confidence_pct="95"),
 "multi_factor":dict(factors=["Market","Size"],factor_returns_pct=[["1","0"],["0","1"],["-1","2"],["2","-1"],["3","1"],["-2","-2"]],asset_excess_pct=["2.5","0.5","-1.5","4.5","4.5","-1.5"]),
 "bond_portfolio":dict(bonds=[dict(s.BOND,market_price=None),dict(s.BOND,coupon_pct="0",periods=4,market_price=None)],shock_bps="100"),
 "drawdown_recovery":dict(returns_pct=["10","-20","10","15","-10","-5","2"])
}
PREFIX={k:k for k in EXAMPLES}
NOTES={
 "walk_forward":"Nested chronological validation. Each outer decision selects the best compounded net inner-validation return using only prior rows. Each inner candidate starts pre-funded; actual outer costs use drifted holdings. Long-only grid, first allocation pre-funded. No market data. Few outer observations are not evidence of live performance.",
 "backtest_bootstrap":"Paired circular moving-block bootstrap of realized net holdout returns (block length 1 is IID); same resampled indices for strategy and benchmark. Percentile intervals for compounded percentage-point difference; no refitting or forward prediction. Tiny synthetic samples and wrap-around dependence limit inference. Positive draw fraction is not a p-value or future win probability.",
 "multi_factor":"OLS on supplied excess returns and factors (percentage points), with intercept. Residual error uses n-p degrees of freedom. Association, not causality or predictive evidence.",
 "bond_portfolio":"Same-currency fixed-rate bullet bonds, parallel nominal annual yield shocks; quantities represented by face amounts. No accrued interest, credit changes or embedded options.",
 "drawdown_recovery":"Wealth starts at 100. Episodes start at prior high, trough is deepest point, recovery is first return to high; open episodes are censored. Periods are observation counts, not calendar days."
}
def parse(kind,body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Input size limit.")
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,RecursionError):raise ValueError("Use a JSON contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLES[kind]):raise ValueError("Use exact contract fields; see help.")
    if kind in ("walk_forward","backtest_bootstrap"):
        b=p.parse("portfolio_backtest",json.dumps(d["backtest"]));n=len(b["returns_pct"])
        if kind=="walk_forward":
            l=d["lookbacks"];v=d["inner_periods"]
            if not isinstance(l,list) or not 1<=len(l)<=3 or any(type(x)is not int or not 4<=x<=20 for x in l) or len(set(l))!=len(l) or type(v)is not int or not 2<=v<=6 or max(l)+v>n-2:raise ValueError("Use 1–3 unique lookbacks of 4–20, 2–6 inner periods and at least two outer periods.")
            if n>36 or math.comb(100//b["grid_pct"]+len(b["assets"])-1,len(b["assets"])-1)>150:raise ValueError("Nested search resource limit: 36 rows and 150 grid points.")
        else:
            l=d["block_lengths"];n-=b["lookback"]
            if not isinstance(l,list) or not 1<=len(l)<=4 or any(type(x)is not int or not 1<=x<=n for x in l) or len(set(l))!=len(l):raise ValueError("Invalid block lengths.")
            if type(d["draws"])is not int or not 1000<=d["draws"]<=20000 or type(d["seed"])is not int or not 0<=d["seed"]<2**32:raise ValueError("Use 1,000–20,000 draws and unsigned 32-bit seed.")
            decimal_str(d["confidence_pct"],80,"99.9")
    elif kind=="multi_factor":
        f=d["factors"];r=d["factor_returns_pct"]
        if not isinstance(f,list) or not 2<=len(f)<=4 or any(not isinstance(x,str) or not LABEL.fullmatch(x) for x in f) or len({x.casefold() for x in f})!=len(f):raise ValueError("Use 2–4 unique factor names.")
        if not isinstance(r,list) or not len(f)+2<=len(r)<=60:raise ValueError("Insufficient observations.")
        for row in r:q.vector(row,len(f),-100,200)
        q.vector(d["asset_excess_pct"],len(r),-100,200)
        try:factor(d)
        except ValueError:raise ValueError("Rank-deficient factor matrix.") from None
    elif kind=="bond_portfolio":
        bonds=d["bonds"];decimal_str(d["shock_bps"],"0.01",500)
        if not isinstance(bonds,list) or not 2<=len(bonds)<=10:raise ValueError("Use 2–10 bonds.")
        for b in bonds:
            s.parse("bond_valuation",json.dumps(b))
            if b["market_price"] is not None or not -10<=float(b["yield_pct"])-float(d["shock_bps"])/100 or float(b["yield_pct"])+float(d["shock_bps"])/100>100:raise ValueError("Use null market price and shocks inside supported yields.")
        if len({b["currency"] for b in bonds})!=1:raise ValueError("Currency mismatch: no portfolio calculation.")
    else:
        r=d["returns_pct"]
        if not isinstance(r,list) or not 2<=len(r)<=60:raise ValueError("Use 2–60 observations.")
        q.vector(r,len(r),-99,200)
    return d

def walk(d,stop=lambda:False,alternate=False):
    b=d["backtest"];rows=[list(map(float,r)) for r in b["returns_pct"]];n=len(rows);start=max(d["lookbacks"])+d["inner_periods"];initial=float(b["capital"]);rate=float(b["cost_bps"])/10000;bench=list(map(float,b["benchmark_weights_pct"]));cache={}
    def fit(i,l):
        if (i,l) not in cache:cache[i,l]=p.search(b,rows[i-l:i],stop,alternate)
        return cache[i,l]
    def advance(state,weights,row):
        w=[x/100 for x in weights];before=state["wealth"][-1];old=state["drift"]
        turn=0 if old is None else math.fsum(abs(x-y) for x,y in zip(old,w))/2
        fee=before*turn*rate;g=[1+x/100 for x in row]
        if alternate:
            holdings=[(before-fee)*x*y for x,y in zip(w,g)];end=math.fsum(holdings);drift=[x/end for x in holdings]
        else:
            fac=q.dot(w,g);end=(before-fee)*fac;drift=[x*y/fac for x,y in zip(w,g)]
        state["wealth"].append(end);state["drift"]=drift;state["returns"].append((end/before-1)*100);state["costs"].append(fee);state["turnover"].append(turn)
    def new():return dict(wealth=[initial],drift=None,returns=[],costs=[],turnover=[])
    def weights(i,l,k):
        hit=fit(i,l)[k];return hit["weights_pct"] if hit else bench
    states={k:new() for k in ("adaptive","benchmark")};folds=[]
    for i in range(start,n):
        if stop():raise InterruptedError
        choices=[]
        for l in sorted(d["lookbacks"]):
            for k in ("sharpe","sortino"):
                st=new()
                for j in range(i-d["inner_periods"],i):advance(st,weights(j,l,k),rows[j])
                choices.append(dict(lookback=l,objective=k,inner_return_pct=(st["wealth"][-1]/initial-1)*100))
        winner=choices[0]
        for c in choices[1:]:
            if c["inner_return_pct"]>winner["inner_return_pct"]+1e-10:winner=c
        w=weights(i,winner["lookback"],winner["objective"])
        advance(states["adaptive"],w,rows[i]);advance(states["benchmark"],bench,rows[i])
        folds.append(dict(test_row=i+1,inner_first_row=i-d["inner_periods"]+1,inner_last_row=i,chosen=winner,weights_pct=w,candidates=choices,adaptive_wealth=states["adaptive"]["wealth"][-1],benchmark_wealth=states["benchmark"]["wealth"][-1]))
    return dict(outer_observations=n-start,folds=folds,strategies={k:dict(**p.performance(st["wealth"],st["returns"],st["turnover"],st["costs"],b,alternate),wealth=st["wealth"]) for k,st in states.items()})

def bootstrap_paths(series,block,draws,seed,confidence,stop=lambda:False,alternate=False):
    n=len(series["benchmark"]);rng=random.Random(seed);scores={k:[] for k in series if k!="benchmark"}
    def compound(values,indices):
        if alternate:return math.exp(math.fsum(math.log(values[i]) for i in indices))
        return math.prod(values[i] for i in indices)
    for j in range(draws):
        if j%128==0 and stop():raise InterruptedError
        ids=[]
        while len(ids)<n:
            start=rng.randrange(n);ids.extend((start+a)%n for a in range(block))
        ids=ids[:n];bm=compound(series["benchmark"],ids)
        for k in scores:scores[k].append(100*(compound(series[k],ids)-bm))
    a=(1-confidence/100)/2
    def quantile(v,p):
        t=(len(v)-1)*p;i=int(t);return v[i]+(v[min(i+1,len(v)-1)]-v[i])*(t-i)
    # Alternate multiplication may differ by floating roundoff at zero; tolerance defines ties.
    return {k:dict(observed_pp=100*(compound(series[k],range(n))-compound(series["benchmark"],range(n))),lower_pp=quantile(sorted(v),a),upper_pp=quantile(sorted(v),1-a),positive_fraction=sum(x>1e-10 for x in v)/draws) for k,v in scores.items()}

def bootstrap(d,stop=lambda:False,alternate=False):
    b=p.backtest(d["backtest"],stop,alternate);series={k:[y/x for x,y in zip(v["wealth"],v["wealth"][1:])] for k,v in b["strategies"].items()}
    return dict(observations=b["test_rows"],draws=d["draws"],seed=d["seed"],confidence_pct=float(d["confidence_pct"]),blocks=[dict(block_length=l,strategies=bootstrap_paths(series,l,d["draws"],d["seed"],float(d["confidence_pct"]),stop,alternate)) for l in d["block_lengths"]])

def factor(d,alternate=False):
    x=[[F(1)]+list(map(F,r)) for r in d["factor_returns_pct"]];y=list(map(F,d["asset_excess_pct"]));cols=list(zip(*x));n=len(y);m=len(cols)
    if alternate:
        # Exact orthogonal projection (unnormalized Gram-Schmidt).
        orth=[];transform=[]
        for i,c in enumerate(cols):
            v=list(c);t=[F(int(i==j)) for j in range(m)]
            for u,a in zip(orth,transform):
                z=q.dot(v,u)/q.dot(u,u);v=[b-z*w for b,w in zip(v,u)];t=[b-z*w for b,w in zip(t,a)]
            if not any(v):raise ValueError("Rank-deficient factor matrix.")
            orth.append(v);transform.append(t)
        beta=[sum(q.dot(y,u)/q.dot(u,u)*t[i] for u,t in zip(orth,transform)) for i in range(m)]
    else:beta=q.solve([[q.dot(a,b) for b in cols] for a in cols],[q.dot(a,y) for a in cols])
    residual=[v-q.dot(r,beta) for r,v in zip(x,y)];ss=sum(z*z for z in residual);total=sum((z-sum(y)/n)**2 for z in y)
    return dict(intercept_pct=float(beta[0]),loadings=dict(zip(d["factors"],map(float,beta[1:]))),r_squared=float(1-ss/total) if total else None,residual_std_error_pct=math.sqrt(float(ss/(n-m))),observations=n,normal_equation_residual=[float(q.dot(c,residual)) for c in cols])

def bonds(d,alternate=False):
    shock=float(d["shock_bps"])/10000;items=[]
    def value(b,change=0):
        if not alternate:return s.bond(dict(b,yield_pct=str(float(b["yield_pct"])+change*100)))["price"]
        f=float(b["face"]);m=b["payments_per_year"];n=b["periods"];c=f*float(b["coupon_pct"])/100/m;r=(float(b["yield_pct"])/100+change)/m;disc=(1+r)**-n
        return c*n+f if r==0 else c*(1-disc)/r+f*disc
    for b in d["bonds"]:
        v=s.bond(b);price=value(b)
        if alternate:
            # Independently sum discounted derivatives, rather than reuse duration output.
            f=float(b["face"]);m=b["payments_per_year"];n=b["periods"];c=f*float(b["coupon_pct"])/100/m;r=1+float(b["yield_pct"])/100/m
            dur=math.fsum((c+(f if i==n else 0))*i/m/r**(i+1) for i in range(1,n+1))/price
            cv=math.fsum((c+(f if i==n else 0))*i*(i+1)/m**2/r**(i+2) for i in range(1,n+1))/price
        else:dur=v["modified_duration"];cv=v["convexity"]
        items.append((price,dur,cv,value(b,shock),value(b,-shock)))
    total=sum(x[0] for x in items);dur=sum(x[0]*x[1] for x in items)/total;cv=sum(x[0]*x[2] for x in items)/total
    return dict(currency=d["bonds"][0]["currency"],price=total,modified_duration=dur,convexity=cv,dv01=total*dur/10000,up_exact=sum(x[3] for x in items),down_exact=sum(x[4] for x in items),up_second_order=total*(1-dur*shock+cv*shock**2/2),down_second_order=total*(1+dur*shock+cv*shock**2/2))

def drawdown(d,alternate=False):
    growth=[1+F(x)/100 for x in d["returns_pct"]];path=[F(100)]
    for i,g in enumerate(growth):path.append(100*math.prod(growth[:i+1]) if alternate else path[-1]*g)
    peak=0;trough=None;episodes=[]
    def record(end,recovered):
        return dict(peak_row=peak,trough_row=trough,recovery_row=end if recovered else None,observed_duration=end-peak,depth_pct=float((1-path[trough]/path[peak])*100))
    for i,x in enumerate(path[1:],1):
        if x>=path[peak]:
            if trough is not None:episodes.append(record(i,True))
            peak=i;trough=None
        elif trough is None or x<path[trough]:trough=i
    if trough is not None:episodes.append(record(len(path)-1,False))
    return dict(wealth=list(map(float,path)),episodes=episodes,max_drawdown_pct=max((x["depth_pct"] for x in episodes),default=0),unrecovered=trough is not None)

def analyze(kind,d,stop=lambda:False,alternate=False):
    if kind=="walk_forward":return walk(d,stop,alternate)
    if kind=="backtest_bootstrap":return bootstrap(d,stop,alternate)
    if kind=="multi_factor":return factor(d,alternate)
    if kind=="bond_portfolio":return bonds(d,alternate)
    return drawdown(d,alternate)
def verify(kind,d,a,stop=lambda:False):
    if not q.close(a,analyze(kind,d,stop,True)):raise ValueError("Independent numerical replay mismatch.")
    return dict(status="verified",input_sha256=digest(d),analysis_sha256=digest(a))
def step(kind,name,body,inputs,stop):
    p=PREFIX[kind]
    if name==p+"_report" and body.lower() in ("help","template"):return "JSON: "+json.dumps(EXAMPLES[kind])+". "+NOTES[kind]
    d=parse(kind,body)
    if name==p+"_intake":return json.dumps(d,sort_keys=True)
    if json.loads(inputs[p+"_intake"])!=d:raise ValueError("Intake mismatch.")
    if name==p+"_analyze":return json.dumps(analyze(kind,d,stop),sort_keys=True,allow_nan=False)
    a=json.loads(inputs[p+"_analyze"])
    if name==p+"_verify":return json.dumps(verify(kind,d,a,stop))
    if name==p+"_report":
        v=json.loads(inputs[p+"_verify"])
        if v!=dict(status="verified",input_sha256=digest(d),analysis_sha256=digest(a)):raise ValueError("Verification mismatch.")
        if kind=="walk_forward":out=json.dumps(dict(outer_observations=a["outer_observations"],strategies=a["strategies"],selected=[f["chosen"] for f in a["folds"]]),indent=2)
        else:out=json.dumps(a,indent=2)
        return kind.replace("_"," ").title()+"\nIndependent check: verified\n"+out+"\n"+NOTES[kind]+"\nSupplied or synthetic data only; not investment advice."
    raise ValueError("Unknown validation lab operation.")
