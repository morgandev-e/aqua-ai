"""Educational constant-weight portfolio analysis; no market access or personalized advice."""
import json
import re
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
import project_review as pr

HELP=r"""Portfolio risk analysis · supplied data only
Use portfolio-risk: followed by JSON or attach a JSON file and type portfolio-risk.
Example: {"frequency":"monthly","assets":["A","B"],"weights_pct":["60","40"],"returns_pct":[["2","-1"],["-3","1"],["4","2"]],"tail_pct":10,"currency":"USD","capital":"10000","scenarios":[{"name":"Drawdown","returns_pct":["-20","-5"]}]}
Use 2–6 unique asset labels; 3–60 equally spaced chronological rows of total returns in percent, columns in asset order. All numbers except tail_pct are quoted decimal strings, at most six decimal places. Long-only weights sum exactly to 100; returns range from -100 to +200 percent. Frequency is annual, quarterly, monthly, weekly, or trading_daily. tail_pct is 5, 10 or 20. Capital is a positive hypothetical amount; scenarios are optional simultaneous one-period shocks, at most eight.
Assumes constant weights rebalanced before each period, no fees, taxes, cash flows or slippage. Historical statistics and hypothetical stress results are not forecasts or investment recommendations. No live data."""
FREQUENCIES={"annual":1,"quarterly":4,"monthly":12,"weekly":52,"trading_daily":252}
NUMBER=re.compile(r"-?\d{1,13}(?:\.\d{1,6})?\Z")
LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,23}\Z")
SCENARIO=re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}\Z")
UNIT=Decimal("0.000001")

def decimal_str(value,lo,hi):
    if not isinstance(value,str) or not NUMBER.fullmatch(value):
        raise ValueError("Use quoted bounded decimal strings; no units, commas or exponent notation.")
    d=Decimal(value)
    if not Decimal(lo)<=d<=Decimal(hi):
        raise ValueError("Numeric value outside supported range.")
    return value

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Portfolio data limit is 7,500 characters.")
    try:d=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON portfolio contract.") from None
    required={"frequency","assets","weights_pct","returns_pct","tail_pct","currency","capital"}
    if not isinstance(d,dict) or not required<=set(d)<=required|{"scenarios"}:raise ValueError("Incomplete or unknown portfolio fields.")
    freq=d["frequency"];assets=d["assets"]
    if not isinstance(freq,str) or freq not in FREQUENCIES:raise ValueError("Unknown sampling frequency.")
    if not isinstance(assets,list) or not 2<=len(assets)<=6 or any(not isinstance(x,str) or not LABEL.fullmatch(x) for x in assets) or len({x.casefold() for x in assets})!=len(assets):
        raise ValueError("Use 2–6 unique simple asset labels.")
    m=len(assets)
    weights=d["weights_pct"]
    if not isinstance(weights,list) or len(weights)!=m:raise ValueError("One weight per asset required.")
    for item in weights:decimal_str(item,0,100)
    if sum(Fraction(item) for item in weights)!=100:raise ValueError("Long-only weights must sum exactly to 100 percent.")
    def row(values):
        if not isinstance(values,list) or len(values)!=m:raise ValueError("Each row must contain one return per asset.")
        return [decimal_str(x,-100,200) for x in values]
    returns=d["returns_pct"]
    if not isinstance(returns,list) or not 3<=len(returns)<=60:raise ValueError("Use 3–60 chronological, equally spaced return rows.")
    for values in returns:row(values)
    if type(d["tail_pct"]) is not int or d["tail_pct"] not in (5,10,20):raise ValueError("Tail percentage must be 5, 10 or 20.")
    if not isinstance(d["currency"],str) or not re.fullmatch(r"[A-Z]{3}",d["currency"]):raise ValueError("Use a 3-letter currency label.")
    decimal_str(d["capital"],"0.000001",10**12)
    scenarios=d.get("scenarios",[])
    if not isinstance(scenarios,list) or len(scenarios)>8:raise ValueError("Use zero to eight scenarios.")
    names=set()
    for s in scenarios:
        if not isinstance(s,dict) or set(s)!={"name","returns_pct"} or not isinstance(s["name"],str) or not SCENARIO.fullmatch(s["name"]) or s["name"].casefold() in names:
            raise ValueError("Scenarios need unique simple names and one shock row.")
        names.add(s["name"].casefold());row(s["returns_pct"])
    return dict(d,scenarios=scenarios)

