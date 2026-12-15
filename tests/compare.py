import sys,time,json,resource,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
from runtime import LocalModel,Runtime,Store
model=LocalModel(sys.argv[1])
rt=Runtime(Store(':memory:'),model)
cases=[('What is '+expr+'?',str(answer)) for expr,answer in [('12 + 8',20),('27 * 16',432),('504 / 7',72),('25 - 17',8),('19 * 23',437),('135 + 286',421),('12 * (8 + 3)',132),('11 * 11',121)]]
for label in ['direct','routed']:
    results=[]
    for prompt,expected in cases:
        start=time.monotonic()
        cpu=time.process_time()
        if label=='direct':
            result=model.generate('Give a concise answer. For arithmetic return the number only.',prompt,48,lambda:False)
            calls=1
        else:
            key=rt.start(prompt)
            while key in rt.active:time.sleep(.001)
            run=rt.snapshot(key)
            result=run.get('result','')
            calls=run['model_calls']
        nums=re.findall(r'(?<![\d.])-?\d+(?:\.\d+)?',result)
        results.append(dict(task=prompt,exact=bool(nums and float(nums[-1])==int(expected)),complete=bool(result),
            ms=round((time.monotonic()-start)*1000,2),cpu_ms=round((time.process_time()-cpu)*1000,2),calls=calls))
    print(json.dumps(dict(route=label,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,results=results)),flush=True)
