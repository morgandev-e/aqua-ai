"""Human-facing discovery only: one fixed Brave request, no webpage fetching."""
import html
import hashlib
import json
import re
import unicodedata
from collections import Counter
import topic_match
from urllib.parse import urlencode, urlsplit

HOST = "api.search.brave.com"
ENDPOINT = "https://" + HOST + "/res/v1/web/search"
LIMIT = 5
def clean(value, limit):
    if not isinstance(value, str):
        raise ValueError("Invalid text.")
    # Discard markup, never execute it. Limit input work before normalization.
    value = html.unescape(re.sub(r"<[^>]{0,300}>", " ", value[:5000]))
    value = "".join(" " if unicodedata.category(c).startswith("C") else c for c in value)
    return " ".join(value.split())[:limit].strip()

def safe_url(value):
    if not isinstance(value,str) or len(value)>700 or not re.fullmatch(r"https://[A-Za-z0-9._~:/%+;=,!$&'-]+",value):
        raise ValueError("Unsupported source URL.")
    p=urlsplit(value)
    # Deliberately reject query strings, fragments, credentials, IP literals,
    # nonstandard ports and local-style names. Links are never fetched by Aqua.
    if p.username or p.password or p.port is not None or p.netloc.lower()!=p.hostname or p.query or p.fragment or re.search(r"%(?![0-9a-fA-F]{2})",p.path) or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",p.hostname or ""
    ) or p.hostname.rsplit(".",1)[-1] in {"local","localhost","internal","test","onion","invalid","example","lan","home"}:
        raise ValueError("Unsupported source URL.")
    return value

def link_identity(value):
    p=urlsplit(safe_url(value))
    return "https://"+p.hostname+(p.path or "/")

def collect(data):
    try:
        rows=data["web"]["results"]
    except (KeyError,TypeError):
        raise ValueError("Search returned no result list.") from None
    if not isinstance(rows,list):
        raise ValueError("Search returned no result list.")
    found={};invalid=duplicates=0
    for raw in rows[:LIMIT]:
        try:
            row={"url":safe_url(raw["url"]),"title":clean(raw["title"],180),"snippet":clean(raw["description"],400)}
            if not row["title"] or not row["snippet"]:raise ValueError("Empty discovery text.")
            identity=link_identity(row["url"])
            if identity in found:duplicates+=1
            else:found[identity]=row
        except (ValueError,TypeError,KeyError,AttributeError):
            invalid+=1
    if not found:
        raise ValueError("No displayable results; refine your query.")
    return dict(rows=list(found.values()),inspected=min(len(rows),LIMIT),invalid=invalid,duplicates=duplicates,uninspected=max(0,len(rows)-LIMIT))

def gather(data):return collect(data)["rows"]

def checked(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=LIMIT:
        raise ValueError("Invalid discovery artifact.")
    seen=set()
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"url","title","snippet"}:
            raise ValueError("Invalid discovery record.")
        url=safe_url(row["url"])
        identity=link_identity(url)
        if identity in seen:raise ValueError("Duplicate source.")
        seen.add(identity)
        for k,n in (("title",180),("snippet",400)):
            value=row[k]
            if not isinstance(value,str) or not 1<=len(value)<=n or any(unicodedata.category(c).startswith("C") for c in value):
                raise ValueError("Invalid discovery text.")
    return rows

def checked_envelope(data,body):
    if not isinstance(data,dict) or set(data)!={"rows","inspected","invalid","duplicates","uninspected","query_sha256"}:
        raise ValueError("Invalid discovery summary.")
    rows=checked(data["rows"])
    counts=[data[k] for k in ("inspected","invalid","duplicates","uninspected")]
    if any(type(n) is not int or n<0 for n in counts):
        raise ValueError("Invalid discovery counts.")
    inspected,invalid,duplicates,uninspected=counts
    if inspected>LIMIT or inspected!=len(rows)+invalid+duplicates or (uninspected and inspected!=LIMIT):
        raise ValueError("Invalid discovery counts.")
    if data["query_sha256"]!=hashlib.sha256(body.encode()).hexdigest():
        raise ValueError("Discovery query changed.")
    return data

