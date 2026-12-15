"""Explicit, local-only research notebook. Never injected into model prompts."""
import datetime as dt
import hashlib
import json
import re
import secrets
import time
import uuid
from urllib.parse import urlsplit


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def field(data, name, limit, required=True):
    v = data.get(name, "")
    if not isinstance(v, str):
        raise ValueError(name)
    v = v.replace("\r\n", "\n").replace("\r", "\n")
    if (required and not v.strip()) or len(v) > limit or any(ord(c) < 32 and c not in "\n\t" for c in v):
        raise ValueError(name)
    return v


class Vault:
    def __init__(self, db):
        self.db = db
        self.tickets = {}
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS vault_notes(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, fingerprint TEXT UNIQUE NOT NULL, record TEXT NOT NULL)")

    def preview(self, data):
        if not isinstance(data, dict):
            raise ValueError("Invalid note")
        title = field(data, "title", 180).strip()
        publisher = field(data, "publisher", 160).strip()
        url = field(data, "url", 600, False).strip()
        rights = data.get("rights")
        if rights not in ("own", "licensed", "public_domain", "permitted_excerpt"):
            raise ValueError("Rights")
        if url:
            u = urlsplit(url)
            if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment or any(c.isspace() for c in url):
                raise ValueError("Use a clean HTTPS source pointer")
        elif rights != "own":
            raise ValueError("Source pointer required")
        observed = dt.date.fromisoformat(field(data, "observed", 10))
        today = dt.date.today()
        if observed > today:
            raise ValueError("Future source date")
        days = data.get("expires_days")
        if type(days) is not int or not 1 <= days <= 365:
            raise ValueError("Expiry")
        source = field(data, "source_text", 12000)
        quote = field(data, "quote", 500)
        pos = source.find(quote)
        if pos < 0 or source.find(quote, pos + 1) >= 0:
            raise ValueError("Excerpt must match exactly once")
        revision = data.get("revision", 0)
        note_id = data.get("id")
        if note_id:
            current = self.get(note_id)
            if type(revision) is not int or revision != current["revision"]:
                raise ValueError("Stale revision")
        elif note_id is not None or type(revision) is not int or revision != 0:
            raise ValueError("New note")
        else:
            note_id = uuid.uuid4().hex
        record = dict(id=note_id, revision=revision + 1, title=title, publisher=publisher,
            url=url, observed=observed.isoformat(), rights=rights,
            rights_note=field(data, "rights_note", 250), quote=quote,
            interpretation=field(data, "interpretation", 700, False),
            source_hash=digest(source), quote_hash=digest(quote), start=pos,
            end=pos+len(quote), line=1+source[:pos].count("\n"),
            expires=(today+dt.timedelta(days=days)).isoformat(),
            status="Exact match to supplied text; external source, authenticity and claim not independently verified.")
        now = time.monotonic()
        self.tickets = {k: v for k, v in self.tickets.items() if v[0] > now}
        if len(self.tickets) >= 16:
            self.tickets.pop(next(iter(self.tickets)))
        ticket = secrets.token_urlsafe(24)
        self.tickets[ticket] = (now + 120, record)
        return {"ticket": ticket, "record": record}

    def get(self, key):
        if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
            raise ValueError("Invalid note ID")
        row = self.db.execute("SELECT record FROM vault_notes WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("Unknown note")
        return json.loads(row[0])

    def save(self, ticket, approve):
        if approve is not True or not isinstance(ticket, str):
            raise ValueError("Explicit approval required")
        grant = self.tickets.pop(ticket, None)
        if not grant or grant[0] <= time.monotonic():
            raise ValueError("Missing or expired preview")
        record = grant[1]
        key, version = record["id"], record["revision"]
        fingerprint = digest(record["source_hash"] + ":" + record["quote_hash"])
        with self.db:
            if self.db.execute("SELECT 1 FROM vault_notes WHERE fingerprint=? AND id<>?", (fingerprint,key)).fetchone():
                raise ValueError("Duplicate evidence")
            if version == 1:
                if self.db.execute("SELECT COUNT(*) FROM vault_notes").fetchone()[0] >= 200:
                    raise ValueError("Vault limit")
                self.db.execute("INSERT INTO vault_notes VALUES (?,?,?,?)", (key,version,fingerprint,json.dumps(record)))
            else:
                n = self.db.execute("UPDATE vault_notes SET revision=?,fingerprint=?,record=? WHERE id=? AND revision=?",
                    (version,fingerprint,json.dumps(record),key,version-1)).rowcount
                if n != 1:
                    raise ValueError("Stale or deleted note")
        return record

    def list(self, query="", include_expired=False):
        if not isinstance(query, str) or len(query) > 200:
            raise ValueError("Search query")
        terms = re.findall(r"\w+", query.casefold())[:20]
        today = dt.date.today().isoformat()
        result = []
        for (raw,) in self.db.execute("SELECT record FROM vault_notes ORDER BY rowid DESC"):
            note = json.loads(raw)
            note["expired"] = note["expires"] <= today
            if note["expired"] and not include_expired:
                continue
            words = " ".join(note[k] for k in ("title","publisher","quote","interpretation")).casefold()
            if all(t in words for t in terms):
                result.append(note)
        return result

    def remove(self, key, revision, approve):
        if approve is not True or type(revision) is not int or self.get(key)["revision"] != revision:
            raise ValueError("Deletion requires current approved revision")
        with self.db:
            self.db.execute("DELETE FROM vault_notes WHERE id=? AND revision=?", (key,revision))
        # Invalidate any outstanding edit preview for this note.
        self.tickets = {k:v for k,v in self.tickets.items() if v[1]["id"] != key}
        return {"deleted": True}
