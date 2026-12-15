"""Compare two submitted Python project snapshots. No source execution or file access."""
import ast
import difflib
import json
from collections import Counter, defaultdict

import call_compat
import call_sites
import code_review
import project_review as pr

HELP=r"""Python regression review · local only
Use regression-review: followed by JSON or attach a JSON file and type regression-review.
Example: {"before":{"files":{"main.py":"from util import add","util.py":"def add(a,b): return a+b"}},"after":{"files":{"main.py":"from util import add","util.py":"def add(a,b): return a-b"}}}
Each snapshot is a complete regular-package project manifest with files and optional external declarations, no changed field. Use 1–12 Python files per snapshot and up to 7,500 characters combined. Aqua compares source changes, static finding locations, declarations, import relationships, potential cycles and affected importers, then suggests focused tests.
This is static regression triage, not execution or proof of behavioral equivalence."""

def bounded(value):
    s=pr.dump(value)
    if len(s)>14500:raise ValueError("Regression evidence exceeds output budget; use a smaller project pair.")
    return s

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:
        raise ValueError("Regression manifest must be 1–7,500 characters.")
    try:raw=json.loads(body,object_pairs_hook=pr.unique_object)
    except (json.JSONDecodeError,RecursionError):raise ValueError("Provide a JSON snapshot pair.") from None
    if not isinstance(raw,dict) or set(raw)!={"before","after"}:
        raise ValueError("Provide exactly before and after snapshots.")
    out={}
    for key,value in raw.items():
        if not isinstance(value,dict) or not set(value)<={"files","external"}:
            raise ValueError("Snapshots support files and optional external only.")
        out[key]=pr.parse(pr.dump(value))
    return out

def changes(pair):
    b,a=(pair[k]["files"] for k in ("before","after"))
    added=sorted(a.keys()-b.keys());removed=sorted(b.keys()-a.keys())
    modified=sorted(p for p in a.keys()&b.keys() if a[p]!=b[p])
    unchanged=sorted(p for p in a.keys()&b.keys() if a[p]==b[p])
    return dict(added=added,removed=removed,modified=modified,unchanged=unchanged,
                external_changed=pair["before"]["external"]!=pair["after"]["external"],
                before_sha256=pr.digest(pair["before"]),after_sha256=pr.digest(pair["after"]))

def signature(node):
    if isinstance(node,ast.ClassDef):return ["class"]
    a=node.args;pos=[*a.posonlyargs,*a.args];required=len(pos)-len(a.defaults)
    # Defaults expressed as presence only; actual expressions, annotations,
    # decorators and implementation are not a compatibility proof.
    return ["async" if isinstance(node,ast.AsyncFunctionDef) else "function",
            [[x.arg,i<required] for i,x in enumerate(a.posonlyargs)],
            [[x.arg,i+len(a.posonlyargs)<required] for i,x in enumerate(a.args)],
            a.vararg.arg if a.vararg else None,
            [[x.arg,d is None] for x,d in zip(a.kwonlyargs,a.kw_defaults)],
            a.kwarg.arg if a.kwarg else None]

def declarations(tree):
    rows=[]
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and not node.name.startswith("_"):
            if len(node.name)>60:raise ValueError("Public declaration name exceeds limit.")
            # Bounds ensure one huge signature does not consume all evidence.
            shape=signature(node)
            if len(pr.dump(shape))>600:raise ValueError("Public declaration shape exceeds limit.")
            rows.append([node.name,node.lineno,shape])
    return rows

def analyze(project):
    inv=pr.inventory(project)
    network=pr.graph(project,inv)
    static={};public={}
    for row in inv["files"]:
        path=row["path"];source=project["files"][path]
        scan=code_review.inspect(source)
        if scan["truncated"]:raise ValueError("Static finding budget exceeded; reduce the project pair.")
        static[path]=dict(syntax_ok=scan["syntax_ok"],findings=scan["findings"])
        if scan["syntax_ok"]:public[path]=declarations(code_review.bounded_tree(source))
    if sum(len(x["findings"]) for x in static.values())>36 or sum(map(len,public.values()))>40:
        raise ValueError("Use at most 36 findings and 40 public declarations per snapshot.")
    return dict(inventory=inv,network=network,static=static,public=public)

