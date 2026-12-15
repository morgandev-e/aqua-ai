"""Inline visuals: Aqua decides when a chart helps, fetches real data, and returns a validated chart spec.

Pipeline (all model-driven, nothing about any particular topic is hard-coded here):
  1. decide  - one model call: is a visual the better answer? which tools fetch the data?
  2. fetch   - generic tools: web search / page read (Tavily) and a small allowlist of public JSON APIs.
  3. build   - one model call turns the fetched material into a compact chart spec.
  4. validate- the spec is checked, sanitized and compiled into an ECharts option (no functions, no HTML).
  5. fall back to a plain data table whenever any step cannot be trusted.
The result is Markdown: a short plain-English summary plus one fenced block (language "aqua-visual")
that the chat front end (visuals.js) turns into an interactive chart. Keys never leave this process.
"""
import contextvars
import json
import math
import os
import re
import time
import unicodedata
import urllib.request as http
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from urllib.parse import urlencode, urlsplit

import visual_checks
import visual_sources

TYPES = ("bar", "line", "pie", "scatter", "table", "timeline")
FENCE = "aqua-visual"
MAX_ROWS = 120
MAX_COLS = 8
MAX_SERIES = 6
MAX_FETCHES = 3  # what the planner may ask for
SITE_HITS = 4  # most pages kept from site-restricted searches
HARD_FETCHES = 5  # planned fetches plus the two site-restricted searches
DIGEST_BUDGET = 18000
PER_SOURCE = 3200
RESULT_LIMIT = 14500  # the run store refuses step outputs above 15000 characters

# Public JSON APIs the planner may call. Host -> short hint about what the endpoints return.
# This is a tool registry, not per-question logic: the model decides whether and how to use them.
API_HOSTS = {
    "api.coingecko.com": "crypto market data: /api/v3/coins/{id}/market_chart?vs_currency=usd&days=N&interval=daily ; /api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=10 ; /api/v3/simple/price?ids=a,b&vs_currencies=usd",
    "api.frankfurter.dev": "official currency exchange rates: /v1/latest?base=USD&symbols=EUR,JPY ; /v1/YYYY-MM-DD..YYYY-MM-DD?base=USD&symbols=EUR",
    "api.worldbank.org": "country indicators: /v2/country/{ISO3 or all}/indicator/{CODE}?format=json&date=2010:2024&per_page=100",
    "restcountries.com": "country facts: /v3.1/all?fields=name,population,area,capital ; /v3.1/region/{region}?fields=name,population ; /v3.1/name/{name}",
    "api.open-meteo.com": "weather forecast: /v1/forecast?latitude=..&longitude=..&daily=temperature_2m_max,precipitation_sum&timezone=auto",
    "archive-api.open-meteo.com": "historical weather: /v1/archive?latitude=..&longitude=..&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&daily=temperature_2m_mean",
    "en.wikipedia.org": "article text/data: /api/rest_v1/page/summary/{title} ; /w/api.php?action=query&prop=extracts&explaintext=1&titles={title}&format=json",
    "api.bls.gov": "official US labour statistics, no key: /publicAPI/v1/timeseries/data/{SERIES_ID}?startyear=YYYY&endyear=YYYY",
    "api.github.com": "public repo facts: /repos/{owner}/{repo} ; /repos/{owner}/{repo}/stats/contributors",
}


class SpecError(ValueError):
    """The chart spec cannot be trusted; the caller falls back to a table or plain text."""


# ---------------------------------------------------------------- small helpers
def clean(value, limit=160):
    """Plain text only: no control characters, no markup brackets, bounded length."""
    if not isinstance(value, str):
        value = "" if value is None else str(value)
    value = unicodedata.normalize("NFKC", value)
    value = "".join(" " if unicodedata.category(c).startswith("C") else c for c in value)
    value = value.replace("<", "").replace(">", "").replace("\\", "/").replace("`", "'")
    return " ".join(value.split())[:limit].strip()


def safe_url(value):
    """Public https URL for a citation or page read. No credentials, ports, or local-style hosts."""
    if not isinstance(value, str) or len(value) > 600 or not re.fullmatch(r"https://[A-Za-z0-9._~:/%+;=,!$&'()*?@#\[\]-]+", value):
        raise SpecError("Unsupported source URL.")
    p = urlsplit(value)
    host = (p.hostname or "").lower()
    if p.username or p.password or p.port is not None or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host):
        raise SpecError("Unsupported source URL.")
    if host.rsplit(".", 1)[-1] in {"local", "localhost", "internal", "test", "onion", "invalid", "example", "lan", "home"}:
        raise SpecError("Unsupported source URL.")
    return value.split("#", 1)[0]


def api_url(value):
    """Only approved public API hosts, https, no credentials, no redirects, bounded length."""
    url = safe_url(value)
    host = urlsplit(url).hostname.lower()
    if host not in API_HOSTS:
        raise SpecError("API host is not approved.")
    return url


def parse_json_object(text):
    """Extract the JSON object from model text. Tolerates code fences, <think> blocks and chatter; when a reasoning
    model writes braces before its answer, the last complete object wins."""
    if not isinstance(text, str):
        raise SpecError("No JSON.")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    m = re.search(r"\`\`\`(?:json)?\s*(\{.*\})\s*\`\`\`", text, re.S)
    if m:
        text = m.group(1)
    found, pos, decoder = [], 0, json.JSONDecoder()
    while True:
        start = text.find("{", pos)
        if start < 0:
            break
        try:
            data, end = decoder.raw_decode(text[start:])
        except ValueError:
            pos = start + 1
            continue
        if isinstance(data, dict) and data:
            found.append(data)
        pos = start + end
    if not found:
        raise SpecError("No JSON object.")
    return found[-1]


def number(value):
    """Parse a number the way people write it (2,882 / $1.5 / 12%). Anything else is not a number."""
    if isinstance(value, bool):
        raise SpecError("Not a number.")
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise SpecError("Not a finite number.")
        return value
    if isinstance(value, str):
        s = value.strip().replace(",", "").replace("\u2212", "-")
        s = re.sub(r"^[$€£¥]", "", s)
        s = re.sub(r"%$", "", s)
        if re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", s):
            v = float(s)
            if math.isfinite(v):
                return int(v) if v.is_integer() and abs(v) < 2 ** 53 and "." not in s and "e" not in s.lower() else v
    raise SpecError("Not a number.")


