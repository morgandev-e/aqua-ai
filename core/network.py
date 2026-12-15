"""No redirects, arbitrary hosts, cookies, retries or provider fallback."""

import json
import os
import public_web
import topic_match
from topic_match import topic_coverage
import re
import time
import unicodedata
import urllib.request as http
from contextvars import ContextVar
from urllib.parse import quote, urlencode, urlsplit


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


meter = ContextVar("meter", default=None)


class RemoteError(ValueError):
    """A remote call failed. The message carries the real cause (HTTP status, provider reason,
    timeout) with anything key-like redacted; never request headers or credentials."""

    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status, self.retry_after = status, retry_after


KEYLIKE = re.compile(r"(AIza[0-9A-Za-z_\-]{8,}|gsk_[0-9A-Za-z]{8,}|sk-[0-9A-Za-z_\-]{8,}|Bearer\s+\S+|key=[^&\s]+|[A-Za-z0-9_\-]{32,})")


def redact(text):
    return KEYLIKE.sub("[redacted]", str(text))


def _reason(err):
    """Short provider reason from an HTTP error body (JSON error.message), redacted."""
    try:
        body = json.loads(err.read(20000) or b"{}")
    except Exception:
        return ""
    e = body.get("error") if isinstance(body, dict) else None
    msg = ""
    if isinstance(e, dict):
        msg = e.get("message") or e.get("status") or e.get("code") or ""
        raw = (e.get("metadata") or {}).get("raw") if isinstance(e.get("metadata"), dict) else None
        if isinstance(raw, str) and len(str(msg)) < 40:
            msg = str(msg) + " (" + raw + ")"
    elif isinstance(e, str):
        msg = e
    text = redact(" ".join(str(msg).split()))
    return text if len(text) <= 220 else text[:220].rsplit(" ", 1)[0] + "…"


def transfer(url, stop, payload=None, headers=None, budget=12):
    if stop():
        raise InterruptedError
    start = time.monotonic()
    sample = dict(host=urlsplit(url).hostname, started=time.time(), status="failed")
    try:
        data = _send(url, stop, payload, headers, **({"budget": budget} if budget != 12 else {}))
        sample["status"] = "received"
        if payload and isinstance(data, dict):
            metrics = data.get("usageMetadata") or data.get("usage") or {}
            total = metrics.get("totalTokenCount", metrics.get("total_tokens")) if isinstance(metrics,dict) else None
            if type(total) == int and 0 <= total <= 10**9:
                sample["tokens"] = total
        return data
    except InterruptedError:
        sample["status"] = "interrupted"
        raise
    finally:
        sample["ms"] = round(1000 * (time.monotonic() - start), 2)
        if meter.get():
            meter.get()(sample)


def _send(url, stop, payload, headers, budget=12):
    if stop():
        raise InterruptedError
    req = http.Request(
        url,
        data=json.dumps(payload).encode() if payload else None,
        headers={
            "User-Agent": "AquaResearch/0.2 (local desktop tool)",
            "Accept": "application/json",
            **(headers or {}),
        },
    )
    # model calls get a longer budget (long answers); everything else keeps the 12 s cap
    end = time.monotonic() + budget
    try:
        with http.build_opener(NoRedirect()).open(req, timeout=8 if budget <= 12 else budget) as response:
            if response.status != 200 or response.url != url:
                raise RemoteError("unexpected HTTP %s or redirect" % response.status, response.status)
            data = bytearray()
            while True:
                if stop():
                    raise InterruptedError
                if time.monotonic() > end or len(data) > 600000:
                    raise RemoteError("response exceeded the %g s / 600 KB limit" % budget)
                chunk = response.read1(16384)
                if not chunk:
                    break
                data.extend(chunk)
            return json.loads(data)
    except (InterruptedError, RemoteError):
        raise
    except http.HTTPError as err:
        reason = _reason(err)
        raise RemoteError("HTTP %s %s%s" % (err.code, err.reason or "", (": " + reason) if reason else ""),
                          err.code, err.headers.get("Retry-After") if err.headers else None) from None
    except TimeoutError:
        raise RemoteError("timed out after %g s" % (8 if budget <= 12 else budget)) from None
    except http.URLError as err:
        reason = getattr(err, "reason", "")
        if isinstance(reason, TimeoutError) or "timed out" in str(reason):
            raise RemoteError("timed out after %g s" % (8 if budget <= 12 else budget)) from None
        raise RemoteError("connection failed: " + redact(reason)[:80]) from None
    except json.JSONDecodeError:
        raise RemoteError("response was not valid JSON") from None
    except Exception:
        raise ValueError("Remote request failed or exceeded limits.") from None


CROSSREF = "https://api.crossref.org/works"


def public_query(text):
    if not re.fullmatch(r"[\w ,.()'+\-]{2,120}", text):
        raise ValueError("Use a short public research topic.")
    return text


def doi_id(value):
    if not isinstance(value,str):raise ValueError("Invalid DOI.")
    doi=value.lower()
    if len(doi)>180 or not re.fullmatch(r"10\.\d{4,9}/[-a-z0-9._;()/]+",doi) or any(part in ("",".","..") for part in doi.split("/")):
        raise ValueError("Unsupported DOI identifier.")
    return doi

