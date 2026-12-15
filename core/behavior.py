"""Compare explicit behavioral contracts through two bounded, non-Python interpreters."""
import json
from collections import Counter
import code_repair as rp
import project_review as pr
import regression as rg
import repair_gate

HELP=r"""Behavioral regression review · local only
Use behavior-review: followed by JSON, or attach a JSON file and type behavior-review.
Example: {"before":{"files":{"calc.py":"def add(a,b): return a+b"}},"after":{"files":{"calc.py":"def add(a,b): return a-b"}},"contracts":[{"path":"calc.py","function":"add","cases":[{"args":[2,3],"expected":5},{"args":[4,0],"expected":4}]}]}
Before and after are complete small Python project manifests. Contracts select 1–6 files, each containing exactly one named pure function in the supported restricted integer/Boolean subset. Supply 1–8 explicit argument/result examples per contract, at most 24 total. All source and cases together must fit in 7,500 characters.
Two separately implemented interpreters evaluate each version, compare typed outputs to your expected values, and identify retained passes, regressions, improvements, persistent failures or inconclusive cases. Missing, unsupported, budget-exhausted or disagreeing evaluations are inconclusive.
The repair assessment also checks static project risks and whether changed files have supplied contracts. No source code runs in the Python interpreter. This is not general Python or full-project testing. No external requests or edits."""

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:
        raise ValueError("Behavior manifest must be 1–7,500 characters.")
    try:raw=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON behavioral contract.") from None
    if not isinstance(raw,dict) or set(raw)!={"before","after","contracts"}:
        raise ValueError("Provide exactly before, after and contracts.")
    pair=rg.parse(pr.dump({k:raw[k] for k in ("before","after")}))
    contracts=raw["contracts"]
    if not isinstance(contracts,list) or not 1<=len(contracts)<=6:
        raise ValueError("Provide 1–6 function contracts.")
    available=set(pair["before"]["files"])|set(pair["after"]["files"]);seen=set();total=0
    for c in contracts:
        if not isinstance(c,dict) or set(c)!={"path","function","cases"}:
            raise ValueError("Each contract needs path, function and cases.")
        path=c["path"];name=c["function"];cases=c["cases"]
        if not isinstance(path,str) or path not in available or path in seen:
            raise ValueError("Contract paths must be unique submitted files.")
        seen.add(path)
        if not isinstance(name,str):raise ValueError("Use a function identifier.")
        rp.identifier(name)
        if not isinstance(cases,list) or not 1<=len(cases)<=8:
            raise ValueError("Use 1–8 supplied cases per contract.")
        tuples=set()
        for case in cases:
            if not isinstance(case,dict) or set(case)!={"args","expected"} or not isinstance(case["args"],list) or not 1<=len(case["args"])<=3:
                raise ValueError("Each case needs 1–3 integer/Boolean args and expected.")
            for value in case["args"]+[case["expected"]]:rp.bound(value)
            key=tuple((type(v).__name__,v) for v in case["args"])
            if key in tuples:raise ValueError("Duplicate typed argument tuple.")
            tuples.add(key)
        total+=len(cases)
    if total>24:raise ValueError("Use at most 24 supplied cases total.")
    return dict(pair,contracts=contracts)

def intake(data):
    return dict(snapshot_sha256={k:pr.digest(data[k]) for k in ("before","after")},
                contract_sha256=pr.digest(data["contracts"]),
                source_changes=rg.changes(data),contracts=data["contracts"],
                cases=sum(len(c["cases"]) for c in data["contracts"]))

def outcome(f,args,runner):
    if len(args)!=len(f.args.args):return {"state":"unsupported","reason":"arity"}
    try:
        value=runner(f,args)
        # Do not let Python/JSON equality conflate True with 1.
        return {"state":"value","actual":rp.bound(value),"actual_type":type(value).__name__}
    except rp.BudgetError:return {"state":"budget","reason":"bounded_evaluation_limit"}
    except ZeroDivisionError:return {"state":"error","reason":"zero_division"}
    except KeyError:return {"state":"error","reason":"missing_local"}
    except (ArithmeticError,ValueError):return {"state":"error","reason":"undefined_computation"}

def evaluate(data,side,runner):
    files=data[side]["files"];out=[]
    for c in data["contracts"]:
        source=files.get(c["path"]);f=None;reason=None
        if source is None:reason="missing_file"
        else:
            try:
                f=rp.tree(source)
            except (SyntaxError,ValueError,RecursionError):
                reason="unsupported_source"
            if f is not None and f.name!=c["function"]:
                reason="target_name_mismatch";f=None
        rows=[]
        for case in c["cases"]:
            rows.append({"state":"unsupported","reason":reason} if reason else outcome(f,case["args"],runner))
        out.append(dict(path=c["path"],function=c["function"],source_sha256=None if source is None else rp.sha(source),outcomes=rows))
    return out

def consensus(a,b,expected):
    # A budget exhaustion is uncertainty, even if both implementations stopped.
    if a["state"]=="budget" or b["state"]=="budget":return "inconclusive"
    if pr.dump(a)!=pr.dump(b) or a["state"]=="unsupported":return "inconclusive"
    if a["state"]=="error":return "fail"
    return "pass" if a["state"]=="value" and a["actual_type"]==type(expected).__name__ and a["actual"]==expected else "fail"

