import sys, json
sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
from scipy.signal import lfilter
R={r['exp']:r for r in le.load_runs('wildlife')}
def ema(x,tau,x0=0.0):
    a=np.exp(-1/tau); return lfilter([1-a],[1,-a],x,zi=[a*x0])[0]
PAIR={'predator_north':'prey_north','predator_south':'prey_south'}
def F(r,prey):
    c=np.array([a['corridor_access'] for a in r['actions']])
    s=np.clip((100.0-prey)/100.0,0,None)
    return np.column_stack([ema(c,6.0),ema(c,40.0),ema(ema(s,10.0),40.0),np.ones(len(c))])
out={}
for tag,blocks in (('all',[('E103L',150,1350),('P1',150,350)]),('preW1',[('E103L',150,1150),('P1',150,350)])):
    out[tag]={}
    for o,po in PAIR.items():
        X=[];Y=[]
        for e,lo,hi in blocks:
            r=R[e]; m=(r['t']>=lo)&(r['t']<=hi)
            X.append(F(r,r['y'][po])[m]); Y.append(r['y'][o][m])
        X=np.vstack(X);Y=np.concatenate(Y)
        cf,*_=np.linalg.lstsq(X,Y,rcond=None)
        out[tag][o]=[float(x) for x in cf]
        print(tag,o,cf,'rmse',np.sqrt(np.mean((X@cf-Y)**2)),'n',len(Y))
json.dump(out,open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_coef.json','w'),indent=1)
