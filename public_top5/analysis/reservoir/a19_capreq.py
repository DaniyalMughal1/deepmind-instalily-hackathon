import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
R=[]
for r in runs:
    p=pred(BASE,r); cap=p['level']>=L0-1e-6
    req=np.array([a['release_rate']+a['irrigation_allocation'] for a in r['actions']])
    aer=np.array([a['aeration'] for a in r['actions']]); wd=np.array([a['withdrawal_depth'] for a in r['actions']])
    el=p['level']-r['y']['level']; es=smooth_err(el,9)
    for i in np.where(cap)[0]:
        R.append((r['exp'],r['t'][i],req[i],p['inflow'][i]-req[i],el[i],es[i],aer[i],wd[i]))
import collections
R=np.array([(x[2],x[3],x[4],x[5],x[6],x[7]) for x in R])
print('by req:')
for lo,hi in [(0,2.5),(2.5,6),(6,10),(10,30)]:
    m=(R[:,0]>=lo)&(R[:,0]<hi)
    if m.sum(): print('  req %4.1f-%4.1f n %4d  err %+.2f (dn %+.2f)'%(lo,hi,m.sum(),R[m,2].mean(),R[m,3].mean()))
print('by net inflow (pred inflow - req):')
for lo,hi in [(-5,0),(0,1),(1,2),(2,4),(4,6),(6,8),(8,12)]:
    m=(R[:,1]>=lo)&(R[:,1]<hi)
    if m.sum(): print('  net %4.1f-%4.1f n %4d  err %+.2f (dn %+.2f)'%(lo,hi,m.sum(),R[m,2].mean(),R[m,3].mean()))
print('by aeration/withdrawal:')
for a in (0,1):
  for w in (0,1):
    m=(np.round(R[:,4])==a)&(np.round(R[:,5])==w)
    if m.sum(): print('  aer %d wd %d n %4d err %+.2f'%(a,w,m.sum(),R[m,2].mean()))
