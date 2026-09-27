import sys; sys.path.insert(0,'public_top5/analysis/reservoir'); sys.path.insert(0,'build')
from rlib import *
from _runner import schedule
import importlib.util
sp=importlib.util.spec_from_file_location('l2v1','models/release/l2v1/reservoir/predict.py'); M1=importlib.util.module_from_spec(sp); sp.loader.exec_module(M1)
V1=json.load(open('models/release/l2v1/reservoir/model.json'))
def q1(r): return np.asarray(M1.forecast(V1, r['actions'], r['initial'])['quality'],float)
s=sig['quality']
print('run  n  R1q_raw  l2v1q_raw  R1q_dn  l2v1q_dn   | late R1 raw/dn  l2v1 raw/dn')
for r in runs:
    p=pred(BASE,r)['quality']; v=q1(r); y=r['y']['quality']
    f=lambda e: np.mean(1/(1+np.abs(e)/s))
    L=r['t']>1150
    extra=''
    if L.any(): extra='| late %.4f/%.4f  %.4f/%.4f'%(f((p-y)[L]),f(smooth_err(p-y,15)[L]),f((v-y)[L]),f(smooth_err(v-y,15)[L]))
    print('%-6s %4d %.4f %.4f  %.4f %.4f %s   medE R1 %+.4f l2v1 %+.4f'%(r['exp'],r['T'],f(p-y),f(v-y),f(smooth_err(p-y,15)),f(smooth_err(v-y,15)),extra,np.median(p-y),np.median(v-y)))
meta=json.load(open('static/kit_meta.json'))['reservoir']; census=json.load(open('static/census_summary.json'))['reservoir']['stats']
rng=np.random.default_rng(7); D=[]
for ep in range(12):
    init={k: float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in meta['observables']}
    sch=schedule(meta,4000,rng)
    a=M.forecast(BASE,sch,init)['quality']; b=M1.forecast(V1,sch,init)['quality']; D.append(b-a)
D=np.concatenate(D); print('test-like l2v1-R1 quality: mean %+.4f  mean|d| %.4f  (|d|/sigma %.3f)'%(D.mean(),np.abs(D).mean(),np.abs(D).mean()/s))
# sustained pulse / recovery
for name,act in [('pulse',meta['p']),('recovery',meta['r']),('half',{c:(meta['r'][c]+meta['p'][c])/2 for c in meta['r']})]:
    sch=[dict(act)]*4000; init={'level':500,'inflow':10,'outflow':6,'quality':0.86}
    a=M.forecast(BASE,sch,init)['quality']; b=M1.forecast(V1,sch,init)['quality']
    print(name,'R1 q at t=50,200,1000,4000:',np.round(a[[49,199,999,3999]],4),' l2v1:',np.round(b[[49,199,999,3999]],4))