def source_line_map(before,after):
    # Match only exactly equal lines, including shifts due to unrelated insertions.
    matcher=difflib.SequenceMatcher(None,before.splitlines(),after.splitlines(),autojunk=False)
    return {i+off+1:j+off+1 for i,j,n in matcher.get_matching_blocks() for off in range(n)}

def finding_key(f,line=None):
    return (f["rule"],f["line"] if line is None else line,f["column"],f["severity"])

def by_path_edges(snapshot):
    paths=[row["path"] for row in snapshot["inventory"]["files"]]
    return {(paths[i],paths[j]) for i,j in snapshot["network"]["edges"]}

def references(snapshot):
    paths=[r["path"] for r in snapshot["inventory"]["files"]]
    index=defaultdict(list)
    for i,line,scope,target,status,dst in snapshot["network"]["references"]:
        index[(paths[i],scope,target)].append([line,status,paths[dst] if dst is not None else None])
    return index

def cycles(snapshot):
    paths=[row["path"] for row in snapshot["inventory"]["files"]]
    return {tuple(sorted(paths[i] for i in row)) for row in snapshot["network"]["cycles"]}

def impact(snapshot,changed):
    inv=snapshot["inventory"];paths=[r["path"] for r in inv["files"]]
    return {paths[j] for i,p in enumerate(paths) if p in changed for j in snapshot["network"]["downstream"][i]}

