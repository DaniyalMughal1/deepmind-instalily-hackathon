"""Is a big public cluster of over-predicted low-aeration rows compatible with the public quality shift results?
G(x) = E[1/(1+|e+x|/s)], e ~ (1-f) N(mA, sA) + f N(mA+D, sB).  Public: G(-.003)-G(0)=+.0032, G(-.006)-G(-.003)=-.0332."""
import numpy as np
rng=np.random.default_rng(0); Z=rng.standard_normal(40000)
def G(x,f,mA,sA,D,sB,s):
    n=len(Z); k=int(f*n)
    e=np.concatenate([mA+sA*Z[k:], mA+D+sB*Z[:k]])
    return np.mean(1/(1+np.abs(e+x)/s))
for s in (0.0147,):
  for f,D in [(0.0,0.0),(0.1,0.01),(0.2,0.01),(0.3,0.01),(0.47,0.01),(0.2,0.02),(0.3,0.015)]:
    best=None
    for mA in np.arange(-0.004,0.008,0.00025):
        for sA in (0.002,0.004,0.006,0.008,0.01,0.014):
            g0=G(0,f,mA,sA,D,0.006,s); g1=G(-0.003,f,mA,sA,D,0.006,s); g2=G(-0.006,f,mA,sA,D,0.006,s)
            err=(g1-g0-0.0032)**2+(g2-g1+0.0332)**2
            if best is None or err<best[0]: best=(err,mA,sA,g1-g0,g2-g1,g1)
    err,mA,sA,d1,d2,g1=best
    print('f %.2f D %.3f: best mA %+.5f sA %.3f -> d1 %+.4f d2 %+.4f (target +.0032 -.0332)  level G(-.003)=%.3f  rmse %.4f'%(f,D,mA,sA,d1,d2,g1,np.sqrt(err/2)))
