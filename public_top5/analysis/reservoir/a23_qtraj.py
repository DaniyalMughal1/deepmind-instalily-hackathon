import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
r=[r for r in runs if r['exp']=='E103L'][0]; p=pred(BASE,r); y=r['y']['quality']
ys=smooth_err(y,21)  # smoothed truth
A={c:np.array([a[c] for a in r['actions']]) for c in BASE['controls']}
lam=M.corridor_coordinate(r['actions'],BASE['controls'],BASE['r'],BASE['p'])
e300=M.ema(lam,300.0); e100=M.ema(lam,100.0)
for i in range(10,1280,20):
    print('t%4d aer %.2f wd %.2f lam %.2f ema100 %.2f ema300 %.2f | q_s %.4f pred %.4f err %+.4f | L %.0f'%(i+1,A['aeration'][i],A['withdrawal_depth'][i],lam[i],e100[i],e300[i],ys[i],p['quality'][i],p['quality'][i]-ys[i],r['y']['level'][i]))