def compare(pair,delta,b,a):
    before,after=(pair[k]["files"] for k in ("before","after"))
    modified=set(delta["modified"]); added=set(delta["added"]);removed=set(delta["removed"])
    changed=modified|added|removed; valid_b={p for p,v in b["static"].items() if v["syntax_ok"]}
    valid_a={p for p,v in a["static"].items() if v["syntax_ok"]}
    signals=[];checks=defaultdict(set);compatibility=[]
    def signal(priority,kind,path,message,old=None,new=None):
        signals.append(dict(priority=priority,kind=kind,path=path,detail=message,before=old,after=new))
        checks[path].add((priority,kind))
    # A declaration or import absent because parsing failed is not evidence it was removed.
    for p in sorted(after):
        if p not in valid_a:
            if p in valid_b or p in added:
                signal(0,"syntax_failure",p,"Newly observed syntax failure.",None,a["static"][p]["findings"][0])
            else:signal(0,"syntax_blocked",p,"Still cannot compile; dependency and declaration comparison is incomplete.",b["static"][p]["findings"][0],a["static"][p]["findings"][0])
        elif p not in valid_b and p in before:
            signal(2,"syntax_recovered",p,"Source now compiles; run the original failing scenario.",b["static"][p]["findings"][0],None)
    matched=0;unmatched_after=0;unmatched_before=0
    for p in sorted(valid_a&valid_b):
        mapping=source_line_map(before[p],after[p])
        outstanding=Counter(finding_key(f,mapping[f["line"]]) for f in b["static"][p]["findings"] if f["line"] in mapping)
        for f in a["static"][p]["findings"]:
            key=finding_key(f)
            if outstanding[key]:
                matched+=1;outstanding[key]-=1
            else:
                unmatched_after+=1
                signal(1 if f["severity"]=="defect" else 2,"unmatched_finding",p,
                    "After finding lacks an exact unchanged-line match; may be moved, changed or new.",None,f)
        # Count unmatched before independently of whether a deleted/changed line even mapped.
        # Each after match consumes precisely one before finding.
        count_matched=sum(Counter(finding_key(f,mapping[f["line"]]) for f in b["static"][p]["findings"] if f["line"] in mapping).values())-sum(outstanding.values())
        unmatched_before+=len(b["static"][p]["findings"])-count_matched
    for p in sorted(valid_a&added):
        for f in a["static"][p]["findings"]:
            unmatched_after+=1
            signal(1 if f["severity"]=="defect" else 2,"unmatched_finding",p,"Finding in added source file.",None,f)
    # Compare only top-level uniquely named public declarations. Duplicate overloads,
    # nested or conditional declarations and rebinding are not resolved.
    for p in sorted(valid_b&valid_a):
        old=defaultdict(list);new=defaultdict(list)
        for name,line,shape in b["public"][p]:old[name].append([line,shape])
        for name,line,shape in a["public"][p]:new[name].append([line,shape])
        for name in sorted(old.keys()|new.keys()):
            x,y=old.get(name,[]),new.get(name,[])
            if len(x)>1 or len(y)>1:
                if p in modified:signal(2,"ambiguous_declaration",p,"Repeated declaration name: "+name+"; inspect manually.")
            elif x and not y:
                signal(1,"declaration_removed",p,"Public top-level declaration no longer observed: "+name,x[0],None)
            elif x and y and x[0][1]!=y[0][1]:
                signal(1,"declaration_shape",p,"Public declaration shape changed: "+name,x[0],y[0])
                finding=call_compat.compare(x[0][1],y[0][1])
                if finding is not None:
                    compatibility.append(dict(path=p,name=name,before_line=x[0][0],after_line=y[0][0],**finding))
    # Only compare identical observed calls in both snapshots to the same
    # changed declaration, preventing new or already-broken calls being
    # mislabeled as regressions.
    oldcalls,oldskipped=call_sites.collect(pair["before"],valid_b,b["public"])
    newcalls,newskipped=call_sites.collect(pair["after"],valid_a,a["public"])
    old_shapes={(p,n,line):shape for p,rows in b["public"].items() for n,line,shape in rows}
    new_shapes={(p,n,line):shape for p,rows in a["public"].items() for n,line,shape in rows}
    changed_shapes={(c["path"],c["name"],c["before_line"],c["after_line"]) for c in compatibility}
    mappings={p:source_line_map(before[p],after[p]) for p in valid_b&valid_a}
    call_findings=[];matched_calls=0
    for (p,line,col),prior in sorted(oldcalls.items()):
        mapped=mappings.get(p,{}).get(line)
        current=newcalls.get((p,mapped,col))
        if current is None or prior[:2]!=current[:2] or prior[3:]!=current[3:]:continue
        matched_calls+=1
        target,name,oldline,n,keys,_=prior
        newline=current[2]
        if (target,name,oldline,newline) not in changed_shapes:continue
        oldshape=old_shapes[target,name,oldline];newshape=new_shapes[target,name,newline]
        if call_compat.rejection(oldshape,n,keys):continue
        reason=call_compat.rejection(newshape,n,keys)
        if reason:
            if len(call_findings)>=24:raise ValueError("Call site finding budget exceeded; reduce project pair.")
            call_findings.append(dict(path=p,before_line=line,after_line=mapped,column=col+1,
                target=target,name=name,positional=n,keywords=keys,reason=reason))
            checks[p].add((1,"call_site_regression"))
    call_review=dict(matched_calls=matched_calls,old_resolved=len(oldcalls),new_resolved=len(newcalls),
                     old_skipped=oldskipped,new_skipped=newskipped,findings=call_findings)
    oldrefs,newrefs=references(b),references(a)
    for key,vals in sorted(newrefs.items()):
        p,scope,target=key
        if p in before and p not in valid_b:continue
        old=oldrefs.get(key,[])
        old_states={(v[1],v[2]) for v in old}
        new_states={(v[1],v[2]) for v in vals}
        if old_states==new_states:continue
        uncertain={"unresolved_local","invalid_relative","unclassified"}
        if not ({s for s,_ in new_states}&uncertain):continue
        lost=any(s in ("local","possible_submodule") for s,_ in old_states)
        high=lost or bool({s for s,_ in new_states}&{"unresolved_local","invalid_relative"})
        signal(1 if high else 2,"import_change",p,
               ("Previously mapped reference became unresolved or uncertain: " if lost else "New or changed unresolved/uncertain reference: ")+target+" ["+scope+"]",old,vals)
    before_edges=by_path_edges(b);after_edges=by_path_edges(a)
    # Filter unavailable endpoint *source* comparisons rather than suggesting that
    # every import vanished when a file fails to compile.
    comparable={p for p in set(before)|set(after) if (p not in before or p in valid_b) and (p not in after or p in valid_a)}
    edge_added=sorted([list(e) for e in after_edges-before_edges if e[0] in comparable])
    edge_removed=sorted([list(e) for e in before_edges-after_edges if e[0] in comparable])
    added_cycles=sorted(cycles(a)-cycles(b))
    for group in added_cycles:
        for p in group:checks[p].add((2,"cycle_group"))
    before_impact=impact(b,changed);after_impact=impact(a,changed)
    affected=sorted((before_impact|after_impact)-changed)
    for p in changed:checks[p].add((2,"changed_file" if p not in removed else "removed_file"))
    for p in affected:checks[p].add((3,"dependent"))
    if delta["external_changed"]:
        for p,_,_ in set(oldrefs)|set(newrefs):checks[p].add((2,"external_context"))
    tests=[dict(path=p,priority=min(k[0] for k in req),reasons=sorted({k[1] for k in req},key=lambda reason:(min(k[0] for k in req if k[1]==reason),reason)))
           for p,req in checks.items()]
    tests.sort(key=lambda row:(row["priority"],row["path"]))
    signals.sort(key=lambda row:(row["priority"],row["path"],row["kind"],row["detail"]))
    return dict(changes=delta,signals=signals,call_compatibility=compatibility,call_site_review=call_review,matched_findings=matched,unmatched_after_findings=unmatched_after,
                unmatched_before_findings=unmatched_before,uncomparable=sorted((set(before)-valid_b)|(set(after)-valid_a)),
                added_edges=edge_added,removed_edges=edge_removed,new_cycle_groups=[list(group) for group in added_cycles],
                affected=affected,tests=tests)

