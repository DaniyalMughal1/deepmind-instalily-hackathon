"""Fit quality correction -g*max(0, th - EMA_tau(aeration)) on t<=1150 rows; test on W1 (t>1150)."""
import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
s=sig['quality']
P={r['run_id']:pred(BASE,r)['quality'] for r in runs}
AER={r['run_id']:np.array([a['aeration'] for a in r['actions']]) for r in runs}
def corr(r,g,th,tau):
    ea=M.ema(AER[r['run_id']],tau,1.0)   # starts at reference aeration 1
    return -g*np.maximum(0.0,th-ea)
def sc(g,th,tau,sel,W=15):
    S=0;N=0
    for r in runs:
        m=sel(r)
        if m.sum()==0: continue
        e=smooth_err(P[r['run_id']]+corr(r,g,th,tau)-r['y']['quality'],W)
        S+=np.sum(1/(1+np.abs(e[m])/s)); N+=m.sum()
    return S/N
tr=lambda r: (r['t']<=1150)&(r['t']>5)
te=lambda r: r['t']>1150
allr=lambda r: r['t']>0
base_tr,base_te,base_all=sc(0,0.3,60,tr),sc(0,0.3,60,te),sc(0,0.3,60,allr)
print('base dn: train %.4f  test(W1) %.4f  all %.4f'%(base_tr,base_te,base_all))
best=[]
for tau in (30,60,100,150,200):
    for th in (0.2,0.3,0.4,0.5):
        for g in (0.02,0.04,0.06,0.08,0.1):
            best.append((sc(g,th,tau,tr),g,th,tau))
best.sort(reverse=True)
for v,g,th,tau in best[:8]:
    print('train %.4f (%+.4f)  test %.4f (%+.4f) all %.4f | g %.2f th %.2f tau %d'%(v,v-base_tr,sc(g,th,tau,te),sc(g,th,tau,te)-base_te,sc(g,th,tau,allr),g,th,tau))
# per-run effect of the best
v,g,th,tau=best[0]
for r in runs:
    a=sc(0,th,tau,lambda rr: np.full(rr['T'],rr['run_id']==r['run_id'])); b=sc(g,th,tau,lambda rr: np.full(rr['T'],rr['run_id']==r['run_id']))
    print('  ',r['exp'],'%.4f -> %.4f'%(a,b))
