import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R1/reservoir'
r=[r for r in runs if r['exp']=='E103L'][0]
p=le.predict(B,r)
A=r['actions']
prev=None; start=1
segs=[]
for i,a in enumerate(A+[None]):
    key=None if a is None else tuple(round(a[c],3) for c in ['release_rate','irrigation_allocation','withdrawal_depth','aeration'])
    if key!=prev:
        if prev is not None: segs.append((start,i,prev))
        prev=key; start=i+1
for s,e,k in segs:
    sl=slice(s-1,e)
    y=r['y']; 
    print('t%5d-%5d len%4d act %-28s L %6.1f->%6.1f pL %6.1f->%6.1f eL %+6.1f | out %5.2f pO %5.2f | in %5.2f pI %5.2f | q %.3f->%.3f pq %.3f->%.3f eq %+.4f'%(
      s,e,e-s+1,str(k),y['level'][s-1],y['level'][e-1],p['level'][s-1],p['level'][e-1],np.mean(p['level'][sl]-y['level'][sl]),
      np.mean(y['outflow'][sl]),np.mean(p['outflow'][sl]),np.mean(y['inflow'][sl]),np.mean(p['inflow'][sl]),
      y['quality'][s-1],y['quality'][e-1],p['quality'][s-1],p['quality'][e-1],np.mean(p['quality'][sl]-y['quality'][sl])))
