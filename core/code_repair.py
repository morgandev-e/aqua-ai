"""Bounded, test-driven single-token repair of pure integer functions.
Submitted code is parsed; neither it nor candidate patches are executed by Python.
"""
import ast
import difflib
import io
import itertools
import json
import operator
import re
import tokenize
from code_review import bounded_tree, dump, sha

HELP=r"""Test-driven integer function repair · local only
Use code-repair: followed by JSON:
{"code":"def add(a,b):\n    return a - b", "tests":[{"args":[2,3],"expected":5},{"args":[4,-2],"expected":2},{"args":[-1,3],"expected":2}], "held_out":[{"args":[8,9],"expected":17},{"args":[0,-7],"expected":-7}]}
One pure function, 1–3 positional integer/boolean arguments; integer arithmetic, comparisons, assignment, if/else and bounded for range loops. No imports, attributes, arbitrary calls, recursion, while, floating point or arbitrary code execution.
Supply at least 2 training examples and 1 distinct held-out example. Search edits one supported operator or integer literal by one. If no unique candidate passes training, or held-out tests disagree, no patch is accepted. Optional properties: ["commutative"] for two arguments, or ["odd","even","nondecreasing"] for one integer argument. These are explicit user requirements tested on a small fixed integer grid, not inferred or proved. Ambiguous candidates receive unlabeled discriminating examples. No file is edited.
"""
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod}
CMP={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}
BIN_TEXT={ast.Add:"+",ast.Sub:"-",ast.Mult:"*",ast.FloorDiv:"//",ast.Mod:"%"}
CMP_TEXT={ast.Eq:"==",ast.NotEq:"!=",ast.Lt:"<",ast.LtE:"<=",ast.Gt:">",ast.GtE:">="}
LIMIT=10**12
class BudgetError(ValueError):pass

def bound(x):
    if type(x) not in (int,bool) or abs(x)>LIMIT:raise BudgetError("Integer budget")
    return x

def identifier(name):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,30}",name) or name=="range":
        raise ValueError("Unsupported identifier")

def tree(code):
    if not isinstance(code,str) or not code.isascii() or len(code)>2400:raise ValueError("Use ASCII Python code, up to 2,400 characters")
    root=bounded_tree(code)
    if len(root.body)!=1 or type(root.body[0]) is not ast.FunctionDef or sum(1 for _ in ast.walk(root))>140:
        raise ValueError("One bounded pure function required")
    f=root.body[0];a=f.args
    identifier(f.name)
    if f.decorator_list or f.returns or getattr(f,"type_params",None) or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg or a.defaults or not 1<=len(a.args)<=3:
        raise ValueError("Use 1–3 plain positional arguments")
    for arg in a.args:
        identifier(arg.arg)
        if arg.annotation:raise ValueError("Annotations are outside repair scope")
    def expr(n):
        if type(n) is ast.Constant:
            bound(n.value)
        elif type(n) is ast.Name:identifier(n.id)
        elif type(n) is ast.BinOp and type(n.op) in OPS:expr(n.left);expr(n.right)
        elif type(n) is ast.UnaryOp and type(n.op) in (ast.UAdd,ast.USub,ast.Not):expr(n.operand)
        elif type(n) is ast.Compare and len(n.ops)==1 and type(n.ops[0]) in CMP:expr(n.left);expr(n.comparators[0])
        elif type(n) is ast.BoolOp and type(n.op) in (ast.And,ast.Or) and 2<=len(n.values)<=4:
            for v in n.values:expr(v)
        else:raise ValueError("Unsupported expression: "+type(n).__name__)
    def suite(nodes):
        for n in nodes:
            if type(n) is ast.Return and n.value is not None:expr(n.value)
            elif type(n) is ast.Assign and len(n.targets)==1 and type(n.targets[0]) is ast.Name:
                identifier(n.targets[0].id);expr(n.value)
            elif type(n) is ast.AugAssign and type(n.target) is ast.Name and type(n.op) in OPS:
                identifier(n.target.id);expr(n.value)
            elif type(n) is ast.If:expr(n.test);suite(n.body);suite(n.orelse)
            elif type(n) is ast.For and type(n.target) is ast.Name and type(n.iter) is ast.Call and type(n.iter.func) is ast.Name and n.iter.func.id=="range" and 1<=len(n.iter.args)<=3 and not n.iter.keywords and not n.orelse:
                identifier(n.target.id)
                for x in n.iter.args:expr(x)
                suite(n.body)
            else:raise ValueError("Unsupported statement: "+type(n).__name__)
    suite(f.body)
    return f