DATE_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?)?)?$")


def date_key(value):
    """Sortable (y, m, d, hh, mm) for ISO-like dates and bare years, else None."""
    if not isinstance(value, str):
        return None
    m = DATE_RE.match(value.strip())
    if not m:
        return None
    parts = [int(g) if g else 0 for g in m.groups()[:5]]
    y, mo, d = parts[0], parts[1] or 1, parts[2] or 1
    if not (1000 <= y <= 2999 and 1 <= mo <= 12 and 1 <= d <= 31):
        return None
    try:
        date(y, mo, min(d, 28))
    except ValueError:
        return None
    return (y, mo, d, parts[3], parts[4])


def is_time_axis(values):
    """ISO dates (not bare years) become a real time axis; everything else a category axis."""
    return bool(values) and all(isinstance(v, str) and re.match(r"^\d{4}-\d{2}", v.strip()) and date_key(v) for v in values)


# ---------------------------------------------------------------- spec validation
def cell(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise SpecError("Non-finite number.")
        return value
    if isinstance(value, str):
        return clean(value, 200)
    raise SpecError("Unsupported cell value.")


def validate_spec(spec, source_count=0):
    """Return a normalized, sanitized spec or raise SpecError. Never trusts model output."""
    if not isinstance(spec, dict):
        raise SpecError("Spec is not an object.")
    kind = spec.get("type")
    if kind not in TYPES:
        raise SpecError("Unknown chart type.")
    columns = spec.get("columns")
    if not isinstance(columns, list) or not 2 <= len(columns) <= MAX_COLS or not all(isinstance(c, str) and clean(c, 60) for c in columns):
        raise SpecError("Bad columns.")
    columns = [clean(c, 60) for c in columns]
    if kind == "table" and len(columns) < 1:
        raise SpecError("Bad columns.")
    rows_in = spec.get("rows")
    cap = 60 if kind == "timeline" else MAX_ROWS
    if not isinstance(rows_in, list) or not 1 <= len(rows_in) <= cap:
        raise SpecError("Bad row count.")
    rows = []
    for r in rows_in:
        if isinstance(r, dict):  # tolerate objects keyed by column name
            r = [r.get(c) for c in spec["columns"]]
        if not isinstance(r, list) or len(r) != len(columns):
            raise SpecError("Row does not match columns.")
        rows.append([cell(v) for v in r])
    out = dict(type=kind, columns=columns)
    for key, limit in (("title", 120), ("subtitle", 160), ("summary", 700), ("caveats", 400), ("asOf", 90), ("yLabel", 60), ("unit", 16)):
        if spec.get(key) not in (None, ""):
            out[key] = clean(spec[key], limit)
    if not out.get("title"):
        raise SpecError("Missing title.")
    x = spec.get("x", 0)
    if kind not in ("table",) and (type(x) is not int or not 0 <= x < len(columns)):
        raise SpecError("Bad x column.")
    if kind == "table":
        x = 0
    out["x"] = x
    ys = spec.get("y", [] if kind in ("table", "timeline") else [1])
    if isinstance(ys, int) and not isinstance(ys, bool):
        ys = [ys]
    if kind in ("table", "timeline"):
        ys = []
    if not isinstance(ys, list) or (kind not in ("table", "timeline") and not 1 <= len(ys) <= MAX_SERIES):
        raise SpecError("Bad series columns.")
    if any(type(i) is not int or not 0 <= i < len(columns) or i == x for i in ys) or len(set(ys)) != len(ys):
        raise SpecError("Bad series columns.")
    out["y"] = ys
    label = spec.get("label")
    if label is not None:
        if type(label) is not int or not 0 <= label < len(columns):
            raise SpecError("Bad label column.")
        out["label"] = label
    for i in ys:  # series values must be real numbers (or empty)
        for r in rows:
            r[i] = None if r[i] in (None, "") else number(r[i])
    if kind == "pie":
        if len(ys) != 1 or not 2 <= len(rows) <= 12:
            raise SpecError("A pie needs one series and 2-12 slices.")
        vals = [r[ys[0]] for r in rows]
        if any(v is None or v < 0 for v in vals) or sum(vals) <= 0:
            raise SpecError("Pie slices must be positive parts of one whole.")
    if kind == "scatter":
        if len(ys) != 1:
            raise SpecError("A scatter plot needs one y column.")
        for r in rows:
            r[x] = number(r[x])
    if kind == "timeline":
        if any(not isinstance(r[x], str) or not r[x] for r in rows):
            raise SpecError("Timeline entries need a date or period.")
        keys = [date_key(r[x]) for r in rows]
        if all(keys):
            rows = [r for _, r in sorted(zip(keys, rows), key=lambda t: t[0])]
    if kind == "line":
        xs = [r[x] for r in rows]
        if is_time_axis([str(v) for v in xs if v is not None]) and len(xs) == len([v for v in xs if v is not None]):
            rows.sort(key=lambda r: date_key(str(r[x])))
            out["time"] = True
    if kind in ("bar", "line", "pie") and any(r[x] is None or r[x] == "" for r in rows):
        raise SpecError("Missing category labels.")
    if kind in ("bar", "line") and all(r[i] is None for i in ys for r in rows):
        raise SpecError("No numeric values.")
    out["rows"] = rows
    base = spec.get("baseline")
    out["baseline"] = "auto" if base == "auto" and kind in ("bar", "line", "scatter") else "zero"
    ids = spec.get("sources", [])
    if not isinstance(ids, list) or any(type(i) is not int or not 1 <= i <= max(source_count, 0) for i in ids):
        ids = [i for i in ids if type(i) is int and 1 <= i <= source_count] if isinstance(ids, list) else []
    out["sources"] = sorted(set(ids))
    return out


def nice_floor(lo, hi):
    """Axis minimum for a 'zoomed' baseline that leaves visible headroom below the smallest value."""
    span = hi - lo or abs(hi) or 1
    raw = lo - span * 0.25
    mag = 10 ** math.floor(math.log10(max(abs(span), 1e-9)))
    return math.floor(raw / mag) * mag


ALLOWED_KEYS = {
    "tooltip", "trigger", "axisPointer", "type", "legend", "grid", "xAxis", "yAxis", "series", "name", "encode", "x", "y",
    "itemName", "value", "tooltip_dims", "radius", "center", "label", "show", "formatter", "position", "min", "max", "inverse",
    "boundaryGap", "scale", "showSymbol", "smooth", "dimensions", "nameLocation", "nameGap", "axisLabel", "rotate", "interval",
    "containLabel", "left", "right", "top", "bottom", "data", "dataZoom", "sampling", "emphasis", "barMaxWidth", "symbolSize",
    "itemStyle", "borderRadius", "avoidLabelOverlap", "stack", "color", "orient", "id", "dataset", "source", "sourceHeader",
    "minInterval", "splitNumber", "labelLine", "selectedMode", "filterMode", "start", "end", "xAxisIndex", "yAxisIndex",
    "labelLayout", "hideOverlap", "moveOverlap", "seriesLayoutBy", "coordinateSystem", "animation", "lineStyle", "width", "areaStyle", "opacity", "datasetIndex",
}


def check_option(node, depth=0):
    """Whitelist the compiled ECharts option: known keys only, no functions or markup."""
    if depth > 9:
        raise SpecError("Option too deep.")
    if isinstance(node, dict):
        for k, v in node.items():
            if k not in ALLOWED_KEYS:
                raise SpecError("Disallowed option key: " + str(k)[:30])
            check_option(v, depth + 1)
    elif isinstance(node, list):
        if len(node) > 400:
            raise SpecError("Option list too long.")
        for v in node:
            check_option(v, depth + 1)
    elif isinstance(node, str):
        if len(node) > 300 or "<" in node or re.match(r"\s*(function|=>|javascript:)", node, re.I):
            raise SpecError("Unsafe option string.")
    elif node is not None and not isinstance(node, (bool, int, float)):
        raise SpecError("Unsupported option value.")
    elif isinstance(node, float) and not math.isfinite(node):
        raise SpecError("Non-finite option value.")


def compile_option(spec):
    """ECharts option for bar/line/pie/scatter (data comes from the spec's columns/rows via dataset)."""
    kind, x, ys, rows, cols = spec["type"], spec["x"], spec["y"], spec["rows"], spec["columns"]
    if kind in ("table", "timeline"):
        return None
    unit = spec.get("unit", "")
    if kind == "pie":
        opt = dict(
            tooltip=dict(trigger="item"),
            legend=dict(type="scroll", bottom=0),
            series=[dict(type="pie", radius=["38%", "68%"], center=["50%", "46%"], avoidLabelOverlap=True,
                         itemStyle=dict(borderRadius=6), label=dict(show=len(rows) <= 8, formatter="{b}"),
                         encode=dict(itemName=x, value=ys[0]))],
        )
    elif kind == "scatter":
        lab = spec.get("label")
        enc = dict(x=x, y=ys[0])
        if lab is not None:
            enc.update(itemName=lab)
        xs = [r[x] for r in rows]
        yv = [r[ys[0]] for r in rows if r[ys[0]] is not None]
        opt = dict(
            tooltip=dict(trigger="item"),
            grid=dict(left=8, right=48, top=28, bottom=24, containLabel=True),
            xAxis=dict(type="value", name=cols[x], nameLocation="middle", nameGap=28, scale=True),
            yAxis=dict(type="value", name=spec.get("yLabel") or cols[ys[0]], scale=True),
            series=[dict(type="scatter", name=cols[ys[0]], encode=enc, symbolSize=11,
                         label=dict(show=lab is not None and len(rows) <= 25, formatter="{b}", position="top"),
                         labelLayout=dict(hideOverlap=True, moveOverlap="shiftY"))],
        )
        if spec["baseline"] == "zero" and xs and min(xs) >= 0 and yv and min(yv) >= 0:
            opt["xAxis"]["scale"] = False
            opt["yAxis"]["scale"] = False
    else:
        horizontal = kind == "bar" and (len(rows) > 6 or any(len(str(r[x])) > 14 for r in rows))
        vals = [r[i] for i in ys for r in rows if r[i] is not None]
        valaxis = dict(type="value", name=spec.get("yLabel") or (unit if len(ys) > 1 or not unit else cols[ys[0]]))
        if kind == "line":
            valaxis["scale"] = True
        if spec["baseline"] == "auto" and vals:
            valaxis["min"] = nice_floor(min(vals), max(vals))
            valaxis["scale"] = True
        if kind == "bar" and spec["baseline"] == "zero" and vals and min(vals) >= 0:
            valaxis["min"] = 0
        cat = dict(type="time" if spec.get("time") else "category", boundaryGap=kind == "bar", axisLabel=dict(rotate=0, interval=0 if (kind == "bar" and not horizontal and len(rows) <= 12) else "auto"))
        if kind == "bar":
            series = [dict(type="bar", name=cols[i], encode=dict(x=i if horizontal else x, y=x if horizontal else i), barMaxWidth=36,
                           itemStyle=dict(borderRadius=[0, 4, 4, 0] if horizontal else [4, 4, 0, 0])) for i in ys]
            if len(rows) <= 15 and len(ys) == 1:
                for s in series:
                    s["label"] = dict(show=True, position="right" if horizontal else "top")
        else:
            series = [dict(type="line", name=cols[i], encode=dict(x=x, y=i), showSymbol=len(rows) <= 40, smooth=False,
                           sampling="lttb") for i in ys]
        if horizontal:
            valaxis.update(nameLocation="middle", nameGap=32)
            opt_axes = dict(xAxis=valaxis, yAxis=dict(cat, inverse=True, boundaryGap=True))
        else:
            opt_axes = dict(xAxis=cat, yAxis=valaxis)
        opt = dict(tooltip=dict(trigger="axis", axisPointer=dict(type="shadow" if kind == "bar" else "line")),
                   grid=dict(left=8, right=28 if horizontal else 18, top=40 if len(ys) > 1 else 28, bottom=40 if horizontal else 16, containLabel=True),
                   series=series, **opt_axes)
        if len(ys) > 1:
            opt["legend"] = dict(top=0, type="scroll")
        if kind == "line" and len(rows) > 60:
            opt["dataZoom"] = [dict(type="inside", filterMode="none")]
    check_option(opt)
    return opt


# ---------------------------------------------------------------- fallback table
def md_cell(value):
    if value is None:
        return ""
    if isinstance(value, float):
        value = ("%.6g" % value)
    return clean(str(value), 120).replace("|", "/")


def fallback_markdown(spec_like, sources=(), reason=""):
    """A plain Markdown table from whatever sanitized rows we have. Never raises on odd shapes."""
    try:
        cols = [md_cell(clean(c, 60)) or "Value" for c in spec_like.get("columns", [])][:MAX_COLS]
        rows = []
        for r in (spec_like.get("rows") or [])[:MAX_ROWS]:
            if isinstance(r, dict):
                r = [r.get(c) for c in spec_like.get("columns", [])]
            if isinstance(r, list):
                rows.append([md_cell(v) for v in r[:len(cols)]] + [""] * (len(cols) - len(r)))
        if not cols or not rows:
            return ""
    except Exception:
        return ""
    lines = []
    title = clean(spec_like.get("title", ""), 120)
    if title:
        lines.append("**" + title + "**")
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "|".join(["---"] * len(cols)) + "|")
    for r in rows:
        lines.append("| " + " | ".join(r) + " |")
    note = TABLE_NOTE + (": " + reason if reason else ".")
    return note + "\n\n" + "\n".join(lines) + source_lines(sources)


