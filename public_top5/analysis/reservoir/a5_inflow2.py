import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le, json, math
runs=le.load_runs('reservoir')
r=[r for r in runs if r['exp']=='E103L'][0]
y=r['y']['inflow']; t=r['t'].astype(float)
for P in (67.7485, 67.74, 67.735):
    print('P',P)
    for a0 in list(range(0,1150,230))+[1150]:
        sl=slice(a0,min(a0+230,1280) if a0<1150 else 1280); tt=t[sl]; w=2*np.pi*tt/P
        X=np.column_stack([np.ones_like(tt),np.sin(w),np.cos(w)])
        c,*_=np.linalg.lstsq(X,y[sl],rcond=None)
        print('  win %4d-%4d mean %.3f amp %.3f phase %+.4f'%(a0+1,sl.stop,c[0],np.hypot(c[1],c[2]),math.atan2(c[2],c[1])))
# pooled short-run phase (t 16..350) for other runs
