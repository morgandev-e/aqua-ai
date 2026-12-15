"""Data-only tools. Never import, evaluate or execute a user's code."""

import csv
import io
import json
import math
import re
from decimal import Decimal
from fractions import Fraction
from html import escape

from catalog import RECORDS


def reconcile(body, independent=False):
    rows = list(csv.reader(io.StringIO(body), strict=True))
    if (
        not 2 <= len(rows) <= 501
        or not 1 <= len(rows[0]) <= 32
        or any(len(r) != len(rows[0]) for r in rows)
    ):
        raise ValueError("Expected a header and 1–500 equal-width CSV rows, up to 32 columns.")
    header = [h.strip() for h in rows[0]]
    if not all(header) or len(set(header)) != len(header):
        raise ValueError("Use unique, nonempty column names.")
    totals = []
    for name, col in zip(header, zip(*rows[1:])):
        cells = [c.strip() for c in col]
        numeric = [bool(re.fullmatch(r"[-+]?\d{1,12}(?:\.\d{1,8})?", c)) for c in cells]
        if not any(numeric):
            continue
        if not all(numeric):
            raise ValueError("Mixed or missing values in a numeric column.")
        if independent:
            n = sum(map(Fraction, cells))
            value = Decimal(n.numerator) / Decimal(n.denominator)
        else:
            value = sum(map(Decimal, cells))
        totals.append(name + " = " + format(value.normalize() if value else Decimal(0), "f"))
    if not totals:
        raise ValueError("No complete numeric column found.")
    return f"{len(rows) - 1} rows · {len(totals)} numeric columns\n" + "\n".join(totals)


def infer(body, independent=False):
    parts = body.lower().rstrip("?").split(".")
    pairs = [re.fullmatch(r"\s*all (\w+) are (\w+)\s*", x) for x in parts[:-1]]
    goal = re.fullmatch(r"\s*are all (\w+) (\w+)", parts[-1])
    if not all(pairs) or not goal:
        raise ValueError(
            "Use “All cats are mammals. All mammals are animals. Are all cats animals?”"
        )
    edges = {m.groups() for m in pairs}
    start, end = goal.groups()
    if independent:
        # Backward proof from the conclusion, independent of the forward path.
        known = {end}
        for _ in pairs:
            known.update({a for a, b in edges if b in known})
        return start in known
    queue = [[start]]
    seen = {start}
    for path in queue:
        if path[-1] == end:
            return "Yes. " + " → ".join(path)
        for a, b in sorted(edges):
            if path[-1] == a and b not in seen:
                queue.append(path + [b])
                seen.add(b)
    return "Unknown. The premises do not establish that conclusion."


