"""Local, structured numeric claim comparison. Never verifies real-world truth."""
import datetime as dt
import hashlib
import json
import re
from decimal import Decimal
import claim_units

FIELDS=("entity","metric","date","unit","value")
DIMENSIONS=FIELDS[:-1]
CONTEXT=("period_start","scope","basis","status")
EXAMPLE={"claim":{"entity":"Example Co","metric":"Revenue","date":"2025-12-31","unit":"USD","value":"125"},
         "sources":[{"id":"report-a","publisher":"Example publisher A","text":"Synthetic report\nExample Co | Revenue | 2025-12-31 | USD | 125","quote":"Example Co | Revenue | 2025-12-31 | USD | 125"},
                    {"id":"report-b","publisher":"Example publisher B","text":"Synthetic comparison\nExample Co | Revenue | 2025-12-31 | USD | 120","quote":"Example Co | Revenue | 2025-12-31 | USD | 120"}]}
def dump(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True)
def sha(value):return hashlib.sha256(value.encode()).hexdigest()
def pairs(items):
    out={}
    for k,v in items:
        if k in out:raise ValueError("Duplicate JSON key.")
        out[k]=v
    return out

def exact(obj,keys):
    if not isinstance(obj,dict) or set(obj)!=set(keys):raise ValueError("Unexpected or missing fields.")
def word(value,pattern):
    if not isinstance(value,str) or not re.fullmatch(pattern,value):raise ValueError("Invalid claim label or value.")
    return value
