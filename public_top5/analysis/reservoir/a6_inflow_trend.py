import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir')
B='models/release/top5/R1/reservoir'
r=[r for r in runs if r['exp']=='E103L'][0]
p=le.predict(B,r); e=r['y']['inflow']-p['inflow']
A=r['actions']; irr=np.array([a['irrigation_allocation'] for a in A]); rel=np.array([a['release_rate'] for a in A])
for a0 in range(0,1280,40):
    sl=slice(a0,a0+40)
    print('t %4d-%4d resid %+.3f  sd %.3f | irr %.2f rel %.2f  level %.0f'%(a0+1,a0+40,e[sl].mean(),e[sl].std(),irr[sl].mean(),rel[sl].mean(),r['y']['level'][sl].mean()))
