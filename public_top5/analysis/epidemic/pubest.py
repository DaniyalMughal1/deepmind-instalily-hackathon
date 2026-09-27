import sys, json, numpy as np
sys.path.insert(0,'build'); sys.path.insert(0,'public_top5/tools')
from _runner import schedule
import localeval as le
runs=le.load_runs('epidemic')
B='models/release/top5/R1/epidemic'
C={n:'models/release/top5/cand/epidemic/'+n for n in ['wl_drain05','early_lag5','d8p5']}
meta=json.load(open('static/kit_meta.json'))['epidemic']
census=json.load(open('static/census_summary.json'))['epidemic']['stats']
thr=0.5
# local gain per changed row
for n,f in C.items():
    g4=[];g6=[];g10=[];cnt=0;tot=0
    for r in runs:
        pb=le.predict(B,r)['hospital_load']; pc=le.predict(f,r)['hospital_load']; y=r['y']['hospital_load']
        m=np.abs(pc-pb)>thr; cnt+=m.sum(); tot+=len(m)
        for s,g in ((4,g4),(6,g6),(10,g10)):
            g.append((1/(1+np.abs(pc-y)/s)-1/(1+np.abs(pb-y)/s))[m])
    g4=np.concatenate(g4);g6=np.concatenate(g6);g10=np.concatenate(g10)
    # test-like exposure
    rng=np.random.default_rng(7); mb=le.load(B); mc=le.load(f); fr=[];byep=[]
    for ep in range(200):
        init={k:float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in meta['observables']}
        s=schedule(meta,4000,rng)
        hb=np.array([x['hospital_load'] for x in mb.predict(dict(init),list(s),{})]); hc=np.array([x['hospital_load'] for x in mc.predict(dict(init),list(s),{})])
        d=np.abs(hc-hb)>thr; fr.append(d.mean()); byep.append(d.any())
    frac=float(np.mean(fr))
    print(f"{n:11s} local changed rows {cnt} ({cnt/tot:.3f}); gain/changed row s4 {g4.mean():+.4f} s6 {g6.mean():+.4f} s10 {g10.mean():+.4f}; frac rows changed test-like {frac:.4f}; episodes touched {np.mean(byep):.2f}; est public total delta s4 {0.5*frac*g4.mean():+.5f} s6 {0.5*frac*g6.mean():+.5f} s10 {0.5*frac*g10.mean():+.5f}")
