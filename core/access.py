"""Access control for the public (Render) launcher: admin code, per-friend guest codes,
signed bearer sessions, failed-unlock lockout, rate limits and proxy-aware client IPs.

Nothing here prints, logs or stores a code or token in clear text:
  * the admin code arrives only as the AQUA_ADMIN_CODE environment variable;
  * guest codes are shown once when issued and only their SHA-256 hash is stored;
  * session tokens are HMAC-signed, stateless and never stored server-side.
"""

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

SESSION_DAYS = 30
LOCK_AFTER = 10          # failed unlock attempts from one client IP ...
LOCK_WINDOW = 15 * 60    # ... within this window lock that IP ...
LOCK_FOR = 15 * 60       # ... for this long
GUEST_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


def digest(code):
    return hashlib.sha256(("aqua-guest-v1:" + code).encode()).hexdigest()


def new_guest_code():
    # 4 groups of 5 from a 32-letter alphabet = 100 bits; easy to read out on a phone
    raw = "".join(secrets.choice(GUEST_ALPHABET) for _ in range(20))
    return "-".join(raw[i:i + 5] for i in range(0, 20, 5))


def normalize(code):
    return code.strip().upper().replace(" ", "") if isinstance(code, str) else ""


# --- client IP behind a proxy ---------------------------------------------------------------
def client_ip(headers, peer, mode="none"):
    """mode 'none': the socket peer. mode 'render': Render sits behind Cloudflare, which sets
    CF-Connecting-IP itself (a client-sent value makes Cloudflare drop the request), so use it;
    otherwise take the X-Forwarded-For entry added by the edge (third from the right: client,
    Cloudflare, Render's internal hop), never the spoofable left-most entry.
    mode 'hops:N': the N-th X-Forwarded-For entry from the right."""
    def valid(value):
        try:
            return str(ipaddress.ip_address(value.strip()))
        except ValueError:
            return None
    if mode == "render":
        ip = valid(headers.get("CF-Connecting-IP", "") or "")
        if ip:
            return ip
        hops = 3
    elif mode.startswith("hops:"):
        hops = max(1, int(mode[5:]))
    else:
        return peer
    chain = [p for p in (headers.get("X-Forwarded-For", "") or "").split(",") if p.strip()]
    if len(chain) >= hops:
        ip = valid(chain[-hops])
        if ip:
            return ip
    return peer


