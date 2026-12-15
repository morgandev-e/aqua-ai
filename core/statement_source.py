"""Review-first extraction of simple single-period financial statement rows.
A source excerpt is untrusted data; no external lookup, model or inferred units.
"""
import json
import re
from decimal import Decimal
from statements import FIELDS, NONNEG, parse as parse_csv, dump, sha
from specialists import document_lines

ALIASES = {
    "assets": ("total assets",),
    "liabilities": ("total liabilities",),
    "equity": ("total equity", "total shareholders' equity", "total stockholders' equity"),
    "current_assets": ("total current assets", "current assets"),
    "current_liabilities": ("total current liabilities", "current liabilities"),
    "cash_balance": ("cash balance", "cash and cash equivalents"),
    "interest_bearing_debt": ("interest bearing debt", "interest-bearing debt"),
    "revenue": ("revenue", "total revenue", "net sales"),
    "cogs": ("cost of goods sold", "cost of sales", "cogs"),
    "gross_profit": ("gross profit",),
    "operating_expenses": ("total operating expenses", "operating expenses"),
    "operating_income": ("operating income", "operating profit", "operating loss"),
    "other_income_net": ("other income net", "other income, net", "other income (expense), net"),
    "interest_expense": ("interest expense",),
    "income_tax": ("income tax expense", "income tax benefit", "income tax expense (benefit)"),
    "net_income": ("net income", "net loss", "net income (loss)"),
    "opening_cash": ("opening cash", "cash at beginning of period", "cash and cash equivalents at beginning of period"),
    "cash_from_operations": ("cash from operations", "net cash from operating activities"),
    "cash_from_investing": ("cash from investing", "net cash from investing activities"),
    "cash_from_financing": ("cash from financing", "net cash from financing activities"),
    "fx_effect": ("fx effect", "effect of exchange rate changes on cash"),
    "closing_cash": ("closing cash", "cash at end of period", "cash and cash equivalents at end of period"),
    "capex": ("capital expenditure", "capital expenditures", "cash capex", "capex"),
}
# One signed amount, no currency symbol, footnote, range, or second period column.
NUMBER = r"(?:-?(?:\d{1,12}|\d{1,3}(?:,\d{3}){1,3})(?:\.\d{1,2})?|\((?:\d{1,12}|\d{1,3}(?:,\d{3}){1,3})(?:\.\d{1,2})?\))"
LABELS = {}
for metric in FIELDS:
    for label in (metric.replace("_"," "),*ALIASES[metric]):
        LABELS[label.casefold()] = metric
PATTERNS = [(label, metric, re.compile(r"^\s*"+re.escape(label)+r"(?:\s*:\s*|\s+)("+NUMBER+r")\s*$", re.I|re.ASCII))
    for label,metric in sorted(LABELS.items(),key=lambda item:-len(item[0]))]
HELP = """Source-to-finance review · local only
Attach a small text PDF or TXT and type statement-source, or paste a single-period source passage after statement-source:
Only clearly labeled lines containing exactly one amount are proposed. For example: Total assets: 1,250
Use a single entity, period, currency and scale. No currency conversion, table-column guessing, OCR, or missing-value estimation.
All 23 required fields must be present before review. If a field has multiple candidates, choose one after comparing the source; the app never chooses automatically.
After extraction, open Review figures. Supply the entity, fiscal year, currency and scale, inspect each candidate and approve.
Source excerpts and statements are separately saved in normal local runs, not uploaded to a model. Temporary conversations cannot submit a saved financial review.
"""

def canonical_amount(raw, metric):
    if not re.fullmatch(NUMBER,raw):
        raise ValueError("Unsupported amount format")
    text=raw.replace(",","")
    if text.startswith("("):
        text="-"+text[1:-1]
    if not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,2})?",text):
        raise ValueError("Amount outside limits")
    v=Decimal(text)
    if metric in NONNEG and v<0:
        raise ValueError("Unsupported negative cost or balance")
    return format(v,"f")

