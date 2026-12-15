"""Aqua Core handoff brief. Read once at server start from AQUA_HANDOFF.md (local, read-only).

Gives Aqua Morgan's plan, status and work order when he asks about them. The file holds key
names only; no secrets are read or stored here.
"""
import re
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "AQUA_HANDOFF.md"
SECTIONS = ()
BRIEF = ""
TRIGGER = re.compile(
    r"\b(plans?|next|roadmap|vision|goals?|priorit\w*|handoff|hand-off|stacy|morgan|work order|"
    r"steps?|progress|status|built|building|so far|departments?|firebase|firestore|backup|github|"
    r"preferences?|aqua core|project|working on|to-?do|what'?s left)\b",
    re.I,
)
BRAND = re.compile(
    r"\b(logo|logos|brand\w*|wordmark|favicon|lockup|ribbon mark|visual identity|"
    r"(?:your|aqua'?s?) colou?rs?|colou?r palette|what do you look like)\b",
    re.I,
)
PLAN_INSTRUCTION = ("When asked about Morgan's plan, status or what's next, answer "
                    "from this handoff in short plain language (at most 90 words). Do not invent progress.")
BRAND_INSTRUCTION = ("The user is asking about Aqua's logo or brand. Answer from the brand section above in plain "
                     "language (at most 120 words): name the parts (ribbon A, left leg, right leg, wave crossbar, "
                     "core dot, wordmark), give the exact hex colors from it, and add the usage rules when asked. "
                     "Do not invent details that are not in it.")
STOP = {"a", "an", "the", "and", "or", "of", "to", "for", "is", "are", "what", "whats", "s", "my",
        "me", "i", "you", "your", "it", "in", "on", "do", "does", "how", "with", "about", "aqua"}


def load(path=PATH):
    """(Re)load the handoff. Returns the number of sections; 0 when the file is missing."""
    global SECTIONS, BRIEF
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        SECTIONS, BRIEF = (), ""
        return 0
    sections = []
    for part in re.split(r"(?m)^## ", text)[1:]:
        title, _, body = part.partition("\n")
        sections.append((title.strip(), body.strip()))
    SECTIONS = tuple(sections)
    BRIEF = next((b for t, b in sections if t.lower().startswith("quick brief")), "")
    return len(sections)


def brand_section():
    return next((b for t, b in SECTIONS if t.lower().startswith("brand")), "")


def is_brand(question):
    return bool(brand_section()) and bool(BRAND.search(question or ""))


def relevant(question):
    return is_brand(question) or (bool(BRIEF) and bool(TRIGGER.search(question or "")))


def instruction(question):
    """The answering instruction that goes with context(question)."""
    return BRAND_INSTRUCTION if is_brand(question) else PLAN_INSTRUCTION


def context(question, limit=3200):
    """Handoff excerpt for a model role: the quick brief plus the best-matching section."""
    if not relevant(question):
        return ""
    if is_brand(question):
        return ("Aqua brand and logo (AQUA_HANDOFF.md 'Brand and logo' section, loaded at startup; "
                "authoritative; reference image assets/brand/aqua-logo-official.png):\n" + brand_section())[:limit]
    terms = set(re.findall(r"[a-z0-9]+", question.lower())) - STOP
    best, score = None, 0
    for title, body in SECTIONS:
        if title.lower().startswith("quick brief"):
            continue
        text = (title + " " + body).lower()
        s = sum(text.count(w) for w in terms) + 3 * sum(w in title.lower() for w in terms)
        if s > score:
            best, score = (title, body), s
    out = ("Project handoff (AQUA_HANDOFF.md, loaded at startup; authoritative for Morgan's plan, "
           "status and what's next):\n" + BRIEF)
    if best:
        out += "\n\n" + best[0] + ":\n" + best[1]
    return out[:limit]


load()