def verify(data,prepared,before,after):
    if pr.dump(prepared)!=pr.dump(intake(data)):
        raise ValueError("Behavioral input contract changed.")
    primary={"before":before,"after":after}
    secondary={}
    for side in ("before","after"):
        # Check persisted primary results before comparing against a separate evaluator.
        if pr.dump(primary[side])!=pr.dump(evaluate(data,side,rp.run_ast)):
            raise ValueError("Stored behavioral observations changed.")
        secondary[side]=evaluate(data,side,rp.run_vm)
    rows=[]
    for i,c in enumerate(data["contracts"]):
        cases=[]
        for j,case in enumerate(c["cases"]):
            outcomes={}
            for side in ("before","after"):
                ast=primary[side][i]["outcomes"][j];vm=secondary[side][i]["outcomes"][j]
                outcomes[side]=dict(status=consensus(ast,vm,case["expected"]),ast=ast,vm=vm)
            b,a=(outcomes[k]["status"] for k in ("before","after"))
            if "inconclusive" in (b,a):change="inconclusive"
            else:change={("pass","pass"):"retained",("pass","fail"):"regressed",
                         ("fail","pass"):"improved",("fail","fail"):"still_failing"}[(b,a)]
            cases.append(dict(args=case["args"],expected=case["expected"],expected_type=type(case["expected"]).__name__,
                              before=outcomes["before"],after=outcomes["after"],change=change))
        rows.append(dict(path=c["path"],function=c["function"],
                         before_sha256=before[i]["source_sha256"],after_sha256=after[i]["source_sha256"],cases=cases))
    all_cases=[case for row in rows for case in row["cases"]]
    change_counts=Counter(c["change"] for c in all_cases)
    version_counts={side:{status:sum(c[side]["status"]==status for c in all_cases) for status in ("pass","fail","inconclusive")}
                    for side in ("before","after")}
    status="fails_supplied_cases" if version_counts["after"]["fail"] else "inconclusive" if version_counts["after"]["inconclusive"] else "passes_supplied_cases"
    result=dict(contracts=rows,changes={k:change_counts[k] for k in ("retained","regressed","improved","still_failing","inconclusive")},
                versions=version_counts,candidate_status=status,input_sha256=pr.digest(prepared),
                evidence_sha256=pr.digest([prepared,before,after,secondary]))
    result["repair_assessment"]=repair_gate.assess(data,result)
    return result

def observations(row):
    def describe(obs):
        if obs["state"]=="value":return pr.dump(obs["actual"])+" ("+obs["actual_type"]+")"
        return obs["state"]+" "+obs["reason"]
    ast,vm=row["ast"],row["vm"]
    return row["status"]+" · "+describe(ast)+(f" / VM: {describe(vm)}" if pr.dump(ast)!=pr.dump(vm) else " (both interpreters)")

def render(v):
    out=["Behavioral regression review · restricted local interpreters",
         "Candidate result: "+v["candidate_status"].replace("_"," ").upper(),
         "Evidence SHA-256: "+v["evidence_sha256"]]
    for side,counts in v["versions"].items():
        out.append(side.title()+": "+", ".join(f"{n} {status}" for status,n in counts.items()))
    out.append("Changes: "+", ".join(f"{n} {kind.replace('_',' ')}" for kind,n in v["changes"].items()))
    gate=v["repair_assessment"]; static=gate["static"]
    out.append("\nRepair assessment: "+gate["decision"].replace("_"," ").upper())
    out.append(f"Static review: {static['state']} · {static['risks']} potential risk signals.")
    for risk in static["examples"]:out.append(f"  {risk['path']} · {risk['kind'].replace('_',' ')}")
    if static["risks"]>len(static["examples"]):out.append("  Additional risk signals omitted; use regression-review for details.")
    if gate["uncovered_changed_files"]:out.append("Changed files without supplied behavioral contracts: "+", ".join(gate["uncovered_changed_files"]))
    if gate["external_changed"]:out.append("External declarations changed; environment review required.")
    out.append("An improvement on supplied cases is not a verified full-project fix or deployment approval.")
    for c in v["contracts"]:
        out.append("\n"+c["path"]+" :: "+c["function"])
        for case in c["cases"]:
            out.append(f"  {pr.dump(case['args'])} → expected {pr.dump(case['expected'])} ({case['expected_type']}) · {case['change'].upper().replace('_',' ')}")
            out.append("    Before: "+observations(case["before"]))
            out.append("    After: "+observations(case["after"]))
    out.append("\nThese are real restricted evaluations against user-supplied expected values. Passing cases do not prove general correctness. Unsupported source, missing targets, arity mismatch, budget exhaustion or evaluator disagreement are inconclusive. Both implementations share a restricted parser and numeric limits. No Python source, imports or external tools ran; no patch or deployment was performed.")
    answer="\n".join(out)
    if len(answer)>14500:raise ValueError("Behavior report exceeds output budget.")
    return answer

def step(name,body,inputs):
    if name=="behavior_report" and body.strip().lower() in ("help","template"):return HELP
    data=parse(body)
    if name=="behavior_intake":return rg.bounded(intake(data))
    prepared=json.loads(inputs["behavior_intake"])
    if pr.dump(prepared)!=pr.dump(intake(data)):raise ValueError("Behavioral intake mismatch.")
    if name=="behavior_before":return rg.bounded(evaluate(data,"before",rp.run_ast))
    if name=="behavior_after":return rg.bounded(evaluate(data,"after",rp.run_ast))
    before=json.loads(inputs["behavior_before"]);after=json.loads(inputs["behavior_after"])
    if name=="behavior_verify":return rg.bounded(verify(data,prepared,before,after))
    if name=="behavior_report":
        result=json.loads(inputs["behavior_verify"])
        if result["input_sha256"]!=pr.digest(prepared):raise ValueError("Behavioral report input mismatch.")
        # Recompute the verified report: no unauthenticated artifact can turn a failure into a pass.
        if pr.dump(result)!=pr.dump(verify(data,prepared,before,after)):raise ValueError("Behavioral report evidence changed.")
        return render(result)
    raise ValueError("Invalid behavioral review step.")
