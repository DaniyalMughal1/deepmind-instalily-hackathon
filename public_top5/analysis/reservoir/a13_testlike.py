"""Fraction of test-like 4,000-step rows at the spill cap under the base model; level/quality distributions."""
import sys; sys.path.insert(0,'public_top5/analysis/reservoir'); sys.path.insert(0,'build')
from rlib import *
from _runner import schedule
meta=json.load(open('static/kit_meta.json'))['reservoir']
census=json.load(open('static/census_summary.json'))['reservoir']['stats']
rng=np.random.default_rng(20260927)
L0=BASE['structure']['Lcap']
F=[];LV=[];Q=[];OUT=[];IN=[]
import time
for ep in range(24):
    init={k: float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in meta['observables']}
    sch=schedule(meta,4000,rng)
    t0=time.time(); p=M.forecast(BASE,sch,init); dt=time.time()-t0
    F.append(np.mean(p['level']>=L0-1e-6)); LV.append(p['level']); Q.append(p['quality']); OUT.append(p['outflow'])
print('at-cap frac per episode', np.round(F,2), 'mean %.3f'%np.mean(F), 'forecast sec %.3f'%dt)
LV=np.concatenate(LV); print('level sd %.1f mean %.1f  q10/50/90'%(LV.std(),LV.mean()), np.percentile(LV,[10,50,90]).round(0))
Q=np.concatenate(Q); print('quality pred sd %.4f mean %.4f range %.4f..%.4f'%(Q.std(),Q.mean(),Q.min(),Q.max()))
O=np.concatenate(OUT); print('outflow sd %.2f'%O.std())
