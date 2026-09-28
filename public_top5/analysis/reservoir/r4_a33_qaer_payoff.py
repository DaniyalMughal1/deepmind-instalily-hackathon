import sys, json, importlib.util; sys.path.insert(0,'build')
import numpy as np
from _runner import schedule
meta=json.load(open('static/kit_meta.json'))['reservoir']
F='models/release/top5/R3/reservoir'
spec=importlib.util.spec_from_file_location('m',F+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
rng=np.random.default_rng(7)
AER=[]
for ep in range(40):
    sch=schedule(meta,4000,rng); AER.append(M.ema(np.array([a['aeration'] for a in sch]),60,1.0))
AER=np.concatenate(AER)[::2]
Z=np.random.default_rng(3).standard_normal(len(AER))
def G(x,c,m,sA,s): return np.mean(1/(1+np.abs(x-c+m+sA*Z)/s))
prior={0:0.15,0.02:0.10,0.04:0.15,0.06:0.30,0.08:0.20,0.10:0.10}
GD=(0.03,0.04,0.05,0.06)
for s in (0.010,0.0147,0.020):
  for tht in (0.4,0.5):
    ev=np.zeros(len(GD)); evq=0; evc=np.zeros(len(GD)); rows=[]
    for g,pw in prior.items():
        c=-g*np.maximum(0,tht-AER)
        best=None
        for m in np.arange(-0.003,0.005,0.00025):
            for sA in (0.002,0.003,0.004,0.005,0.006,0.007):
                g0,g1,g2=G(0,c,m,sA,s),G(-0.003,c,m,sA,s),G(-0.006,c,m,sA,s)
                err=(g1-g0-0.0032)**2+(g2-g1+0.0332)**2
                if best is None or err<best[0]: best=(err,m,sA,g1)
        err,m,sA,g1=best
        dep=np.array([(G(-0.003+0,c-(-gd*np.maximum(0,0.4-AER)),m,sA,s)-g1)/4 for gd in GD])
        # corr + q_vertex together
        depq=np.array([(G(-0.0018,c-(-gd*np.maximum(0,0.4-AER)),m,sA,s)-g1)/4 for gd in GD])
        qv=(G(-0.0018,c,m,sA,s)-g1)/4
        ev+=pw*dep; evq+=pw*qv; evc+=pw*depq
        rows.append('g_t %.2f rmse %.4f qv %+.4f | %s | +qv %s'%(g,np.sqrt(err/2),qv,' '.join('%+.4f'%d for d in dep),' '.join('%+.4f'%d for d in depq)))
    print('== s %.4f th_t %.1f'%(s,tht)); print('\n'.join('   '+r for r in rows))
    print('   EV: q_vertex %+.4f | corr g_d %s: %s | corr+qv: %s'%(evq,GD,' '.join('%+.4f'%x for x in ev),' '.join('%+.4f'%x for x in evc)))
