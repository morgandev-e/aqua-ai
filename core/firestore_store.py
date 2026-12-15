"""Firestore-backed run store for the Hugging Face Space (the Space disk is temporary).

Same interface as runtime.Store (save/get/count/all/remove, .vault, .db, .memory), so Runtime
does not know the difference. Reads are served from an in-memory cache that is loaded from
Firestore at start, so a wake-up after sleep or a restart reloads every saved run. Writes go to
Firestore right away; if Firestore is briefly unreachable the run keeps working, the write is kept
as pending and retried on the next save (and at exit). Nothing here ever prints a credential.
"""

import atexit
import json
import os
import sys
import threading
import time
import zlib

from runtime import Store

COLLECTION = "aqua_runs"
PROJECT = "aqua-core-mem-7x4k"
MAX_BYTES = 900_000  # Firestore documents are capped at 1 MiB


def make_client(env=os.environ, project=None):
    """Build a Firestore client from the service-account JSON in the environment (Space secret)."""
    from google.cloud import firestore
    from google.oauth2 import service_account

    info = json.loads(env["FIREBASE_SERVICE_ACCOUNT_JSON"])
    credentials = service_account.Credentials.from_service_account_info(info)
    return firestore.Client(project=project or info.get("project_id") or PROJECT, credentials=credentials)


class FirestoreStore(Store):
    backend = "firestore"

    def __init__(self, client, collection=COLLECTION, log=None):
        super().__init__(":memory:")  # keeps the evidence vault (and device tables) in a throwaway local db
        self.client = client
        self.collection = client.collection(collection)
        self.log = log or (lambda msg: print(msg, file=sys.stderr, flush=True))
        self.guard = threading.RLock()
        self.cache = {}  # id -> [sequence, json text]
        self.pending = {}  # id -> json text to write, or None to delete
        self.sequence = 0
        self.warned = False
        self.load()
        atexit.register(self.flush)

    # --- loading -------------------------------------------------------------------------
    def load(self):
        """Idempotent: replaces the cache with whatever Firestore holds right now."""
        rows = []
        for doc in self.collection.stream():
            data = doc.to_dict() or {}
            try:
                text = zlib.decompress(data["blob"]).decode()
                json.loads(text)
            except Exception:
                self.log("firestore_store: skipped unreadable run document")
                continue
            rows.append((int(data.get("updated", 0)), doc.id, text))
        rows.sort()
        with self.guard:
            self.cache = {}
            for _, key, text in rows:
                self.sequence += 1
                self.cache[key] = [self.sequence, text]
        return len(rows)

    # --- Firestore writes ----------------------------------------------------------------
    def push(self, key, text):
        doc = self.collection.document(key)
        if text is None:
            doc.delete()
            return
        blob = zlib.compress(text.encode(), 6)
        if len(blob) > MAX_BYTES:
            self.log("firestore_store: a run is too large to persist; kept in memory only")
            return
        doc.set({"blob": blob, "updated": time.time_ns(), "state": json.loads(text).get("state", "")})

    def flush(self):
        """Retry every write that failed earlier. Returns how many are still pending."""
        with self.guard:
            for key, text in list(self.pending.items()):
                try:
                    self.push(key, text)
                    del self.pending[key]
                except Exception as error:
                    self.note(error)
                    break
            return len(self.pending)

    def note(self, error):
        if not self.warned:
            self.warned = True
            self.log("firestore_store: write failed (%s); will retry" % type(error).__name__)

    def write(self, key, text):
        self.pending[key] = text
        self.flush()
        if not self.pending:
            self.warned = False

    # --- the Store interface -------------------------------------------------------------
    def save(self, r):
        if r.get("temporary"):
            return super().save(r)
        text = json.dumps(r)
        with self.guard:
            self.sequence += 1
            self.cache[r["id"]] = [self.sequence, text]
            self.write(r["id"], text)

    def get(self, key):
        if key in self.memory:
            return super().get(key)
        with self.guard:
            row = self.cache.get(key)
        if not row:
            raise ValueError("Unknown run.")
        return json.loads(row[1])

    def count(self):
        with self.guard:
            return len(self.cache)

    def all(self):
        with self.guard:
            rows = sorted(self.cache.values(), key=lambda row: -row[0])
        return [json.loads(text) for _, text in rows]

    def remove(self, key):
        if self.memory.pop(key, None):
            return
        with self.guard:
            self.cache.pop(key, None)
            self.write(key, None)
