"""Static, submitted-manifest-only Python project inspection. No filesystem resolution."""
import ast
import hashlib
import json
import keyword
import re

import code_review

HELP = r"""Python project review · local only
Use project-review: followed by a JSON manifest or attach a JSON file and type project-review.
Example: {"files":{"main.py":"from util import add\n","util.py":"def add(a,b):\n    return a+b\n"},"external":[],"changed":["util.py"]}
The files object contains 1–12 root-relative Python paths and their complete source text.
Use regular packages (include each parent __init__.py). External is an optional list of declared non-local root module names; changed optionally selects files for impact analysis.
This reviews explicit imports and selected static patterns, not dynamic dependencies, installed packages, or running code. Never reads paths from disk. Total manifest up to 7,500 characters."""
# Keep individual artifacts below the runtime's 15,000 character output budget.
PATH = re.compile(r"(?:[a-zA-Z_][a-zA-Z_0-9]*/)*[a-zA-Z_][a-zA-Z_0-9]*\.py\Z")
NAME = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*\Z")
MAX_REFERENCES = 48

def dump(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True)

def digest(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()

def unique_object(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field or file path.")
        result[key] = value
    return result

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:
        raise ValueError("Project manifest must be 1–7,500 characters.")
    try:
        raw=json.loads(body,object_pairs_hook=unique_object)
    except (json.JSONDecodeError,RecursionError):
        raise ValueError("Provide a JSON project manifest.") from None
    if not isinstance(raw,dict) or not set(raw)<= {"files","external","changed"} or "files" not in raw:
        raise ValueError("Expected files, optional external and optional changed.")
    files=raw["files"]
    if not isinstance(files,dict) or not 1<=len(files)<=12:
        raise ValueError("Provide between 1 and 12 Python files.")
    modules={}
    for path,source in files.items():
        if len(path)>60 or not PATH.fullmatch(path) or path=="__init__.py":
            raise ValueError("Use regular package or root-relative Python module paths.")
        parts=path[:-3].split("/")
        if any(keyword.iskeyword(part) for part in parts) or len(parts)>5:
            raise ValueError("Unsupported module path.")
        if not isinstance(source,str) or not 1<=len(source)<=6500 or "\0" in source or len(source.splitlines())>250:
            raise ValueError("Each file must contain bounded complete Python source.")
        try:source.encode("utf-8")
        except UnicodeEncodeError:raise ValueError("Invalid Unicode source.") from None
        if any("/".join(parts[:i]+["__init__.py"]) not in files for i in range(1,len(parts))):
            raise ValueError("Include every regular package initializer; namespace packages are unsupported.")
        module=".".join(parts[:-1] if parts[-1]=="__init__" else parts)
        if module in modules:
            raise ValueError("Conflicting regular package and module names.")
        modules[module]=path
    if len({p.casefold() for p in files})!=len(files):
        raise ValueError("Case-colliding file paths.")
    ext=raw.get("external",[])
    changed=raw.get("changed",[])
    if not isinstance(ext,list) or len(ext)>16 or any(not isinstance(x,str) or len(x)>40 or not NAME.fullmatch(x) or keyword.iskeyword(x) for x in ext):
        raise ValueError("External declarations must be simple module root names.")
    if len(set(ext))!=len(ext) or set(ext)&{m.split(".")[0] for m in modules}:
        raise ValueError("External declarations conflict or repeat.")
    if not isinstance(changed,list) or len(changed)>12 or any(not isinstance(x,str) or x not in files for x in changed) or len(set(changed))!=len(changed):
        raise ValueError("Changed paths must be unique submitted files.")
    return dict(files=dict(sorted(files.items())),external=sorted(ext),changed=sorted(changed))

def inventory(project):
    rows=[]
    for path,source in project["files"].items():
        package=path.endswith("/__init__.py")
        module=(path[:-12] if package else path[:-3]).replace("/",".")
        rows.append(dict(path=path,module=module,package=package,lines=len(source.splitlines()),sha256=code_review.sha(source)))
    return dict(files=rows,manifest_sha256=digest(project),external=project["external"],changed=project["changed"])

def scan(project, inv):
    result=[]
    for row in inv["files"]:
        findings=code_review.inspect(project["files"][row["path"]])
        # Preserve total count and a small sample per source; never label a capped scan complete.
        result.append(dict(path=row["path"],source_sha256=findings["source_sha256"],syntax_ok=findings["syntax_ok"],
                           count=len(findings["findings"]),findings=findings["findings"][:8],
                           truncated=findings["truncated"] or len(findings["findings"])>8))
    return result

def imports_for(tree):
    # A direct module statement is distinguished from conditional/deferred imports.
    # Do not claim a direct import is actually executed.
    parents={id(n) for n in tree.body}
    return sorted(((n,"module" if id(n) in parents else "nested") for n in ast.walk(tree)
                   if isinstance(n,(ast.Import,ast.ImportFrom))),key=lambda x:(x[0].lineno,x[0].col_offset))

def references(project, inv):
    modules={row["module"]:i for i,row in enumerate(inv["files"])}
    roots={m.split(".")[0] for m in modules}
    ext=set(project["external"])
    rows=[]; skipped=[]
    def add(src,node,scope,target,status,dst=None):
        if len(rows)>=MAX_REFERENCES:
            raise ValueError("Project exceeds the 48 import-reference budget. Submit a smaller module set.")
        if len(target)>100:
            raise ValueError("Import reference name exceeds limit.")
        rows.append([src,node.lineno,scope,target,status,dst])
    for src,row in enumerate(inv["files"]):
        try:
            tree=code_review.bounded_tree(project["files"][row["path"]])
        except SyntaxError:
            skipped.append(src);continue
        for node,scope in imports_for(tree):
            def resolve(target,relative=False,from_base=False):
                i=modules.get(target)
                if i is not None:
                    # A from-import from the current module's package itself is not
                    # evidence of a self-cycle; the possible child is handled separately.
                    add(src,node,scope,target,"context" if from_base and i==src and row["package"] else "local",i)
                elif relative or target.split(".")[0] in roots:
                    add(src,node,scope,target,"unresolved_local")
                elif target.split(".")[0] in ext:
                    add(src,node,scope,target,"declared_external")
                else:
                    add(src,node,scope,target,"unclassified")
                return i
            if isinstance(node,ast.Import):
                for alias in node.names:resolve(alias.name)
                continue
            if node.module=="__future__" and not node.level:
                add(src,node,scope,"__future__","compiler_directive")
                continue
            base=node.module or ""
            if node.level:
                package=row["module"] if row["package"] else row["module"].rpartition(".")[0]
                parts=package.split(".") if package else []
                if node.level>len(parts):
                    add(src,node,scope,"."*node.level+base,"invalid_relative")
                    continue
                base=".".join(parts[:len(parts)-node.level+1]+([base] if base else []))
            i=resolve(base,relative=bool(node.level),from_base=True)
            # from pkg import member could be an exported value, not a module.
            if i is not None and inv["files"][i]["package"]:
                for alias in node.names:
                    target=base+"."+alias.name
                    if target in modules:
                        add(src,node,scope,target,"possible_submodule",modules[target])
    return rows,skipped

def adjacency(n, refs):
    g=[set() for _ in range(n)]
    for s,_,_,_,status,t in refs:
        if status in ("local","possible_submodule"):g[s].add(t)
    return g

def metrics(g, changed):
    reach=[]
    for start in range(len(g)):
        seen=set();todo=list(g[start])
        while todo:
            x=todo.pop()
            if x not in seen:
                seen.add(x);todo.extend(g[x]-seen)
        reach.append(seen)
    return summarize(reach,changed)

def summarize(reach,changed):
    cycles=[];seen=set()
    for i,targets in enumerate(reach):
        if i in targets and i not in seen:
            group=[j for j in sorted(targets) if i in reach[j]]
            cycles.append(group);seen.update(group)
    downstream=[[j for j in range(len(reach)) if i!=j and i in reach[j]] for i in range(len(reach))]
    impacted=sorted({j for i in changed for j in downstream[i]}-set(changed))
    return dict(cycles=cycles,downstream=downstream,impacted=impacted)

def graph(project,inv):
    refs,skipped=references(project,inv)
    g=adjacency(len(inv["files"]),refs)
    changed=[i for i,r in enumerate(inv["files"]) if r["path"] in project["changed"]]
    return dict(columns=["source","line","scope","target","status","destination"],references=refs,
                skipped=skipped,edges=[[i,j] for i,targets in enumerate(g) for j in sorted(targets)],
                **metrics(g,changed))

def verify(project,inv,findings,network):
    if inv!=inventory(project) or findings!=scan(project,inv):
        raise ValueError("Project inventory or static findings changed.")
    refs,skipped=references(project,inv)
    if network["references"]!=refs or network["skipped"]!=skipped:
        raise ValueError("Import source records changed.")
    # Independent transitive closure using a Boolean matrix, instead of DFS.
    n=len(inv["files"]);matrix=[[False]*n for _ in range(n)]
    expected_edges=set()
    for s,_,_,_,status,t in refs:
        if status in ("local","possible_submodule"):
            matrix[s][t]=True;expected_edges.add((s,t))
    for k in range(n):
        for i in range(n):
            for j in range(n):
                matrix[i][j] = matrix[i][j] or (matrix[i][k] and matrix[k][j])
    reach=[{j for j,v in enumerate(row) if v} for row in matrix]
    changed=[i for i,r in enumerate(inv["files"]) if r["path"] in project["changed"]]
    # Check SCCs and reverse impact with the independent closure; shared output
    # formatting is not an independent proof of Python import resolution.
    expected=dict(columns=["source","line","scope","target","status","destination"],references=refs,
                  skipped=skipped,edges=[list(e) for e in sorted(expected_edges)],**summarize(reach,changed))
    if network!=expected:
        raise ValueError("Dependency graph or impact calculation changed.")
    return digest([inv,findings,network])

def render(inv,findings,network):
    files=[r["path"] for r in inv["files"]]
    def names(ids):return ", ".join(files[i] for i in ids) or "none"
    out=["Python project review · static, local-only",
         f"{len(files)} submitted files · {len(network['edges'])} unique explicit or possible local edges · {len(network['references'])} import references",
         "Manifest SHA-256 "+inv["manifest_sha256"],
         "Files: "+", ".join(files),
         "\nImport evidence (module = direct module statement; nested = conditional/deferred/other scope):"]
    for s,line,scope,target,status,t in network["references"]:
        out.append(f"{files[s]}:{line} [{scope}] → {target} · {status}"+(f" ({files[t]})" if t is not None else ""))
    if not network["references"]:out.append("No supported import statements recorded.")
    if network["skipped"]:out.append("Imports skipped because syntax check failed: "+names(network["skipped"]))
    out.append("\nPotential cyclic dependency groups (including possible/deferred imports):")
    out.extend([" • "+names(group) for group in network["cycles"]] or ["None in the observed graph."])
    out.append("\nDownstream impact (transitive importers, potential only):")
    for i,ds in sorted(enumerate(network["downstream"]),key=lambda item:(-len(item[1]),files[item[0]])):
        out.append(f"{files[i]} · {len(ds)}: "+names(ds))
    if inv["changed"]:
        out.append("Selected changes: "+", ".join(inv["changed"]))
        out.append("Other potentially affected files: "+names(network["impacted"]))
    out.append("\nStatic findings (up to eight per file; counts are capped by the scanner):")
    for f in findings:
        out.append(f"{f['path']} · {'syntax OK' if f['syntax_ok'] else 'syntax failed'} · {f['count']} recorded"+(" (partial display/count)" if f["truncated"] else ""))
        for item in f["findings"]:
            out.append(f"  L{item['line']}:{item['column']} {item['severity']} · {item['rule']}")
    out.append("\nCoverage: submitted regular-package manifest only. Unclassified imports may be external or omitted from the manifest; declarations do not verify installation. From-import symbols, dynamic imports, runtime search paths and implicit package initialization dependencies are not resolved. Cycles and reachability are potential relationships, not observed runtime failure. No submitted code ran; no files were read from disk or modified.")
    answer="\n".join(out)
    if len(answer)>14500:raise ValueError("Report exceeds display budget; submit a smaller project.")
    return answer

def step(name,body,inputs):
    if name=="project_report" and body.lower().strip() in ("help","template"):return HELP
    p=parse(body)
    if name=="project_inventory":return dump(inventory(p))
    inv=json.loads(inputs["project_inventory"])
    if inv!=inventory(p):raise ValueError("Inventory mismatch.")
    if name=="project_scan":return dump(scan(p,inv))
    if name=="project_dependencies":return dump(graph(p,inv))
    f=json.loads(inputs["project_scan"]);g=json.loads(inputs["project_dependencies"])
    if name=="project_verify":return verify(p,inv,f,g)
    if name=="project_report":
        if inputs["project_verify"]!=digest([inv,f,g]):raise ValueError("Unverified project report.")
        return render(inv,f,g)
    raise ValueError("Invalid project review operation.")
