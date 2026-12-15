"""Source ranking for inline visuals: generic domain-type rules, no per-topic lists.

Tiers: 3 official / primary (government, intergovernmental, statistics bodies, established data APIs, or the
publisher the request names), 2 reference works, 1 general websites, 0 social media and user-generated posts.
Social sources are dropped whenever anything better was fetched. Pure functions, no network.
"""
import re
from urllib.parse import urlsplit

SOCIAL = {
    "facebook.com", "fb.com", "fb.watch", "instagram.com", "x.com", "twitter.com", "t.co", "tiktok.com", "threads.net", "reddit.com",
    "pinterest.com", "quora.com", "youtube.com", "youtu.be", "linkedin.com", "tumblr.com", "snapchat.com", "t.me", "vk.com", "weibo.com",
    "discord.com", "bsky.app", "mastodon.social", "medium.com", "substack.com", "blogspot.com", "wordpress.com", "wixsite.com",
}
REFERENCE = {"wikipedia.org", "wikimedia.org", "britannica.com", "wikidata.org", "ourworldindata.org"}
INTERGOVERNMENTAL = {
    "un.org", "worldbank.org", "imf.org", "oecd.org", "wto.org", "bis.org", "iso.org", "unesco.org", "unicef.org", "fao.org", "ilo.org",
    "itu.int", "who.int", "europa.eu", "ecb.europa.eu", "iea.org", "opec.org",
}
OFFICIAL_SUFFIX = re.compile(r"\.(gov|mil|int|edu)(\.[a-z]{2})?$|\.(go|gob|gouv|govt|gv|gub|ac|edu|nic)\.[a-z]{2}$|\.gc\.ca$")
OFFICIAL_LABEL = re.compile(r"(^|[.-])(stats?|statistics?|statistik|census|opendata|bureau|centralbank|reservebank|stockexchange)([.-]|$)")
GENERIC_WORDS = {"www", "news", "data", "info", "world", "global", "top", "best", "list", "the", "and", "stats", "online", "live", "ratings", "rating", "ranking", "rankings"}
SECOND_LEVEL = {"co", "com", "org", "net", "gov", "ac", "edu", "go", "or", "ne"}

LABELS = {3: "official or primary source", 2: "reference work", 1: "general website", 0: "social media post"}


def host(url):
    h = (urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def registrable(h):
    parts = h.split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _in(h, names):
    return any(h == n or h.endswith("." + n) for n in names)


def words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def classify(url, context="", api=False, sites=()):
    """Return (tier, label) for a URL. `context` is the request text plus the planner's own words (publisher, queries)."""
    h = host(url)
    if not h:
        return 0, LABELS[0]
    if _in(h, SOCIAL):
        return 0, LABELS[0]
    if api:
        return 3, "established data API"
    if any(h == registrable(x) or h.endswith("." + registrable(x)) for x in sites):
        return 3, "the publisher's own site"
    if _in(h, INTERGOVERNMENTAL) or OFFICIAL_SUFFIX.search(h) or OFFICIAL_LABEL.search(h):
        return 3, LABELS[3]
    reg = registrable(h)
    name = reg.split(".")[0]
    if len(name) >= 3 and name not in GENERIC_WORDS and name in words(context):  # the request names this publisher
        return 3, "the publisher named in the request"
    if _in(h, REFERENCE):
        return 2, LABELS[2]
    return 1, LABELS[1]


def density(text):
    """Numbers per 1000 characters: table-like pages carry the data, menus and prose do not."""
    text = text or ""
    return min(60.0, 1000.0 * len(re.findall(r"\d[\d,.]*", text)) / max(len(text), 1000))


def rank(sources, context="", sites=()):
    """Tag every source with tier/kind, drop social posts when anything better exists, sort best-first (stable)."""
    tagged = []
    for s in sources:
        tier, kind = classify(s["url"], context, bool(s.get("api")), sites)
        tagged.append(dict(s, tier=tier, kind=kind))
    if any(s["tier"] > 0 for s in tagged):
        tagged = [s for s in tagged if s["tier"] > 0]
    return sorted(tagged, key=lambda s: (-s["tier"], -round(density(s.get("text")) / 5)))  # within a tier: data-heavy pages first, search order otherwise


def note_for(cited):
    """A rule-backed source-reliability note for the sources a chart cites, or ''."""
    if not cited:
        return ""
    if any(s.get("tier", 1) == 0 for s in cited):
        return "Includes a social-media source (" + host(next(s for s in cited if s.get("tier", 1) == 0)["url"]) + "); treat the numbers with care."
    if all(s.get("tier", 1) < 3 for s in cited):
        kinds = sorted({s.get("kind", LABELS[1]) for s in cited})
        return "No official or primary publisher of this data was found; the source" + ("s are " if len(cited) > 1 else " is a ") + " and ".join(kinds) + "."
    return ""


SITE_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,80}\.[a-z]{2,24}$")


def valid_site(value):
    """A bare host name the planner proposes as the publisher's official site; social hosts and junk are refused."""
    h = host("https://" + str(value or "").strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0])
    return h if SITE_RE.match(h) and not _in(h, SOCIAL) else ""


EXCLUDE_DOMAINS = sorted(d for d in SOCIAL if d not in ("medium.com", "substack.com", "blogspot.com", "wordpress.com", "wixsite.com", "t.co", "youtu.be", "fb.com", "fb.watch"))
