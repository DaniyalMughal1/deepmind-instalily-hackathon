import sys, json, numpy as np, importlib.util
sys.path.insert(0,'build'); from _runner import schedule
meta=json.load(open('static/kit_meta.json'))['power_grid']
census=json.load(open('static/census_summary.json'))['power_grid']['stats']
def load(f,n):
    sp=importlib.util.spec_from_file_location(n,f+'/predict.py'); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
st2=load('models/release/st2/power_grid','st2')
rng=np.random.default_rng(20260927)
C=['price_signal','reserve_dispatch','charging_allowance','interconnector']
P=[];A=[];T=[]
for ep in range(40):
    init={k: float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in meta['observables']}
    s=schedule(meta,4000,rng)
    rows=st2.predict(dict(init),list(s),{})
    P.append(np.array([r['renewable_share'] for r in rows])); A.append(np.array([[a[c] for c in C] for a in s])); T.append(np.arange(4000))
P=np.concatenate(P);A=np.concatenate(A);T=np.concatenate(T)
np.savez('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/tl40.npz',P=P,A=A,T=T)
ic=A[:,3]; d=A[:,1]
for a in [0.20,0.16,0.14,0.12,0.10,0.08,0.06,0.04]:
    for k in [0.36]:
        cap=a+k*ic; b=P>cap
        print(a,k,'bite %.4f'%b.mean(),'mean cut %.4f'%np.mean(np.where(b,P-cap,0)),'| d<105 & ic<.5 frac of bitten: %.2f'%np.mean((d[b]<105)), 'mean d %.1f ic %.2f pred %.3f'%(d[b].mean(),ic[b].mean(),P[b].mean()))
print('st2 pred by regime:')
for lo,hi in [(0,1e-9),(1e-9,30),(30,60),(60,90),(90,105),(105,151)]:
    for il,ih in [(0,0.2),(0.2,0.4),(0.4,0.7),(0.7,1.01)]:
        m=(d>=lo)&(d<hi if hi>1e-9 else d<=0)&(ic>=il)&(ic<ih) if lo>0 or hi>1e-9 else None
        if lo==0: m=(d==0)&(ic>=il)&(ic<ih)
        else: m=(d>lo)&(d<hi)&(ic>=il)&(ic<ih)
        if m.sum(): print(' d',lo,hi,'ic',il,ih,'frac %.4f'%m.mean(),'pred mean %.3f p10 %.3f p90 %.3f'%(P[m].mean(),np.percentile(P[m],10),np.percentile(P[m],90)))
