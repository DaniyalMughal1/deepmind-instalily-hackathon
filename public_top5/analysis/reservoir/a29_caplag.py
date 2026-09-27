import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']; s=sig['outflow']
def run(tau,b,W=9):
    E=[];E0=[]
    for r in runs:
        p=pred(BASE,r); cap=np.isclose(p['level'],L0,atol=1e-6)
        if not cap.any(): continue
        o=p['outflow'].copy()
        if tau>0:
            # lagged spill: at cap rows, outflow = ema of base outflow (reset on entry) - b
            prev=None
            for i in range(r['T']):
                if cap[i]:
                    prev = o[i] if prev is None else prev + (p['outflow'][i]-prev)/tau
                    o[i]=prev-b
                else: prev=None
        else:
            o=np.where(cap,o-b,o)
        e=smooth_err(o-r['y']['outflow'],W); e0=smooth_err(p['outflow']-r['y']['outflow'],W)
        ok=np.convolve(cap.astype(float),np.ones(W),'same')>=W-0.5
        E.append(e[ok]);E0.append(e0[ok])
    E=np.concatenate(E);E0=np.concatenate(E0)
    return E.mean(),E.std(),np.mean(1/(1+np.abs(E)/s))-np.mean(1/(1+np.abs(E0)/s))
for tau in (0,1.5,2,3,4,6):
    for b in (0.0,0.05,0.08,0.1):
        m,sd,g=run(tau,b); print('tau %.1f b %.2f: dn err mean %+.3f sd %.3f gain/row %+.4f'%(tau,b,m,sd,g))
