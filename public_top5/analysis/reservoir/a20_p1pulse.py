import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
r=[r for r in runs if r['exp']=='P1'][0]; p=pred(BASE,r); y=r['y']
for i in range(225,290):
    a=r['actions'][i]
    print('t%4d rel %4.1f irr %3.1f | in %6.3f p %6.3f e %+.3f | L %6.1f pL %6.1f | out %6.2f p %6.2f'%(i+1,a['release_rate'],a['irrigation_allocation'],y['inflow'][i],p['inflow'][i],y['inflow'][i]-p['inflow'][i],y['level'][i],p['level'][i],y['outflow'][i],p['outflow'][i]))
