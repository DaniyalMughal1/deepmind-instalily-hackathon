import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
for W in (9,15):
  for o,dv in (('outflow',[-0.05,-0.08,-0.1,-0.12,-0.15]),('level',[2,3,3.4,4])):
    E=[]
    for r in runs:
        p=pred(BASE,r); cap=p['level']>=L0-1e-6
        m=cap.copy(); m[1:]&=cap[:-1]; m[0]=False
        e=smooth_err(p[o]-r['y'][o],W)
        # only use rows whose whole window is steady-cap
        ok=np.convolve(m.astype(float),np.ones(W),'same')>=W-0.5
        E.append(e[ok])
    E=np.concatenate(E); s=sig[o]
    b0=np.mean(1/(1+np.abs(E)/s))
    print('W',W,o,'n',len(E),'dn err mean %+.3f sd %.3f'%(E.mean(),E.std()),' '.join('d%+.2f:%+.4f'%(d,np.mean(1/(1+np.abs(E+d)/s))-b0) for d in dv), '| bias/sigma %.4f'%(abs(E.mean())/s))
