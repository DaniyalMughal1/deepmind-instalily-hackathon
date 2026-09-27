import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
s=sig['quality']
for r in runs:
    p=pred(BASE,r)['quality']; y=r['y']['quality']
    print(r['exp'],'q0 %.4f | t1..8 truth %s | pred %s'%(r['initial']['quality'],np.round(y[:8],3),np.round(p[:8],3)))
def qi(r,a,b,tau):
    p=pred(BASE,r)['quality']; t=np.arange(r['T'])
    anchor=a+b*float(r['initial']['quality'])
    return p+(anchor-p[0])*np.exp(-t/tau)
def ev(a,b,tau,n=30):
    S=[];S0=[]
    for r in runs:
        y=r['y']['quality'][:n]
        S.append(np.mean(1/(1+np.abs(qi(r,a,b,tau)[:n]-y)/s))); S0.append(np.mean(1/(1+np.abs(pred(BASE,r)['quality'][:n]-y)/s)))
    return np.mean(S),np.mean(S0),S
best=None
for b in (0.0,0.5,1.0):
    for a in np.arange(-0.05,0.95,0.005):
        for tau in (2,3,4,6,8):
            v,v0,_=ev(a,b,tau)
            if best is None or v>best[0]: best=(v,a,b,tau,v0)
print('best first-30 rows: score %.4f (base %.4f) a %.3f b %.2f tau %d'%best)
v,a,b,tau,v0=best
_,_,S=ev(a,b,tau)
print('per-run first30:',np.round(S,3))
# leave-one-run-out check for b=1 (anchor = q0 + a)
for i,r in enumerate(runs):
    bb=None
    for aa in np.arange(-0.02,0.08,0.0025):
        for tt in (2,3,4,6,8):
            sc=np.mean([np.mean(1/(1+np.abs(qi(rr,aa,1.0,tt)[:30]-rr['y']['quality'][:30])/s)) for j,rr in enumerate(runs) if j!=i])
            if bb is None or sc>bb[0]: bb=(sc,aa,tt)
    rr=runs[i]; y=rr['y']['quality'][:30]
    print(' LORO',rr['exp'],'a %.4f tau %d -> held-out first30 %.3f vs base %.3f'%(bb[1],bb[2],np.mean(1/(1+np.abs(qi(rr,bb[1],1.0,bb[2])[:30]-y)/s)),np.mean(1/(1+np.abs(pred(BASE,rr)['quality'][:30]-y)/s))))