def source_lines(sources):
    items = []
    for s in sources:
        try:
            items.append("- [" + clean(s.get("title") or s["url"], 90).replace("[", "(").replace("]", ")") + "](" + safe_url(s["url"]) + ")")
        except (SpecError, KeyError, AttributeError):
            continue
    return ("\n\nSources:\n" + "\n".join(items[:8])) if items else ""


# ---------------------------------------------------------------- tools (generic data fetchers)
def _key():
    return os.environ.get("AQUA_TAVILY_KEY") or os.environ.get("TAVILY_API_KEY") or ""


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class ApprovedRedirect(http.HTTPRedirectHandler):
    """Public data APIs sometimes redirect (trailing slash, host move); follow only to approved https hosts."""
    max_redirections = 2

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            api_url(newurl)
        except SpecError:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _request(url, stop, payload=None, headers=None, timeout=14, limit=1_500_000, follow=False):
    if stop():
        raise InterruptedError
    req = http.Request(url, data=json.dumps(payload).encode() if payload is not None else None,
                       headers={"User-Agent": "AquaVisuals/1.0 (private local assistant)", "Accept": "application/json",
                                **({"Content-Type": "application/json"} if payload is not None else {}), **(headers or {})})
    start = time.monotonic()
    host = urlsplit(url).hostname
    status = "failed"
    try:
        with http.build_opener(ApprovedRedirect() if follow else NoRedirect()).open(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise ValueError("HTTP " + str(resp.status))
            data = bytearray()
            while True:
                if stop():
                    raise InterruptedError
                if time.monotonic() - start > timeout + 6 or len(data) > limit:
                    raise ValueError("Response too large or slow.")
                chunk = resp.read1(32768)
                if not chunk:
                    break
                data.extend(chunk)
        status = "received"
        return bytes(data)
    except InterruptedError:
        status = "interrupted"
        raise
    except Exception as exc:
        code = getattr(exc, "code", None)
        why = " (response too large or too slow)" if str(exc).startswith("Response too large") else (" (HTTP " + str(code) + ")" if code else " (" + type(exc).__name__ + ")")
        raise ValueError("Request to " + str(host) + " failed" + why + ".") from None
    finally:
        try:  # show the request in the run's activity, like model calls
            from network import meter
            if meter.get():
                meter.get()(dict(host=host, started=time.time(), status=status, ms=round(1000 * (time.monotonic() - start), 2)))
        except Exception:
            pass


def interesting(text, budget):
    """Keep the passages most likely to hold data (digits, table rows), in their original order."""
    text = re.sub(r"\n{3,}", "\n\n", text or "").strip()
    if len(text) <= budget:
        return text
    chunks, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) > 300 and cur:
            chunks.append(cur)
            cur = ""
        cur += line + "\n"
    if cur:
        chunks.append(cur)
    scored = sorted(range(len(chunks)), key=lambda i: -(sum(c.isdigit() for c in chunks[i]) + 4 * chunks[i].count("|") - (0 if i else -50)))
    keep, used = set(), 0
    # A ranking table must stay contiguous from its first row: keep the first run of table chunks in order (up to 80% of the budget)
    # before the scored fill, so "the top 10" never loses rows 4-9.
    table = [c.count("|") >= 4 for c in chunks]
    first = next((i for i in range(len(chunks) - 2) if table[i] and table[i + 1] and table[i + 2]), None)
    if first is not None:
        i = first
        while i < len(chunks) and table[i] and used + len(chunks[i]) <= budget * 0.8:
            keep.add(i)
            used += len(chunks[i])
            i += 1
    for i in scored:
        if used + len(chunks[i]) > budget:
            continue
        keep.add(i)
        used += len(chunks[i])
    return "\n".join(chunks[i].strip() for i in sorted(keep))[:budget]


