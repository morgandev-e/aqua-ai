"""Seeded risk-neutral European option Monte Carlo, antithetic variance reduction."""
import json,math,random,statistics
import securities
from project_review import digest,unique_object
EXAMPLE={"option":dict(securities.OPTION),"seed":18018,"paths":100000}
HELP="Monte Carlo European options, exact terminal GBM, antithetic paths. JSON: "+json.dumps(EXAMPLE)+". Choose an even path count of 1,000–200,000 (independent pairs), integer seed 0–4294967295. No market quotes. Volatility × sqrt(years) must be <= 1.5 for this bounded numerical pilot. Reports 95% normal-approximation intervals, analytic reference and 4-SE diagnostic; not an investment forecast. Individual runs need not converge monotonically."
def parse(body):
    try:d=json.loads(body,object_pairs_hook=unique_object)
    except (ValueError,TypeError,RecursionError):raise ValueError("Use Monte Carlo JSON contract.") from None
    if not isinstance(d,dict) or set(d)!=set(EXAMPLE):raise ValueError("Use exact Monte Carlo fields.")
    n,seed=d["paths"],d["seed"]
    if type(n) is not int or n%2 or not 1000<=n<=200000:raise ValueError("Use an even path count from 1,000 to 200,000.")
    if type(seed) is not int or not 0<=seed<=2**32-1:raise ValueError("Use a 32-bit unsigned integer seed.")
    o=securities.parse("options_pricing",json.dumps(d["option"]))
    if o["quoted_call"] is not None or o["quoted_put"] is not None:raise ValueError("Monte Carlo accepts no market quotes.")
    _,_,t,_,_,v=securities.option_terms(o)
    if v*math.sqrt(t)>1.5:raise ValueError("Volatility × sqrt(years) exceeds the supported simulation range (1.5).")
    return d
def stages(n):
    return sorted({max(100,n//100),max(100,n//10),n})
def pairs(d,stop):
    s,k,t,r,q,v=securities.option_terms(d["option"])
    rng=random.Random(d["seed"]);drift=(r-q-v*v/2)*t;sigma=v*math.sqrt(t);disc=math.exp(-r*t)
    for i in range(d["paths"]//2):
        if i%1024==0 and stop():raise InterruptedError
        z=rng.gauss(0,1)
        plus=s*math.exp(drift+sigma*z);minus=s*math.exp(drift-sigma*z)
        c=disc*(max(plus-k,0)+max(minus-k,0))/2
        p=disc*(max(k-plus,0)+max(k-minus,0))/2
        yield c,p,c-p
class Moment:
    def __init__(self):self.n=0;self.mean=0.;self.m2=0.
    def push(self,x):
        self.n+=1;delta=x-self.mean;self.mean+=delta/self.n;self.m2+=delta*(x-self.mean)
    def result(self):
        se=math.sqrt(max(0,self.m2)/(self.n-1)/self.n)
        return self.mean,se
def metrics(mean,se,analytic):
    error=mean-analytic
    # A degenerate sample alone is not proof there is no tail value.
    tolerance=1e-12*max(1,abs(analytic))
    within=abs(error)<=4*se+tolerance
    return {"estimate":mean,"standard_error":se,"ci95":[mean-1.95996398454*se,mean+1.95996398454*se],"reference":analytic,"absolute_error":abs(error),"within_4se":within}
def refs(d):
    o=d["option"];a=securities.options(o);s,k,t,r,q,v=securities.option_terms(o)
    return a["call"],a["put"],s*math.exp(-q*t)-k*math.exp(-r*t)
def simulate(d,stop=lambda:False):
    points=stages(d["paths"]//2);moments=[Moment() for _ in range(3)];reference=refs(d);rows=[]
    for i,values in enumerate(pairs(d,stop),1):
        for m,x in zip(moments,values):m.push(x)
        if i in points:
            rows.append({"paths":2*i,**{k:metrics(*m.result(),ref) for k,m,ref in zip(("call","put","parity"),moments,reference)}})
    return {"seed":d["seed"],"rows":rows}
def verify(d,a,stop=lambda:False):
    # Independent two-pass variance estimator from replayed deterministic sample stream.
    reference=refs(d);points=stages(d["paths"]//2);values=[[],[],[]];rows=[]
    for i,row in enumerate(pairs(d,stop),1):
        for arr,x in zip(values,row):arr.append(x)
        if i in points:
            rows.append({"paths":i*2,**{k:metrics(statistics.fmean(arr),statistics.stdev(arr)/math.sqrt(i),ref) for k,arr,ref in zip(("call","put","parity"),values,reference)}})
    def compare(x,y):
        if type(x)==bool or type(y)==bool:return type(x)==type(y) and x==y
        if isinstance(x,(float,int)) and isinstance(y,(float,int)):return math.isclose(x,y,rel_tol=1e-8,abs_tol=1e-9)
        if isinstance(x,dict) and isinstance(y,dict):return x.keys()==y.keys() and all(compare(v,y[k]) for k,v in x.items())
        if isinstance(x,list) and isinstance(y,list):return len(x)==len(y) and all(compare(v,w) for v,w in zip(x,y))
        return False
    if not compare(a,{"seed":d["seed"],"rows":rows}):raise ValueError("Monte Carlo independent replay mismatch.")
    final=rows[-1]
    return {"status":"verified","convergence":"within_4se" if all(final[k]["within_4se"] for k in ("call","put","parity")) else "outside_4se","input_sha256":digest(d),"analysis_sha256":digest(a)}
def step(name,body,inputs,stop):
    if name=="mc_report" and body.lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="mc_intake":return json.dumps(d,sort_keys=True)
    if json.loads(inputs["mc_intake"])!=d:raise ValueError("Monte Carlo intake mismatch.")
    if name=="mc_simulate":return json.dumps(simulate(d,stop),sort_keys=True,allow_nan=False)
    a=json.loads(inputs["mc_simulate"])
    if name=="mc_verify":return json.dumps(verify(d,a,stop),sort_keys=True)
    if name=="mc_report":
        v=json.loads(inputs["mc_verify"])
        if v.get("status")!="verified" or v.get("input_sha256")!=digest(d) or v.get("analysis_sha256")!=digest(a):raise ValueError("Monte Carlo verification mismatch.")
        result=a["rows"][-1]
        lines=[f"Seeded Monte Carlo · {d['option']['currency']} per share",f"Seed {d['seed']}; {d['paths']:,} simulated paths ({d['paths']//2:,} independent antithetic pairs).",f"Independent replay: verified. Convergence diagnostic: {v['convergence']}."]
        for k in ("call","put","parity"):
            m=result[k];lo,hi=m["ci95"]
            lines.append(f"{k}: {m['estimate']:.6f}; analytic {m['reference']:.6f}; absolute error {m['absolute_error']:.6f}; SE {m['standard_error']:.6f}; approx. 95% CI [{lo:.6f}, {hi:.6f}]")
        lines.append("Convergence checkpoints (paths | call error | put error):")
        lines.extend(f"{r['paths']:,} | {r['call']['absolute_error']:.6f} | {r['put']['absolute_error']:.6f}" for r in a["rows"])
        lines.append("Antithetic-pair standard error; intervals approximate and may extend below zero. Sampling uncertainty is not market risk or future price prediction. No trading advice.")
        return "\n".join(lines)
    raise ValueError("Unknown Monte Carlo operation.")
