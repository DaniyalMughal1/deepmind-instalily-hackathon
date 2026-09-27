import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
late=lambda r,p: r['t']>1150
atcap=lambda r,p: p['level']>=L0-1e-6
print('dLcap   all_level  late_level  E103L<=1150  P1  short')
for d in [0,1,2,3,3.5,4,5,6]:
    m=mod(st_Lcap=L0+d)
    a=scores(m,obs=['level'])['level']; b=scores(m,late,obs=['level'])['level']
    c=scores(m,lambda r,p:(r['exp']=='E103L')&(r['t']<=1150),obs=['level'])['level']
    e=scores(m,lambda r,p:np.full(r['T'],r['exp']=='P1'),obs=['level'])['level']
    f=scores(m,lambda r,p:np.full(r['T'],r['T']<100),obs=['level'])['level']
    o=scores(m,obs=['outflow'])['outflow']
    print('%+.1f  %.5f  %.5f  %.5f  %.5f  %.5f  outflow %.5f'%(d,a,b,c,e,f,o))