def search_tool(item, stop):
    key = _key()
    if not key:
        raise ValueError("Web search is not configured (no server-side Tavily key).")
    query = clean(item.get("query", ""), 200)
    if len(query) < 3:
        raise ValueError("Empty search query.")
    body = dict(query=query, search_depth="basic", max_results=5, include_raw_content="markdown", include_answer=False,
                exclude_domains=visual_sources.EXCLUDE_DOMAINS)
    site = visual_sources.valid_site(item.get("domain"))
    if site:
        body.pop("exclude_domains", None)
        body.update(include_domains=[site], search_depth="advanced", max_results=8)  # a site-restricted search ranks the right page only at this depth
    fresh = item.get("freshness")
    if fresh in ("day", "week", "month", "year"):
        body["time_range"] = fresh
    raw = _request("https://api.tavily.com/search", stop, body, {"Authorization": "Bearer " + key}, timeout=25, limit=8_000_000)
    data = json.loads(raw)
    out = []
    for r in (data.get("results") or [])[:8 if site else 5]:
        if site and isinstance(r.get("score"), (int, float)) and r["score"] < 0.3:
            continue  # a site-restricted search always returns something; keep only pages that really match
        try:
            url = safe_url(r.get("url", ""))
        except SpecError:
            continue
        text = clean_text(r.get("raw_content") or "") or clean_text(r.get("content") or "")
        snippet = clean_text(r.get("content") or "")
        out.append(dict(url=url, title=clean(r.get("title") or url, 120), text=interesting(text, PER_SOURCE), snippet=snippet[:300], site=bool(site)))
    if key in json.dumps(out):
        raise ValueError("Unsafe provider response.")
    return dict(tool="search", label="web search: " + query, sources=out)


