import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
bins=[(0,5),(5,15),(15,30),(30,60),(60,120),(120,400)]
for ex in ['P1','E103L']:
    r=[r for r in runs if r['exp']==ex][0]; p=pred(BASE,r)
    cap=p['level']>=L0-1e-6
    since=np.full(r['T'],-1)
    c=-1
    for i in range(r['T']):
        c = c+1 if cap[i] else -1
        since[i]=c
    el=p['level']-r['y']['level']; eo=p['outflow']-r['y']['outflow']
    for b in bins:
        m=(since>=b[0])&(since<b[1])
        if m.sum(): print(ex,'since entry',b,'n %3d  level err %+.2f  outflow err %+.3f  (truth L %.1f)'%(m.sum(),el[m].mean(),eo[m].mean(),r['y']['level'][m].mean()))
