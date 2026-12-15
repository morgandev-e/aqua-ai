"""Live data for chat answers (public deploy): stock quotes (Finnhub, Alpha Vantage backup),
sports odds (The Odds API) and web search (Tavily). Off unless AQUA_LIVE_TOOLS=1 (set on Render only),
so the private local launcher keeps its per-request web approval.

At most ONE lookup per answer. Every lookup happens inside a chat run, so it is already covered by the
public API's per-IP / per-session limits and the guests' run budgets. A per-provider daily cap
(AQUA_LIVE_DAILY, default 300) protects the free quotas on top of that. Keys come from env only and are
never put in returned text, errors or logs.
"""
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

ON = lambda env=os.environ: env.get("AQUA_LIVE_TOOLS") == "1"
_lock = threading.Lock()
_used = {}  # (provider, day) -> count

FINANCE = re.compile(r"\b(stock|share)s?\s+price\b|\bprice of\b.*\b(stock|shares?)\b|\bstock quote\b|\bquote for\b|\bmarket cap\b|\btrading at\b|\$[A-Z]{1,5}\b", re.I)
ODDS = re.compile(r"\b(betting\s+)?odds\b|\bmoneyline\b|\bpoint spread\b", re.I)
SEARCH = re.compile(r"\b(latest|today'?s?|tonight|this week|yesterday|news|current(ly)?|recent(ly)?|right now|as of now|who won|search (the )?web|look up)\b", re.I)
STOP = set("what is are was the a an of for on in to me my please tell show give current currently today now latest stock stocks share shares price prices quote quotes how much does do trading at market cap right 's s company inc corp".split())
SPORTS = [("americanfootball_nfl", r"\bnfl\b|super bowl"), ("basketball_nba", r"\bnba\b"), ("icehockey_nhl", r"\bnhl\b"),
          ("baseball_mlb", r"\bmlb\b"), ("soccer_epl", r"premier league|\bepl\b"), ("soccer_uefa_champs_league", r"champions league|\bucl\b"),
          ("mma_mixed_martial_arts", r"\bufc\b|\bmma\b"), ("americanfootball_ncaaf", r"college football|ncaaf"), ("basketball_ncaab", r"college basketball|ncaab")]


def key(name, env=os.environ):
    return env.get("AQUA_" + name + "_KEY") or env.get(name + "_API_KEY") or ""


def allow(provider, env=os.environ):
    cap = int(env.get("AQUA_LIVE_DAILY", "300") or 300)
    day = time.strftime("%Y-%m-%d", time.gmtime())
    with _lock:
        n = _used.get((provider, day), 0)
        if n >= cap:
            return False
        _used[(provider, day)] = n + 1
        return True


def http_json(url, data=None, headers=None, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers=dict({"Accept": "application/json", "User-Agent": "aqua-core"}, **(headers or {})))
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(2_000_000))


def _q(params):
    return urllib.parse.urlencode(params)


def symbol_hint(text):
    m = re.search(r"\$([A-Z]{1,5})\b", text) or re.search(r"\b([A-Z]{2,5})\b(?=\s+(stock|shares?|price|quote))", text)
    if m:
        return m.group(1), True
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z.&-]*", text.replace("'s", " ")) if w.lower() not in STOP]
    return " ".join(words[:4]), False


