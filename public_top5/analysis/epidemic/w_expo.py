import sys, json, time, numpy as np
ROOT='<repo>'
sys.path.insert(0,ROOT+'/public_top5/tools')
import pubsched, localeval as le, mkvariant
meta=json.load(open(ROOT+'/static/kit_meta.json'))['epidemic']; census=json.load(open(ROOT+'/static/census_summary.json'))['epidemic']['stats']
B='models/release/top5/R6/epidemic'
C=['e1_endblend','e2_endblend_w05','e3_schoollag','e3_schoollag_onE1']
mods={c:le.load('models/release/top5/candW/epidemic/'+c) for c in C}; mb=le.load(B)
rng=np.random.default_rng(1234); obs=meta['observables']
st={c:{'frac':[], 'mad':{o:[] for o in obs},'rt':[]} for c in C}
for e in range(40):
    kind=['sustained','order','recovery','composition'][e%4]
    acts=pubsched.public_like(meta,4000,rng,kind)
    init={k:float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in obs}
    yb=mb.predict(dict(init),list(acts),{})
    for c in C:
        t0=time.time(); y=mods[c].predict(dict(init),list(acts),{}); st[c]['rt'].append(time.time()-t0)
        ch=np.zeros(4000,bool)
        for o in obs:
            d=np.array([a[o]-b[o] for a,b in zip(y,yb)]); ch|=np.abs(d)>1e-9; st[c]['mad'][o].append(np.mean(np.abs(d)))
        st[c]['frac'].append(ch.mean())
for c in C:
    print(c, 'sha',mkvariant.folder_sha(__import__('pathlib').Path(ROOT)/'models/release/top5/candW/epidemic'/c), 'rows changed %.3f'%np.mean(st[c]['frac']), {o:round(float(np.mean(v)),3) for o,v in st[c]['mad'].items()}, 'runtime max %.3fs'%max(st[c]['rt']))