# --- rate limits and lockout ------------------------------------------------------------------
class Limiter:
    """Sliding-window counters: allow(key, limit, window) -> (ok, retry_after_seconds)."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.hits = defaultdict(deque)

    def allow(self, key, limit, window):
        now = self.clock()
        with self.lock:
            q = self.hits[key]
            while q and q[0] <= now - window:
                q.popleft()
            if len(q) >= limit:
                return False, max(1, int(q[0] + window - now) + 1)
            q.append(now)
            if len(self.hits) > 50000:  # bounded memory under a flood of distinct keys
                for k in [k for k, v in self.hits.items() if not v][:25000]:
                    del self.hits[k]
            return True, 0


class Lockout:
    """After LOCK_AFTER failed unlocks from one IP within LOCK_WINDOW, refuse that IP for LOCK_FOR."""

    def __init__(self, clock=time.monotonic, after=LOCK_AFTER, window=LOCK_WINDOW, duration=LOCK_FOR):
        self.clock, self.after, self.window, self.duration = clock, after, window, duration
        self.lock = threading.Lock()
        self.fails = defaultdict(deque)
        self.until = {}

    def blocked(self, ip):
        with self.lock:
            left = self.until.get(ip, 0) - self.clock()
            if left <= 0:
                self.until.pop(ip, None)
                return 0
            return int(left) + 1

    def fail(self, ip):
        now = self.clock()
        with self.lock:
            q = self.fails[ip]
            while q and q[0] <= now - self.window:
                q.popleft()
            q.append(now)
            if len(q) >= self.after:
                self.until[ip] = now + self.duration
                q.clear()
                return True
            return False

    def succeed(self, ip):
        with self.lock:
            self.fails.pop(ip, None)


# --- signed sessions --------------------------------------------------------------------------
class Sessions:
    """Stateless bearer tokens: base64url(payload).base64url(HMAC-SHA256). The signing key is
    derived from the admin code, so rotating AQUA_ADMIN_CODE signs everyone out."""

    def __init__(self, admin_code, clock=time.time, days=SESSION_DAYS):
        self.key = hmac.new(admin_code.encode(), b"aqua-session-v1", hashlib.sha256).digest()
        self.clock, self.ttl = clock, int(days * 86400)

    @staticmethod
    def _b64(raw):
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    def issue(self, role, guest=""):
        exp = int(self.clock()) + self.ttl
        payload = self._b64(json.dumps({"r": role, "g": guest, "e": exp, "n": secrets.token_hex(8)}, separators=(",", ":")).encode())
        sig = self._b64(hmac.new(self.key, payload.encode(), hashlib.sha256).digest())
        return payload + "." + sig, exp

    def verify(self, token):
        if not isinstance(token, str) or len(token) > 400 or token.count(".") != 1:
            return None
        payload, sig = token.split(".")
        good = self._b64(hmac.new(self.key, payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        try:
            data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        except ValueError:
            return None
        if not isinstance(data, dict) or data.get("r") not in ("admin", "guest") or int(data.get("e", 0)) < self.clock():
            return None
        return data


# --- guest codes ------------------------------------------------------------------------------
class GuestBook:
    """Per-friend guest codes. Persists only {id, label, hash, created, revoked, used, runs}.
    Backend: a local JSON file (0600) or a Firestore collection (survives Render restarts)."""

    def __init__(self, path=None, collection=None, clock=time.time):
        self.path = Path(path) if path else None
        self.collection = collection
        self.clock = clock
        self.lock = threading.RLock()
        self.guests = {}
        self.load()

    backend = property(lambda self: "firestore" if self.collection is not None else "file" if self.path else "memory")

    def load(self):
        with self.lock:
            if self.collection is not None:
                self.guests = {d.id: d.to_dict() for d in self.collection.stream()}
            elif self.path and self.path.exists():
                self.guests = json.loads(self.path.read_text())
            return len(self.guests)

    def _save(self, gid):
        g = self.guests[gid]
        if self.collection is not None:
            self.collection.document(gid).set(g)
        elif self.path:
            tmp = self.path.with_suffix(".tmp")
            old = os.umask(0o077)
            try:
                tmp.write_text(json.dumps(self.guests))
            finally:
                os.umask(old)
            os.replace(tmp, self.path)

    def issue(self, label):
        label = " ".join(str(label or "").split())[:40]
        if not label:
            raise ValueError("Give the guest a name.")
        with self.lock:
            if sum(1 for g in self.guests.values() if not g.get("revoked")) >= 50:
                raise ValueError("Too many active guest codes; revoke some first.")
            code = new_guest_code()
            gid = secrets.token_hex(8)
            self.guests[gid] = {"label": label, "hash": digest(normalize(code)), "created": int(self.clock()), "revoked": 0, "used": 0, "runs": []}
            self._save(gid)
            return {"id": gid, "label": label, "code": code}

    def check(self, code):
        h = digest(normalize(code))
        with self.lock:
            for gid, g in self.guests.items():
                if not g.get("revoked") and hmac.compare_digest(g["hash"], h):
                    return gid
        return None

    def active(self, gid):
        with self.lock:
            g = self.guests.get(gid)
            return bool(g) and not g.get("revoked")

    def touch(self, gid):
        with self.lock:
            g = self.guests.get(gid)
            if g and self.clock() - g.get("used", 0) > 300:
                g["used"] = int(self.clock())
                self._save(gid)

    def label(self, gid):
        with self.lock:
            return (self.guests.get(gid) or {}).get("label", "")

    def revoke(self, gid):
        with self.lock:
            g = self.guests.get(gid) if isinstance(gid, str) else None
            if not g:
                raise ValueError("No such guest.")
            g["revoked"] = int(self.clock())
            self._save(gid)
            return True

    def listing(self):
        with self.lock:
            rows = [{"id": gid, "label": g["label"], "created": g["created"], "used": g.get("used", 0),
                     "revoked": g.get("revoked", 0), "runs": len(g.get("runs", []))} for gid, g in self.guests.items()]
        return sorted(rows, key=lambda r: (bool(r["revoked"]), -r["created"]))

    # which runs belong to which guest (guests only ever see their own)
    def own(self, gid, run):
        with self.lock:
            g = self.guests.get(gid)
            if g is not None and isinstance(run, str) and run not in g.setdefault("runs", []):
                g["runs"] = (g["runs"] + [run])[-500:]
                self._save(gid)

    def owns(self, gid, run):
        with self.lock:
            return run in (self.guests.get(gid) or {}).get("runs", [])

    def runs(self, gid):
        with self.lock:
            return set((self.guests.get(gid) or {}).get("runs", []))