def finance(text, fetch=http_json, env=os.environ):
    hint, is_symbol = symbol_hint(text)
    if not hint:
        return ""
    fk, ak = key("FINNHUB", env), key("ALPHAVANTAGE", env)
    if fk and allow("finnhub", env):
        try:
            sym = hint
            if not is_symbol:
                found = fetch("https://finnhub.io/api/v1/search?" + _q({"q": hint}), headers={"X-Finnhub-Token": fk}).get("result", [])
                found = [r for r in found if "." not in r.get("symbol", "") and r.get("type", "") in ("Common Stock", "ADR", "ETP", "")] or found
                sym = found[0]["symbol"] if found else ""
            if sym:
                q = fetch("https://finnhub.io/api/v1/quote?" + _q({"symbol": sym}), headers={"X-Finnhub-Token": fk})
                if q.get("c"):
                    when = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(q.get("t") or time.time()))
                    return ("Live stock quote from Finnhub (as of %s): %s last price %.2f USD, change %+.2f (%+.2f%%) today; open %.2f, high %.2f, low %.2f, previous close %.2f."
                            % (when, sym, q["c"], q.get("d") or 0, q.get("dp") or 0, q.get("o") or 0, q.get("h") or 0, q.get("l") or 0, q.get("pc") or 0))
        except Exception:
            pass
    if ak and allow("alphavantage", env):
        try:
            sym = hint
            if not is_symbol:
                m = fetch("https://www.alphavantage.co/query?" + _q({"function": "SYMBOL_SEARCH", "keywords": hint, "apikey": ak})).get("bestMatches", [])
                sym = m[0]["1. symbol"] if m else ""
            if sym:
                g = fetch("https://www.alphavantage.co/query?" + _q({"function": "GLOBAL_QUOTE", "symbol": sym, "apikey": ak})).get("Global Quote", {})
                if g.get("05. price"):
                    return ("Live stock quote from Alpha Vantage (latest trading day %s): %s price %s USD, change %s (%s); previous close %s."
                            % (g.get("07. latest trading day", "?"), sym, g["05. price"], g.get("09. change", "?"), g.get("10. change percent", "?"), g.get("08. previous close", "?")))
        except Exception:
            pass
    return ""


def odds(text, fetch=http_json, env=os.environ):
    k = key("ODDS", env)
    sport = next((s for s, pat in SPORTS if re.search(pat, text, re.I)), None)
    if not k or not sport or not allow("odds", env):
        return ""
    try:
        events = fetch("https://api.the-odds-api.com/v4/sports/%s/odds/?%s" % (sport, _q({"apiKey": k, "regions": "us", "markets": "h2h", "oddsFormat": "american"})))
    except Exception:
        return ""
    lines = []
    for e in events[:6]:
        book = (e.get("bookmakers") or [{}])[0]
        prices = ", ".join("%s %+d" % (o["name"], o["price"]) for m in book.get("markets", [])[:1] for o in m.get("outcomes", [])[:3])
        lines.append("- %s vs %s, %s UTC: %s (%s)" % (e.get("home_team"), e.get("away_team"), e.get("commence_time", "")[:16].replace("T", " "), prices or "no prices yet", book.get("title", "")))
    return ("Live betting odds from The Odds API (%s, moneyline, US books):\n" % sport + "\n".join(lines)) if lines else ""


def search(text, fetch=http_json, env=os.environ):
    k = key("TAVILY", env)
    if not k or not allow("tavily", env):
        return ""
    try:
        r = fetch("https://api.tavily.com/search", data={"query": text[:400], "max_results": 5, "search_depth": "basic"}, headers={"Authorization": "Bearer " + k}, timeout=20)
    except Exception:
        return ""
    rows = ["- %s (%s): %s" % (x.get("title", "")[:120], x.get("url", ""), " ".join(x.get("content", "").split())[:500]) for x in r.get("results", [])[:5]]
    return ("Web search results from Tavily (fetched %s):\n" % time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()) + "\n".join(rows)) if rows else ""


def context(text, fetch=http_json, env=os.environ):
    """One live lookup for a chat question, or "" (off, no match, no key, cap reached or provider error)."""
    if not ON(env) or not isinstance(text, str) or not text.strip():
        return ""
    if FINANCE.search(text):
        out = finance(text, fetch, env)
        if out:
            return out
    if ODDS.search(text):
        out = odds(text, fetch, env)
        if out:
            return out
    if SEARCH.search(text) or FINANCE.search(text) or ODDS.search(text):
        return search(text, fetch, env)
    return ""


INSTRUCTION = ("Use the live data above to answer; it was fetched just now. State the figures it gives, name the source "
               "(and link when a URL is given) and its time. Do not invent numbers that are not in it.")
