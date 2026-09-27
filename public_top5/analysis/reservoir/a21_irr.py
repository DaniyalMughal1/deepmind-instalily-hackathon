import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
r=[r for r in runs if r['exp']=='E103L'][0]; p=pred(BASE,r); y=r['y']
for i in list(range(900,960)):
    a=r['actions'][i]
    print('t%4d rel %5.2f irr %4.2f wd %.2f aer %.2f | in %6.3f p %6.3f e %+.3f | L %6.1f pL %6.1f | out %6.2f p %6.2f'%(i+1,a['release_rate'],a['irrigation_allocation'],a['withdrawal_depth'],a['aeration'],y['inflow'][i],p['inflow'][i],y['inflow'][i]-p['inflow'][i],y['level'][i],p['level'][i],y['outflow'][i],p['outflow'][i]))