def intake(d):
    return dict(source_sha256=pr.digest(d),assets=d["assets"],weights_pct=d["weights_pct"],frequency=d["frequency"],
                observations=len(d["returns_pct"]),tail_pct=d["tail_pct"],currency=d["currency"],capital=d["capital"],
                scenarios=[s["name"] for s in d["scenarios"]],input=d)

def dec(x):
    return Decimal(x.numerator)/Decimal(x.denominator) if isinstance(x,Fraction) else Decimal(x)

def fmt(x):
    v=dec(x).quantize(UNIT,rounding=ROUND_HALF_EVEN)
    if not v:v=abs(v)
    return format(v,"f")

def root(x):
    return dec(x).sqrt()

def primary(d):
    # Centered exact sample moments and rational compounding; use Decimal only
    # for square roots and final report precision.
    with localcontext() as ctx:
        ctx.prec=120
        rows=[[Fraction(x) for x in row] for row in d["returns_pct"]];n=len(rows)
        w=[Fraction(x)/100 for x in d["weights_pct"]];m=len(w);annual=FREQUENCIES[d["frequency"]]
        cols=list(zip(*rows))
        port=[sum(x*y for x,y in zip(row,w)) for row in rows]
        def mean(x):return sum(x)/len(x)
        def cov(x,y):
            mx,my=mean(x),mean(y)
            return sum((a-mx)*(b-my) for a,b in zip(x,y))/(n-1)
        variances=[cov(c,c) for c in cols];variance=cov(port,port)
        risk=[fmt(w_i*cov(col,port)/variance*100) if variance else None for w_i,col in zip(w,cols)]
        corr=[[fmt(dec(cov(x,y))/root(variances[i]*variances[j])) if variances[i] and variances[j] else None for j,y in enumerate(cols)] for i,x in enumerate(cols)]
        wealth=Fraction(1);peak=Fraction(1);maxdd=Fraction(0);series=[]
        for r in port:
            wealth*=1+r/100;peak=max(peak,wealth)
            drawdown=1-wealth/peak;maxdd=max(maxdd,drawdown)
            series.append(dict(return_pct=fmt(r),wealth_index=fmt(wealth*100),drawdown_pct=fmt(drawdown*100)))
        k=(n*d["tail_pct"]+99)//100
        loss=sorted((-r for r in port),reverse=True)[:k]
        capital=Fraction(d["capital"])
        shocks=[]
        for scenario in d["scenarios"]:
            shock=sum(x*Fraction(y) for x,y in zip(w,scenario["returns_pct"]))
            pnl=capital*shock/100
            shocks.append(dict(name=scenario["name"],return_pct=fmt(shock),pnl=fmt(pnl),end_capital=fmt(capital+pnl)))
        return dict(observations=n,period_mean_pct=fmt(mean(port)),sample_volatility_pct=fmt(root(variance)),
                    annualized_volatility_pct=fmt(root(variance*annual)),compounded_return_pct=fmt((wealth-1)*100),
                    max_drawdown_pct=fmt(maxdd*100),ending_capital=fmt(capital*wealth),
                    tail_count=k,tail_threshold_signed_loss_pct=fmt(loss[-1]),worst_k_mean_signed_loss_pct=fmt(mean(loss)),
                    asset_mean_pct=[fmt(mean(c)) for c in cols],asset_volatility_pct=[fmt(root(v)) for v in variances],
                    variance_contribution_pct=risk,correlation=corr,series=series,scenarios=shocks)

