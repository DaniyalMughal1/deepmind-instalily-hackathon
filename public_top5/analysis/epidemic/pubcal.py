import sys, json, numpy as np
sys.path.insert(0,'build'); sys.path.insert(0,'public_top5/tools')
from _runner import schedule
import localeval as le
runs=le.load_runs('epidemic')
meta=json.load(open('static/kit_meta.json'))['epidemic']
census=json.load(open('static/census_summary.json'))['epidemic']['stats']
thr=0.5
def est(B,f,label):
    g={4:[],6:[],10:[]};cnt=0;tot=0
    for r in runs:
        pb=le.predict(B,r)['hospital_load']; pc=le.predict(f,r)['hospital_load']; y=r['y']['hospital_load']
        m=np.abs(pc-pb)>thr; cnt+=m.sum(); tot+=len(m)
        for s in g: g[s].append((1/(1+np.abs(pc-y)/s)-1/(1+np.abs(pb-y)/s))[m])
    g={s:np.concatenate(v).mean() for s,v in g.items()}
    rng=np.random.default_rng(7); mb=le.load(B); mc=le.load(f); fr=[]
    for ep in range(100):
        init={k:float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in meta['observables']}
        s=schedule(meta,4000,rng)
        hb=np.array([x['hospital_load'] for x in mb.predict(dict(init),list(s),{})]); hc=np.array([x['hospital_load'] for x in mc.predict(dict(init),list(s),{})])
        fr.append((np.abs(hc-hb)>thr).mean())
    frac=float(np.mean(fr))
    print(label,'frac',round(frac,4),{s:round(0.5*frac*v,5) for s,v in g.items()})
est('models/release/st3/epidemic','models/release/top5/R1/epidemic','d7->d8 (public +0.0009)')
est('models/release/top5/R1/epidemic','models/release/top5/R2/epidemic','d8->d10 (public -0.0010)')
