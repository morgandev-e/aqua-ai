"""Immutable local specialist contracts: no plugins, model grants or arbitrary paths."""
import csv
import re
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "knowledge" / "specialists.tsv"
FIELDS=("goal","input","procedure","evidence","limit")
EFFECTS={"local","model","crossref","brave"}

def load():
    records={}
    with PATH.open(newline="") as f:
        for line in csv.reader(f,delimiter="\t"):
            if len(line)!=8:
                raise RuntimeError("Malformed operation contract.")
            name,kinds,effect,*details=line
            if name in records or not re.fullmatch(r"[a-z_]+",name) or effect not in EFFECTS:
                raise RuntimeError("Invalid or duplicate operation contract.")
            if not all(details) or any(len(v)>500 for v in details):
                raise RuntimeError("Invalid operation contract text.")
            records[name]=dict(id=name,kinds=tuple(kinds.split(",")),effect=effect,**dict(zip(FIELDS,details)))
    return records

CONTRACTS=load()

def validate_registry(roles, model_steps):
    if set(CONTRACTS)!=set(roles) or {k for k,c in CONTRACTS.items() if c["effect"]=="model"}!=set(model_steps):
        raise RuntimeError("Runtime and specialist contracts disagree.")
    return True

def describe(query,roles):
    key=query.strip().lower()
    if not key or key in {"all","list","tools","help"}:
        lines=[f"Aqua's {len(roles)} actual registered operations (not independent AI models):"]
        groups={}
        for name,(room,_) in roles.items():
            groups.setdefault(room.split(".")[0],[]).append(name)
        for group,names in sorted(groups.items()):
            lines.append(f"{group} ({len(names)}): "+", ".join(sorted(names)))
        return "\n".join(lines)+"\nUse capabilities: <operation ID> for the full contract or capabilities: <department prefix> for role names. Model/provider availability depends on the launcher. Crossref and public web discovery require separate explicit grants. Catalog candidates are not activated by this directory."
    if key in CONTRACTS:
        c=CONTRACTS[key]; room,title=roles[key]
        return (f"{title} · {key}\nRoom: {room}\nExecution: {c['effect']}\nSupported workflow(s): {', '.join(c['kinds'])}\n"
            + "\n".join(f"{f.title()}: {c[f]}" for f in FIELDS))
    subset=[n for n,(r,t) in roles.items() if r.split(".")[0]==key or r==key]
    if subset:
        return "\n".join(f"{n} · {roles[n][1]} · {CONTRACTS[n]['effect']}" for n in subset)
    return "No callable operation or room matches. Catalog reference listings are not deployed specialists."

def preview(tasks,roles):
    return [{"id":n,"room":roles[n][0],"role":roles[n][1],"effect":CONTRACTS[n]["effect"],
             "evidence":CONTRACTS[n]["evidence"],"dependsOn":list(deps)} for n,deps in tasks.items()]

def authorize(name,kind,destination,engine,web_enabled):
    """Runtime guard; the user's text and reference profiles grant nothing."""
    c=CONTRACTS.get(name)
    if not c or kind not in c["kinds"]:
        raise PermissionError("Operation not permitted for this workflow.")
    if c["effect"]=="crossref":
        if not web_enabled or destination!="api.crossref.org" or kind!="web":
            raise PermissionError("Research grant required.")
    elif c["effect"]=="brave":
        if not web_enabled or destination!="api.search.brave.com" or kind!="public_web":
            raise PermissionError("Public search grant required.")
    elif c["effect"]=="model":
        if not getattr(engine,"engine",None):
            raise ValueError("No permitted model is loaded.")
        # An external adapter cannot run without the explicitly matched destination.
        label=getattr(engine,"label",None)
        if label and destination!=label:
            raise PermissionError("Model destination mismatch.")
        if destination and destination!=label:
            raise PermissionError("Model destination mismatch.")
    elif destination and kind not in ("answer","coding","web","public_web"):
        raise PermissionError("Unnecessary external destination.")