def source_lines(body):
    if not isinstance(body,str) or len(body)>7500:
        raise ValueError("Use at most 7,500 characters of source")
    _, lines, pages = document_lines(body) if body.startswith("AQUA-PDF\n") else ("",body.splitlines(),[None]*len(body.splitlines()))
    if not lines or len(lines)>250:
        raise ValueError("Use 1–250 source lines")
    return lines,pages

def locate(body):
    lines,pages=source_lines(body)
    candidates={m:[] for m in FIELDS}; blocked=set(); rejected=[]
    for i,(line,page) in enumerate(zip(lines,pages),1):
        if len(line)>160 or any(ord(c)<32 and c!="\t" for c in line):
            continue
        # The label and exact numeric token are both anchored to one physical line.
        for label,metric,pattern in PATTERNS:
            match=pattern.fullmatch(line)
            if match:
                try:
                    amount=canonical_amount(match[1],metric)
                    if label in ("income tax benefit","operating loss","net loss") and Decimal(amount)>0:
                        raise ValueError("Loss or benefit needs explicit negative sign")
                except ValueError:
                    rejected.append({"line":i,"metric":metric});blocked.add(metric);break
                if len(candidates[metric])>=3:
                    blocked.add(metric);break
                candidates[metric].append([i,page,line,amount])
                break
        else:
            # A known label followed by colon or a numeric-looking amount but
            # not the exact row format is unresolved. Do not hide it behind a
            # different, well-formed candidate for the same metric.
            stripped=line.strip().casefold()
            for label,metric,_ in PATTERNS:
                if not stripped.startswith(label):
                    continue
                tail=stripped[len(label):]
                if not tail or tail[0]==":" or (tail[0].isspace() and re.match(r"[:$€£(\d+–—-]",tail.strip())):
                    blocked.add(metric)
                    rejected.append({"line":i,"metric":metric})
                    break
    for metric in blocked:
        candidates[metric]=[]
    return {"source_sha256":sha(body),"candidates":candidates,
        "blocked":sorted(blocked),"rejected":rejected[:40]}

def validate_candidate(metric, item):
    # Separate exact split-and-normalize path; never search for a nearby number.
    if not isinstance(item,list) or len(item)!=4:
        raise ValueError("Malformed candidate")
    line,page,quote,claimed=item
    if type(line) is not int or not 1<=line<=250 or (page is not None and (not isinstance(page,str) or not re.fullmatch(r"Physical PDF page [1-9]\d?",page) or int(page.split()[-1])>60)):
        raise ValueError("Malformed source location")
    if not isinstance(quote,str) or len(quote)>160 or "\n" in quote or "\r" in quote:
        raise ValueError("Malformed source line")
    pieces=quote.strip().rsplit(None,1)
    if ":" in quote:
        label,raw=quote.strip().rsplit(":",1)
    elif len(pieces)==2:
        label,raw=pieces
    else:
        raise ValueError("No unique numeric token")
    if LABELS.get(label.strip().casefold())!=metric:
        raise ValueError("Metric label mismatch")
    raw=raw.strip()
    # Validate groups separately from locate's regex.
    negative=raw.startswith("-") or (raw.startswith("(") and raw.endswith(")"))
    unsigned=raw[1:-1] if raw.startswith("(") and raw.endswith(")") else raw[1:] if raw.startswith("-") else raw
    whole,dot,dec=unsigned.partition(".")
    groups=whole.split(",")
    if not all(g.isascii() and g.isdigit() for g in groups) or (len(groups)>1 and (not 1<=len(groups[0])<=3 or any(len(g)!=3 for g in groups[1:]))):
        raise ValueError("Ambiguous number")
    digits="".join(groups)
    if len(digits)>12 or (dot and (not 1<=len(dec)<=2 or not dec.isascii() or not dec.isdigit())):
        raise ValueError("Unsupported precision")
    value=Decimal(("-" if negative else "")+digits+dot+dec)
    if (metric in NONNEG and value<0) or (label.strip().casefold() in ("income tax benefit","operating loss","net loss") and value>0) or not isinstance(claimed,str) or value!=Decimal(claimed):
        raise ValueError("Amount mismatch")
    return claimed

