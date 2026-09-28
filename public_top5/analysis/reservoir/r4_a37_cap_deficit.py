import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le, json
runs=le.load_runs('reservoir')
P=None
allrows=[]
for r in runs:
    y=r['y']; A=r['actions']
    req=np.array([a['release_rate']+a['irrigation_allocation'] for a in A])
    Lprev=np.concatenate([[r['initial']['level']],y['level'][:-1]])
    Ls=np.convolve(np.concatenate([[Lprev[0]]*2,Lprev,[Lprev[-1]]*2]),np.ones(5)/5,'valid')
    lim=(req>y['outflow']+0.6)&(Lprev<930)
    for j in np.where(lim)[0]: allrows.append((r['exp'],j+1,Ls[j],y['outflow'][j]))
v=np.array([(L,q) for e,t,L,q in allrows if e=='P1' and t>203])
s=np.polyfit(v[:,0],v[:,1],1); print('P1 fit', s)
for e,t,L,q in allrows:
    if e=='E103L':
        d=q-np.polyval(s,L)
        if t%3==0 or t in (1151,1152,1153,481,482,504,505,532,533,637,638,877,878): print(e,t,'L %.0f out %.2f deficit %+.2f'%(L,q,d))
