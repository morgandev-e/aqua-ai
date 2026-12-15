"""Bounded Python static analysis. Never import or execute submitted source."""
import ast
import hashlib
import io
import json
import tokenize
import warnings
import flow_check

RULES={
    "mutable_default":("risk","Mutable literal default is shared between calls; review whether shared state is intended."),
    "bare_except":("risk","Bare except catches even control-flow exceptions; narrow the handler where appropriate."),
    "swallowed_exception":("risk","Exception handler contains only pass; failures may be hidden."),
    "unreachable":("defect","Statement follows an unconditional exit in the same suite; it cannot be reached from that suite."),
    "finally_return":("risk","Return inside finally can discard a pending exception or override a return."),
    "literal_zero_divisor":("defect","Literal zero divisor raises an error if this expression executes."),
    "duplicate_dict_key":("defect","Duplicate literal dictionary key overrides an earlier entry."),
    "assert_check":("risk","Assert statements can be omitted under optimization; do not rely on them for required validation."),
    "dynamic_execution":("risk","Dynamic execution-like call requires a trust-boundary review; this is a syntactic finding, not proof of exploitability."),
    "literal_identity":("risk","Identity comparison with a numeric or string literal is not a value comparison."),
    "raise_notimplemented":("risk","NotImplemented is a sentinel, not an exception. Raising the builtin sentinel produces TypeError; consider NotImplementedError."),
    "local_before_assignment":("risk","A function-local name is read before any assignment on the analyzed syntactic paths. Check the source location; this can raise UnboundLocalError."),
    "local_maybe_unassigned":("risk","A function-local name is assigned on only some analyzed paths before this read. Check whether the unassigned path is feasible."),
    "literal_index_bounds":("defect","The constant integer index is outside this literal sequence's bounds if the expression executes."),
    "literal_noncallable":("defect","This literal value cannot be called as a function if the expression executes."),
    "syntax":("defect","Source did not parse or compile; no further static checks were performed."),
}
HELP="Python static review · local only\nUse code-review: followed by Python source, or attach a .py file and type code-review.\nReports bounded syntax, control-flow and risk patterns with original line locations. No code, imports or subprocesses are executed. Findings are not a comprehensive security audit."

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def dump(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True)

def bounded_tree(code):
    if not isinstance(code,str) or not 1<=len(code)<=6500 or len(code.splitlines())>250 or "\0" in code:
        raise ValueError("Use 1–6,500 characters in at most 250 lines.")
    # A pre-parser token budget prevents simple pathological nesting/long expression chains.
    depth=0; tokens=0
    try:
        for t in tokenize.generate_tokens(io.StringIO(code).readline):
            tokens+=1
            if tokens>1500 or len(t.string)>4000:
                raise ValueError("Token budget exceeded.")
            if t.type==tokenize.OP:
                if t.string in ("(","[","{"):depth+=1
                elif t.string in (")","]","}"):depth-=1
                if depth>28:
                    raise ValueError("Nesting budget exceeded.")
    except tokenize.TokenError:
        # ast.parse provides the actual source location of malformed tokens.
        pass
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree=ast.parse(code)
        # Compilation checks context/scoping legality, but never runs the code object.
        if sum(1 for _ in ast.walk(tree))>1200:
            raise ValueError("AST budget exceeded.")
        compile(tree,"<submitted source>","exec",dont_inherit=True,optimize=0)
    return tree