def parse(body):
    if not isinstance(body,str) or len(body)>7500:raise ValueError("Repair request limit")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError("Duplicate JSON key")
            result[k]=v
        return result
    d=json.loads(body,object_pairs_hook=unique)
    if not isinstance(d,dict) or not {"code","tests","held_out"}<=set(d)<={"code","tests","held_out","properties"}:raise ValueError("Use code, tests, held_out and optional properties")
    f=tree(d["code"]);seen=set()
    for key,minimum in (("tests",2),("held_out",1)):
        cases=d[key]
        if not isinstance(cases,list) or not minimum<=len(cases)<=12:raise ValueError("Use 2–12 training and 1–12 held-out cases")
        for c in cases:
            if not isinstance(c,dict) or set(c)!={"args","expected"} or not isinstance(c["args"],list) or len(c["args"])!=len(f.args.args):
                raise ValueError("Test argument mismatch")
            for x in [*c["args"],c["expected"]]:bound(x)
            # Even bool/int inputs that compare equal are not reused between partitions.
            keyargs=tuple(c["args"])
            if keyargs in seen:raise ValueError("All test input tuples must be distinct")
            seen.add(keyargs)
    properties=d.get("properties",[])
    allowed={"commutative"} if len(f.args.args)==2 else {"odd","even","nondecreasing"} if len(f.args.args)==1 else set()
    if not isinstance(properties,list) or len(properties)>3 or any(not isinstance(x,str) or x not in allowed for x in properties) or len(set(properties))!=len(properties):
        raise ValueError("Unsupported or duplicate property for function arity")
    return d

def run_ast(f,args):
    env=dict(zip((a.arg for a in f.args.args),args))
    budget=600
    def tick():
        nonlocal budget
        budget-=1
        if budget<0:raise BudgetError("Execution budget")
    def ex(n):
        tick()
        if type(n) is ast.Constant:return n.value
        if type(n) is ast.Name:return env[n.id]
        if type(n) is ast.BinOp:return bound(OPS[type(n.op)](ex(n.left),ex(n.right)))
        if type(n) is ast.Compare:return CMP[type(n.ops[0])](ex(n.left),ex(n.comparators[0]))
        if type(n) is ast.UnaryOp:
            v=ex(n.operand)
            return not v if type(n.op) is ast.Not else bound(-v if type(n.op) is ast.USub else +v)
        if type(n) is ast.BoolOp:
            v=ex(n.values[0])
            for x in n.values[1:]:
                if (type(n.op) is ast.And and not v) or (type(n.op) is ast.Or and v):return v
                v=ex(x)
            return v
        raise ValueError("Expression outside evaluator")
    def suite(nodes):
        for n in nodes:
            tick()
            if type(n) is ast.Return:return (True,ex(n.value))
            if type(n) is ast.Assign:env[n.targets[0].id]=ex(n.value)
            elif type(n) is ast.AugAssign:env[n.target.id]=bound(OPS[type(n.op)](env[n.target.id],ex(n.value)))
            elif type(n) is ast.If:
                hit,val=suite(n.body if ex(n.test) else n.orelse)
                if hit:return hit,val
            elif type(n) is ast.For:
                rng=range(*(ex(a) for a in n.iter.args))
                if len(rng)>64:raise BudgetError("Loop limit")
                for value in rng:
                    tick();env[n.target.id]=bound(value)
                    hit,val=suite(n.body)
                    if hit:return hit,val
        return False,None
    found,val=suite(f.body)
    if not found:raise ValueError("Missing return")
    return bound(val)

