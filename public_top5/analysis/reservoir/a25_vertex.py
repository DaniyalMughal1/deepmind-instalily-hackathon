"""Fit public quality curve G(x) = F(k*x + d) (F = local raw pooled curve of the st1 quality shift) to the two public
differences (st1 -> -0.003: +0.0032 obs; -0.003 -> -0.006: -0.0332 obs) and locate the public vertex."""
import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
q0=BASE['obs']['quality']['intercept']+0.003   # st1
xs=np.round(np.arange(0.012,-0.0201,-0.00025),6)
F={}
for W,tag in ((1,'raw'),(15,'dn15')):
    vals=[]
    for x in xs:
        m=mod(int_quality=q0+x)
        vals.append(scores(m,obs=['quality'])['quality'] if W==1 else dn_scores(m,obs=['quality'])['quality'])
    F[tag]=np.array(vals)
for tag in F:
    f=lambda z: np.interp(-z, -xs, F[tag])
    best=None
    for k in np.arange(0.4,2.01,0.02):
        for d in np.arange(-0.006,0.006,0.00005):
            g1=f(k*-0.003+d)-f(d); g2=f(k*-0.006+d)-f(k*-0.003+d)
            err=(g1-0.0032)**2+(g2+0.0332)**2
            if best is None or err<best[0]: best=(err,k,d,g1,g2)
    err,k,d,g1,g2=best
    grid=np.arange(-0.006,0.0005,0.0001)
    G=np.array([f(k*x+d) for x in grid]); i=np.argmax(G)
    print(tag,'k %.2f d %+.5f fit g1 %+.4f g2 %+.4f | public vertex %+.4f ; G(v)-G(-0.003) = %+.4f obs = %+.4f sys; G(-0.0018)-G(-0.003) %+.5f sys; G(-0.0015) %+.5f; G(-0.0022) %+.5f'%(
        k,d,g1,g2,grid[i],G[i]-f(k*-0.003+d),(G[i]-f(k*-0.003+d))/4,(f(k*-0.0018+d)-f(k*-0.003+d))/4,(f(k*-0.0015+d)-f(k*-0.003+d))/4,(f(k*-0.0022+d)-f(k*-0.003+d))/4))