def fields(obj):
    if not isinstance(obj,dict) or set(obj) not in (set(FIELDS),set(FIELDS)|{"context"}):raise ValueError("Unexpected or missing claim fields.")
    for k in ("entity","metric"):
        word(obj[k],r"[A-Za-z0-9][A-Za-z0-9 .(),&_'/-]{0,69}")
        if obj[k]!=obj[k].strip():raise ValueError("Use clean labels.")
    word(obj["date"],r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
    dt.date.fromisoformat(obj["date"])
    word(obj["unit"],r"[A-Za-z%][A-Za-z0-9%/_-]{0,19}")
    word(obj["value"],r"-?(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,6})?")
    if "context" in obj:
        c=obj["context"];exact(c,CONTEXT)
        if c["period_start"]!="instant":
            word(c["period_start"],r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
            if dt.date.fromisoformat(c["period_start"])>dt.date.fromisoformat(obj["date"]):
                raise ValueError("Period start cannot follow the end date.")
        for k in ("scope","basis"):
            word(c[k],r"[A-Za-z0-9][A-Za-z0-9 .(),&_'/-]{0,49}")
            if c[k]!=c[k].strip():raise ValueError("Use clean context labels.")
        if c["status"] not in ("actual","forecast","estimate","target"):
            raise ValueError("Use actual, forecast, estimate or target.")
    return obj

def parse(body):
    if not isinstance(body,str) or not 1<=len(body)<=7500:raise ValueError("Use a bounded JSON evidence manifest.")
    try:obj=json.loads(body,object_pairs_hook=pairs)
    except (ValueError,RecursionError):raise ValueError("Invalid evidence JSON.") from None
    exact(obj,("claim","sources"));fields(obj["claim"])
    rows=obj["sources"]
    if not isinstance(rows,list) or not 1<=len(rows)<=6:raise ValueError("Use one to six supplied sources.")
    ids=set()
    for s in rows:
        exact(s,("id","publisher","text","quote"))
        word(s["id"],r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")
        word(s["publisher"],r"[A-Za-z0-9][A-Za-z0-9 .(),&_'/-]{0,79}")
        if s["id"] in ids:raise ValueError("Repeated source identifier.")
        ids.add(s["id"])
        for k,n in (("text",1000),("quote",240)):
            v=s[k]
            if not isinstance(v,str) or not 1<=len(v)<=n or any(not c.isprintable() and c!="\n" for c in v):raise ValueError("Invalid supplied text.")
        if "\n" in s["quote"]:raise ValueError("Quote must be a single source line.")
        parse_row(s["quote"])
        if s["text"].split("\n").count(s["quote"])!=1:raise ValueError("Quote must match exactly one complete source line.")
    return obj

def parse_row(quote):
    values=quote.split(" | ")
    if len(values) not in (5,9):raise ValueError("Use five numeric fields or nine fields including the four context qualifiers.")
    obj=dict(zip(FIELDS,values[:5]))
    if len(values)==9:obj["context"]=dict(zip(CONTEXT,values[5:]))
    return fields(obj)

def extract(data):
    rows=[]
    for s in data["sources"]:
        text=s["text"];quote=s["quote"]
        i=text.split("\n").index(quote)
        start=sum(len(x)+1 for x in text.split("\n")[:i])
        rows.append(dict(id=s["id"],publisher=s["publisher"],line=i+1,start=start,quote=quote,
                         source_hash=sha(text),quote_hash=sha(quote),fields=parse_row(quote)))
    return rows

def relation(values,expected):
    if not values:return "unsupported"
    if values=={expected}:return "consistent"
    return "conflicting" if expected in values else "contradicted"

def audit_supplied(data,independent=False):
    """Scan all supplied complete structured lines, not just selected quotes.

    No inference from prose or from omitted material. Sample at most six
    alternate comparable rows, prioritizing disagreements.
    """
    claim=data["claim"]
    if independent:
        base,expected=claim_units.rational(claim["unit"],claim["value"])
    else:
        normalized=claim_units.normalize(claim["unit"],claim["value"])
        base,expected=normalized["unit"],Decimal(normalized["value"])
    values=set();summary=[];samples=[];quotes=set()
    for source in data["sources"]:
        counts=dict(id=source["id"],matches=0,differs=0,not_comparable=0,unstructured=0,
                    invalid_structured=0,unselected_comparable=0,unselected_differs=0)
        offset=0
        for number,text in enumerate(source["text"].split("\n"),1):
            start=offset;offset+=len(text)+1
            if " | " not in text:
                counts["unstructured"]+=1;continue
            try:
                if len(text)>240:raise ValueError("Row exceeds quote budget.")
                row=parse_row(text)
            except ValueError:
                counts["invalid_structured"]+=1;continue
            if independent:
                unit,value=claim_units.rational(row["unit"],row["value"])
                norm={"unit":unit,"value":claim_units.rational_text(value)}
                dimensions=tuple(row[k] for k in DIMENSIONS[:-1])+(unit,)
                claim_dimensions=tuple(claim[k] for k in DIMENSIONS[:-1])+(base,)
                comparable=dimensions==claim_dimensions and row.get("context")==claim.get("context")
            else:
                norm=claim_units.normalize(row["unit"],row["value"])
                value=Decimal(norm["value"])
                comparable=(norm["unit"]==base and all(row[k]==claim[k] for k in DIMENSIONS if k!="unit")
                            and row.get("context")==claim.get("context"))
            if not comparable:
                counts["not_comparable"]+=1;continue
            quotes.add(text);values.add(value)
            kind="matches" if value==expected else "differs"
            counts[kind]+=1
            if text!=source["quote"]:
                counts["unselected_comparable"]+=1
                counts["unselected_differs"]+=int(kind=="differs")
                samples.append(dict(id=source["id"],line=number,start=start,quote=text,
                                    status=kind,normalized=norm))
        summary.append(counts)
    samples.sort(key=lambda x:x["status"]!="differs") # stable original source/line order
    return dict(status=relation(values,expected),distinct_values=len(values),distinct_comparable_quotes=len(quotes),
                sources=summary,samples=samples[:6],omitted_samples=max(0,len(samples)-6))


def compare(data,rows):
    claim=data["claim"];results=[];seen=set()
    normalized=claim_units.normalize(claim["unit"],claim["value"])
    for r in rows:
        fields_=r["fields"]
        record=claim_units.normalize(fields_["unit"],fields_["value"])
        differing=[k for k in DIMENSIONS if (record["unit"]!=normalized["unit"] if k=="unit" else fields_[k]!=claim[k])]
        left,right=claim.get("context"),fields_.get("context")
        if (left is None)!=(right is None):differing.append("context-presence")
        elif left is not None:differing.extend(k for k in CONTEXT if left[k]!=right[k])
        duplicate=r["source_hash"] in seen;seen.add(r["source_hash"])
        status="not-comparable" if differing else "matches" if Decimal(record["value"])==Decimal(normalized["value"]) else "differs"
        results.append(dict(id=r["id"],status=status,differing=differing,duplicate_text=duplicate,normalized=record))
    statuses={r["status"] for r in results}
    state=("conflicting" if {"matches","differs"}<=statuses else "consistent" if "matches" in statuses else "contradicted" if "differs" in statuses else "unsupported")
    return dict(status=state,records=results,distinct_texts=len(seen),claim_normalized=normalized,
                supplied_audit=audit_supplied(data),distinct_selected_quotes=len({r["quote"] for r in rows}))

def verify(body,data,rows,result):
    # Re-read original manifest; check byte identity, complete source line and
    # offset via a distinct iteration; classify from numeric value sets.
    if parse(body)!=data or len(rows)!=len(data["sources"]):raise ValueError("Manifest mismatch.")
    claim=data["claim"];vals=set();checks=[];seen=set()
    base,expected=claim_units.rational(claim["unit"],claim["value"])
    normalized={"unit":base,"value":claim_units.rational_text(expected)}
    for s,r in zip(data["sources"],rows):
        exact(r,("id","publisher","line","start","quote","source_hash","quote_hash","fields"))
        if (r["id"],r["publisher"],r["quote"])!=(s["id"],s["publisher"],s["quote"]):raise ValueError("Source mismatch.")
        lines=s["text"].split("\n")
        if type(r["line"]) is not int or type(r["start"]) is not int or not 1<=r["line"]<=len(lines) or lines[r["line"]-1]!=r["quote"]:
            raise ValueError("Line mismatch.")
        offset=len("\n".join(lines[:r["line"]-1]))+(1 if r["line"]>1 else 0)
        if r["start"]!=offset or r["source_hash"]!=sha(s["text"]) or r["quote_hash"]!=sha(s["quote"]):raise ValueError("Provenance mismatch.")
        values=tuple(r["quote"].split(" | "))
        expected_fields=dict(zip(FIELDS,values[:5]))
        if len(values)==9:expected_fields["context"]=dict(zip(CONTEXT,values[5:]))
        if r["fields"]!=expected_fields:raise ValueError("Extracted field mismatch.")
        row_base,v=claim_units.rational(values[3],values[4])
        differences=[k for k,raw in zip(DIMENSIONS,values) if (row_base!=base if k=="unit" else claim[k]!=raw)]
        # Independently compare each explicit context value in its source column.
        if "context" in claim:
            if len(values)==5:differences.append("context-presence")
            else:differences.extend(k for k,v_ in zip(CONTEXT,values[5:]) if v_!=claim["context"][k])
        elif len(values)==9:differences.append("context-presence")
        duplicate=r["source_hash"] in seen;seen.add(r["source_hash"])
        if differences:status="not-comparable"
        else:
            vals.add(v)
            status="matches" if v==expected else "differs"
        checks.append(dict(id=s["id"],status=status,differing=differences,duplicate_text=duplicate,normalized={"unit":row_base,"value":claim_units.rational_text(v)}))
    state="unsupported" if not vals else "consistent" if vals=={expected} else "conflicting" if expected in vals else "contradicted"
    if result!=dict(status=state,records=checks,distinct_texts=len(seen),claim_normalized=normalized,
                    supplied_audit=audit_supplied(data,independent=True),distinct_selected_quotes=len({s["quote"] for s in data["sources"]})):raise ValueError("Comparison mismatch.")
    return sha(dump([data,rows,result]))

def render(data,rows,result):
    c=data["claim"]
    audit=result["supplied_audit"]
    out=["Numeric claim review · SELECTED QUOTES "+result["status"].upper(),
         "All supplied structured rows: "+audit["status"].upper()+f" · {audit['distinct_values']} distinct comparable normalized values.",
         "Claim: "+" | ".join(c[k] for k in FIELDS),
         "Normalized claim: "+result["claim_normalized"]["value"]+" "+result["claim_normalized"]["unit"],
         "Comparison applies only to the explicitly selected supplied rows, not the real world."]
    if audit["status"]!=result["status"]:
        out.append("WARNING: the selected quotes and all supplied structured rows lead to different claim classifications.")
    if audit["distinct_values"]>1:
        out.append("Comparable supplied rows disagree with one another; investigate revisions or missing context.")
    if "context" in c:
        out.append("Claim context: "+", ".join(k+"="+c["context"][k] for k in CONTEXT))
        out.append("Context must match exactly; an unqualified source is not comparable.")
    else:
        out.append("Unqualified claim: period start, reporting scope, basis and actual/forecast status are not established. Legacy five-field matches are limited numeric consistency only.")
    for row,check in zip(rows,result["records"]):
        out.append(f"{row['id']} · {row['publisher']} · L{row['line']} offset {row['start']} · {check['status']}"
                   + (" · different "+", ".join(check["differing"]) if check["differing"] else "")
                   + (" · repeated source text" if check["duplicate_text"] else "")
                   +"\n"+row["quote"]+"\nNormalized: "+check["normalized"]["value"]+" "+check["normalized"]["unit"])
    for r in audit["sources"]:
        out.append(f"{r['id']} · {r['matches']} match · {r['differs']} differ · {r['not_comparable']} not comparable · "
                   f"{r['unselected_comparable']} unselected comparable ({r['unselected_differs']} differing) · "
                   f"{r['invalid_structured']} invalid structured · {r['unstructured']} unstructured lines.")
    for sample in audit["samples"]:
        out.append(f"Unselected {sample['status']} · {sample['id']} · L{sample['line']} offset {sample['start']}\n"+
                   sample["quote"]+"\nNormalized: "+sample["normalized"]["value"]+" "+sample["normalized"]["unit"])
    if audit["omitted_samples"]:out.append(f"{audit['omitted_samples']} additional comparable alternate rows not displayed; included in counts.")
    out.append("Only explicit bounded numeric rows were scanned; free prose, invalid rows and material not supplied were not evaluated.")
    out.append(f"{len(rows)} supplied records · {result['distinct_texts']} distinct source texts · "
               f"{result['distinct_selected_quotes']} distinct selected quotes. Duplicate or different publisher labels do not prove independent corroboration.")
    out.append("Exact row provenance and decimal comparison checked. Only explicitly listed same-unit scales are converted; no foreign exchange or inferred units. No source authentication, general fact checking, or verification of publisher credibility. No network or model was used.")
    return "\n\n".join(out)

def step(name,body,inputs):
    if name=="claim_report" and body.strip().lower() in ("help","template"):
        return "Use claim-review: followed by a JSON manifest with explicit numeric rows. Explicit scale units include USD_thousand, USD_million, USD_billion, percent, bps, ratio_fraction and count_million; currency exchange is forbidden. Unknown units compare only by exact spelling. Optional context object has period_start (ISO date or instant), scope, basis, status (actual/forecast/estimate/target); append those four fields in that order to a source row. Qualified and unqualified rows are not comparable. All other valid structured rows in supplied text are audited separately, with differing values and omitted quotes disclosed. Prose is not evaluated. Example (synthetic):\n"+json.dumps(EXAMPLE,indent=2)
    if name=="claim_intake":return dump(parse(body))
    data=json.loads(inputs["claim_intake"])
    if name=="claim_extract":return dump(extract(data))
    rows=json.loads(inputs["claim_extract"])
    if name=="claim_compare":return dump(compare(data,rows))
    result=json.loads(inputs["claim_compare"])
    if name=="claim_verify":return verify(body,data,rows,result)
    if name=="claim_report":
        if inputs["claim_verify"]!=verify(body,data,rows,result):raise ValueError("Unverified comparison.")
        return render(data,rows,result)
    raise ValueError("Invalid step.")