def secondary(d):
    # Independent raw-moment covariance, weighted return matrix multiplication,
    # wealth path with accumulated peak, order-statistic tail, direct scenario sums.
    with localcontext() as ctx:
        ctx.prec=120
        r=[[Decimal(x) for x in row] for row in d["returns_pct"]];n=len(r);m=len(d["assets"])
        weights=[Decimal(x)/100 for x in d["weights_pct"]]
        p=[sum((r[t][j]*weights[j] for j in range(m)),Decimal(0)) for t in range(n)]
        cols=[[r[t][j] for t in range(n)] for j in range(m)]
        allcols=cols+[p]
        totals=[sum(c) for c in allcols]
        covs=[[(sum(x*y for x,y in zip(a,b))-totals[i]*totals[j]/n)/(n-1)
                for j,b in enumerate(allcols)] for i,a in enumerate(allcols)]
        v=[covs[i][i] for i in range(m+1)]
        if any(x<0 for x in v):raise ValueError("Independent covariance check produced invalid negative variance.")
        corr=[[fmt(covs[i][j]/(v[i]*v[j]).sqrt()) if v[i] and v[j] else None for j in range(m)] for i in range(m)]
        risk=[fmt(weights[j]*covs[j][m]*100/v[m]) if v[m] else None for j in range(m)]
        path=[Decimal(100)]
        for x in p:path.append(path[-1]*(Decimal(100)+x)/100)
        drawdowns=[100*(max(path[:t+1])-path[t])/max(path[:t+1]) for t in range(1,n+1)]
        series=[dict(return_pct=fmt(p[t]),wealth_index=fmt(path[t+1]),drawdown_pct=fmt(drawdowns[t])) for t in range(n)]
        k=int((Decimal(n)*d["tail_pct"]/100).to_integral_value(rounding="ROUND_CEILING"))
        worst=sorted(p)[:k];capital=Decimal(d["capital"])
        scenarios=[]
        for s in d["scenarios"]:
            amounts=[capital*weights[i]*Decimal(s["returns_pct"][i])/100 for i in range(m)]
            pnl=sum(amounts)
            scenarios.append(dict(name=s["name"],return_pct=fmt(pnl/capital*100),pnl=fmt(pnl),end_capital=fmt(capital+pnl)))
        return dict(observations=n,period_mean_pct=fmt(totals[m]/n),sample_volatility_pct=fmt(v[m].sqrt()),
                    annualized_volatility_pct=fmt((v[m]*FREQUENCIES[d["frequency"]]).sqrt()),
                    compounded_return_pct=fmt(path[-1]-100),max_drawdown_pct=fmt(max(drawdowns)),
                    ending_capital=fmt(capital*path[-1]/100),tail_count=k,tail_threshold_signed_loss_pct=fmt(-worst[-1]),
                    worst_k_mean_signed_loss_pct=fmt(-sum(worst)/k),asset_mean_pct=[fmt(totals[j]/n) for j in range(m)],
                    asset_volatility_pct=[fmt(v[j].sqrt()) for j in range(m)],variance_contribution_pct=risk,
                    correlation=corr,series=series,scenarios=scenarios)

def compare(a,b):
    if type(a) is not type(b):raise ValueError("Portfolio verifier shape mismatch.")
    if isinstance(a,dict):
        if set(a)!=set(b):raise ValueError("Portfolio verifier field mismatch.")
        for k in a:compare(a[k],b[k])
    elif isinstance(a,list):
        if len(a)!=len(b):raise ValueError("Portfolio verifier array mismatch.")
        for x,y in zip(a,b):compare(x,y)
    elif isinstance(a,str) and re.fullmatch(r"-?\d+\.\d{6}",a):
        if not re.fullmatch(r"-?\d+\.\d{6}",b):raise ValueError("Portfolio verifier precision mismatch.")
        with localcontext() as ctx:
            ctx.prec=120
            if abs(Decimal(a)-Decimal(b))>UNIT:raise ValueError("Independent portfolio calculations disagree.")
    elif a!=b:raise ValueError("Independent portfolio evidence disagrees.")

def verify(d,i,analysis):
    if pr.dump(i)!=pr.dump(intake(d)) or pr.dump(analysis)!=pr.dump(primary(d)):
        raise ValueError("Portfolio source or analysis changed.")
    check=secondary(d);compare(analysis,check)
    return dict(status="verified",source_sha256=i["source_sha256"],analysis_sha256=pr.digest(analysis),
                verification_sha256=pr.digest([i,analysis,check]),comparison_precision="absolute 0.000001 displayed units")

