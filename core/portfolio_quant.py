"""Bounded, local portfolio analytics using supplied annual arithmetic return assumptions."""
import itertools, json, math, random, statistics, re
from fractions import Fraction as F
from statistics import NormalDist
from project_review import digest, unique_object
from portfolio import decimal_str, LABEL, SCENARIO

MODEL=dict(assets=["A","B"],mean_pct=["6","12"],vol_pct=["10","20"],correlation=[["1","0.25"],["0.25","1"]])
WEIGHTED=dict(model=MODEL,weights_pct=["60","40"])
EXAMPLES={
 "correlated_mc":dict(**WEIGHTED,currency="USD",capital="1000000",confidence_pct="99",paths=50000,seed=20020),
 "efficient_frontier":dict(model=MODEL,points=11),
 "portfolio_attribution":dict(**WEIGHTED),
 "portfolio_stress":dict(**WEIGHTED,currency="USD",capital="1000000",confidence_pct="99",scenarios=[
   dict(name="Correlation and volatility shock",mean_shift_pct=["-10","-15"],vol_multiplier=["1.5","1.5"],correlation=[["1","0.8"],["0.8","1"]])])
}
PREFIX={"correlated_mc":"correlated_mc","efficient_frontier":"frontier","portfolio_attribution":"attribution","portfolio_stress":"stress"}
NOTES={
 "correlated_mc":"One-year jointly normal arithmetic returns; Cholesky covariance simulation, fixed portfolio weights and linear P&L, not GBM or price paths. Unbounded normal losses can exceed capital. Empirical VaR is the smallest loss in the worst exact tail count; ES is its mean; sampling diagnostics are not predictions.",
 "efficient_frontier":"Long-only, fully invested minimum variance at evenly spaced expected-return targets from the global minimum-variance portfolio to the maximum supplied mean. Strictly positive definite covariance, no transaction costs, cash, leverage or shorting. Inputs are hypothetical annual arithmetic means and volatilities, not estimates from market feeds.",
 "portfolio_attribution":"Annual volatility attribution via Euler marginal risk. Contributions can be negative for hedging assets; marginal changes are unconstrained exposure changes rather than fully invested trades.",
 "portfolio_stress":"One-year normal linear P&L risk across supplied mean shifts, volatility multipliers and replacement correlations. These are hypothetical regimes, not predicted probabilities or regulatory stress tests."
}
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def mv(a,b):return [dot(row,b) for row in a]
def cholesky(a):
    n=len(a);l=[[0.]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            x=a[i][j]-math.fsum(l[i][k]*l[j][k] for k in range(j))
            if i==j:
                if x<=1e-8:raise ValueError("Correlation must be positive definite and not near singular.")
                l[i][j]=math.sqrt(x)
            else:l[i][j]=x/l[j][j]
    return l

def vector(v,n,lo,hi):
    if not isinstance(v,list) or len(v)!=n:raise ValueError("One value per asset is required.")
    for x in v:decimal_str(x,lo,hi)
def correlation(c,n):
    if not isinstance(c,list) or len(c)!=n:raise ValueError("Correlation matrix shape mismatch.")
    for row in c:vector(row,n,-1,1)
    if any(F(c[i][i])!=1 or any(F(c[i][j])!=F(c[j][i]) for j in range(n)) for i in range(n)):raise ValueError("Correlation matrix must be symmetric with unit diagonal.")
    return cholesky([list(map(float,row)) for row in c])
def model(m):
    if not isinstance(m,dict) or set(m)!=set(MODEL):raise ValueError("Use exact model fields.")
    names=m["assets"]
    if not isinstance(names,list) or not 2<=len(names)<=6 or any(not isinstance(x,str) or not LABEL.fullmatch(x) for x in names) or len({x.casefold() for x in names})!=len(names):raise ValueError("Use 2–6 unique asset labels.")
    n=len(names);vector(m["mean_pct"],n,-100,200);vector(m["vol_pct"],n,"0.1",100);correlation(m["correlation"],n)
def parse(kind,body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Input size limit.")
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,RecursionError):raise ValueError("Use a JSON contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLES[kind]):raise ValueError("Use exact contract fields; see help.")
    model(d["model"]);n=len(d["model"]["assets"])
    if "weights_pct" in d:
        vector(d["weights_pct"],n,0,100)
        if sum(map(F,d["weights_pct"]))!=100:raise ValueError("Long-only weights must sum exactly to 100.")
    if "capital" in d:
        decimal_str(d["capital"],"0.01",10**12)
        if not isinstance(d["currency"],str) or not re.fullmatch("[A-Z]{3}",d["currency"]):raise ValueError("Use a three-letter currency.")
        if d["confidence_pct"] not in ("95","97.5","99"):raise ValueError("Confidence must be 95, 97.5 or 99 percent.")
    if kind=="correlated_mc":
        if type(d["paths"]) is not int or not 10000<=d["paths"]<=100000 or d["paths"]%1000:raise ValueError("Use 10,000–100,000 paths in multiples of 1,000.")
        if type(d["seed"]) is not int or not 0<=d["seed"]<=2**32-1:raise ValueError("Use a 32-bit unsigned integer seed.")
    if kind=="efficient_frontier":
        if type(d["points"]) is not int or not 2<=d["points"]<=21:raise ValueError("Use 2–21 frontier points.")
    if kind=="portfolio_stress":
        scenarios=d["scenarios"]
        if not isinstance(scenarios,list) or not 1<=len(scenarios)<=8:raise ValueError("Use 1–8 stress scenarios.")
        names=set()
        for s in scenarios:
            if not isinstance(s,dict) or set(s)!={"name","mean_shift_pct","vol_multiplier","correlation"} or not isinstance(s["name"],str) or not SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names or s["name"].casefold()=="baseline":raise ValueError("Use unique named stress scenarios.")
            names.add(s["name"].casefold());vector(s["mean_shift_pct"],n,-100,100);vector(s["vol_multiplier"],n,"0.1",5);correlation(s["correlation"],n)
    return d
def terms(m,number=float):
    means=list(map(number,m["mean_pct"]));vol=list(map(number,m["vol_pct"]));c=[[number(x) for x in r] for r in m["correlation"]]
    return means,[[vol[i]*vol[j]*c[i][j] for j in range(len(vol))] for i in range(len(vol))]
def weights(d,number=float):return [number(w)/100 for w in d["weights_pct"]]
def stats(mu,c,w):return float(dot(mu,w)),float(dot(w,mv(c,w)))
def tail(mu,variance,d):
    n=float(d["capital"])/100;c=float(d["confidence_pct"])/100;z=NormalDist().inv_cdf(c);sd=math.sqrt(variance)
    return dict(mean_pct=mu,vol_pct=sd,var=n*(-mu+sd*z),expected_shortfall=n*(-mu+sd*math.exp(-z*z/2)/math.sqrt(2*math.pi)/(1-c)))
def samples(d,stop):
    m=d["model"];n=len(m["assets"]);mu=list(map(float,m["mean_pct"]));vol=list(map(float,m["vol_pct"]));l=correlation(m["correlation"],n);w=weights(d);rng=random.Random(d["seed"])
    for i in range(d["paths"]):
        if i%512==0 and stop():raise InterruptedError
        z=[rng.gauss(0,1) for _ in range(n)]
        row=[mu[j]+vol[j]*dot(l[j][:j+1],z[:j+1]) for j in range(n)]
        yield row,dot(row,w)
def mc_summary(d,cols,port,secondary=False):
    n=len(port);means=[statistics.fmean(x) for x in cols]
    if secondary:
        cov=[[math.fsum(a*b for a,b in zip(x,y))/ (n-1)-n*means[i]*means[j]/(n-1) for j,y in enumerate(cols)] for i,x in enumerate(cols)]
        pmean=statistics.fmean(port);pvar=math.fsum(x*x for x in port)/(n-1)-n*pmean*pmean/(n-1)
    else:
        cov=[[math.fsum((a-means[i])*(b-means[j]) for a,b in zip(x,y))/(n-1) for j,y in enumerate(cols)] for i,x in enumerate(cols)]
        pmean=statistics.fmean(port);pvar=statistics.variance(port)
    corr=[[cov[i][j]/math.sqrt(cov[i][i]*cov[j][j]) for j in range(len(cols))] for i in range(len(cols))]
    k=int(F(n)*(100-F(d["confidence_pct"]))/100);loss=sorted(-x*float(d["capital"])/100 for x in port)
    ref_mu,ref_cov=terms(d["model"]);ref=tail(*stats(ref_mu,ref_cov,weights(d)),d)
    return dict(paths=n,seed=d["seed"],asset_mean_pct=means,asset_covariance_pct2=cov,asset_correlation=corr,portfolio_mean_pct=pmean,portfolio_vol_pct=math.sqrt(pvar),empirical_tail_count=k,var=loss[-k],expected_shortfall=statistics.fmean(loss[-k:]),analytic=ref)
def mc(d,stop=lambda:False,secondary=False):
    cols=[[] for _ in d["model"]["assets"]];port=[]
    for row,p in samples(d,stop):
        for c,x in zip(cols,row):c.append(x)
        port.append(p)
    return mc_summary(d,cols,port,secondary)

def solve(a,b):
    """Exact rational Gaussian elimination; covariance systems are nonsingular."""
    n=len(b);r=[list(row)+[v] for row,v in zip(a,b)]
    for i in range(n):
        p=next((j for j in range(i,n) if r[j][i]),None)
        if p is None:raise ValueError("Singular covariance system.")
        r[i],r[p]=r[p],r[i];v=r[i][i];r[i]=[x/v for x in r[i]]
        for j in range(n):
            if j!=i and r[j][i]:
                v=r[j][i];r[j]=[x-v*y for x,y in zip(r[j],r[i])]
    return [row[-1] for row in r]
def faces(mu,c,stop):
    n=len(mu)
    for size in range(1,n+1):
        for idx in itertools.combinations(range(n),size):
            if stop():raise InterruptedError
            sub=[[c[i][j] for j in idx] for i in idx];m=[mu[i] for i in idx]
            v=solve(sub,[F(1)]*size);w0=[x/sum(v) for x in v];r0=dot(w0,m)
            direction=None
            if min(m)!=max(m):
                delta=[x-r0 for x in m];u=solve(sub,delta);den=dot(delta,u);direction=[x/den for x in u]
            yield idx,w0,r0,direction
def best(mu,c,fs,target=None):
    options=[]
    for idx,w0,r0,direction in fs:
        if target is None:w=w0
        elif direction is None:
            if target!=r0:continue
            w=w0
        else:w=[a+(target-r0)*b for a,b in zip(w0,direction)]
        if min(w)<0:continue
        full=[F(0)]*len(mu)
        for i,x in zip(idx,w):full[i]=x
        options.append((dot(full,mv(c,full)),full))
    if not options:raise ValueError("No feasible portfolio at target.")
    return min(options,key=lambda x:x[0])[1]
def row(mu,c,w):
    r,v=stats(mu,c,w)
    return dict(weights_pct=[float(x*100) for x in w],expected_return_pct=r,vol_pct=math.sqrt(v),variance_pct2=v)
def frontier(d,stop=lambda:False):
    mu,c=terms(d["model"],F);fs=list(faces(mu,c,stop));g=best(mu,c,fs);start=dot(mu,g);end=max(mu)
    targets=[start] if start==end else [start+(end-start)*F(i,d["points"]-1) for i in range(d["points"])]
    return dict(global_minimum=row(mu,c,g),frontier=[row(mu,c,best(mu,c,fs,t)) for t in targets])
def close(a,b):
    if type(a) in (int,float) and type(b) in (int,float):return math.isfinite(a) and math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-7)
    if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(close(v,b[k]) for k,v in a.items())
    if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(close(v,w) for v,w in zip(a,b))
    return type(a)==type(b) and a==b
def verify_frontier(d,a):
    # Convex optimality certificate over vertices of the simplex / its target-return slice.
    # Independent of the production active-face solver and exact Gaussian elimination.
    mu,c=terms(d["model"]);n=len(mu)
    def vertices(t):
        for i in range(n):
            if t is None or abs(mu[i]-t)<1e-10:
                yield [float(j==i) for j in range(n)]
        if t is not None:
            for i,j in itertools.combinations(range(n),2):
                if min(mu[i],mu[j])<=t<=max(mu[i],mu[j]) and mu[i]!=mu[j]:
                    v=[0.]*n;v[i]=(t-mu[j])/(mu[i]-mu[j]);v[j]=1-v[i];yield v
    def certify(r,t):
        if not isinstance(r,dict) or set(r)!={"weights_pct","expected_return_pct","vol_pct","variance_pct2"} or not isinstance(r["weights_pct"],list) or len(r["weights_pct"])!=n:raise ValueError("Invalid frontier row.")
        w=[v/100 for v in r["weights_pct"]]
        if not all(math.isfinite(v) and v>=-1e-9 for v in w) or abs(sum(w)-1)>1e-9 or (t is not None and abs(dot(mu,w)-t)>1e-8) or not close(r,row(mu,c,w)):raise ValueError("Frontier feasibility or metrics failed.")
        grad=mv(c,w);q=dot(grad,w);vs=list(vertices(t))
        if not vs or any(dot(grad,v)<q-1e-7*max(1,abs(q)) for v in vs):raise ValueError("Frontier optimality certificate failed.")
    if not isinstance(a,dict) or set(a)!={"global_minimum","frontier"}:raise ValueError("Invalid frontier artifact.")
    g=a["global_minimum"];certify(g,None)
    start=g["expected_return_pct"];end=max(mu);targets=[start] if abs(start-end)<1e-10 and len(a["frontier"])==1 else [start+(end-start)*i/(d["points"]-1) for i in range(d["points"])]
    # Snap endpoints to exact maxima to avoid floating rounding excluding vertices.
    targets[-1]=end
    if not isinstance(a["frontier"],list) or len(a["frontier"])!=len(targets):raise ValueError("Frontier length mismatch.")
    for r,t in zip(a["frontier"],targets):certify(r,t)
    if not close(g,a["frontier"][0]):raise ValueError("Global minimum must start frontier.")
def attribution(d):
    mu,c=terms(d["model"]);w=weights(d);r,v=stats(mu,c,w);s=math.sqrt(v);m=[x/s for x in mv(c,w)];parts=[x*y for x,y in zip(w,m)]
    return dict(mean_pct=r,vol_pct=s,marginal_vol_pct=m,component_vol_pct=parts,share_pct=[x/s*100 for x in parts])
def verify_attribution(d,a):
    mu,c=terms(d["model"]);w=weights(d);r,v=stats(mu,c,w);s=math.sqrt(v)
    # Exact central derivative of quadratic variance divided by 2 sigma.
    m=[]
    for i in range(len(w)):
        plus=w.copy();minus=w.copy();plus[i]+=.001;minus[i]-=.001
        m.append((stats(mu,c,plus)[1]-stats(mu,c,minus)[1])/.004/s)
    p=[x*y for x,y in zip(w,m)]
    if not close(a,dict(mean_pct=r,vol_pct=s,marginal_vol_pct=m,component_vol_pct=p,share_pct=[x/s*100 for x in p])) or not math.isclose(sum(p),s,rel_tol=1e-8,abs_tol=1e-8):raise ValueError("Euler risk attribution check failed.")
def stress(d,secondary=False):
    m=d["model"];mu,c=terms(m);w=weights(d);rows=[]
    for scenario in [None]+d["scenarios"]:
        if scenario:
            means=[x+float(y) for x,y in zip(mu,scenario["mean_shift_pct"])];vol=[float(x)*float(y) for x,y in zip(m["vol_pct"],scenario["vol_multiplier"])];corr=[[float(x) for x in row] for row in scenario["correlation"]]
            cov=[[vol[i]*vol[j]*corr[i][j] for j in range(len(vol))] for i in range(len(vol))]
        else:
            means=mu;cov=c;vol=list(map(float,m["vol_pct"]));corr=[[float(x) for x in row] for row in m["correlation"]]
        if secondary:
            l=cholesky(corr);exposure=[sum(w[i]*vol[i]*l[i][j] for i in range(len(w))) for j in range(len(w))];r=dot(means,w);v=dot(exposure,exposure)
            # Independent normal quantile and integration from the preceding risk engine;
            # direct percent inputs kept at full precision instead of its strict JSON parser.
            import market_risk
            ref=market_risk.reference("normal_risk",dict(capital=d["capital"],days=1,mean_daily_pct=str(r),vol_daily_pct=str(math.sqrt(v)),confidence_pct=d["confidence_pct"]))
            t=dict(mean_pct=r,vol_pct=math.sqrt(v),var=ref["var"],expected_shortfall=ref["expected_shortfall"])
        else:t=tail(*stats(means,cov,w),d)
        rows.append(dict(name=scenario["name"] if scenario else "Baseline",**t))
    return dict(rows=rows,changes=[dict(name=x["name"],var_change=x["var"]-rows[0]["var"],es_change=x["expected_shortfall"]-rows[0]["expected_shortfall"]) for x in rows[1:]])
def analyze(kind,d,stop=lambda:False):
    if kind=="correlated_mc":return mc(d,stop)
    if kind=="efficient_frontier":return frontier(d,stop)
    if kind=="portfolio_attribution":return attribution(d)
    return stress(d)
def verify(kind,d,a,stop=lambda:False):
    if kind=="efficient_frontier":verify_frontier(d,a)
    elif kind=="portfolio_attribution":verify_attribution(d,a)
    else:
        ref=mc(d,stop,True) if kind=="correlated_mc" else stress(d,True)
        if not close(a,ref):raise ValueError("Independent portfolio reconciliation failed.")
    result=dict(status="verified",input_sha256=digest(d),analysis_sha256=digest(a))
    if kind=="correlated_mc":
        _,cov=terms(d["model"]);corr=[[float(x) for x in row] for row in d["model"]["correlation"]];n=d["paths"]
        result["max_correlation_error"]=max(abs(a["asset_correlation"][i][j]-corr[i][j]) for i in range(len(corr)) for j in range(len(corr)))
        result["within_5se_mean"]=abs(a["portfolio_mean_pct"]-a["analytic"]["mean_pct"])<=5*a["analytic"]["vol_pct"]/math.sqrt(n)
        result["within_5se_vol"]=abs(a["portfolio_vol_pct"]-a["analytic"]["vol_pct"])<=5*a["analytic"]["vol_pct"]/math.sqrt(2*(n-1))
    return result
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
        lines=[kind.replace("_"," ").title()+" · "+", ".join(d["model"]["assets"]),"Independent check: verified"]
        if kind=="efficient_frontier":
            lines+=["Global minimum variance: "+json.dumps(a["global_minimum"]),"Efficient frontier: expected return % | volatility % | weights %"]
            lines += [f"{r['expected_return_pct']:.6f} | {r['vol_pct']:.6f} | "+", ".join(f"{x:.6f}" for x in r["weights_pct"]) for r in a["frontier"]]
        elif kind=="correlated_mc":
            lines += [f"Seed {a['seed']}; {a['paths']:,} paths; worst {a['empirical_tail_count']:,} outcomes.",f"Sample portfolio mean {a['portfolio_mean_pct']:.6f}%; volatility {a['portfolio_vol_pct']:.6f}%.",f"VaR {a['var']:,.6f}; ES {a['expected_shortfall']:,.6f} {d['currency']}.",f"Analytic reference VaR {a['analytic']['var']:,.6f}; ES {a['analytic']['expected_shortfall']:,.6f}.",f"Maximum correlation error {v['max_correlation_error']:.6f}. Mean / vol within approximate 5 SE: {v['within_5se_mean']} / {v['within_5se_vol']}.","Sample correlation: "+json.dumps(a["asset_correlation"])]
        else:lines.append(json.dumps(a,indent=2))
        return "\n".join(lines+[NOTES[kind],"Hypothetical assumptions only, not an investment recommendation."])
    raise ValueError("Unknown quantitative portfolio operation.")
