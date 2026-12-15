"""Tests for the Firestore run store and the Hugging Face Space launcher.
Fake client always; one real round trip only when FIREBASE_SERVICE_ACCOUNT_JSON is set (test collection, cleaned up)."""
import argparse, json, os, sys, time, unittest, urllib.error, urllib.request, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from firestore_store import FirestoreStore, make_client
from runtime import RUN_LIMIT, Runtime, Store
import serve_space

CODE = 'test-admin-code-' + 'x' * 20


class Doc:
    def __init__(self, backend, key): self.backend, self.id = backend, key
    def set(self, data):
        if self.backend.fail: raise ConnectionError('offline')
        self.backend.docs[self.id] = dict(data)
    def delete(self):
        if self.backend.fail: raise ConnectionError('offline')
        self.backend.docs.pop(self.id, None)
    def to_dict(self): return dict(self.backend.docs[self.id])


class Collection:
    def __init__(self, backend): self.backend = backend
    def document(self, key): return Doc(self.backend, key)
    def stream(self): return [Doc(self.backend, k) for k in list(self.backend.docs)]


class FakeClient:
    """Stands in for google.cloud.firestore.Client; .docs survives 'restarts' like the real database."""
    def __init__(self): self.docs, self.fail = {}, False
    def collection(self, name): return Collection(self)


def run(i, state='complete', **extra):
    return dict({'id': '%032x' % i, 'state': state, 'request': 'r%d' % i, 'events': []}, **extra)


def finish(rt, key):
    for _ in range(500):
        if key not in rt.active: return rt.snapshot(key)
        time.sleep(.01)
    raise AssertionError('timeout')


class StoreContract(unittest.TestCase):
    def test_same_interface_and_order_as_sqlite(self):
        for store in (Store(':memory:'), FirestoreStore(FakeClient())):
            for i in (1, 2, 3): store.save(run(i))
            store.save(run(1, 'failed'))  # re-saving moves it to the front, like INSERT OR REPLACE
            self.assertEqual(store.count(), 3)
            self.assertEqual([r['request'] for r in store.all()], ['r1', 'r3', 'r2'])
            self.assertEqual(store.get(run(1)['id'])['state'], 'failed')
            store.remove(run(3)['id'])
            self.assertEqual(store.count(), 2)
            with self.assertRaises(ValueError): store.get(run(3)['id'])
            self.assertTrue(hasattr(store, 'vault') and hasattr(store, 'db') and hasattr(store, 'memory'))

    def test_temporary_runs_stay_in_memory_only(self):
        client = FakeClient(); store = FirestoreStore(client)
        store.save(run(9, temporary=True))
        self.assertEqual(client.docs, {})
        self.assertEqual(store.get(run(9)['id'])['request'], 'r9')
        self.assertEqual(store.count(), 0)

    def test_get_returns_copies(self):
        store = FirestoreStore(FakeClient()); store.save(run(1))
        store.get(run(1)['id'])['state'] = 'mutated'
        self.assertEqual(store.get(run(1)['id'])['state'], 'complete')

    def test_restart_reloads_everything_and_is_idempotent(self):
        client = FakeClient(); a = FirestoreStore(client)
        for i in range(1, 6): a.save(run(i))
        a.save(run(2, 'failed')); a.remove(run(4)['id'])
        before = [r['request'] for r in a.all()]
        b = FirestoreStore(client)  # a new process after a restart or after the 48h sleep
        self.assertEqual([r['request'] for r in b.all()], before)
        self.assertEqual(b.load(), 4); self.assertEqual(b.load(), 4)  # reloading again changes nothing
        self.assertEqual([r['request'] for r in b.all()], before)
        self.assertEqual(b.count(), 4)

    def test_running_runs_become_interrupted_after_wake(self):
        client = FakeClient(); FirestoreStore(client).save(run(1, 'running', events=[dict(status='running')]))
        rt = Runtime(FirestoreStore(client))
        self.assertEqual(rt.store.get(run(1)['id'])['state'], 'interrupted')
        self.assertEqual(Runtime(FirestoreStore(client)).store.get(run(1)['id'])['state'], 'interrupted')

    def test_firestore_outage_never_breaks_a_run_and_catches_up(self):
        client = FakeClient(); logs = []; store = FirestoreStore(client, log=logs.append)
        client.fail = True
        store.save(run(1)); store.save(run(2))
        self.assertEqual(store.count(), 2)  # still usable
        self.assertEqual(len(store.pending), 2); self.assertEqual(len(logs), 1)  # one calm warning, not spam
        self.assertNotIn('offline', ' '.join(logs))
        client.fail = False
        store.save(run(3))  # the next save retries the earlier ones
        self.assertEqual(store.pending, {}); self.assertEqual(len(client.docs), 3)
        self.assertEqual(FirestoreStore(client).count(), 3)

    def test_oversized_run_is_kept_in_memory_not_crashed(self):
        import os as _os
        client = FakeClient(); logs = []; store = FirestoreStore(client, log=logs.append)
        store.save(run(1, blob=_os.urandom(900000).hex()))
        self.assertEqual(store.count(), 1); self.assertEqual(client.docs, {})
        self.assertTrue(any('too large' in m for m in logs))

    def test_unreadable_documents_are_skipped(self):
        client = FakeClient(); client.docs['bad'] = {'blob': b'not zlib', 'updated': 1}
        FirestoreStore(client).save(run(1))
        self.assertEqual(FirestoreStore(client, log=lambda m: None).count(), 1)

    def test_run_limit_is_the_runtimes_and_still_applies(self):
        client = FakeClient(); store = FirestoreStore(client)
        for i in range(RUN_LIMIT): store.save(run(i + 1))
        with self.assertRaises(ValueError): Runtime(store).start('calculate: 1+1')

    def test_real_runtime_persists_a_finished_run(self):
        client = FakeClient(); rt = Runtime(FirestoreStore(client))
        key = rt.start('calculate: (3+2)*4', 'Deep'); r = finish(rt, key)
        self.assertEqual(r['state'], 'complete'); self.assertIn('20', r['result'])
        self.assertEqual(len(client.docs), 1)
        woke = Runtime(FirestoreStore(client))
        self.assertEqual(woke.snapshot(key)['state'], 'complete'); self.assertIn('20', woke.snapshot(key)['result'])


