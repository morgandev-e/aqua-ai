"""Deterministic checks on a validated chart spec: order, duplicates, totals and shares, requested item count and
source-vs-number matching. Only things the code itself can confirm are returned; no model is involved and no
model opinion is ever shown as a warning. Each note is {"level": "warn"|"info", "text": str}.
"""
import re
from datetime import datetime

MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
SCALES = ((1e12, "trillion"), (1e9, "billion"), (1e6, "million"), (1e3, "thousand"))


def fmt(v):
    return ("{:,.0f}".format(v) if float(v).is_integer() else "{:,.4g}".format(v))


def note(level, text):
    return dict(level=level, text=text[:240])


def values(spec, i):
    return [r[i] for r in spec["rows"]]


def order_note(spec):
    """A ranking that is sorted except for a row or two: say exactly which rows break the order."""
    if spec["type"] not in ("bar", "pie") or not spec["y"]:
        return None
    y, x = spec["y"][0], spec["x"]
    rows = [r for r in spec["rows"] if r[y] is not None]
    n = len(rows)
    if n < 5:
        return None
    desc = [i for i in range(n - 1) if rows[i][y] < rows[i + 1][y]]
    asc = [i for i in range(n - 1) if rows[i][y] > rows[i + 1][y]]
    bad, direction = (desc, "falling") if len(desc) <= len(asc) else (asc, "rising")
    other = len(asc) if bad is desc else len(desc)
    if not 1 <= len(bad) <= max(1, (n - 1) // 5) or other < 3 * len(bad):
        return None
    i = bad[0]
    a, b = rows[i], rows[i + 1]
    return note("info", "Rows are mostly in %s order, but %s (%s) is listed after %s (%s)." % (direction, b[x], fmt(b[y]), a[x], fmt(a[y])))


def duplicate_note(spec):
    if spec["type"] not in ("bar", "pie", "table") and not (spec["type"] == "line" and not spec.get("time")):
        return None
    seen, dup = {}, []
    for r in spec["rows"]:
        key = re.sub(r"\s+", " ", str(r[spec["x"]]).strip().lower())
        if key and key in seen and key not in dup:
            dup.append(key)
        seen[key] = 1
    if not dup:
        return None
    names = [str(r[spec["x"]]) for r in spec["rows"] if re.sub(r"\s+", " ", str(r[spec["x"]]).strip().lower()) in dup]
    return note("warn", "Listed more than once: " + ", ".join(sorted(set(names))[:3]) + ".")


def share_note(spec):
    if spec["type"] != "pie":
        return None
    total = sum(values(spec, spec["y"][0]))
    if "%" in (spec.get("unit") or "") and total > 100.5:
        return note("warn", "The slices add up to %s%%, which is more than 100%%." % fmt(round(total, 2)))
    return None


def total_note(spec):
    if spec["type"] not in ("bar", "table", "pie") or not spec["y"]:
        return None
    y, x = spec["y"][0], spec["x"]
    rows = [r for r in spec["rows"] if r[y] is not None]
    totals = [r for r in rows if re.match(r"^\s*(grand total|overall total|total|sum|combined)\b", str(r[x]), re.I)]
    rest = [r for r in rows if r not in totals]
    if len(totals) != 1 or len(rest) < 2:
        return None
    t, s = totals[0][y], sum(r[y] for r in rest)
    if t and abs(s - t) / abs(t) > 0.02:
        return note("warn", "The rows add up to %s but the total row says %s." % (fmt(s), fmt(t)))
    return None


def count_note(spec, wanted):
    if type(wanted) is not int or not 2 <= wanted <= 60 or spec["type"] in ("line", "scatter", "timeline"):
        return None
    got = len(spec["rows"])
    if got < wanted:
        return note("info", "The sources gave %d of the %d items asked for." % (got, wanted))
    return None


def forms(v):
    out = {"%g" % v, "%.1f" % v, "%.2f" % v}
    if float(v).is_integer():
        out.add("%d" % v)
    out.add(repr(float(v)).rstrip("0").rstrip("."))
    for size, _ in SCALES:  # "25.5 million" style figures
        if abs(v) >= size:
            for d in (0, 1, 2, 3):
                out.add(("%." + str(d) + "f") % (v / size))
            break
    return {f for f in out if f}


def grounding(spec, text):
    """Which series values appear in the fetched text (a hallucination guard). Returns counts and up to 3 missing row labels."""
    hay = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    checked = matched = 0
    missing = []
    for i in spec["y"] + ([spec["x"]] if spec["type"] == "scatter" else []):
        for r in spec["rows"]:
            v = r[i]
            if v is None:
                continue
            checked += 1
            if any(re.search(r"(?<![\d.])" + re.escape(f) + r"(?![\d])", hay) for f in forms(v)):
                matched += 1
            elif len(missing) < 3:
                missing.append("%s (%s)" % (r[spec["x"]] if spec["type"] != "scatter" else r[spec.get("label", 0) or 0], fmt(v)))
    return dict(checked=checked, matched=matched, missing=missing)


def ground_note(g):
    if g["checked"] >= 3 and g["matched"] / g["checked"] < 0.6:
        return note("warn", "%d of %d values were not found word-for-word in the fetched pages: %s." % (g["checked"] - g["matched"], g["checked"], ", ".join(g["missing"])))
    return None


def latest_period(spec):
    """Latest (year, month-or-None) named in the chart's as-of text or its last time-axis label; None when it names no year."""
    texts = [str(spec.get("asOf") or "")]
    if spec.get("time") and spec["rows"]:
        texts.append(str(spec["rows"][-1][spec["x"]]))
    best = None
    for t in texts:
        t = t.lower()
        for m in re.finditer(r"(?:19|20)\d\d", t):
            month = None
            iso = re.match(r"-(\d\d)\b", t[m.end():])
            before = re.search(r"([a-z]{3})[a-z]*\.?\s*$", t[max(0, m.start() - 14):m.start()])
            if iso and 1 <= int(iso.group(1)) <= 12:
                month = int(iso.group(1))
            elif before and before.group(1) in MONTHS:
                month = MONTHS[before.group(1)]
            cand = (int(m.group()), month)
            if best is None or (cand[0], cand[1] or 12) > (best[0], best[1] or 12):
                best = cand
    return best


def stale_text(spec, fresh, now=None):
    """Text like 'as of October 2023' when the data is older than the question implies; '' otherwise."""
    if fresh not in ("day", "week", "month", "year"):
        return ""
    period = latest_period(spec)
    if not period:
        return ""
    now = now or datetime.now()
    age = (now.year * 12 + now.month) - (period[0] * 12 + (period[1] or 12))
    if age > (15 if fresh == "year" else 3):
        return "as of " + (spec.get("asOf") or ("%d" % period[0]))[:40]
    return ""


def stale_note(spec, fresh, now=None):
    text = stale_text(spec, fresh, now)
    return note("warn", "The data is " + text + ", which looks out of date for a question about current figures.") if text else None


UNITS = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "mn": 1e6, "billion": 1e9, "bn": 1e9, "b": 1e9, "trillion": 1e12, "tn": 1e12}
NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s*(%|(?:percent|thousand|million|billion|trillion|mn|bn|tn|k|m|b)\b))?", re.I)


