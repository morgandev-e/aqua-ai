"""Bounded long-only grid allocation and chronological synthetic/supplied-data testing."""
import json, math, statistics, itertools
from fractions import Fraction as F
import portfolio_lab as p
import portfolio_quant as q
from portfolio import decimal_str
from project_review import unique_object,digest

BASE=p.EXAMPLES["portfolio_backtest"]
EXAMPLES={
 "cost_optimizer":dict(backtest=BASE,current_weights_pct=["50","35","15"],risk_aversion="0.15",shrinkage_pct="25"),
 "robust_covariance":dict(backtest=BASE,shrinkage_pct="25"),
 "threshold_rebalance":dict(backtest=BASE,threshold_pct="10"),
 "regime_diagnostics":dict(backtest=BASE,vol_threshold_pct="2"),
 "strategy_compare":dict(backtest=BASE,risk_aversion="0.15",shrinkage_pct="25",threshold_pct="10")
}
PREFIX={k:k for k in EXAMPLES}
NOTES={
 "cost_optimizer":"Long-only finite grid and hold-current candidate. Objective in periodic percentage points: sample mean minus risk_aversion times shrunk sample variance minus estimated proportional turnover fee. Turnover is half L1 weight difference. Fee is a one-period penalty; not a continuous optimum or expected realized profit.",
 "robust_covariance":"Sample covariance shrunk toward its diagonal with supplied fixed intensity. No automated estimation of optimal shrinkage, positive definiteness guarantee or outlier robustness claim. Variance units are percent squared per observation.",
 "threshold_rebalance":"Fixed target versus threshold-based rebalance and buy-and-hold; rebalance if half-L1 drift exceeds threshold. Same initial benchmark funding, same dates and fees. No taxes or market impact. No future rows used to choose weights.",
 "regime_diagnostics":"Labels each next period using only the preceding lookback's benchmark mean and sample volatility. Threshold is supplied, not learned. Descriptive regime grouping, not a market prediction; small or absent groups are explicit.",
 "strategy_compare":"Predeclared rolling rules: fixed benchmark, gross mean-variance grid, fee-aware grid, shrunk fee-aware grid and shrunk fee-aware with no-trade threshold. All start at the same benchmark weights and capital, pay matching modeled fees, and use only earlier observations. No winner selection, live prices or proof of superiority."
}
def parse(kind,body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Input size limit.")
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,RecursionError):raise ValueError("Use a JSON contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLES[kind]):raise ValueError("Use exact contract fields; see help.")
    b=p.parse("portfolio_backtest",json.dumps(d["backtest"]))
    for key in ("risk_aversion","shrinkage_pct","threshold_pct","vol_threshold_pct"):
        if key in d:decimal_str(d[key],0,10 if key=="risk_aversion" else 100)
    if "current_weights_pct" in d:
        w=d["current_weights_pct"];q.vector(w,len(b["assets"]),0,100)
        if sum(map(F,w))!=100:raise ValueError("Current weights must sum to 100.")
    if kind in ("threshold_rebalance","strategy_compare") and len(b["returns_pct"])-b["lookback"]>(24 if len(b["assets"])<=3 else 18):raise ValueError("Maximum 24 out-of-sample observations for 2–3 assets, 18 for 4–6, to bound evidence size.")
    if kind in ("cost_optimizer","strategy_compare") and math.comb(100//b["grid_pct"]+len(b["assets"])-1,len(b["assets"])-1)>150:raise ValueError("Maximum 150 grid candidates.")
    return d

def moments(rows,shrink,alternate=False):
    # Alternate path uses exact rational raw moments; primary centered products.
    n=len(rows);cols=list(zip(*rows))
    if alternate:
        x=[list(map(lambda z:F(str(z)),c)) for c in cols];m=[sum(c)/n for c in x]
        cov=[[float((sum(a*b for a,b in zip(c,e))-n*m[i]*m[j])/(n-1)) for j,e in enumerate(x)] for i,c in enumerate(x)]
        mean=list(map(float,m))
    else:
        mean=[statistics.fmean(c) for c in cols]
        cov=[[math.fsum((a-mean[i])*(b-mean[j]) for a,b in zip(c,e))/(n-1) for j,e in enumerate(cols)] for i,c in enumerate(cols)]
    adj=[[v if i==j else v*(1-shrink) for j,v in enumerate(c)] for i,c in enumerate(cov)]
    return mean,cov,adj

def turnover(a,b):return math.fsum(abs(x-y) for x,y in zip(a,b))/2

def choose(rows,current,grid,risk,shrink,fee,stop=lambda:False,alternate=False):
    mean,_,cov=moments(rows,shrink,alternate);u=100//grid;n=len(current)
    # Alternate grid enumeration by integer compositions from Cartesian product
    # is bounded by using combinations of separator positions.
    if alternate:
        def weights():
            for bars in itertools.combinations(range(u+n-1),n-1):
                edges=(-1,)+bars+(u+n-1,)
                yield [(edges[i+1]-edges[i]-1)/u for i in range(n)]
    else:
        def weights():
            for ints in p.grid(n,u):yield [i/u for i in ints]
    best=None;count=0
    for w in itertools.chain([current],weights()):
        if count%32==0 and stop():raise InterruptedError
        count+=1;mu=math.fsum(x*y for x,y in zip(mean,w))
        variance=math.fsum(w[i]*cov[i][j]*w[j] for i in range(n) for j in range(n))
        t=turnover(w,current);cost=fee*t;score=mu-risk*variance-cost
        if best is None or score>best["objective_pp"]+1e-10:
            best=dict(weights_pct=[x*100 for x in w],objective_pp=score,mean_pct=mu,variance_pct_squared=variance,turnover_pct=t*100,estimated_fee_pct=cost)
    return dict(**best,candidates=count)
def rows_of(b):return [list(map(float,r)) for r in b["returns_pct"]]

def cost(d,stop,alternate):
    b=d["backtest"]
    return choose(rows_of(b)[:b["lookback"]],[float(x)/100 for x in d["current_weights_pct"]],b["grid_pct"],float(d["risk_aversion"]),float(d["shrinkage_pct"])/100,float(b["cost_bps"])/100,stop,alternate)

def covariance(d,alternate):
    b=d["backtest"];mean,cov,adj=moments(rows_of(b)[:b["lookback"]],float(d["shrinkage_pct"])/100,alternate)
    w=[float(x)/100 for x in b["benchmark_weights_pct"]]
    def variance(c):return math.fsum(w[i]*w[j]*c[i][j] for i in range(len(w)) for j in range(len(w)))
    return dict(assets=b["assets"],observations=b["lookback"],mean_pct=mean,sample_covariance_pct_squared=cov,shrunk_covariance_pct_squared=adj,benchmark_sample_variance=variance(cov),benchmark_shrunk_variance=variance(adj))

def replay(d,kind,stop,alternate):
    b=d["backtest"];rows=rows_of(b);start=b["lookback"];cap=float(b["capital"]);fee=float(b["cost_bps"])/10000
    benchmark=[float(x)/100 for x in b["benchmark_weights_pct"]]
    keys=("benchmark","threshold","buy_hold") if kind=="threshold_rebalance" else ("benchmark","gross_grid","fee_aware","shrunk_fee_aware","shrunk_threshold")
    states={k:dict(path=[cap],drift=benchmark[:],returns=[],turnover=[],costs=[],trades=0) for k in keys};periods=[]
    for i in range(start,len(rows)):
        if stop():raise InterruptedError
        period={"test_row":i+1,"training_last_row":i,"strategies":{}}
        for k,st in states.items():
            old=st["drift"]
            if k=="benchmark":w=benchmark
            elif k=="threshold":w=benchmark if turnover(old,benchmark)*100>float(d["threshold_pct"])+1e-10 else old
            elif k=="buy_hold":w=old
            else:
                select=choose(rows[i-start:i],old,b["grid_pct"],float(d["risk_aversion"]),float(d["shrinkage_pct"])/100 if k.startswith("shrunk") else 0,0 if k=="gross_grid" else fee*100,stop,alternate)
                w=[v/100 for v in select["weights_pct"]]
                if k=="shrunk_threshold" and turnover(old,w)*100<=float(d["threshold_pct"])+1e-10:w=old
            t=turnover(old,w);before=st["path"][-1];cost=before*t*fee;g=[1+x/100 for x in rows[i]]
            if alternate:
                holdings=[(before-cost)*a*z for a,z in zip(w,g)];end=math.fsum(holdings);drift=[x/end for x in holdings]
            else:
                factor=math.fsum(a*z for a,z in zip(w,g));end=(before-cost)*factor;drift=[a*z/factor for a,z in zip(w,g)]
            st["path"].append(end);st["returns"].append((end/before-1)*100);st["turnover"].append(t);st["costs"].append(cost);st["drift"]=drift;st["trades"]+=int(t>1e-10)
            period["strategies"][k]=[[v*100 for v in w],t*100,cost,end]
        periods.append(period)
    return dict(test_observations=len(rows)-start,period_fields=["weights_pct","turnover_pct","fee","wealth"],periods=periods,strategies={k:dict(**p.performance(st["path"],st["returns"],st["turnover"],st["costs"],b,alternate),rebalance_count=st["trades"],wealth=st["path"]) for k,st in states.items()})

def regimes(d,alternate):
    b=d["backtest"];rows=rows_of(b);w=[float(x)/100 for x in b["benchmark_weights_pct"]];r=[math.fsum(a*z for a,z in zip(w,row)) for row in rows];look=b["lookback"]
    groups={k:[] for k in ("positive_low_vol","positive_high_vol","nonpositive_low_vol","nonpositive_high_vol")};labels=[]
    for i in range(look,len(r)):
        prior=r[i-look:i];mean=statistics.fmean(prior)
        vol=math.sqrt(math.fsum((x-mean)**2 for x in prior)/(len(prior)-1)) if alternate else statistics.stdev(prior)
        key=("positive" if mean>1e-10 else "nonpositive")+("_high_vol" if vol>float(d["vol_threshold_pct"])+1e-10 else "_low_vol")
        groups[key].append(r[i]);labels.append(dict(test_row=i+1,prior_mean_pct=mean,prior_vol_pct=vol,label=key,realized_benchmark_pct=r[i]))
    return dict(labels=labels,groups={k:dict(count=len(v),mean_realized_pct=statistics.fmean(v) if v else None) for k,v in groups.items()})

def analyze(kind,d,stop=lambda:False,alternate=False):
    if stop():raise InterruptedError
    if kind=="cost_optimizer":return cost(d,stop,alternate)
    if kind=="robust_covariance":return covariance(d,alternate)
    if kind=="regime_diagnostics":return regimes(d,alternate)
    return replay(d,kind,stop,alternate)
def verify(kind,d,a,stop=lambda:False):
    if not q.close(a,analyze(kind,d,stop,True)):raise ValueError("Independent numerical replay mismatch.")
    return dict(status="verified",input_sha256=digest(d),analysis_sha256=digest(a))
def compact(x):
    # Numeric precision exceeds the independent replay tolerance, keeping evidence bounded.
    if type(x) is float:return float(f"{x:.10g}")
    if isinstance(x,list):return [compact(v) for v in x]
    if isinstance(x,dict):return {k:compact(v) for k,v in x.items()}
    return x
def step(kind,name,body,inputs,stop):
    prefix=PREFIX[kind]
    if name==prefix+"_report" and body.lower() in ("help","template"):return "JSON: "+json.dumps(EXAMPLES[kind])+". "+NOTES[kind]
    d=parse(kind,body)
    if name==prefix+"_intake":return json.dumps(d,sort_keys=True)
    if json.loads(inputs[prefix+"_intake"])!=d:raise ValueError("Intake mismatch.")
    if name==prefix+"_analyze":return json.dumps(compact(analyze(kind,d,stop)),sort_keys=True,allow_nan=False,separators=(",",":"))
    a=json.loads(inputs[prefix+"_analyze"])
    if name==prefix+"_verify":return json.dumps(verify(kind,d,a,stop))
    if name==prefix+"_report":
        if json.loads(inputs[prefix+"_verify"])!=dict(status="verified",input_sha256=digest(d),analysis_sha256=digest(a)):raise ValueError("Verification mismatch.")
        out={k:v for k,v in a.items() if k!="periods"}
        return kind.replace("_"," ").title()+"\nIndependent check: verified\n"+json.dumps(out,indent=2)+"\n"+NOTES[kind]+"\nSupplied or synthetic data only; not investment advice."
    raise ValueError("Unknown strategy operation.")
