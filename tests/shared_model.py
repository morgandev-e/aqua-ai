import sys,time,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
from runtime import Runtime,Store,LocalModel
rt=Runtime(Store(':memory:'),LocalModel(sys.argv[1]))
for mode in ['Surge','Deep']:
 key=rt.start('Explain why water freezes.',mode)
 while key in rt.active:time.sleep(.02)
 r=rt.snapshot(key)
 print(mode,r['state'],r['model_calls'],r['ms'],list(r['artifacts']),flush=True)
 assert r['state']=='complete' and r['model_calls']==(1 if mode=='Surge' else 3)