def summary_note(spec):
    """Numbers quoted in the summary must exist in the chart data (a value, or a plain statistic of the values such as min, max, mean, first, last, total, a share or a change)."""
    text = spec.get("summary") or ""
    cols = list(spec["y"]) + ([spec["x"]] if spec["type"] == "scatter" else [])
    pool = []
    for i in cols:
        vals = [r[i] for r in spec["rows"] if isinstance(r[i], (int, float))]
        if not vals:
            continue
        lo, hi, tot = min(vals), max(vals), sum(vals)
        pool += vals + [lo, hi, hi - lo, tot, tot / len(vals), vals[0], vals[-1], vals[-1] - vals[0], abs(vals[-1] - vals[0])]
        if vals[0]:
            pool.append((vals[-1] - vals[0]) / abs(vals[0]) * 100)
        if lo:
            pool.append((hi - lo) / abs(lo) * 100)
        if hi:
            pool.append((hi - lo) / abs(hi) * 100)
        if tot and spec["type"] in ("pie", "bar"):  # shares of a whole only make sense for parts, not for a time series
            pool += [v / tot * 100 for v in vals]
        if lo > 0:
            pool += [v / lo for v in vals]  # "2.0 times the smallest"
        if hi > 0:
            pool += [v / hi for v in vals] + [hi / v for v in vals if v > 0]
    if not pool:
        return None
    missing = []
    for m in NUMBER.finditer(text):
        whole, frac, unit = m.group(1), m.group(2) or "", (m.group(3) or "").lower()
        if re.fullmatch(r"(19|20)\d\d", whole) and not frac and not unit:
            continue  # a year
        value = float(whole.replace(",", "") + frac)
        scale = UNITS.get(unit, 1.0)
        plain_small = not frac and not unit and "," not in whole and value < 100  # counts and ranks ("top 10", "5 cities")
        if plain_small:
            continue
        x, tol = value * scale, 0.5 * 10 ** -len(frac.lstrip(".")) * scale
        tol = max(tol, 1e-9)
        if not any(abs(x - p) <= tol + 1e-9 for p in pool):
            token = m.group(0).strip()
            if token not in missing:
                missing.append(token)
    if missing:
        return note("warn", "The summary mentions " + ", ".join(missing[:2]) + ", which does not appear in the chart data.")
    return None


def run(spec, ground, wanted=None, source_note="", fresh=None):
    notes = [n for n in (stale_note(spec, fresh), summary_note(spec), duplicate_note(spec), share_note(spec), total_note(spec), ground_note(ground), order_note(spec), count_note(spec, wanted)) if n]
    if source_note:
        notes.append(note("info", source_note))
    return notes