class SpaceLauncher(unittest.TestCase):
    def setUp(self):
        self.host = 'morganaiwork-aqua-core.hf.space'
        self.client = FakeClient()
        env = {'AQUA_ADMIN_CODE': CODE, 'SPACE_HOST': self.host}
        args = argparse.Namespace(port=0, model=None, web=False, provider=[], bind='127.0.0.1')
        self.http, self.store = serve_space.build(args, env, store=FirestoreStore(self.client))
        import threading
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%d' % self.http.server_port
    def tearDown(self): self.http.shutdown(); self.http.server_close()

    def call(self, body, host=None, origin=None, token=CODE, path='/core'):
        h = {'Host': host or self.host, 'Origin': origin or 'https://' + self.host, 'Content-Type': 'application/json'}
        if token is not None: h['Authorization'] = 'Bearer ' + token
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), headers=h)
        return urllib.request.urlopen(req)

    def test_lock_stays_on(self):
        with self.call({'op': 'health'}) as r: self.assertEqual(r.status, 200)
        for kwargs in (dict(token='wrong' * 8), dict(token=None), dict(origin='https://evil.example'), dict(host='evil.example')):
            with self.assertRaises(urllib.error.HTTPError) as e: self.call({'op': 'health'}, **kwargs)
            self.assertEqual(e.exception.code, 403, kwargs)

    def test_refuses_to_start_unlocked(self):
        args = argparse.Namespace(port=0, model=None, web=False, provider=[], bind='127.0.0.1')
        for env in ({'SPACE_HOST': 'h'}, {'AQUA_ADMIN_CODE': 'short', 'SPACE_HOST': 'h'}, {'AQUA_ADMIN_CODE': CODE}):
            with self.assertRaises(SystemExit): serve_space.build(args, env, store=Store(':memory:'))

    def test_headers_and_healthz_and_no_code_in_responses(self):
        req = urllib.request.Request(self.base + '/', headers={'Host': self.host})
        with urllib.request.urlopen(req) as r:
            body = r.read(); h = {k.lower(): v for k, v in r.headers.items()}
        self.assertIn(b'<html', body); self.assertNotIn(CODE.encode(), body)
        self.assertIn("default-src 'self'", h['content-security-policy'])
        self.assertIn('huggingface.co', h['content-security-policy']); self.assertNotIn("frame-ancestors 'none'", h['content-security-policy'])
        self.assertEqual(h['x-content-type-options'], 'nosniff'); self.assertEqual(h['referrer-policy'], 'no-referrer')
        self.assertEqual(h['cache-control'], 'no-store'); self.assertIn('max-age', h['strict-transport-security'])
        self.assertNotIn('x-frame-options', h)
        with urllib.request.urlopen(urllib.request.Request(self.base + '/healthz', headers={'Host': 'internal-probe'})) as r:
            self.assertEqual(json.loads(r.read()), {'ok': True})
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(self.base + '/', headers={'Host': 'evil.example'}))
        self.assertEqual(e.exception.code, 403)

    def test_chat_style_run_through_http_lands_in_firestore(self):
        with self.call({'op': 'start', 'request': 'calculate: 6*7', 'mode': 'Deep'}) as r: key = json.loads(r.read())
        key = key if isinstance(key, str) else key.get('id', key)
        for _ in range(300):
            with self.call({'op': 'get', 'id': key}) as r: got = json.loads(r.read())
            if got['state'] != 'running': break
            time.sleep(.02)
        self.assertEqual(got['state'], 'complete'); self.assertIn('42', got['result'])
        self.assertEqual(len(self.client.docs), 1)


@unittest.skipUnless(os.environ.get('FIREBASE_SERVICE_ACCOUNT_JSON'), 'needs FIREBASE_SERVICE_ACCOUNT_JSON')
class RealFirestore(unittest.TestCase):
    def test_round_trip_in_a_scratch_collection(self):
        name = 'aqua_runs_test_' + uuid.uuid4().hex[:8]
        client = make_client(); col = client.collection(name)
        try:
            a = FirestoreStore(client, name)
            for i in (1, 2, 3): a.save(run(i))
            a.save(run(1, 'failed')); a.remove(run(2)['id'])
            b = FirestoreStore(client, name)  # fresh process
            self.assertEqual([r['request'] for r in b.all()], ['r1', 'r3'])
            self.assertEqual(b.get(run(1)['id'])['state'], 'failed')
            self.assertEqual(len(list(col.stream())), 2)
        finally:
            for d in col.stream(): d.reference.delete()
        self.assertEqual(len(list(col.stream())), 0)


if __name__ == '__main__': unittest.main()