def inspect(code):
    result={"source_sha256":sha(code),"findings":[],"truncated":False}
    f=result["findings"]
    def add(rule,node):
        loc=(rule,getattr(node,"lineno",1),getattr(node,"col_offset",0)+1)
        item={"rule":loc[0],"line":max(1,loc[1]),"column":max(1,loc[2]),"severity":RULES[rule][0]}
        if item not in f:
            if len(f)>=100:result["truncated"]=True
            else:f.append(item)
    try:
        tree=bounded_tree(code)
    except SyntaxError as exc:
        result["findings"]=[{"rule":"syntax","line":exc.lineno or 1,"column":max(1,exc.offset or 1),"severity":"defect"}]
        result["syntax_ok"]=False
        return result
    result["syntax_ok"]=True
    for n in ast.walk(tree):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
            flow_check.analyze(n,add)
        if isinstance(n,ast.Subscript):
            seq=n.value
            size=None
            if isinstance(seq,(ast.List,ast.Tuple)) and not any(isinstance(x,ast.Starred) for x in seq.elts):
                size=len(seq.elts)
            elif isinstance(seq,ast.Constant) and type(seq.value) in (str,bytes):
                size=len(seq.value)
            i=n.slice
            idx=i.value if isinstance(i,ast.Constant) and type(i.value) is int else None
            if isinstance(i,ast.UnaryOp) and isinstance(i.op,(ast.USub,ast.UAdd)) and isinstance(i.operand,ast.Constant) and type(i.operand.value) is int:
                idx=(-1 if isinstance(i.op,ast.USub) else 1)*i.operand.value
            if size is not None and idx is not None and not -size<=idx<size:
                add("literal_index_bounds",i)
        if isinstance(n,ast.Call):
            value=n.func
            if isinstance(value,(ast.List,ast.Tuple,ast.Dict,ast.Set)) or isinstance(value,ast.Constant) and type(value.value) in (int,float,complex,bool,str,bytes,type(None),type(Ellipsis)):
                add("literal_noncallable",value)
        if isinstance(n,ast.Raise) and isinstance(n.exc,ast.Name) and n.exc.id=="NotImplemented":
            # The name could be shadowed, so only report when no binding is apparent.
            if not any((isinstance(x,ast.Name) and isinstance(x.ctx,(ast.Store,ast.Del)) and x.id=="NotImplemented") or (isinstance(x,ast.arg) and x.arg=="NotImplemented") or (isinstance(x,ast.alias) and (x.asname or x.name.split(".")[0])=="NotImplemented") or (isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.ExceptHandler)) and x.name=="NotImplemented") for x in ast.walk(tree)):
                add("raise_notimplemented",n)
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):
            for default in [*n.args.defaults,*n.args.kw_defaults]:
                if isinstance(default,(ast.List,ast.Dict,ast.Set,ast.ListComp,ast.DictComp,ast.SetComp)):
                    add("mutable_default",default)
        if isinstance(n,ast.ExceptHandler):
            if n.type is None:add("bare_except",n)
            if n.body and all(isinstance(x,ast.Pass) for x in n.body):add("swallowed_exception",n)
        if isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Div,ast.FloorDiv,ast.Mod)):
            if isinstance(n.right,ast.Constant) and type(n.right.value) in (int,float,complex) and n.right.value==0:
                add("literal_zero_divisor",n.right)
        if isinstance(n,ast.Dict):
            seen=set()
            for key in n.keys:
                if isinstance(key,ast.Constant) and type(key.value) in (int,str,bool,float,bytes,type(None)):
                    if key.value in seen:add("duplicate_dict_key",key)
                    seen.add(key.value)
        if isinstance(n,ast.Assert):add("assert_check",n)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ("eval","exec","compile"):
            add("dynamic_execution",n)
        if isinstance(n,ast.Compare):
            values=[n.left,*n.comparators]
            for i,op in enumerate(n.ops):
                if isinstance(op,(ast.Is,ast.IsNot)) and any(isinstance(v,ast.Constant) and type(v.value) in (int,str,float,bytes,complex) for v in values[i:i+2]):
                    add("literal_identity",n)
        if isinstance(n,ast.Try) or (hasattr(ast,"TryStar") and isinstance(n,ast.TryStar)):
            # Skip nested function/class scopes; returns there do not exit this finally.
            def returns(nodes):
                for item in nodes:
                    if isinstance(item,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.Lambda)):continue
                    if isinstance(item,ast.Return):add("finally_return",item)
                    returns(ast.iter_child_nodes(item))
            returns(n.finalbody)
        # All actual statement-suite lists, not expression lists.
        for _,v in ast.iter_fields(n):
            if isinstance(v,list) and v and all(isinstance(x,ast.stmt) for x in v):
                exited=False
                for stmt in v:
                    if exited:add("unreachable",stmt)
                    if isinstance(stmt,(ast.Return,ast.Raise,ast.Break,ast.Continue)):exited=True
    f.sort(key=lambda x:(x["line"],x["column"],x["rule"]))
    return result

def verify(code, report):
    # Fresh parse and compare findings; separately enforce source hash, line bounds and registry.
    if report!=inspect(code):
        raise ValueError("Changed review findings")
    if report["source_sha256"]!=sha(code) or any(x["rule"] not in RULES or not 1<=x["line"]<=max(1,len(code.splitlines())) for x in report["findings"]):
        raise ValueError("Finding source mismatch")
    return sha(dump(report))

def render(report):
    out=["Python static review · source SHA-256 "+report["source_sha256"],
        "Syntax compilation checked; submitted source was never run.",
        f"{len(report['findings'])} recorded findings"+(" (capped at 100)" if report["truncated"] else "")+"."]
    if not report["findings"]:out.append("No supported patterns detected. This does not establish correctness or security.")
    for f in report["findings"]:
        out.append(f"{f['severity'].upper()} · {f['rule']} · L{f['line']} column {f['column']} — {RULES[f['rule']][1]}")
    out.append("Locations are based on Python parser positions; columns are AST UTF-8 byte offsets except syntax diagnostics. Local-binding analysis covers simple function suites only; loops, imports, try, nested definitions and complex scopes abstain. Path feasibility is not proven. Risk findings need human review. No code was changed, no tests were executed, and this is not a complete security audit.")
    return "\n".join(out)

def step(name,body,inputs):
    if name=="code_review_report" and body.lower().strip() in ("help","template"):return HELP
    if name=="code_scan":return dump(inspect(body))
    if name=="code_review_verify":return verify(body,json.loads(inputs["code_scan"]))
    if name=="code_review_report":
        data=json.loads(inputs["code_scan"])
        if sha(dump(data))!=inputs["code_review_verify"]:raise ValueError("Unverified findings")
        return render(data)
    raise ValueError("Invalid review step")