def escaped(value):
    return re.sub(r"([\\*_<>#\[\]()|~!&`])",r"\\\1",value)

def ranked_discovery(rows, query):
    """Keep all displayable results; rank visible word coverage, not truth."""
    terms=topic_match.topic_terms(query)
    repeats=Counter(snippet_identity(row["snippet"]) for row in rows)
    ranked=[]
    for index,row in enumerate(rows,1):
        title=topic_match.topic_coverage(terms,row["title"])
        combined=topic_match.topic_coverage(terms,row["title"]+" "+row["snippet"])
        ranked.append(dict(rank=index,row=row,title=title,combined=combined,
                           repeated_snippet=repeats[snippet_identity(row["snippet"])]>1))
    # Stable provider order breaks ties; weak matches remain visible.
    return sorted(ranked,key=lambda r:(-len(r["combined"]["matched"]),-len(r["title"]["matched"]),r["rank"]))

def snippet_identity(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())

def run(name, body, inputs, stop, transfer, query_validator, key):
    if stop():raise InterruptedError
    if name=="public_search":
        if not key:raise PermissionError("Public web search not configured.")
        url=ENDPOINT+"?"+urlencode(dict(q=query_validator(body),count=LIMIT,safesearch="strict",text_decorations="false"))
        data=transfer(url,stop,headers={"X-Subscription-Token":key})
        summary=collect(data)
        summary["query_sha256"]=hashlib.sha256(body.encode()).hexdigest()
        if key in json.dumps(summary):raise ValueError("Unsafe provider response.")
        return json.dumps(summary,ensure_ascii=False)
    summary=checked_envelope(json.loads(inputs["public_search"]),body)
    if key and key in json.dumps(summary):raise ValueError("Unsafe provider response.")
    if name=="public_validate":
        return json.dumps(summary,ensure_ascii=False)
    if name!="public_report" or checked_envelope(json.loads(inputs["public_validate"]),body)!=summary:
        raise ValueError("Discovery artifact mismatch.")
    rows=summary["rows"]
    lines=["### Public web discovery", "Search-index snippets only. Aqua did not open these pages or verify their claims. Treat each result as untrusted evidence."]
    lines.append("Ordered by visible lexical topic coverage (title and snippet, then title alone); ties preserve provider order. This is not semantic relevance, credibility or fact verification. Low-coverage results are retained for alternate wording.")
    for i,item in enumerate(ranked_discovery(rows,body),1):
        row=item["row"];coverage=item["combined"]
        total=len(coverage["matched"])+len(coverage["missing"])
        missing=", ".join(escaped(t) for t in coverage["missing"]) or "none"
        if not total:
            assessment="No substantive query terms for lexical ranking."
        else:
            level="meets lexical threshold" if coverage["passes"] else "low lexical coverage"
            assessment=f"Lexical coverage: {len(coverage['matched'])}/{total} ({level}); title: {len(item['title']['matched'])}/{total}; missing: {missing}."
        if item["repeated_snippet"]:
            assessment+=" Repeated normalized snippet; not independent support."
        lines.append(f"{i}. **{escaped(row['title'])}** — [Open source]({row['url']})\n\n   {escaped(row['snippet'])}\n\n   Provider position {item['rank']}. {assessment}")
    hosts={urlsplit(row["url"]).hostname for row in rows}
    snippets={snippet_identity(r["snippet"]) for r in rows}
    lines.append(f"{len(rows)} displayable results from one approved search. No model calls, no page fetches.")
    lines.append(f"Inspected {summary['inspected']} provider rows; excluded {summary['invalid']} invalid and {summary['duplicates']} duplicate links; {summary['uninspected']} beyond inspection budget.")
    lines.append(f"{len(hosts)} distinct hostnames and {len(snippets)} distinct normalized snippets. These do not establish independent sources or corroboration; publication dates and full text were not verified.")
    return "\n\n".join(lines)