def page_tool(item, stop):
    key = _key()
    if not key:
        raise ValueError("Page reading is not configured (no server-side Tavily key).")
    url = safe_url(item.get("url", ""))
    raw = _request("https://api.tavily.com/extract", stop, dict(urls=[url], format="markdown"), {"Authorization": "Bearer " + key}, timeout=30, limit=4_000_000)
    data = json.loads(raw)
    rows = data.get("results") or []
    if not rows:
        raise ValueError("The page could not be read.")
    r = rows[0]
    return dict(tool="page", label="page: " + url, sources=[dict(url=url, title=clean(r.get("title") or urlsplit(url).hostname, 120),
                                                                 text=interesting(clean_text(r.get("raw_content") or ""), PER_SOURCE * 2), snippet="")])


def api_tool(item, stop):
    url = api_url(item.get("url", ""))
    data = json.loads(_request(url, stop, timeout=22, limit=3_000_000, follow=True))
    return dict(tool="api", label="api: " + urlsplit(url).hostname, sources=[dict(url=url, title=urlsplit(url).hostname + " API", text=compact_json_text(data, 7000), snippet="", api=True)])


TOOLS = {"search": search_tool, "page": page_tool, "api": api_tool}


def clean_text(text):
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text or "")  # drop images
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)     # keep link text only
    text = re.sub(r"[ \t]+", " ", text)
    return "".join(c if c in "\n|" or not unicodedata.category(c).startswith("C") else " " for c in text).strip()


def _stamp(v):
    if type(v) in (int, float) and 10 ** 11 <= v <= 4 * 10 ** 12:
        d = datetime.fromtimestamp(v / 1000, timezone.utc)
        return d.strftime("%Y-%m-%d") if d.hour == 0 and d.minute == 0 else d.strftime("%Y-%m-%dT%H:%M")
    return v


def compact_json(obj, depth=0):
    """Shrink API JSON for the model: downsample long series, convert epoch-ms to dates, trim text."""
    if depth > 7:
        return "..."
    if isinstance(obj, list):
        note = None
        if len(obj) > 45:
            n = len(obj)
            idx = sorted({round(i * (n - 1) / 44) for i in range(45)})
            obj, note = [obj[i] for i in idx], "(downsampled from %d items)" % n
        items = []
        for x in obj:
            if isinstance(x, list) and len(x) == 2 and type(x[0]) in (int, float):
                items.append([_stamp(x[0]), compact_json(x[1], depth + 1)])
            else:
                items.append(compact_json(x, depth + 1))
        return items + ([note] if note else [])
    if isinstance(obj, dict):
        return {str(k)[:60]: compact_json(v, depth + 1) for k, v in list(obj.items())[:60]}
    if isinstance(obj, float):
        return float("%.7g" % obj)
    if isinstance(obj, str):
        return obj[:240]
    return obj


def compact_json_text(data, budget):
    text = json.dumps(compact_json(data), separators=(",", ":"), ensure_ascii=False)
    return text if len(text) <= budget else text[:budget] + "...(truncated)"


# ---------------------------------------------------------------- the pipeline
def today():
    return datetime.now().strftime("%Y-%m-%d")


def decide_prompt():
    hosts = "\n".join("  - " + h + ": " + d for h, d in API_HOSTS.items())
    return (
        "You are the planning stage of Aqua's inline-visuals tool. Today is " + today() + ".\n"
        "Decide whether the user's latest request is best answered with a data visual (chart, table or timeline) built from REAL, "
        "current data: rankings, comparisons, trends over time, shares of a whole, distributions, schedules or histories. "
        "Casual chat, explanations, definitions, maths, coding, writing, advice and opinions are NOT visual.\n"
        "If visual, plan how to fetch the data. Tools (max " + str(MAX_FETCHES) + " in total):\n"
        '  {"tool":"search","query":"<precise web search>","freshness":"day|week|month|year|any"}  web search that returns page text\n'
        '  {"tool":"page","url":"https://..."}  read ONE specific page; only when you are certain of an authoritative URL\n'
        '  {"tool":"api","url":"https://..."}  GET a public JSON API. Approved hosts and example endpoints:\n' + hosts + "\n"
        "If an approved API below is the publisher's own data API, use it rather than a search. Prefer one or two precise searches; add an api call only if you know the exact endpoint and parameters. "
        "Use freshness for anything that changes over time. "
        "SOURCE QUALITY: the data should come from the official or primary publisher (the governing or standards body, statistics agency, central bank, "
        "exchange, company filing or established data API that owns it), never from social media, forums or posts, and only from aggregators, listicles or blogs when nothing better exists. "
        "Name that publisher in \"publisher\" and put its name in the first search query so the official pages rank first; put its official website's domain in \"site\" (a search restricted to that site is then run for you); if you know the exact URL of the official page that holds this data (a ranking, statistics or price table, not a news item), add a page fetch of it as well.\n"
        "When figures depend on the publisher or definition (rankings, populations, market sizes, estimates), use two differently worded searches so the builder can compare sources.\n"
        'Reply with ONLY compact JSON: {"visual":true|false,"why":"short reason","want":"exact data needed: entities, metric, period, units","publisher":"official publisher of this data or empty","site":"bare domain of the publisher official website if you are sure of it, else empty","siteQuery":"3-6 plain words to search on that site, as a visitor would type them: the subject (field, place or product) plus what is measured; no dates, no operators; else empty","items":number of items the user asked for (like 5 for a top 5) or null,"fetch":[...]}'
    )