def render(d,a,v):
    out=["Portfolio risk analysis · supplied data only",f"{len(d['assets'])} assets · {a['observations']} {d['frequency']} observations",
         "Input SHA-256: "+v["source_sha256"],"Independent arithmetic check: "+v["status"],
         "Weights: "+", ".join(f"{n} {w}%" for n,w in zip(d["assets"],d["weights_pct"])),
         "\nHistorical sample (constant-weight, rebalanced):",
         f"Mean periodic return: {a['period_mean_pct']}%",f"Sample periodic volatility: {a['sample_volatility_pct']}%",
         f"Illustrative annualized volatility (square-root scaling): {a['annualized_volatility_pct']}%",
         f"Compounded sample return: {a['compounded_return_pct']}%",f"Maximum peak-to-trough drawdown: {a['max_drawdown_pct']}%",
         f"Hypothetical ending capital: {d['currency']} {a['ending_capital']}",
         f"Empirical worst-{a['tail_count']} of {a['observations']} observations ({d['tail_pct']}% requested tail, rounded up):",
         f"Tail threshold signed loss: {a['tail_threshold_signed_loss_pct']}%",
         f"Worst-k mean signed loss: {a['worst_k_mean_signed_loss_pct']}%",
         "Losses are signed: negative loss means gain. This is a sample order statistic, not a future maximum-loss bound.",
         "\nPer-asset sample statistics (mean, volatility, share of portfolio variance):"]
    for i,n in enumerate(d["assets"]):
        share=a["variance_contribution_pct"][i]
        out.append(f"{n}: {a['asset_mean_pct'][i]}%, {a['asset_volatility_pct'][i]}%, "+("undefined (zero portfolio variance)" if share is None else share+"%"))
    out.append("Variance contributions may be negative with offsetting moves; rounded shares may not sum exactly to 100%. Displayed zero may represent a small nonzero value.")
    out.append("\nSample correlation (undefined for constant series):")
    out.append("Asset order: "+", ".join(d["assets"]))
    for name,row in zip(d["assets"],a["correlation"]):out.append(name+": "+", ".join("undefined" if x is None else x for x in row))
    if a["scenarios"]:
        out.append("\nHypothetical simultaneous one-period shocks, not forecasts:")
        for s in a["scenarios"]:out.append(f"{s['name']}: return {s['return_pct']}% · P/L {d['currency']} {s['pnl']} · ending {d['currency']} {s['end_capital']}")
    out.append("\nPeriod-by-period evidence (wealth starts at 100; drawdown magnitude):")
    for idx,x in enumerate(a["series"],1):out.append(f"{idx}: return {x['return_pct']}% · wealth {x['wealth_index']} · drawdown {x['drawdown_pct']}%")
    out.append("\nAssumptions: equally spaced chronological simple total returns, long-only constant weights rebalanced before each period, no trading cost, taxes, cash flows, liquidity or slippage. Wealth remains zero after complete loss; subsequent period returns are hypothetical standalone weighted returns. Annualizing volatility by square-root scaling is illustrative and assumes uncorrelated equal-distribution periods. Small samples and rounded-up tails are unstable; do not use as risk guarantees. All inputs are user-supplied, not validated market prices; not investment advice, execution or forecasting. Two arithmetic implementations agree within 0.000001 displayed units.")
    report="\n".join(out)
    if len(report)>14500:raise ValueError("Portfolio report exceeds display budget.")
    return report

def step(name,body,inputs):
    if name=="portfolio_report" and body.strip().lower() in ("help","template"):return HELP
    d=parse(body)
    if name=="portfolio_intake":return pr.dump(intake(d))
    i=json.loads(inputs["portfolio_intake"])
    if i!=intake(d):raise ValueError("Portfolio intake mismatch.")
    if name=="portfolio_analyze":return pr.dump(primary(d))
    a=json.loads(inputs["portfolio_analyze"])
    if name=="portfolio_verify":return pr.dump(verify(d,i,a))
    if name=="portfolio_report":
        v=json.loads(inputs["portfolio_verify"])
        if v!=verify(d,i,a):raise ValueError("Portfolio verification changed.")
        return render(d,a,v)
    raise ValueError("Invalid portfolio operation.")
