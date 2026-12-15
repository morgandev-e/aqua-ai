"""Local bounded portfolio laboratory; no market feeds, execution or model calls."""
import itertools,json,math,random,statistics,re
from fractions import Fraction as F
from statistics import NormalDist
from portfolio import decimal_str,LABEL,FREQUENCIES
from project_review import digest,unique_object
import portfolio_quant as q

# Same 12 monthly observations as tests/fixtures/portfolio/risk.json.
SAMPLE=dict(frequency="monthly",assets=["Growth","Defensive","Cash"],returns_pct=[
 ["4","1","0.2"],["-6","2","0.2"],["3","-1","0.2"],["-8","-3","0.2"],["5","2","0.2"],["2","0.5","0.2"],["-2","1","0.2"],["6","-0.5","0.2"],["1","1","0.2"],["-3","-1","0.2"],["2","1","0.2"],["4","0.5","0.2"]])
EXAMPLES={
 "gbm_simulation":dict(model=q.MODEL,initial_prices=["100","100"],currency="USD",years="1",steps=12,paths=10000,seed=21021),
 "ratio_optimizer":dict(**SAMPLE,target_period_pct="0.2",grid_pct=10),
 "portfolio_backtest":dict(**SAMPLE,target_period_pct="0.2",grid_pct=10,lookback=6,capital="100000",currency="USD",cost_bps="10",benchmark_weights_pct=["50","35","15"]),
 "capm_analysis":dict(frequency="monthly",asset_returns_pct=[r[1] for r in SAMPLE["returns_pct"]],market_returns_pct=[r[0] for r in SAMPLE["returns_pct"]],risk_free_period_pct="0.2"),
 "risk_parity":dict(model=q.MODEL,budget_pct=["50","50"])
}
PREFIX={"gbm_simulation":"gbm","ratio_optimizer":"ratio_opt","portfolio_backtest":"backtest","capm_analysis":"capm","risk_parity":"risk_parity"}
NOTES={
 "gbm_simulation":"Correlated exact GBM increments; model mean_pct is instantaneous annual price drift (not expected annual simple return); positive initial prices, no dividends or fees. Model percentiles are not real-world prediction intervals.",
 "ratio_optimizer":"Exhaustive search over the specified long-only weight grid; no claim of continuous optimum. Sharpe = mean excess over target / sample standard deviation, Sortino = mean excess / downside RMS over ALL observations. Same periodic target for both; square-root frequency annualization is illustrative. Zero denominators are undefined and excluded; scores within a 1e-10 tolerance select the first lexicographic allocation.",
 "portfolio_backtest":"Chronological rolling lookback, monthly or other declared periodic returns. Each strategy selects using prior rows only, then earns next-row returns. Rebalance to target before each test period; costs on half-L1 turnover versus drifted holdings, cost deducted before returns, first allocation pre-funded. Benchmark rebalanced identically. Undefined training ratios fall back to benchmark weights. No tax, slippage beyond cost parameter, dividends beyond supplied total returns or real market evidence.",
 "capm_analysis":"Single-factor OLS regression of asset excess returns on market excess returns; beta, fitted alpha, R-squared and sample-implied CAPM expected return. Constant supplied periodic risk-free rate; no causal inference or out-of-sample predictive claim.",
 "risk_parity":"Long-only positive risk budgets with positive definite covariance. Cyclic coordinate solve of convex log-barrier system, weights normalized to full investment, component volatility shares checked against targets. No live estimates or trading."
}
def parse(kind,body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Input size limit.")
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,RecursionError):raise ValueError("Use a JSON contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLES[kind]):raise ValueError("Use exact contract fields; see help.")
    if "currency" in d and (not isinstance(d["currency"],str) or not re.fullmatch("[A-Z]{3}",d["currency"])):raise ValueError("Use a three-letter currency.")
    if "model" in d:
        q.model(d["model"]);n=len(d["model"]["assets"])
        if kind=="gbm_simulation":
            q.vector(d["initial_prices"],n,"0.01",10**7);decimal_str(d["years"],"0.01",5)
            if type(d["steps"]) is not int or not 1<=d["steps"]<=24 or type(d["paths"]) is not int or not 1000<=d["paths"]<=30000 or n*d["steps"]*d["paths"]>1000000:raise ValueError("Use 1–24 steps, 1,000–30,000 paths and at most 1,000,000 asset steps.")
            if type(d["seed"]) is not int or not 0<=d["seed"]<=2**32-1:raise ValueError("Use a 32-bit unsigned integer seed.")
            if max(map(float,d["model"]["vol_pct"]))*math.sqrt(float(d["years"]))/100>1.5:raise ValueError("Volatility × sqrt(years) must be at most 1.5 for this numerical pilot.")
        else:
            q.vector(d["budget_pct"],n,"0.1",100)
            if sum(map(F,d["budget_pct"]))!=100:raise ValueError("Risk budgets must sum to 100.")
    else:
        if not isinstance(d["frequency"],str) or d["frequency"] not in FREQUENCIES:raise ValueError("Unknown frequency.")
        if kind=="capm_analysis":
            a,b=d["asset_returns_pct"],d["market_returns_pct"]
            if not isinstance(a,list) or not isinstance(b,list) or not 4<=len(a)==len(b)<=60:raise ValueError("Use 4–60 matched observations.")
            q.vector(a,len(a),-100,200);q.vector(b,len(b),-100,200);decimal_str(d["risk_free_period_pct"],-10,20)
            if len(set(map(F,b)))<2:raise ValueError("Market variance must be positive.")
        else:
            names=d["assets"];rows=d["returns_pct"]
            if not isinstance(names,list) or not 2<=len(names)<=6 or any(not isinstance(x,str) or not LABEL.fullmatch(x) for x in names) or len({x.casefold() for x in names})!=len(names):raise ValueError("Use 2–6 unique assets.")
            n=len(names)
            if not isinstance(rows,list) or not 4<=len(rows)<=60:raise ValueError("Use 4–60 chronological return observations.")
            for r in rows:q.vector(r,n,-99,200)
            decimal_str(d["target_period_pct"],-10,20)
            g=d["grid_pct"]
            if type(g) is not int or g not in (5,10,20,25,50) or math.comb(100//g+n-1,n-1)>(350 if kind=="portfolio_backtest" else 1000):raise ValueError("Grid too fine for this asset count; choose a coarser percentage step.")
            if kind=="portfolio_backtest":
                if type(d["lookback"]) is not int or not 4<=d["lookback"]<=len(rows)-2:raise ValueError("Use at least four training and two test observations.")
                decimal_str(d["capital"],"0.01",10**12);decimal_str(d["cost_bps"],0,100)
                q.vector(d["benchmark_weights_pct"],n,0,100)
                if sum(map(F,d["benchmark_weights_pct"]))!=100:raise ValueError("Benchmark weights must sum to 100.")
    return d

def gbm_paths(d,stop,alternate=False):
    m=d["model"];n=len(m["assets"]);l=q.correlation(m["correlation"],n);mu=[float(x)/100 for x in m["mean_pct"]];vol=[float(x)/100 for x in m["vol_pct"]];start=list(map(float,d["initial_prices"]));dt=float(d["years"])/d["steps"];rt=math.sqrt(dt);rng=random.Random(d["seed"])
    for i in range(d["paths"]):
        if i%128==0 and stop():raise InterruptedError
        values=start.copy();logs=[0.]*n;points=[start.copy()]
        for _ in range(d["steps"]):
            z=[rng.gauss(0,1) for _ in range(n)]
            for j in range(n):
                shock=sum(l[j][k]*z[k] for k in range(j+1))
                increment=(mu[j]-vol[j]**2/2)*dt+vol[j]*rt*shock
                if alternate:
                    logs[j]+=increment;values[j]=start[j]*math.exp(logs[j])
                else:values[j]*=math.exp(increment)
            points.append(values.copy())
        yield points

def gbm(d,stop=lambda:False,alternate=False):
    n=len(d["initial_prices"]);last=[[] for _ in range(n)];sums=[[0.]*n for _ in range(d["steps"]+1)];examples=[]
    for p in gbm_paths(d,stop,alternate):
        if len(examples)<3:examples.append(p)
        for i,row in enumerate(p):
            for j,x in enumerate(row):sums[i][j]+=x
        for j,x in enumerate(p[-1]):last[j].append(x)
    t=float(d["years"]);out=[];normal=NormalDist()
    for j,col in enumerate(last):
        s0=float(d["initial_prices"][j]);mu=float(d["model"]["mean_pct"][j])/100;v=float(d["model"]["vol_pct"][j])/100
        mean=s0*math.exp(mu*t);sd=mean*math.sqrt(math.expm1(v*v*t));ordered=sorted(col)
        probs=(.05,.5,.95)
        out.append(dict(asset=d["model"]["assets"][j],sample_mean=statistics.fmean(col),sample_sd=statistics.stdev(col),sample_quantiles=[ordered[math.ceil(p*len(col))-1] for p in probs],analytic_mean=mean,analytic_sd=sd,analytic_quantiles=[s0*math.exp((mu-v*v/2)*t+v*math.sqrt(t)*normal.inv_cdf(p)) for p in probs],mean_se=sd/math.sqrt(len(col))))
    logs=[[math.log(x/float(d["initial_prices"][j])) for x in col] for j,col in enumerate(last)]
    corr=[[statistics.correlation(x,y) for y in logs] for x in logs]
    return dict(paths=d["paths"],seed=d["seed"],terminal=out,terminal_log_correlation=corr,mean_path=[[x/d["paths"] for x in r] for r in sums],sample_paths=examples)

def grid(n,total):
    if n==1:yield (total,);return
    for i in range(total+1):
        for rest in grid(n-1,total-i):yield (i,)+rest
def metrics(r,target,frequency,alternate=False):
    n=len(r);avg=statistics.fmean(r);ex=avg-target
    if alternate:
        var=math.fsum((x-avg)**2 for x in r)/(n-1)
        down=math.fsum((target-x)**2 for x in r if x<target)/n
    else:
        var=statistics.variance(r)
        down=statistics.fmean(min(0,x-target)**2 for x in r)
    vol=math.sqrt(var);dd=math.sqrt(down);scale=math.sqrt(FREQUENCIES[frequency])
    return dict(mean_period_pct=avg,vol_period_pct=vol,downside_period_pct=dd,sharpe=ex/vol*scale if vol>1e-10 else None,sortino=ex/dd*scale if dd>1e-10 else None)
def search(d,rows,stop=lambda:False,alternate=False):
    target=float(d["target_period_pct"]);n=len(d["assets"]);units=100//d["grid_pct"];winners={"sharpe":None,"sortino":None};count=0;valid={k:0 for k in winners}
    # Integer allocation grid. Independent weighted return evaluation in alternate replay.
    cols=list(zip(*rows))
    for ints in grid(n,units):
        if count%32==0 and stop():raise InterruptedError
        count+=1;w=[x/units for x in ints]
        if alternate:r=[math.fsum(cols[j][i]*ints[j] for j in range(n))/units for i in range(len(rows))]
        else:r=[q.dot(w,row) for row in rows]
        m=metrics(r,target,d["frequency"],alternate)
        for k in winners:
            score=m[k]
            if score is not None:
                valid[k]+=1
                if winners[k] is None or score>winners[k]["metrics"][k]+1e-10:
                    winners[k]=dict(weights_pct=[x*d["grid_pct"] for x in ints],metrics=m)
    return dict(candidates=count,valid=valid,**winners)
def ratios(d,stop=lambda:False,alternate=False):return search(d,[list(map(float,r)) for r in d["returns_pct"]],stop,alternate)
def performance(path,returns,turnover,costs,d,alternate=False):
    peak=path[0];dd=0.
    for value in path:peak=max(peak,value);dd=max(dd,1-value/peak)
    return dict(ending_capital=path[-1],total_return_pct=(path[-1]/path[0]-1)*100,max_drawdown_pct=dd*100,total_cost=math.fsum(costs),total_turnover_pct=math.fsum(turnover)*100,metrics=metrics(returns,float(d["target_period_pct"]),d["frequency"],alternate))
def backtest(d,stop=lambda:False,alternate=False):
    rows=[list(map(float,r)) for r in d["returns_pct"]];look=d["lookback"];initial=float(d["capital"]);rate=float(d["cost_bps"])/10000;benchmark=list(map(float,d["benchmark_weights_pct"]));keys=("sharpe","sortino","benchmark")
    state={k:dict(path=[initial],returns=[],turnover=[],costs=[],drift=None,holdings=None,periods=[]) for k in keys}
    for i in range(look,len(rows)):
        if stop():raise InterruptedError
        fit=search(d,rows[i-look:i],stop,alternate)
        for k,s in state.items():
            chosen=fit[k] if k!="benchmark" else None
            target=[x/100 for x in (chosen["weights_pct"] if chosen else benchmark)]
            before=s["path"][-1];old=s["drift"]
            if alternate and s["holdings"] is not None:old=[x/before for x in s["holdings"]]
            turn=0 if old is None else math.fsum(abs(x-y) for x,y in zip(old,target))/2
            fee=before*turn*rate;growth=[1+r/100 for r in rows[i]]
            if alternate:
                holdings=[(before-fee)*x*y for x,y in zip(target,growth)];end=math.fsum(holdings);s["holdings"]=holdings
            else:
                factor=q.dot(target,growth);end=(before-fee)*factor;s["drift"]=[x*y/factor for x,y in zip(target,growth)]
            s["path"].append(end);s["returns"].append((end/before-1)*100);s["turnover"].append(turn);s["costs"].append(fee)
            s["periods"].append(dict(test_row=i+1,training_first_row=i-look+1,training_last_row=i,target_weights_pct=[x*100 for x in target],fee=fee,turnover_pct=turn*100,ending_capital=end,fallback=k!="benchmark" and chosen is None))
    return dict(training_rows=look,test_rows=len(rows)-look,strategies={k:dict(**performance(s["path"],s["returns"],s["turnover"],s["costs"],d,alternate),wealth=s["path"],periods=s["periods"]) for k,s in state.items()})
def capm(d,alternate=False):
    rf=F(d["risk_free_period_pct"]);x=[F(v)-rf for v in d["market_returns_pct"]];y=[F(v)-rf for v in d["asset_returns_pct"]];n=len(x);mx=sum(x)/n;my=sum(y)/n
    if alternate:
        vx=sum(v*v for v in x)-n*mx*mx;cv=q.dot(x,y)-n*mx*my;vy=sum(v*v for v in y)-n*my*my
    else:
        vx=sum((v-mx)**2 for v in x);cv=sum((a-mx)*(b-my) for a,b in zip(x,y));vy=sum((v-my)**2 for v in y)
    beta=cv/vx;alpha=my-beta*mx;res=[b-alpha-beta*a for a,b in zip(x,y)]
    return dict(beta=float(beta),alpha_period_pct=float(alpha),alpha_annual_arithmetic_pct=float(alpha*FREQUENCIES[d["frequency"]]),r_squared=float(cv*cv/vx/vy) if vy else None,capm_expected_period_pct=float(rf+beta*mx),observed_asset_mean_pct=float(my+rf),residual_std_error_pct=math.sqrt(float(sum(v*v for v in res)/(n-2))))

def parity(d,stop=lambda:False):
    _,c=q.terms(d["model"]);b=[float(x)/100 for x in d["budget_pct"]];n=len(b);scale=max(c[i][i] for i in range(n));c0=[[x/scale for x in r] for r in c];x=[math.sqrt(b[i]/c0[i][i]) for i in range(n)]
    for cycle in range(1,20001):
        if cycle%32==0 and stop():raise InterruptedError
        for i in range(n):
            cross=math.fsum(c0[i][j]*x[j] for j in range(n) if i!=j);disc=math.sqrt(cross*cross+4*c0[i][i]*b[i])
            x[i]=2*b[i]/(disc+cross) if cross>=0 else (disc-cross)/(2*c0[i][i])
        if max(abs(x[i]*q.dot(c0[i],x)-b[i]) for i in range(n))<1e-10:break
    else:raise ValueError("Risk parity solver did not converge in bounded iterations.")
    w=[v/math.fsum(x) for v in x];mu,_=q.terms(d["model"]);r,v=q.stats(mu,c,w);shares=[w[i]*q.dot(c[i],w)/v*100 for i in range(n)]
    return dict(weights_pct=[z*100 for z in w],mean_pct=r,vol_pct=math.sqrt(v),risk_share_pct=shares,iterations=cycle)
def verify_parity(d,a):
    mu,c=q.terms(d["model"]);w=[x/100 for x in a["weights_pct"]];n=len(mu)
    if len(w)!=n or not all(math.isfinite(x) and x>0 for x in w) or abs(math.fsum(w)-1)>1e-9 or type(a["iterations"]) is not int or not 1<=a["iterations"]<=20000:raise ValueError("Invalid parity allocation.")
    mean,v=q.stats(mu,c,w);vol=math.sqrt(v);shares=[]
    for i in range(n):
        delta=.0001;plus=w.copy();minus=w.copy();plus[i]+=delta;minus[i]-=delta
        share=w[i]*(q.stats(mu,c,plus)[1]-q.stats(mu,c,minus)[1])/(4*delta*v)*100;shares.append(share)
    ref=dict(weights_pct=a["weights_pct"],mean_pct=mean,vol_pct=vol,risk_share_pct=shares,iterations=a["iterations"])
    if not q.close(a,ref) or max(abs(x-float(y)) for x,y in zip(shares,d["budget_pct"]))>1e-6:raise ValueError("Risk budget verification failed.")

def analyze(kind,d,stop=lambda:False,alternate=False):
    if kind=="gbm_simulation":return gbm(d,stop,alternate)
    if kind=="ratio_optimizer":return ratios(d,stop,alternate)
    if kind=="portfolio_backtest":return backtest(d,stop,alternate)
    if kind=="capm_analysis":return capm(d,alternate)
    return parity(d,stop)
def verify(kind,d,a,stop=lambda:False):
    if kind=="risk_parity":verify_parity(d,a)
    elif not q.close(a,analyze(kind,d,stop,True)):raise ValueError("Independent portfolio lab verification failed.")
    v=dict(status="verified",input_sha256=digest(d),analysis_sha256=digest(a))
    if kind=="gbm_simulation":
        v["mean_within_5se"]=[abs(x["sample_mean"]-x["analytic_mean"])<=5*x["mean_se"] for x in a["terminal"]]
        c=d["model"]["correlation"];v["max_log_correlation_error"]=max(abs(x-float(c[i][j])) for i,r in enumerate(a["terminal_log_correlation"]) for j,x in enumerate(r))
    return v
def step(kind,name,body,inputs,stop):
    p=PREFIX[kind]
    if name==p+"_report" and body.lower() in ("help","template"):return "JSON: "+json.dumps(EXAMPLES[kind])+". "+NOTES[kind]
    d=parse(kind,body)
    if name==p+"_intake":return json.dumps(d,sort_keys=True)
    if json.loads(inputs[p+"_intake"])!=d:raise ValueError("Intake mismatch.")
    if name==p+"_analyze":return json.dumps(analyze(kind,d,stop),sort_keys=True,allow_nan=False)
    a=json.loads(inputs[p+"_analyze"])
    if name==p+"_verify":return json.dumps(verify(kind,d,a,stop),sort_keys=True,allow_nan=False)
    if name==p+"_report":
        v=json.loads(inputs[p+"_verify"])
        if v.get("status")!="verified" or v.get("input_sha256")!=digest(d) or v.get("analysis_sha256")!=digest(a):raise ValueError("Verification mismatch.")
        lines=[kind.replace("_"," ").title(),"Independent check: verified"]
        if kind=="gbm_simulation":
            lines += [f"{a['paths']:,} simulated price paths; seed {a['seed']}; currency {d['currency']}.","Terminal asset | sample mean | analytic mean | sample SD"]
            lines += [f"{x['asset']} | {x['sample_mean']:.6f} | {x['analytic_mean']:.6f} | {x['sample_sd']:.6f}" for x in a["terminal"]]
            lines.append("Terminal quantiles (5%, 50%, 95%): "+json.dumps({x["asset"]:x["sample_quantiles"] for x in a["terminal"]}))
            lines.append("Mean within 5 analytical SE: "+str(v["mean_within_5se"]))
            lines.append(f"Terminal log-return maximum correlation error: {v['max_log_correlation_error']:.6f}")
        elif kind=="portfolio_backtest":
            lines += [f"{a['test_rows']} test rows after {a['training_rows']} initial training rows; {d['frequency']}; {d['currency']}.","Strategy | Ending capital | Total return % | Max drawdown % | Cost"]
            lines += [f"{k} | {x['ending_capital']:,.6f} | {x['total_return_pct']:.6f} | {x['max_drawdown_pct']:.6f} | {x['total_cost']:,.6f}" for k,x in a["strategies"].items()]
            lines.append("Chronological net wealth paths: "+json.dumps({k:x["wealth"] for k,x in a["strategies"].items()}))
        else:lines.append(json.dumps(a,indent=2))
        return "\n".join(lines+[NOTES[kind],"Supplied or synthetic data only, not an investment recommendation."])
    raise ValueError("Unknown portfolio lab operation.")
