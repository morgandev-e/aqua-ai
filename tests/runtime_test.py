import sys,time,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
from runtime import Runtime,Store
from skills import work,ROLES
from serve import server
from providers import ExternalAdapter

def finish(rt,key):
    for _ in range(500):
        if key not in rt.active:return rt.snapshot(key)
        time.sleep(.01)
    raise AssertionError('timeout')

class Pilot(unittest.TestCase):
    def test_departments(self):
        rt=Runtime(Store(':memory:'))
        departments=set()
        for q,expected in [('calculate: (3+2)*4','20'),('graph 1 2 5','█'),('map: 40,-75','40'),
          ('document: December 13','L1'),('find PDF in the catalog','PDF.js'),
          ('check html: <img>','alt'),('debug python: if True','colon'),
          ('source: lab.js renderWorkspace','renderWorkspace'),('about','12 departments')]:
            r=finish(rt,rt.start(q,'Deep'))
            self.assertEqual(r['state'],'complete',r)
            self.assertIn(expected,r['result'])
            for event in r['events']:
                departments.add(event['room'].split('.')[0])
                for dep in event['dependencies']:self.assertIn(dep,r['artifacts'])
        self.assertEqual(len(departments),12)
        good=finish(rt,rt.start('python: print(1)'))
        self.assertNotIn('diagnose',good['tasks'])
        self.assertEqual(good['model_calls'],0)
    def test_denial(self):
        rt=Runtime(Store(':memory:'))
        for q in ['math: 2**99999','source: ../README.md','map: 91,0','math: 1/0','graph: nan','no model']:
            self.assertEqual(finish(rt,rt.start(q))['state'],'failed',q)
        with self.assertRaises(ValueError):rt.start('x'*9000)
        with self.assertRaises(PermissionError):ExternalAdapter('groq').generate()
    def test_parallel_cancel_recover(self):
        both=threading.Barrier(3)
        gate=threading.Event()
        def dispatch(*args):
            if args[0] in ('document','search'):
                both.wait(timeout=3);gate.wait(timeout=3)
            return work(*args)
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'db'
            rt=Runtime(Store(db),dispatch=dispatch)
            key=rt.start('document: Run recovery')
            both.wait(timeout=3)
            rt.cancel(key);gate.set()
            r=finish(rt,key)
            self.assertEqual(r['state'],'cancelled')
            self.assertEqual(set(r['artifacts']),{'plan','policy'})
            # Test restart reconciliation using a persisted in-flight status.
            row=rt.store.get(key);row['state']='running';rt.store.save(row)
            rt.store.db.close()
            restored=Runtime(Store(db))
            self.assertEqual(restored.snapshot(key)['state'],'interrupted')
            r=finish(restored,restored.start('',resume=key))
            self.assertEqual(r['state'],'complete')
            self.assertEqual(sum(e['step']=='plan' for e in r['events']),1)
            self.assertEqual(sum(e['step']=='report' for e in r['events']),1)
            with self.assertRaises(ValueError):restored.start('',resume=key)
    def test_http(self):
        http=server(':memory:',0)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        base='http://'+http.host
        try:
            for path,code in [('/core/runtime.py',404),('/runs.db',404),('/../README.md',404)]:
                with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(base+path)
                self.assertEqual(e.exception.code,code)
            for origin,key in [(base,'wrong'),('https://example.org',http.token)]:
                req=urllib.request.Request(base+'/core',data=b'{}',headers={'Origin':origin,'Authorization':'Bearer '+key})
                with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
                self.assertEqual(e.exception.code,403)
        finally:http.shutdown();http.server_close()
if __name__=='__main__':unittest.main()