def compile_vm(f):
    """Separate, non-Python instruction tape; no eval, exec, code-object calls."""
    tape=[]
    def emit(op,arg=None):
        tape.append([op,arg]);return len(tape)-1
    def fix(i):tape[i][1]=len(tape)
    def exp(n):
        if type(n) is ast.Constant:emit("const",n.value)
        elif type(n) is ast.Name:emit("load",n.id)
        elif type(n) is ast.BinOp:exp(n.left);exp(n.right);emit("bin",BIN_TEXT[type(n.op)])
        elif type(n) is ast.Compare:exp(n.left);exp(n.comparators[0]);emit("cmp",CMP_TEXT[type(n.ops[0])])
        elif type(n) is ast.UnaryOp:exp(n.operand);emit("unary","not" if type(n.op) is ast.Not else "-" if type(n.op) is ast.USub else "+")
        elif type(n) is ast.BoolOp:
            ends=[]
            for v in n.values[:-1]:
                exp(v);ends.append(emit("keep_false" if type(n.op) is ast.And else "keep_true"))
            exp(n.values[-1])
            for i in ends:fix(i)
    def suite(nodes):
        for n in nodes:
            emit("tick")
            if type(n) is ast.Return:exp(n.value);emit("return")
            elif type(n) is ast.Assign:exp(n.value);emit("store",n.targets[0].id)
            elif type(n) is ast.AugAssign:emit("load",n.target.id);exp(n.value);emit("bin",BIN_TEXT[type(n.op)]);emit("store",n.target.id)
            elif type(n) is ast.If:
                exp(n.test);i=emit("if_false");suite(n.body);j=emit("jump");fix(i);suite(n.orelse);fix(j)
            elif type(n) is ast.For:
                for arg in n.iter.args:exp(arg)
                emit("range",len(n.iter.args));i=emit("next",[n.target.id,None]);suite(n.body);emit("jump",i);tape[i][1][1]=len(tape)
    suite(f.body)
    return tape

def run_vm(f,args):
    tape=compile_vm(f);env=dict(zip((a.arg for a in f.args.args),args))
    stack=[];loops=[];pc=0;budget=2500
    while pc<len(tape):
        budget-=1
        if budget<0:raise BudgetError("VM budget")
        op,arg=tape[pc];pc+=1
        if op=="tick":continue
        if op=="const":stack.append(arg)
        elif op=="load":stack.append(env[arg])
        elif op=="store":env[arg]=stack.pop()
        elif op=="return":return bound(stack.pop())
        elif op in ("bin","cmp"):
            b=stack.pop();a=stack.pop()
            if op=="bin":
                if arg=="+":v=a+b
                elif arg=="-":v=a-b
                elif arg=="*":v=a*b
                elif arg=="//":v=a//b
                else:v=a%b
            else:
                if arg=="==":v=a==b
                elif arg=="!=":v=a!=b
                elif arg=="<":v=a<b
                elif arg=="<=":v=a<=b
                elif arg==">":v=a>b
                else:v=a>=b
            stack.append(bound(v))
        elif op=="unary":
            a=stack.pop();stack.append(bound(not a if arg=="not" else -a if arg=="-" else +a))
        elif op=="jump":pc=arg
        elif op=="if_false":
            if not stack.pop():pc=arg
        elif op in ("keep_false","keep_true"):
            if bool(stack[-1])==(op=="keep_true"):pc=arg
            else:stack.pop()
        elif op=="range":
            vals=stack[-arg:];del stack[-arg:]
            r=range(*vals)
            if len(r)>64:raise BudgetError("Loop limit")
            loops.append(iter(r))
        elif op=="next":
            try:env[arg[0]]=bound(next(loops[-1]))
            except StopIteration:loops.pop();pc=arg[1]
        else:raise ValueError("Unknown internal opcode")
    raise ValueError("Missing return")

def check(code,cases,runner=run_ast):
    f=tree(code);results=[]
    for c in cases:
        try:
            actual=runner(f,c["args"])
            results.append({"pass":type(actual) is type(c["expected"]) and actual==c["expected"],"actual":actual})
        except (ArithmeticError,ValueError,KeyError,OverflowError):
            results.append({"pass":False,"error":"Undefined or out-of-budget computation"})
    return results

def all_pass(rows):return all(r["pass"] for r in rows)

