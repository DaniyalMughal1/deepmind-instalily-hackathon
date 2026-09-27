"""Top-of-pool mechanism: crest raised by dL and an extra loss c2*max(0, L-Lk) in the level balance."""
import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
st=BASE['structure']
def path(c, k, tauG, goff, cap0, cap1, Lcap, req, inflow, L0, c2, Lk):
    n=len(req); L,G=float(L0),float(L0)+goff
    level,outflow=np.empty(n),np.empty(n)
    for i in range(n):
        deliv=max(0.0,min(req[i],cap0+cap1*(L-800.0)))
        Ln=L+inflow[i]-deliv-c*L-k*(L-G)-c2*max(0.0,L-Lk)
        G+=(L-G)/tauG
        spill=max(0.0,Ln-Lcap)
        L=min(max(Ln-spill,0.0),Lcap)
        level[i],outflow[i]=L,deliv+spill
    return level,outflow
def mkpred(dL,c2,Lk):
    def f(model,r):
        p=pred(model,r)
        L0=M._reservoir_level0(st,r['initial'])
        req=M._control(st,r['actions'],'release_rate')+M._control(st,r['actions'],'irrigation_allocation')
        lv,of=path(st['c'],st['k'],st['tauG'],st['goff'],st['cap0'],st['cap1'],st['Lcap']+dL,req,p['inflow'],L0,c2,Lk)
        p=dict(p); p['level']=lv; p['outflow']=of; return p
    return f
W={'level':15,'outflow':9}
late=lambda r,p: r['t']>1150
b=dn_scores(BASE,obs=['level','outflow'],W=W); bl=dn_scores(BASE,late,obs=['level','outflow'],W=W)
print('base dn level %.5f outflow %.5f | late %.5f %.5f'%(b['level'],b['outflow'],bl['level'],bl['outflow']))
res=[]
for dL in (0.0,3.4):
    for Lk in (850,880,900,920):
        for c2 in (0.0,0.002,0.004,0.006,0.01):
            if c2==0 and Lk!=850: continue
            a=dn_scores(BASE,obs=['level','outflow'],W=W,predfn=mkpred(dL,c2,Lk)); l=dn_scores(BASE,late,obs=['level','outflow'],W=W,predfn=mkpred(dL,c2,Lk))
            res.append((a['level']+a['outflow'],dL,Lk,c2,a['level'],a['outflow'],l['level'],l['outflow']))
            print('dL %.1f Lk %d c2 %.3f: level %.5f (%+.4f) outflow %.5f (%+.4f) | late %.5f %.5f'%(dL,Lk,c2,a['level'],a['level']-b['level'],a['outflow'],a['outflow']-b['outflow'],l['level'],l['outflow']))