def build_prompt():
    return (
        "You turn fetched source material into ONE chart spec for Aqua's chat. Today is " + today() + ".\n"
        "Each source is tagged with its type. Prefer official or primary sources over reference works, and those over general websites; never take numbers from a social-media post when another source has them. "
        "Rules: use ONLY numbers that appear in the sources; copy them exactly (no estimating, no unit conversion, no invented rows); "
        "put the unit in \"unit\". If sources disagree, prefer official statistics bodies, the UN/World Bank/central banks/exchanges and well-sourced reference works over blogs, listicles and social posts, and say so in caveats. When several sources give different numbers for the same item, use the figures that most sources, or the most official one, agree on, and name the disagreement in caveats. "
        "State the data's as-of date or period in \"asOf\". Keep at most 25 rows unless a trend needs more (then at most 60). "
        "For a top-N or ranking request, take the rows in the source's own order and never skip one; if the excerpt may be incomplete or sources define the list differently (for example city proper vs metro area), say so in caveats.\n"
        "Use the source page that matches the request as asked: do not use a narrower category or a sub-list (for example one group or region of a larger ranking) unless the request asks for it. "
        "Pick the type that communicates best: bar (compare categories or rankings), line (trend over time or an ordered x), "
        "pie (shares of ONE whole, at most 8 slices), scatter (two numeric measures per item; x and y numeric), "
        "table (many attributes or precise values), timeline (dated events; columns like Date, Event, Detail).\n"
        "Reply with ONLY JSON of this shape:\n"
        '{"scope":"what exactly the chosen source covers: everyone, one group, one region or one period","matches":true|false,'
        '"ok":true,"type":"bar|line|pie|scatter|table|timeline","title":"...","subtitle":"optional","summary":"1-3 plain-English sentences: what the data shows, with the as-of date",'
        '"columns":["Name","Value"],"rows":[["A",1],["B",2]],"x":0,"y":[1],"label":null,"yLabel":"axis title","unit":"short unit or empty",'
        '"baseline":"zero|auto","sources":[1,2],"asOf":"e.g. March 2026 list","caveats":"data limits, conflicts, freshness"}\n'
        'x/y/label are column indexes. For table use y=[]; for timeline y=[] and x is the date column. Use baseline "auto" only when values are tightly clustered far from zero. '
        '"sources" lists the SOURCE numbers the rows came from. Set "matches" to false when the chosen source covers a narrower or different thing than the request (for example one group out of a larger ranking, or capitals when cities were asked).\n'
        'If the sources do not contain enough real data: {"ok":false,"reason":"what is missing","need":"one better web search query or empty"}'
    )


TOO_BIG = re.compile(r"\b413\b|too large|payload|context length|maximum context|too many tokens", re.I)
LIMIT = re.compile(r"Limit (\d+), Requested (\d+)")


def provider_reason(message):
    """Plain words for a failed provider chain: which free providers were tried and why each failed."""
    message = str(message or "")
    found = re.findall(r"([a-z]+/[\w./:-]+): HTTP (\d{3})", message)
    if "all approved providers failed" not in message and "cooling down" not in message and not found:
        return ""
    seen = []
    for label, code in found:
        item = "%s (%s)" % (label, {"429": "out of quota or rate limited", "503": "busy", "413": "request too large", "500": "server error"}.get(code, "HTTP " + code))
        if item not in seen:
            seen.append(item)
    return "No free provider could answer right now" + (": " + "; ".join(seen[:4]) if seen else "") + ". Please try again in a few minutes."


PER_MINUTE = re.compile(r"per minute|\bITPM\b|\bTPM\b|\bRPM\b", re.I)
RETRY_IN = re.compile(r"try again in (?:(\d+)m)?\s*(\d+(?:\.\d+)?)s", re.I)
_learned = {"budget": 0, "until": 0.0}


def patience(message):
    """Seconds worth waiting before one more try after a per-minute rate limit (0 = do not wait: daily limits, overload, anything else)."""
    message = str(message or "")
    if "429" not in message or re.search(r"per day|\bRPD\b|daily|quota", message, re.I) or not PER_MINUTE.search(message):
        return 0.0
    m = RETRY_IN.search(message)
    return min(50.0, (int(m.group(1) or 0) * 60 + float(m.group(2))) + 1.0) if m else 30.0


def shrunk(budget, message):
    """A smaller digest budget after a provider refused the request as too big (small free-tier token limits)."""
    m = LIMIT.search(message or "")
    factor = min(0.8, 0.6 * int(m.group(1)) / max(1, int(m.group(2)))) if m else 0.5
    return max(1500, int(budget * max(0.2, factor)))


def digest(sources, budget=None):
    budget = budget or DIGEST_BUDGET
    parts, used = [], 0
    for n, s in enumerate(sources, 1):
        body = s["text"] or s["snippet"]
        room = max(600, min(PER_SOURCE * 2, budget - used, int(budget * 0.45)))
        part = "SOURCE [%d] (%s) %s — %s\n%s" % (n, s.get("kind", "general website"), s["title"], s["url"], body[:room])
        parts.append(part)
        used += len(part)
        if used >= budget:
            break
    return "\n\n".join(parts)


def grounding(spec, text):
    return visual_checks.grounding(spec, text)


def render(spec, sources, tools, ms, ground, notes=()):
    cited = [dict(n=i, title=sources[i - 1]["title"], url=sources[i - 1]["url"], kind=sources[i - 1].get("kind", "")) for i in spec["sources"]] or \
            [dict(n=i, title=s["title"], url=s["url"], kind=s.get("kind", "")) for i, s in enumerate(sources[:4], 1)]
    block = {k: spec[k] for k in ("type", "title", "columns", "rows", "x", "y") if k in spec}
    for k in ("subtitle", "yLabel", "unit", "asOf", "caveats", "label", "time"):
        if k in spec:
            block[k] = spec[k]
    opt = compile_option(spec)
    if opt:
        block["option"] = opt
    if spec["baseline"] == "auto":
        block["axisNote"] = "The value axis does not start at zero."
    block.update(v=1, sources=[{k: c[k] for k in ("n", "title", "url", "kind") if k in c} for c in cited], tools=tools, ms=ms,
                 grounding=dict(checked=ground["checked"], matched=ground["matched"]))
    if notes:
        block["notes"] = list(notes)
    text = json.dumps(block, separators=(",", ":"), ensure_ascii=False)
    summary = spec.get("summary") or spec["title"]
    result = summary + "\n\n```" + FENCE + "\n" + text + "\n```"
    if len(result) > RESULT_LIMIT:
        raise SpecError("Visual too large.")
    return result


