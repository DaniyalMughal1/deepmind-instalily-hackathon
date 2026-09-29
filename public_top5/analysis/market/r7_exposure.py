import sys, json, time, importlib.util
import numpy as np
ROOT='<repo>/'
sys.path.insert(0, ROOT+'public_top5/tools'); sys.path.insert(0, ROOT+'build')
import pubsched as PS
from _runner import schedule
from mkvariant import folder_sha
meta=json.load(open(ROOT+'static/kit_meta.json'))['market']
census=json.load(open(ROOT+'static/census_summary.json'))['market']['stats']
def load(f,n):
    s=importlib.util.spec_from_file_location(n, ROOT+f+'/predict.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
F={'R5':'models/release/top5/R5/market','A':'models/release/top5/cand6/market/r7_volspike_alone',
   'Bal':'models/release/top5/cand7/market/r8_pricelead_alone','BonA':'models/release/top5/cand7/market/r8_pricelead_onA'}
MOD={k:load(v,'x'+k) for k,v in F.items()}
SIG={'price':6.5,'volume':0.5,'depth':9.0}
for fam in ('public_like','runner'):
    rng=np.random.default_rng(7); bite={('A','R5'):[], ('Bal','R5'):[], ('BonA','A'):[]}; tmax=0
    for e in range(24):
        init={k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in SIG}
        sched=PS.public_like(meta,4000,rng) if fam=='public_like' else schedule(meta,4000,rng)
        out={}
        for k,m in MOD.items():
            t=time.time(); r=m.predict(dict(init), list(sched), {}); tmax=max(tmax,time.time()-t)
            out[k]={o: np.array([x[o] for x in r]) for o in SIG}
        for (v,b) in bite:
            bite[(v,b)].append(np.mean([np.minimum(np.abs(out[v][o]-out[b][o])/SIG[o],1).mean() for o in SIG]))
    print(fam, {f'{v}-{b}': round(float(np.mean(x)),4) for (v,b),x in bite.items()}, 'max s/episode', round(tmax,3))
for k,v in F.items(): print(k, v, folder_sha(ROOT+v))