TESTS={
    "syntax_failure":"Compile changed source in isolation; reproduce syntax error before any runtime test.",
    "syntax_blocked":"Resolve compiler diagnostic; rerun static review.",
    "syntax_recovered":"Re-run previous failure and normal path in an isolated test environment.",
    "unmatched_finding":"Reproduce the specific line-level behavior with explicit expected results.",
    "ambiguous_declaration":"Review repeated definitions and test the exported binding.",
    "declaration_removed":"Check callers/imports of the prior public name; use existing contract tests.",
    "call_site_regression":"Reproduce the reported unchanged call in an isolated test; update caller or preserve the former contract.",
    "declaration_shape":"Exercise callers using prior positional, keyword and default argument patterns.",
    "import_change":"Verify target resolution in an isolated configured environment; test affected import paths.",
    "cycle_group":"Test package import orders and deferred paths in isolation.",
    "changed_file":"After compiler/import blockers are cleared, run focused tests and add cases from the changed requirements.",
    "removed_file":"Check remaining references and replacement behavior; do not attempt to run the deleted file.",
    "dependent":"After prerequisite blockers are cleared, run integration tests covering the dependency.",
    "external_context":"Check the declared external requirements and actual configured import environment."
}

def verify(pair,delta,b,a,result):
    if delta!=changes(pair) or b!=analyze(pair["before"]) or a!=analyze(pair["after"]):
        raise ValueError("Snapshot evidence changed.")
    for key,snapshot in (("before",b),("after",a)):
        p=pair[key];inv=snapshot["inventory"]
        # Re-use the independent matrix-based graph verifier from Architecture 07.
        pr.verify(p,inv,pr.scan(p,inv),snapshot["network"])
    if result!=compare(pair,delta,b,a):raise ValueError("Regression comparison changed.")
    # Independently traverse backwards from changed paths separately per snapshot,
    # never join edges across versions (which would invent transitive relationships).
    changed=set(delta["added"]+delta["removed"]+delta["modified"])
    seen=set()
    for snap in (b,a):
        edges=by_path_edges(snap); reached=set(changed)
        while True:
            following=reached|{s for s,t in edges if t in reached}
            if following==reached:break
            reached=following
        seen|=reached
    if result["affected"]!=sorted(seen-changed):
        raise ValueError("Independent impact traversal disagrees.")
    return pr.digest([delta,b,a,result])