FAILED = "I tried to build a visual for this but couldn't:"
TABLE_NOTE = "Shown as a table"


def is_visual(text):
    """True for any final output of this tool (chart, table fallback, honest failure): later steps must not rewrite it."""
    return isinstance(text, str) and (("\n```" + FENCE + "\n") in text or text.startswith(FAILED) or ("\n\n" + TABLE_NOTE + ":") in text or text.startswith(TABLE_NOTE + ":"))


def passthrough(step, inputs):
    """Review/revise steps must not rewrite a validated visual."""
    if step == "review":
        return "Visual result: chart spec validated by Aqua's visuals tool; no prose edits needed."
    return inputs["answer"]


def gather(plan, stop, tools):
    fetches = [f for f in (plan.get("fetch") or []) if isinstance(f, dict) and f.get("tool") in tools][:HARD_FETCHES]
    if not fetches:
        raise ValueError("No data tool was chosen.")
    results, errors = [], []

    def run(f):
        return tools[f["tool"]](f, stop)

    with ThreadPoolExecutor(max_workers=HARD_FETCHES) as pool:
        futures = [pool.submit(contextvars.copy_context().run, run, f) for f in fetches]  # keeps the run's request meter
        for f, fut in zip(fetches, futures):
            try:
                results.append(fut.result())
            except InterruptedError:
                raise
            except SpecError as exc:
                errors.append(f["tool"] + ": " + str(exc))
            except Exception as exc:
                errors.append(f["tool"] + ": " + str(exc)[:120])
    return results, errors


def usable(model):
    """True for a real model engine: a single provider adapter, or the retry/fallback chain that wraps several."""
    return bool(getattr(model, "provider", None) or (hasattr(model, "primary") and hasattr(model, "others")))


# Words that mean "draw me something": used ONLY as a safety net when the planner could not be reached or understood,
# so an explicit chart request gets an honest message instead of a code dump or a stray number.
EXPLICIT = re.compile(r"\b(chart|graph|plot|visuali[sz]e|visuali[sz]ation|diagram|infographic|timeline)\b", re.I)


def enabled():
    return os.environ.get("AQUA_VISUALS", "on").lower() not in ("off", "0", "false", "no")


def status():
    """What the visuals tool may contact (shown in the approval text); empty when disabled."""
    if not enabled():
        return []
    return (["Tavily web search"] if _key() else []) + ["approved public data APIs"]