def record(item):
    if not isinstance(item,dict):raise ValueError("Invalid publication record.")
    doi=doi_id(item["DOI"])
    raw=item["title"]
    if not isinstance(raw,list) or not raw or not isinstance(raw[0],str):raise ValueError("Invalid title.")
    title=" ".join(raw[0].split())
    if not 4<=len(title)<=350 or any(unicodedata.category(c).startswith("C") for c in title):
        raise ValueError("Invalid title.")
    year=None
    if "issued" in item:
        issued=item["issued"]
        parts=issued["date-parts"] if isinstance(issued,dict) else None
        if not isinstance(parts,list) or not parts or not isinstance(parts[0],list) or not parts[0]:
            raise ValueError("Invalid publication date.")
        year=parts[0][0]
        if type(year) is not int or not 1<=year<=9999:raise ValueError("Invalid publication year.")
    return dict(doi=doi,title=title,year=year)

def topic_terms(body):
    return topic_match.topic_terms(public_query(body))

def checked_records(rows,body):
    if not isinstance(rows,list) or not 1<=len(rows)<=3:raise ValueError("Invalid publication record budget.")
    terms=topic_terms(body);seen=set()
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"doi","title","year"}:raise ValueError("Invalid publication artifact.")
        if r["doi"]!=doi_id(r["doi"]) or r["doi"] in seen:raise ValueError("Invalid or repeated DOI.")
        title=r["title"];year=r["year"]
        if not isinstance(title,str) or not 4<=len(title)<=350 or title!=" ".join(title.split()) or any(unicodedata.category(c).startswith("C") for c in title):
            raise ValueError("Invalid publication title.")
        if year is not None and (type(year) is not int or not 1<=year<=9999):raise ValueError("Invalid publication year.")
        if not topic_coverage(terms,title)["passes"]:raise ValueError("Publication title did not meet lexical topic coverage.")
        seen.add(r["doi"])
    return rows

def research(name, body, inputs, stop):
    if name in ("public_search","public_validate","public_report"):
        return public_web.run(name,body,inputs,stop,transfer,public_query,os.getenv("AQUA_BRAVE_KEY",""))
    if name == "web":
        terms=topic_terms(body)
        if not terms:raise ValueError("Use a substantive public research topic.")
        url = CROSSREF + "?" + urlencode(dict(query=public_query(body), rows=3))
        response = transfer(url, stop)
        message = response.get("message") if isinstance(response, dict) else None
        matches = message.get("items") if isinstance(message, dict) else None
        if not isinstance(matches, list):
            raise ValueError("Invalid publication result list.")
        rows={};conflicted=set()
        for item in matches[:3]:
            try:
                r = record(item)
            except (KeyError, TypeError, IndexError, AttributeError, ValueError):
                continue
            doi=r["doi"]
            # Conflicting metadata for the same identifier is not a tie
            # breaker. Drop the ambiguous identifier in this discovery run.
            if doi in conflicted:continue
            if doi in rows and rows[doi]!=r:
                del rows[doi];conflicted.add(doi);continue
            rows[doi]=r
        rows={doi:r for doi,r in rows.items() if topic_coverage(terms,r["title"])["passes"]}
        if not rows:
            raise ValueError("No titles met lexical topic coverage. Try a shorter topic or synonyms.")
        return json.dumps(list(rows.values()), ensure_ascii=False)
    originals=checked_records(json.loads(inputs["web"]),body)
    if name == "citations":
        checked = []
        for r in originals:
            try:
                ref = transfer(CROSSREF + "/" + quote(r["doi"], safe="/"), stop)["message"]
                if record(ref) == r:
                    checked.append(r)
            except (KeyError, TypeError, IndexError, AttributeError, ValueError):
                continue
        if not checked:
            raise ValueError("No citation passed the DOI metadata check.")
        return json.dumps(checked, ensure_ascii=False)
    if name!="evidence":raise ValueError("Unknown research operation.")
    hits=checked_records(json.loads(inputs["citations"]),body)
    if any(row not in originals for row in hits) or [originals.index(r) for r in hits]!=sorted(originals.index(r) for r in hits):
        raise ValueError("Source mismatch.")
    lines = ["### Research on " + re.sub(r"[^\w ,.-]", " ", body)]
    for i, r in enumerate(hits, 1):
        title = public_web.escaped(r["title"])
        coverage=topic_coverage(topic_terms(body),r["title"])
        matched=", ".join(public_web.escaped(t) for t in coverage["matched"])
        missing=", ".join(public_web.escaped(t) for t in coverage["missing"]) or "none"
        lines.append(
            f"{i}. {title} ({r['year'] or 'undated'}) · [DOI](https://doi.org/{quote(r['doi'], safe='/')})"
            f"\n\n   Lexical topic coverage: {len(coverage['matched'])}/{len(coverage['matched'])+len(coverage['missing'])}; matched: {matched}; missing: {missing}."
        )
    lines.append(
        f"{len(hits)} of {len(originals)} titles meeting lexical coverage matched a second Crossref lookup by DOI. Publication metadata only. Titles passed a two-thirds lexical coverage threshold (rounded up, at least one), using case-normalized words and limited English plural variants, not semantic relevance. Titles can omit terms or use them in unrelated contexts. Findings, article text, corrections, retractions and publisher credibility were not reviewed."
    )
    if len(hits) < len(originals):
        lines.append(f"{len(originals)-len(hits)} candidate(s) excluded: the second lookup did not establish matching metadata. This can reflect a mismatch, malformed response or request failure; no conclusion about the excluded publications is implied.")
    return "\n\n".join(lines)