def mutations(code):
    f=tree(code)
    lines=code.splitlines(keepends=True)
    offsets=[0]
    for line in lines:offsets.append(offsets[-1]+len(line))
    def pos(p):return offsets[p[0]-1]+p[1]
    tokens=[t for t in tokenize.generate_tokens(io.StringIO(code).readline) if t.type in (tokenize.OP,tokenize.NUMBER)]
    possibilities={}
    for n in ast.walk(f):
        options=[];left=right=None;old=None
        if type(n) is ast.BinOp:left,right=n.left,n.right;old=BIN_TEXT[type(n.op)];options=list(BIN_TEXT.values())
        elif type(n) is ast.Compare:left,right=n.left,n.comparators[0];old=CMP_TEXT[type(n.ops[0])];options=list(CMP_TEXT.values())
        elif type(n) is ast.AugAssign:left,right=n.target,n.value;old=BIN_TEXT[type(n.op)]+"=";options=[s+"=" for s in BIN_TEXT.values()]
        if left is not None:
            found=[t for t in tokens if t.string==old and (left.end_lineno,left.end_col_offset)<=t.start and t.end<=(right.lineno,right.col_offset)]
        elif type(n) is ast.Constant and type(n.value) is int:
            found=[t for t in tokens if t.start==(n.lineno,n.col_offset) and t.end==(n.end_lineno,n.end_col_offset) and re.fullmatch(r"\d+",t.string)]
            options=[str(n.value+1)]+([str(n.value-1)] if n.value>0 else [])
        else:continue
        if len(found)!=1:continue
        tok=found[0];a,b=pos(tok.start),pos(tok.end)
        for new in options:
            if new==tok.string:continue
            patched=code[:a]+new+code[b:]
            possibilities[patched]={"code":patched,"line":tok.start[0],"column":tok.start[1]+1,"from":tok.string,"to":new,"offset":a}
    if len(possibilities)>96:raise ValueError("Too many repair alternatives; narrow the function")
    return list(possibilities.values())

def passing_mutations(source,cases):
    candidates=mutations(source);winners=[]
    for patch in candidates:
        try:
            if all_pass(check(patch["code"],cases)):winners.append(patch)
        except (ValueError,SyntaxError):
            continue
    return candidates,winners

def search(intake,baseline):
    if all_pass(baseline):return {"status":"baseline_pass","tried":0}
    candidates,winners=passing_mutations(intake["code"],intake["tests"])
    if len(winners)!=1:return {"status":"ambiguous" if winners else "no_candidate","tried":len(candidates),"passing_candidates":len(winners)}
    return {"status":"candidate","tried":len(candidates),"patch":winners[0]}

def probes(code, contract):
    # Generate unlabeled boundary probes, never invent expected outputs.
    seen={tuple(c["args"]) for c in contract["tests"]+contract["held_out"]}
    found=[]
    for row in contract["tests"]:
        for i,value in enumerate(row["args"]):
            for n in (value-1,value+1,0,-1,1):
                if abs(n)>LIMIT:continue
                args=list(row["args"]);args[i]=n;key=tuple(args)
                if key not in seen:
                    seen.add(key);found.append(args)
                    if len(found)>=8:break
            if len(found)>=8:break
        if len(found)>=8:break
    output=[]
    f=tree(code)
    def observed(runner,args):
        try:return {"actual":runner(f,args)}
        except (ArithmeticError,ValueError,KeyError,OverflowError):return {"error":"Undefined or out-of-budget computation"}
    for args in found:
        a=observed(run_ast,args);b=observed(run_vm,args)
        agreement=a==b and ("actual" not in a or type(a["actual"]) is type(b["actual"]))
        output.append({"args":args,"agreement":agreement,"observed":a})
    return output

def consensus_observation(f,args):
    """Typed value or explicit uncertainty. No invented expected result."""
    def run(runner):
        try:
            v=runner(f,args)
            return {"state":"value","type":type(v).__name__,"value":v}
        except BudgetError:return {"state":"budget"}
        except (ArithmeticError,ValueError,KeyError):return {"state":"error"}
    a,b=run(run_ast),run(run_vm)
    return a if dump(a)==dump(b) else {"state":"disagreement"}

