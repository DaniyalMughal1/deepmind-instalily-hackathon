import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir')
B='models/release/top5/R1/reservoir'
for ex in ['P1','E101A','E101B','E102A','E102B']:
    r=[r for r in runs if r['exp']==ex][0]
    p=le.predict(B,r); y=r['y']; A=r['actions']
    print(ex)
    step=5 if ex=='P1' else 3
    for i in range(0,r['T'],step):
        a=A[i]
        print('t%4d act %5.2f %4.2f %4.2f %4.2f | in %6.3f p %6.3f e %+.3f | out %6.2f p %6.2f | L %6.1f p %6.1f | q %.4f p %.4f'%(i+1,a['release_rate'],a['irrigation_allocation'],a['withdrawal_depth'],a['aeration'],
            y['inflow'][i],p['inflow'][i],y['inflow'][i]-p['inflow'][i],y['outflow'][i],p['outflow'][i],y['level'][i],p['level'][i],y['quality'][i],p['quality'][i]))