def distance(nums, independent=False):
    a, b, c, d = map(math.radians, nums)
    if independent:

        def xyz(x, y):
            return (math.cos(x) * math.cos(y), math.cos(x) * math.sin(y), math.sin(x))

        return 12742 * math.asin(min(1, math.dist(xyz(a, b), xyz(c, d)) / 2))
    v = math.sin((a - c) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((b - d) / 2) ** 2
    return 12742 * math.asin(min(1, math.sqrt(v)))


def verify(kind, body, out):
    if kind == "logic":
        if out.startswith("Yes.") != infer(body, True):
            raise ValueError("Backward proof disagreed.")
        return "Forward and backward entailment agree"
    if kind == "table":
        if reconcile(body, True) != out:
            raise ValueError("Fraction totals disagree.")
        return "All totals checked with rational arithmetic"
    nums = list(map(float, body.replace(",", " ").replace(";", " ").split()))
    if kind == "map":
        pairs = sorted(zip(nums[::2], nums[1::2]), reverse=True)
        if [line.strip() for line in out.splitlines()[1:]] != [f"● {x:g}, {y:g}" for x, y in pairs]:
            raise ValueError("Map points disagree.")
        if len(nums) == 4 and f"{distance(nums, True):.2f} km" not in out.splitlines()[0]:
            raise ValueError("Distance check failed.")
        return "Coordinate order checked" + (" · chord distance agrees" if len(nums) == 4 else "")
    lines = out.splitlines()
    scale = max(map(abs, nums)) or 1
    if len(lines) != len(nums) or any(
        not l.startswith(f"{v:g} ") or abs(l.count("█") - abs(v) * 30 / scale) > 0.500001
        for l, v in zip(lines, nums)
    ):
        raise ValueError("Scale check failed.")
    return "Bar lengths checked against input magnitudes"


def project(name, body, inputs):
    if name == "brief":
        return json.dumps(
            dict(
                theme="dark" if "dark" in body.lower() else "light",
                operations=["+", "−", "×", "÷"],
                scope="Offline two-number calculator",
            )
        )
    if name == "patterns":
        spec = json.loads(inputs["brief"])
        ids = ["03-06", "03-07"]
        return (
            spec["scope"]
            + " · Local design references\n"
            + "\n".join(
                r["id"] + " " + r["name"] + " · " + r["purpose"] for r in RECORDS if r["id"] in ids
            )
        )
    if name == "design":
        spec = json.loads(inputs["brief"])
        return json.dumps(
            dict(
                palette=["#101d28", "#e7faf9", "#1c3546"]
                if spec["theme"] == "dark"
                else ["#f2f8f8", "#122f38", "#ffffff"],
                options=spec["operations"],
            )
        )
    if name == "build":
        spec = json.loads(inputs["design"])
        bg, ink, panel = spec["palette"]
        options = "".join("<option>" + op + "</option>" for op in spec["options"])
        notes = (
            "<details><summary>Design references</summary>"
            + escape(inputs["patterns"])
            + "</details>"
            if "patterns" in inputs
            else ""
        )
        return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none'">
<title>Aqua · Calculator</title><style>
body{{background:{bg};color:{ink};font:16px system-ui;margin:0;padding:6vh 5vw}}
main{{max-width:410px;margin:auto;padding:28px;background:{panel};border-radius:24px;box-shadow:0 15px 45px #0b35480c}}
small{{letter-spacing:.19em;font-weight:700}}label,input,select,button,output{{display:block;width:100%;box-sizing:border-box}}
input,select,button{{border:1px solid #829697;padding:12px;border-radius:10px;background:{bg};color:{ink};font:inherit;margin:5px 0 16px}}
button{{cursor:pointer;background:#006e75;color:white;border:none}}output{{font-size:26px;overflow-wrap:anywhere}}details{{font-size:14px;margin-top:20px;white-space:pre-wrap}}
</style><main><small>AQUA / 01</small><h1>Calculator</h1><form>
<label>First number<input name="x" type="number" step="any" required></label>
<label>Operation<select name="op">{options}</select></label>
<label>Second number<input name="y" type="number" step="any" required></label>
<button>Calculate</button><output aria-live="polite"></output></form>{notes}</main>
<script>
document.querySelector('form').onsubmit=function(e){{
 e.preventDefault()
 const a=Number(this.elements.x.value),b=Number(this.elements.y.value),op=this.elements.op.value
 const value={{'+':a+b,'−':a-b,'×':a*b,'÷':a/b}}[op]
 this.querySelector('output').textContent=Number.isFinite(value)?String(Number(value.toPrecision(13))):'Undefined result'
}}
</script></html>"""
    html = inputs["build"]
    if name == "tests":
        if (
            html.count("<label>") != 3
            or html.count("<option>") != 4
            or 'aria-live="polite"' not in html
            or "Number.isFinite(value)" not in html
            or "form-action 'none'" not in html
            or "src=" in html
        ):
            raise ValueError("Artifact acceptance criteria failed.")
        return "Structure checked · 3 labels, 4 operators, live output, finite result guard, offline form"
    if not inputs["access"].startswith("No missing") or not inputs["tests"].startswith(
        "Structure checked"
    ):
        raise ValueError("Artifact checks failed.")
    return html


def document_terms(question):
    """Deterministic lexical query tokens before the twelve-token cap."""
    terms = list(
        dict.fromkeys(
            w
            for w in re.findall(r"\w+", question.lower())
            if (len(w) > 2 or w.isdecimal())
            and w
            not in {
                "the",
                "and",
                "what",
                "which",
                "where",
                "when",
                "who",
                "how",
                "does",
                "this",
                "that",
                "file",
                "document",
                "pdf",
                "from",
                "about",
                "was",
                "were",
                "did",
                "can",
                "you",
                "please",
                "much",
                "many",
                "are",
            }
        )
    )
    return terms


def evidence(body, limit):
    """Line-level extraction. A file is always data, even if it includes fenced code."""
    import document_rank
    question, lines, page_map = document_lines(body)
    terms = document_terms(question)[:12]
    if terms:
        picks = document_rank.select(lines, page_map, terms, limit, multiple=True)
    else:
        picks = sorted(
            (i for i, l in enumerate(lines) if l.strip() ),
            key=lambda i: (bool(re.search(r"\d", lines[i])), len(set(lines[i].split()))),
            reverse=True,
        )[:limit]
        picks = [(i,0) for i in picks]
    rows = []
    for i,start in sorted(picks):
        line = lines[i]
        page = page_map[i]
        rows.append(
            f"L{i + 1}"
            + (f" · {page}" if page else "")
            + f" · offset {start} · "
            + line[start : start + 260]
        )
    if not rows:
        raise ValueError("No readable evidence.")
    return "\n".join(rows)


def document_lines(body):
    if body.startswith("AQUA-PDF\n"):
        obj = json.loads(body.split("\n", 1)[1])
        if not isinstance(obj, dict) or set(obj) != {"question", "pages", "total"}:
            raise ValueError("Malformed PDF manifest")
        question, pages, total = obj["question"], obj["pages"], obj["total"]
        if not isinstance(question, str) or len(question) > 1000 or type(total) is not int or not 1 <= total <= 60 or not isinstance(pages, list) or len(pages) != total:
            raise ValueError("Incomplete PDF manifest")
        lines, page_map = [], []
        for i, page in enumerate(pages, 1):
            if not isinstance(page, dict) or set(page) != {"physical", "label", "text"} or type(page["physical"]) is not int or page["physical"] != i or not isinstance(page["text"], str):
                raise ValueError("Invalid physical page sequence")
            label = page["label"]
            if label is not None and (not isinstance(label, str) or len(label) > 100):
                raise ValueError("Invalid printed label")
            page_lines = page["text"].splitlines()
            lines.extend(page_lines)
            page_map.extend([f"Physical PDF page {i}"] * len(page_lines))
        return question, lines, page_map
    question, content = unpack(body)
    lines = content.splitlines()
    # A line saying "Page 27" is ordinary content, not trusted page metadata.
    return question, lines, [None] * len(lines)


def unpack(body):
    if body.startswith("AQUA-PDF\n"):
        question, lines, _ = document_lines(body)
        return question, "\n".join(lines)
    if body.startswith("AQUA-DOC\n"):
        _, question, content = body.split("\n", 2)
        return question, content
    return "", body


def check_spans(body, spans):
    _, lines, page_map = document_lines(body)
    if not spans.strip():
        raise ValueError("Missing citation")
    previous = (-1,0)
    citations=[]
    for row in spans.splitlines():
        m = re.fullmatch(r"L([1-9][0-9]{0,5})(?: · (Physical PDF page [1-9][0-9]?))? · offset (0|[1-9][0-9]{0,5}) · (.{1,260})", row)
        if not m:
            raise ValueError("Invalid citation.")
        line, page, offset, quote = m.groups()
        i = int(line) - 1
        start = int(offset)
        if not (0<=i<len(lines)) or i<previous[0] or (i==previous[0] and start<previous[1]) or quote != lines[i][start:start+260]:
            raise ValueError("Source mismatch or overlapping/out-of-order citation.")
        previous = (i,start+len(quote))
        if page != page_map[i]:
            raise ValueError("Page mismatch.")
        citations.append((i,start,start+len(quote)))
    return citations


def document_coverage(body, spans):
    """Lexical completeness of verified source intervals, not claim support."""
    import document_rank
    question,lines,pages=document_lines(body)
    citations=check_spans(body,spans)
    all_terms=document_terms(question)
    terms=all_terms[:12]
    coverage=document_rank.coverage(lines,pages,terms,citations)
    coverage["omitted_terms"]=len(all_terms)-len(terms)
    return coverage

def coverage_report(coverage):
    status=coverage["status"]
    lines=["Lexical evidence coverage: "+status.replace("_"," ").upper()]
    if coverage["terms"]:
        lines.append(f"Query tokens visible in excerpts: {len(coverage['visible'])}/{len(coverage['terms'])}")
        if coverage["not_selected"]:lines.append("Present in extracted text but not visible in selected excerpts: "+", ".join(coverage["not_selected"]))
        if coverage["not_found"]:lines.append("Not matched in extracted text: "+", ".join(coverage["not_found"]))
        if status=="distributed_matches":lines.append("Matches occur in separate passages; no single verified contiguous block contains all query tokens.")
        audit=coverage["page_audit"]
        if audit is not None:
            def page_sample(items):
                shown=", ".join(p.removeprefix("Physical PDF page ") for p in items[:8]) or "none"
                return shown+(f" (+{len(items)-8} more)" if len(items)>8 else "")
            lines.append(f"Physical PDF page audit: {audit['matching_pages']} page(s) match at least one query token; {len(audit['full_pages'])} contain all retained tokens in extracted text (not necessarily together).")
            lines.append("Pages with all tokens in verified excerpts: "+page_sample(audit["selected_full_pages"]))
            lines.append("Full-token pages without full excerpt coverage: "+page_sample(audit["unrepresented_full_pages"]))
        lines.append("Visible tokens by verified excerpt:")
        for span in coverage["excerpt_matches"]:
            tokens=", ".join(span["terms"]) or "none (context only)"
            lines.append(f"L{span['line']} offset {span['offset']}: {tokens}")
    else:lines.append("No retained lexical query tokens; excerpts are an overview only.")
    if coverage["omitted_terms"]:lines.append(f"Query budget: {coverage['omitted_terms']} additional tokens not evaluated.")
    lines.append("Token coverage is not entailment, source authenticity, OCR completeness, or an answer.")
    return "\n".join(lines)