def verify(body, manifest):
    if dump(locate(body))!=dump(manifest):
        raise ValueError("Source candidate manifest changed")
    lines,pages=source_lines(body)
    for metric, items in manifest["candidates"].items():
        for item in items:
            line,page,quote,_=item
            if not 1<=line<=len(lines) or lines[line-1]!=quote or pages[line-1]!=page:
                raise ValueError("Source quote or page mismatch")
            validate_candidate(metric,item)
    return sha(dump(manifest))

def report(manifest):
    out=["Financial source extraction · proposals only",
        "Review source context, year, currency, scale, sign convention and accounting scope. No financial ratios calculated.",
        f"Source SHA-256: {manifest['source_sha256']}"]
    for metric,items in manifest["candidates"].items():
        label="MISSING" if not items else "REVIEW" if len(items)==1 else "AMBIGUOUS"
        if metric in manifest["blocked"]:
            label="UNRESOLVED — narrow the source"
        out.append(f"{label} · {metric}")
        for item in items:
            out.append(f"  {item[3]} · L{item[0]}"+(f" · {item[1]}" if item[1] else "")+f" · {item[2]}")
    for item in manifest["rejected"]:
        out.append(f"UNSUPPORTED ROW L{item['line']} · {item['metric']}")
    n=sum(bool(v) for v in manifest["candidates"].values())
    out.append(f"\n{n}/{len(FIELDS)} required fields have candidates. No missing amounts are set to zero. Review figures in the saved run before analysis.")
    return "\n".join(out)

def step(name,body,inputs):
    if name=="source_extract":
        return dump(locate(body))
    if name=="source_verify":
        return verify(body,json.loads(inputs["source_extract"]))
    if name=="source_report":
        if body.strip().lower() in ("help","template"):
            return HELP
        m=json.loads(inputs["source_extract"])
        if inputs["source_verify"]!=sha(dump(m)):
            raise ValueError("Candidate review not verified")
        return report(m)
    raise ValueError("Unknown extraction step")

def review_package(parent, manifest, choices, metadata):
    if not isinstance(choices,dict) or set(choices)!=set(FIELDS) or not isinstance(metadata,dict) or set(metadata)!={"entity","year","currency","scale"}:
        raise ValueError("Select all 23 fields and complete metadata")
    selection={}
    for metric in FIELDS:
        index=choices[metric]; options=manifest["candidates"][metric]
        if type(index) is not int or not 0<=index<len(options):
            raise ValueError("Missing or invalid selection: "+metric)
        item=options[index]
        validate_candidate(metric,item)
        selection[metric]=item
    return {"parent":parent,"source_sha256":manifest["source_sha256"],"metadata":metadata,"selection":selection}

def bind(package):
    if not isinstance(package,dict) or set(package)!={"parent","source_sha256","metadata","selection"} or not re.fullmatch(r"[a-f0-9]{32}",package["parent"]) or not re.fullmatch(r"[a-f0-9]{64}",package["source_sha256"]):
        raise ValueError("Malformed reviewed package")
    m=package["metadata"];selection=package["selection"]
    if set(selection)!=set(FIELDS) or set(m)!={"entity","year","currency","scale"} or type(m["year"]) is not int or not all(isinstance(m[k],str) for k in ("entity","currency","scale")):
        raise ValueError("Malformed selections or metadata")
    import csv,io
    buf=io.StringIO();w=csv.writer(buf,lineterminator="\n")
    w.writerow(["metric",m["year"]])
    for k in ("currency","scale","entity"):
        w.writerow([k,m[k]])
    for k in FIELDS:
        w.writerow([k,validate_candidate(k,selection[k])])
    text=buf.getvalue().strip()
    parse_csv(text)
    return text

def reviewed_report(package):
    lines=["\nReviewed source mapping · user-approved selections, not authenticated financial statements.",
        "Parent extraction run: "+package["parent"],"Original submitted text/manifest SHA-256: "+package["source_sha256"],
        "Entity, period, currency and scale are reviewer-supplied. Verify against the original filing."]
    for metric in FIELDS:
        line,page,quote,value=package["selection"][metric]
        lines.append(f"{metric} = {value} · source L{line}"+(f" · {page}" if page else "")+" · "+quote)
    return "\n".join(lines)