def property_review(code,properties):
    f=tree(code);data=[]
    points=(-3,-2,-1,0,1,2,3)
    cache={}
    def get(args):
        t=tuple(args)
        if t not in cache:cache[t]=consensus_observation(f,t)
        return cache[t]
    for prop in properties:
        if prop=="commutative":
            pairs=[((x,y),(y,x)) for x,y in itertools.combinations(points,2)]
        elif prop=="nondecreasing":
            pairs=[((x,),(y,)) for x,y in zip(points,points[1:])]
        else:pairs=[((x,),(-x,)) for x in (0,1,2,3)]
        counts={"pass":0,"fail":0,"inconclusive":0};examples=[]
        for a,b in pairs:
            l,r=get(a),get(b)
            if l["state"]!="value" or r["state"]!="value":
                status="fail" if "error" in (l["state"],r["state"]) and not any(v["state"] in ("budget","disagreement") for v in (l,r)) else "inconclusive"
            elif prop in ("odd","nondecreasing") and (l["type"]!="int" or r["type"]!="int"):
                status="fail"
            else:
                ok=(dump(l)==dump(r) if prop in ("commutative","even") else
                    l["value"]==-r["value"] if prop=="odd" else l["value"]<=r["value"])
                status="pass" if ok else "fail"
            counts[status]+=1
            if status!="pass" and len(examples)<2:
                examples.append(dict(left=list(a),right=list(b),left_observation=l,right_observation=r,status=status))
        data.append(dict(property=prop,counts=counts,examples=examples))
    return data

def discriminating_examples(d):
    # No expected values are invented, and held-out inputs are excluded.
    _,winners=passing_mutations(d["code"],d["tests"])
    fs=[tree(p["code"]) for p in winners]
    arity=len(fs[0].args.args)
    seen={tuple(c["args"]) for c in d["tests"]+d["held_out"]}
    grid=list(itertools.product((-2,-1,0,1,2),repeat=arity))
    # Prioritize mixed signs and nonzero values in higher arities while keeping bounded work.
    grid.sort(key=lambda a:(sum(abs(v) for v in a),a))
    # Probe around visible inputs and source literals, not held-out labels.
    edges=[]
    literals=sorted({n.value for n in ast.walk(tree(d["code"]))
                     if type(n) is ast.Constant and type(n.value) is int})[:8]
    for row in d["tests"][:4]:
        for i,v in enumerate(row["args"]):
            for x in (v-1,v+1,*[y for n in literals for y in (n-1,n,n+1)]):
                if abs(x)>LIMIT:continue
                args=list(row["args"]);args[i]=x;edges.append(tuple(args))
    pool=list(dict.fromkeys(edges[:16]+grid+edges[16:]))
    ranked=[]
    for args in [a for a in pool if a not in seen][:32]:
        groups={}
        for f in fs:
            obs=consensus_observation(f,args)
            if obs["state"] not in ("value","error"):continue
            key=dump(obs)
            groups[key]=groups.get(key,0)+1
        if len(groups)>1:
            predictions=[dict(observation=json.loads(k),candidate_count=n) for k,n in sorted(groups.items())]
            ranked.append(dict(args=list(args),groups=len(groups),predictions=predictions[:6],
                               omitted_groups=max(0,len(groups)-6),unresolved=len(fs)-sum(groups.values())))
    ranked.sort(key=lambda x:(-x["groups"],x["unresolved"],x["args"]))
    return ranked[:3]

def verify(body,intake,baseline,candidate):
    d=parse(body)
    if dump(intake)!=dump({"code":d["code"],"tests":d["tests"]}) or dump(baseline)!=dump(check(d["code"],d["tests"])):
        raise ValueError("Changed repair input or baseline")
    if dump(candidate)!=dump(search(intake,baseline)):
        raise ValueError("Changed repair candidate")
    result={"status":candidate["status"],"baseline_training":baseline,"tried":candidate["tried"]}
    if candidate["status"]=="baseline_pass":
        visible=check(d["code"],d["tests"],run_vm)
        held=check(d["code"],d["held_out"],run_vm)
        other=check(d["code"],d["held_out"])
        result.update(status="unchanged_verified" if dump(visible)==dump(baseline) and dump(held)==dump(other) and all_pass(held) else "unchanged_unverified",held_out=held)
    elif candidate["status"]=="candidate":
        code=candidate["patch"]["code"]
        train_a=check(code,d["tests"]);train_b=check(code,d["tests"],run_vm)
        held_a=check(code,d["held_out"]);held_b=check(code,d["held_out"],run_vm)
        result.update(status="accepted" if dump(train_a)==dump(train_b) and dump(held_a)==dump(held_b) and all_pass(train_a+held_a) else "held_out_rejected",
            training=train_b,held_out=held_b)
        if result["status"]=="accepted":
            result["probes"]=probes(code,d)
            if all(p["agreement"] for p in result["probes"]):
                result["patch"]=candidate["patch"]
            else:
                result["status"]="probe_disagreement"
    else:
        result["passing_candidates"]=candidate["passing_candidates"]
        if candidate["status"]=="ambiguous":
            result["discriminating_examples"]=discriminating_examples(d)
    if result["status"] in ("accepted","unchanged_verified") and d.get("properties"):
        code=result["patch"]["code"] if result["status"]=="accepted" else d["code"]
        result["properties"]=property_review(code,d["properties"])
        if any(x["counts"]["fail"] for x in result["properties"]):
            result["status"]="property_rejected";result.pop("patch",None)
        elif any(x["counts"]["inconclusive"] for x in result["properties"]):
            result["status"]="property_inconclusive";result.pop("patch",None)
    result["source_sha256"]=sha(d["code"]);return result