def render(r):
    d=r["changes"];out=["Python regression review · static comparison, local only",
        "Before SHA-256 "+d["before_sha256"],"After SHA-256 "+d["after_sha256"]]
    for key in ("added","removed","modified","unchanged"):out.append(key.title()+": "+(", ".join(d[key]) or "none"))
    if d["external_changed"]:out.append("External declarations changed; environment review required.")
    out.append(f"\nComparable-file unchanged-line matched findings: {r['matched_findings']}; unmatched after: {r['unmatched_after_findings']}; unmatched before: {r['unmatched_before_findings']}. Unmatched before does NOT mean repaired. Counts exclude removed or syntax-incomparable files.")
    if r["uncomparable"]:out.append("Incomplete syntax coverage: "+", ".join(r["uncomparable"]))
    out.append("\nTriage signals (P0 before P1, then P2 and P3):")
    for s in r["signals"]:
        record=s["after"] if s["after"] is not None else s["before"]
        evidence=""
        if s["kind"] in ("syntax_failure","syntax_blocked","syntax_recovered","unmatched_finding") and isinstance(record,dict):evidence=f" · L{record['line']}:{record['column']} {record['rule']}"
        elif s["kind"] in ("declaration_shape","declaration_removed") and record:evidence=" · declaration L"+str(record[0])
        elif s["kind"]=="import_change" and record:evidence=" · after "+", ".join(f"L{v[0]} {v[1]}" for v in record)
        out.append(f"P{s['priority']} · {s['path']} · {s['detail']}"+evidence)
    if not r["signals"]:out.append("No supported comparison signals. Not proof of unchanged behavior.")
    if r["call_compatibility"]:
        out.append("\nStatic argument binding checks (not executed):")
        for c in r["call_compatibility"]:
            label=f"{c['path']}:{c['after_line']} {c['name']}"
            if c["kind_changed"]:out.append(label+" · synchronous/async execution kind changed.")
            if not c["witnesses"]:out.append(label+" · no rejected old call shape found; behavior not established.")
            for w in c["witnesses"]:
                keys=", ".join(w["keywords"]) or "none"
                out.append(f"{label} · Formerly accepted call shape rejected: {w['positional']} positional; keywords {keys} · {w['reason']}.")
    review=r["call_site_review"]
    out.append(f"\nStatic module-level call sites: {review['matched_calls']} matched; resolved before/after {review['old_resolved']}/{review['new_resolved']}; skipped expression sites {review['old_skipped']}/{review['new_skipped']}.")
    for c in review["findings"]:
        out.append(f"P1 · {c['path']}:{c['after_line']}:{c['column']} · Potential unchanged caller regression: {c['target']}::{c['name']} · {c['reason']}.")
    if not review["findings"]:out.append("No supported unchanged caller regression found; coverage is limited.")
    out.append("Module-level expression calls with explicit lexical bindings (including simple assignment aliases and bounded explicit re-exports) and statically known literal unpacking; unknown unpacking, function bodies, lazy/conditional expressions, dynamic bindings, side effects and actual runtime behavior are not modeled.")
    for key in ("added_edges","removed_edges"):
        out.append("\n"+key.replace("_"," ").capitalize()+" (observed graph): "+("; ".join(" → ".join(e) for e in r[key]) or "none"))
    out.append("New or changed observed cyclic groups: "+("; ".join(", ".join(g) for g in r["new_cycle_groups"]) or "none"))
    out.append("Other potentially affected files (union of before and after importers): "+(", ".join(r["affected"]) or "none"))
    out.append("\nProposed regression test plan (not executed):")
    for t in r["tests"]:
        out.append(f"P{t['priority']} · {t['path']}")
        for reason in t["reasons"]:out.append("  - "+TESTS[reason])
    if not r["tests"]:out.append("No targeted tests inferred from supplied changes; keep existing regression suite.")
    out.append("\nLimits: complete submitted snapshots only. No general semantic equivalence or compatibility proof; public top-level declarations only, no runtime symbol resolution, default-value/annotation semantics, namespace packages or dynamic imports. Findings matched by exact unchanged lines and location; moved or repeated lines may be ambiguous. Priorities are triage suggestions, not test results. No source executed, edited, or read from disk.")
    answer="\n".join(out)
    if len(answer)>14500:raise ValueError("Report exceeds display budget; submit a smaller project pair.")
    return answer

def step(name,body,inputs):
    if name=="regression_report" and body.strip().lower() in ("help","template"):return HELP
    p=parse(body)
    if name=="regression_intake":return bounded(changes(p))
    delta=json.loads(inputs["regression_intake"])
    if delta!=changes(p):raise ValueError("Snapshot intake mismatch.")
    if name=="regression_before":return bounded(analyze(p["before"]))
    if name=="regression_after":return bounded(analyze(p["after"]))
    b=json.loads(inputs["regression_before"]);a=json.loads(inputs["regression_after"])
    if name=="regression_compare":return bounded(compare(p,delta,b,a))
    result=json.loads(inputs["regression_compare"])
    if name=="regression_verify":return verify(p,delta,b,a,result)
    if name=="regression_report":
        if inputs["regression_verify"]!=pr.digest([delta,b,a,result]):raise ValueError("Unverified regression report.")
        return render(result)
    raise ValueError("Invalid regression review step.")
