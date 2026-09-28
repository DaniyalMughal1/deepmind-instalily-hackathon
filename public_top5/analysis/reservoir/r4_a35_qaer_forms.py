import sys; sys.path.insert(0,'public_top5/tools'); sys.path.insert(0,'public_top5/analysis/reservoir')
import numpy as np, localeval as le
from rlib import smooth_err
import importlib.util
runs=le.load_runs('reservoir'); sig=le.sigmas(runs); s=sig['quality']
F='models/release/top5/R3/reservoir'
spec=importlib.util.spec_from_file_location('m',F+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
P={r['run_id']:le.predict(F,r)['quality'] for r in runs}
AER={r['run_id']:np.array([a['aeration'] for a in r['actions']]) for r in runs}
def corr(r,g,th,tau,form):
    a=AER[r['run_id']]
    if form=='hinge_ema': return -g*np.maximum(0.0,th-M.ema(a,tau,1.0))
    else: return -g*M.ema(np.maximum(0.0,th-a),tau,0.0)
def sc(g,th,tau,form,sel,W):
    S=0;N=0
    for r in runs:
        m=sel(r)
        if m.sum()==0: continue
        e=P[r['run_id']]+corr(r,g,th,tau,form)-r['y']['quality']
        e=smooth_err(e,W) if W>1 else e
        S+=np.sum(1/(1+np.abs(e[m])/s)); N+=m.sum()
    return S/N
tr=lambda r: (r['t']<=1150)
te=lambda r: r['t']>1150
al=lambda r: r['t']>0
print('R3 base: raw all %.4f late %.4f | dn all %.4f train %.4f late %.4f'%(sc(0,.4,60,'hinge_ema',al,1),sc(0,.4,60,'hinge_ema',te,1),sc(0,.4,60,'hinge_ema',al,15),sc(0,.4,60,'hinge_ema',tr,15),sc(0,.4,60,'hinge_ema',te,15)))
b=[sc(0,.4,60,'hinge_ema',al,1),sc(0,.4,60,'hinge_ema',te,1),sc(0,.4,60,'hinge_ema',tr,15),sc(0,.4,60,'hinge_ema',te,15)]
for form in ('hinge_ema','ema_hinge'):
  res=[]
  for tau in (30,60,100,150):
    for th in (0.3,0.4,0.5,0.6):
      for g in (0.02,0.04,0.06,0.08,0.10):
        res.append((sc(g,th,tau,form,tr,15),g,th,tau))
  res.sort(reverse=True)
  print('==',form,'top by TRAIN dn')
  for v,g,th,tau in res[:6]:
    print('  g %.2f th %.1f tau %3d | train dn %+.4f | late dn %+.4f late raw %+.4f all raw %+.4f  -> sys-eq all raw %+.5f'%(g,th,tau,v-b[2],sc(g,th,tau,form,te,15)-b[3],sc(g,th,tau,form,te,1)-b[1],sc(g,th,tau,form,al,1)-b[0],(sc(g,th,tau,form,al,1)-b[0])/4))
for g,th,tau in ((0.04,0.4,60),(0.06,0.4,60),(0.08,0.4,60),(0.05,0.45,60)):
    print('hinge_ema g %.2f th %.2f tau %d | train dn %+.4f late dn %+.4f | per-run dn: %s'%(g,th,tau,sc(g,th,tau,'hinge_ema',tr,15)-b[2],sc(g,th,tau,'hinge_ema',te,15)-b[3],
      ' '.join('%s %+.4f'%(r['exp'],sc(g,th,tau,'hinge_ema',lambda rr,rid=r['run_id']: np.full(rr['T'],rr['run_id']==rid),15)-sc(0,th,tau,'hinge_ema',lambda rr,rid=r['run_id']: np.full(rr['T'],rr['run_id']==rid),15)) for r in runs)))