def report(body,result):
    d=parse(body)
    counts=lambda cases: f"{sum(r['pass'] for r in cases)}/{len(cases)}"
    status=result["status"]
    out=["Bounded Python repair · "+status.replace("_"," ").upper(),
        "Source SHA-256: "+result["source_sha256"],"Baseline training: "+counts(result["baseline_training"]),
        f"One-token alternatives evaluated: {result['tried']}"]
    if "training" in result:out.append("Candidate training: "+counts(result["training"]))
    if "held_out" in result:out.append("Separate held-out examples: "+counts(result["held_out"]))
    if "probes" in result:
        out.append("Generated unlabeled boundary probes (observations only, not correctness tests):")
        for x in result["probes"]:
            out.append(f"  {x['args']} → {x['observed'].get('actual',x['observed'].get('error'))} · "+("evaluators agree" if x["agreement"] else "DISAGREE"))
    if "properties" in result:
        out.append("Explicit property checks on a bounded integer grid:")
        for row in result["properties"]:
            out.append(f"  {row['property']}: {row['counts']}")
            for x in row["examples"]:out.append(f"    {x['left']} vs {x['right']}: {x['status']} · {x['left_observation']} vs {x['right_observation']}")
    if "discriminating_examples" in result:
        out.append("Unlabeled candidate-discriminating examples (supply the correct result; no candidate selected):")
        for x in result["discriminating_examples"]:
            out.append(f"  {x['args']} → {x['predictions']} · omitted groups {x['omitted_groups']}; unresolved {x['unresolved']}")
        if not result["discriminating_examples"]:out.append("  No distinguishing outcome found within this small grid.")
    if status=="accepted":
        p=result["patch"]
        out.extend([f"Verified single-token change · L{p['line']} column {p['column']} · {p['from']} → {p['to']}",
            "\nUnified diff:", "\n".join(difflib.unified_diff(d["code"].splitlines(),p["code"].splitlines(),fromfile="original.py",tofile="candidate.py",lineterm="")),
            "\nCandidate source:",p["code"]])
    elif status=="unchanged_verified":
        out.append("No repair needed for the supplied examples; original remains unchanged.")
    else:
        out.append("No patch accepted. "+("Multiple candidates fit training; supply more discriminating examples." if status=="ambiguous" else "Review the examples or widen the supported repair approach manually."))
    out.append("\nSubmitted source was not executed or modified. Two restricted evaluators must agree for acceptance; supplied examples do not prove general correctness. No model call.")
    return "\n".join(out)

def step(name,body,inputs):
    if name=="repair_report" and body.lower().strip() in ("help","template"):return HELP
    if name=="repair_intake":
        d=parse(body);return dump({"code":d["code"],"tests":d["tests"]})
    if name=="repair_baseline":
        d=json.loads(inputs["repair_intake"]);return dump(check(d["code"],d["tests"]))
    if name=="repair_search":return dump(search(json.loads(inputs["repair_intake"]),json.loads(inputs["repair_baseline"])))
    if name=="repair_verify":
        return dump(verify(body,json.loads(inputs["repair_intake"]),json.loads(inputs["repair_baseline"]),json.loads(inputs["repair_search"])))
    if name=="repair_report":
        d=parse(body)
        intake={"code":d["code"],"tests":d["tests"]}
        baseline=check(d["code"],d["tests"])
        candidate=search(intake,baseline)
        result=json.loads(inputs["repair_verify"])
        if dump(result)!=dump(verify(body,intake,baseline,candidate)):
            raise ValueError("Repair report evidence changed")
        return report(body,result)
    raise ValueError("Unknown repair step")