def maybe(request, model, stop, tools=None, generate=None):
    """Return Markdown with an inline visual, or None when this request is not a visual one.

    The model decides. Failures before the decision fall through to a normal answer; failures after it
    are reported honestly (never a made-up chart).
    """
    if not enabled() or not request.strip():
        return None
    tools = tools or TOOLS
    ask = generate or (lambda role, text, limit: model.generate(role, text, limit, stop))
    started = time.monotonic()
    explicit = bool(EXPLICIT.search(request))

    def planned(extra=""):
        try:
            return parse_json_object(ask(decide_prompt(), "User request: " + request[:600] + extra, 900)), ""
        except InterruptedError:
            raise
        except Exception as exc:
            return None, clean(str(exc), 140)

    plan, why = planned()
    if plan is None or "visual" not in plan:  # no answer or not a plan (another provider may do better): ask once more
        plan, why = planned("\nReply with the JSON object only.")
    if plan is None or "visual" not in plan:
        if explicit:
            return FAILED + " I could not get a usable plan from any free provider" + (" (" + why + ")" if why else "") + ". I would rather say so than draw numbers I can't back up."
        return None
    if plan.get("visual") is not True and explicit:
        again, _ = planned("\nThe user explicitly asked for a chart, graph, plot or table of real data. Plan one, unless this is a request to write code or to explain something.")
        plan = again if again and "visual" in again else plan
    if plan.get("visual") is not True:
        return None
    sources, labels, errors, spec_in = [], [], [], None
    context = " ".join([request, str(plan.get("want") or ""), str(plan.get("publisher") or "")] + [str(f.get("query") or "") for f in plan.get("fetch") or [] if isinstance(f, dict)])
    wanted = plan.get("items") if type(plan.get("items")) is int else None

    fresh = next((w for w in ("day", "week", "month", "year") for f in (plan.get("fetch") or []) if isinstance(f, dict) and f.get("freshness") == w), None)
    feedback, stale_tried, scope_tried, skip_gather, prefer_tried, backup = "", False, False, False, False, None
    budget = _learned["budget"] if _learned["until"] > time.monotonic() and _learned["budget"] else DIGEST_BUDGET  # reuse what a small free tier accepted a moment ago
    site = visual_sources.valid_site(plan.get("site"))
    if site:  # a search restricted to the publisher's own site, run alongside the planned fetches
        queries = []
        for q in (plan.get("siteQuery"), plan.get("want"), request):  # two phrasings: site search quality depends a lot on the words
            q = clean(str(q or ""), 100)
            if q and q.lower() not in [x.lower() for x in queries]:
                queries.append(q)
        official = [dict(tool="search", query=q, freshness="any", domain=site) for q in queries[:2]]
        plan = dict(plan, fetch=official + [f for f in (plan.get("fetch") or []) if isinstance(f, dict)][:MAX_FETCHES])

    def ranked(found):
        out, hits = [], 0
        for t in visual_sources.rank(found, context, [site] if site else ()):
            if t.get("site"):  # pages from the site-restricted searches always match something: keep the best few so they cannot crowd out other sources
                hits += 1
                if hits > SITE_HITS:
                    continue
            out.append(t)
        return out
    reason = ""
    try:
        for attempt in range(4):
            if not skip_gather:
                results, errs = gather(plan, stop, tools)
                errors += errs
                for r in results:
                    labels.append(r["label"])
                    for s in r["sources"]:
                        if all(s["url"] != t["url"] for t in sources):
                            sources.append(s)
                if not sources and "search" in tools and not any(f.get("tool") == "search" for f in (plan.get("fetch") or [])):
                    # the chosen data tools all failed: fall back to a plain web search for the same need
                    results, errs = gather(dict(plan, fetch=[dict(tool="search", query=str(plan.get("want") or request)[:200], freshness="any")]), stop, tools)
                    errors += errs
                    for r in results:
                        labels.append(r["label"])
                        sources.extend(r["sources"])
                if sources and attempt == 0 and not any(t["tier"] >= 3 for t in ranked(sources)) and "search" in tools:
                    # nothing official yet: one more search aimed at the publisher itself
                    who = clean(str(plan.get("publisher") or ""), 80)
                    more = dict(tool="search", query=(who + " " if who else "official statistics ") + clean(str(plan.get("want") or request), 150), freshness="any")
                    try:
                        results, errs = gather(dict(plan, fetch=[more]), stop, tools)
                        errors += errs
                        for r in results:
                            labels.append(r["label"])
                            sources.extend(x for x in r["sources"] if all(x["url"] != t["url"] for t in sources))
                    except InterruptedError:
                        raise
                    except Exception:
                        pass
            skip_gather = False
            sources = ranked(sources)
            if not sources:
                reason = "I could not fetch any data (" + "; ".join(errors)[:200] + ")."
                break
            def mkprompt():
                return "User request: " + request[:600] + "\nWhat is needed: " + clean(str(plan.get("want", "")), 300) + feedback + "\n\n" + digest(sources, budget)
            prompt = mkprompt()
            raw, bad_json, transient = None, 0, 0
            while raw is None and bad_json < 2:
                try:
                    raw = parse_json_object(ask(build_prompt(), prompt + ("\n\nYour previous reply was not valid JSON. Reply with ONLY the JSON object." if bad_json else ""), 4500))
                except SpecError:
                    bad_json += 1
                except InterruptedError:
                    raise
                except Exception as exc:
                    if TOO_BIG.search(str(exc)) and budget > 1500:  # a free tier refused the size: rebuild the same request smaller
                        budget = shrunk(budget, str(exc))
                        _learned.update(budget=budget, until=time.monotonic() + 600)
                        prompt = mkprompt()
                        continue
                    if transient:  # one patient retry for a busy provider (rate limit / overload), then report honestly
                        if backup:
                            raw = False
                            break
                        raise
                    transient = 1
                    for _ in range(int(4 * max(2.0, patience(str(exc))))):
                        if stop():
                            raise InterruptedError
                        time.sleep(0.25)
            if backup and (not raw or raw.get("ok") is False or raw.get("matches") is False):
                spec_in, sources = backup  # the official-only rebuild did not work out: keep the first chart as it was
                break
            if raw is None:
                reason = "The chart description from the model was not valid."
                break
            if raw.get("ok") is False:
                reason = clean(str(raw.get("reason", "The sources did not contain enough data.")), 400)
                need = clean(str(raw.get("need", "")), 200)
                if attempt < 2 and need:
                    plan = dict(plan, fetch=[dict(tool="search", query=need, freshness="any")])
                    continue
                break
            spec_in = raw
            if raw.get("matches") is False and not scope_tried and attempt < 2:
                # the builder itself says the chosen page covers a narrower or different thing than was asked: drop those pages and rebuild
                scope_tried, skip_gather = True, True
                bad = {sources[i - 1]["url"] for i in (raw.get("sources") or []) if type(i) is int and 1 <= i <= len(sources)}
                left = [t for t in sources if t["url"] not in bad]
                if left:
                    feedback = "\nA page covering only " + clean(str(raw.get("scope") or "a narrower category"), 120) + " was removed because it is not what the request asks for. Use the remaining sources.\n"
                    sources = left
                    spec_in = None
                    continue
            try:
                stale = visual_checks.stale_text(validate_spec(raw, len(sources)), fresh)
            except SpecError:
                stale = ""
            if stale and not stale_tried and attempt < 2:  # confirmed by code: older than the question implies. One retry for fresher data.
                stale_tried = True
                feedback = "\nYour previous chart was " + stale + ", which is out of date. Use the most recent data in the sources; if they only hold older data, reply ok:false with a better search query in need.\n"
                plan = dict(plan, fetch=[dict(tool="search", query=clean(str(plan.get("want") or request), 150) + " " + datetime.now().strftime("%B %Y"), freshness="month")])
                continue
            if not prefer_tried and not backup and attempt < 3:
                used = [sources[i - 1]["tier"] for i in (raw.get("sources") or []) if type(i) is int and 1 <= i <= len(sources)]
                official = [t for t in sources if t["tier"] >= 3 and len(t.get("text") or "") >= 500 and visual_sources.density(t["text"]) >= 6]
                if used and max(used) < 3 and official:
                    # an official page with real data was fetched but the builder chose a lesser source: rebuild from the official ones only, keep the first chart if that fails
                    prefer_tried, skip_gather, backup = True, True, (raw, list(sources))
                    sources = official
                    feedback = "\nOnly official or primary sources are shown this time. Build the chart from them if they hold the data; otherwise reply ok:false.\n"
                    spec_in = None
                    continue
            break
    except InterruptedError:
        raise
    except Exception as exc:
        reason = provider_reason(exc) or "Something went wrong while building the visual (" + clean(str(exc), 120) + ")."
    ms = round(1000 * (time.monotonic() - started))
    if spec_in is not None:
        try:
            spec = validate_spec(spec_in, len(sources))
            ground = grounding(spec, digest(sources)) if spec["y"] else dict(checked=0, matched=0)
            cited = [sources[i - 1] for i in spec["sources"]] or sources[:4]
            notes = visual_checks.run(spec, ground, wanted, visual_sources.note_for(cited), fresh)
            ms = round(1000 * (time.monotonic() - started))
            return render(spec, sources, sorted({t.split(":")[0] for t in labels}), ms, ground, notes)
        except SpecError as exc:
            table = fallback_markdown(spec_in, [sources[i - 1] for i in spec_in.get("sources", []) if isinstance(i, int) and 1 <= i <= len(sources)] or sources[:3],
                                      "the chart spec failed validation (" + str(exc)[:80] + ")")
            if table:
                return (clean(str(spec_in.get("summary", "")), 600) + "\n\n" if spec_in.get("summary") else "") + table
            reason = "The chart spec failed validation (" + str(exc)[:80] + ")."
    reason = (reason or "no usable data was found").rstrip()
    if len(reason) >= 400:
        reason = reason.rsplit(" ", 1)[0] + "…"
    reason = reason if reason[-1] in ".…!?)" else reason + "."
    return (FAILED + " " + reason +
            " I would rather say so than draw numbers I can't back up." + source_lines(sources[:4]))
