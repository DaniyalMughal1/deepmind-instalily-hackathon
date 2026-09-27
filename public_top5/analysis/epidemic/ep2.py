import sys, numpy as np
sys.path.insert(0,'public_top5/tools'); import localeval as le
runs=le.load_runs('epidemic'); sig=le.sigmas(runs)
F={'l2v0':'models/release/l2v0/epidemic','l2v1':'models/release/l2v1/epidemic','l1v0':'models/release/l1v0/epidemic',
   'st3d7':'models/release/st3/epidemic','R1d8':'models/release/top5/R1/epidemic','R2d10':'models/release/top5/R2/epidemic'}
pub={'pers':0.272,'l2v0':0.2353,'l2v1':0.40,'l1v0':0.5621,'st3d7':0.7257,'R1d8':0.7266,'R2d10':0.7256}
P={}
for k,f in F.items():
    P[k]=[le.predict(f,r) for r in runs]
P['pers']=[{o:np.full(r['T'],r['initial'][o]) for o in r['y']} for r in runs]
def score(k,scale,tmin=0,w='step'):
    tot=[];
    for o in sig:
        s=sig[o]*scale
        vals=[]
        for r,p in zip(runs,P[k]):
            m=(~np.isnan(r['y'][o]))&(r['t']>tmin)
            vals.append(1/(1+np.abs(p[o][m]-r['y'][o][m])/s))
        tot.append(np.mean(np.concatenate(vals)) if w=='step' else np.mean([v.mean() for v in vals if len(v)]))
    return np.mean(tot), tot
for scale in [1,0.5,0.3,0.2,0.1,0.05]:
    print(scale, {k:round(score(k,scale)[0],3) for k in P})
print('run-weighted')
for scale in [1,0.5,0.3,0.2,0.1,0.05]:
    print(scale, {k:round(score(k,scale,w='run')[0],3) for k in P})
print('t>300 only')
for scale in [1,0.5,0.3,0.2,0.1,0.05]:
    print(scale, {k:round(score(k,scale,tmin=300)[0],3) for k in P})
print('pub',pub)
