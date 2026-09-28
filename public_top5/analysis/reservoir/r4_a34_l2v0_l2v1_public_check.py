"""Use the public l2v0 (0.7223) vs l2v1 (0.7117) scores as a test of quality hypotheses: truth proxy = R3 (L/I/O), quality
truth = R3 quality + m0 (H0) or + low-aer correction (H1)."""
import sys, json, importlib.util; sys.path.insert(0,'build')
import numpy as np
from _runner import schedule
meta=json.load(open('static/kit_meta.json'))['reservoir']
def load(f,name):
    spec=importlib.util.spec_from_file_location(name,f+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M); return M
R3=load('models/release/top5/R3/reservoir','r3'); V0=load('models/release/l2v0/reservoir','v0'); V1=load('models/release/l2v1/reservoir','v1')
rngs={'inflow':(8,12),'level':(400,600),'outflow':(4,8),'quality':(0.78,0.94)}
rng=np.random.default_rng(5)
D={k:{'r3':[],'v0':[],'v1':[]} for k in rngs}; AER=[]
for ep in range(40):
    init={k:float(rng.uniform(*rngs[k])) for k in rngs}
    sch=schedule(meta,4000,rng)
    for tag,Mm in (('r3',R3),('v0',V0),('v1',V1)):
        rows=Mm.predict(dict(init),list(sch),{})
        for k in rngs: D[k][tag].append(np.array([r[k] for r in rows]))
    AER.append(R3.ema(np.array([a['aeration'] for a in sch]),60,1.0))
AER=np.concatenate(AER)
for k in D:
    for t in D[k]: D[k][t]=np.concatenate(D[k][t])
sig={'level':120.59,'inflow':1.5766,'outflow':4.2662,'quality':0.0147}
for k in ('level','inflow','outflow'):
    y=D[k]['r3']; s=sig[k]
    print(k,'v0 %.4f v1 %.4f diff %+.4f | mean|v0-v1| %.3f'%(np.mean(1/(1+np.abs(D[k]['v0']-y)/s)),np.mean(1/(1+np.abs(D[k]['v1']-y)/s)),np.mean(1/(1+np.abs(D[k]['v1']-y)/s))-np.mean(1/(1+np.abs(D[k]['v0']-y)/s)),np.mean(np.abs(D[k]['v0']-D[k]['v1']))))
q0,q1,qr=D['quality']['v0'],D['quality']['v1'],D['quality']['r3']
print('quality: mean v0 %.4f v1 %.4f r3 %.4f | mean|v0-v1| %.4f | low-aer rows (EMA<0.4) mean v0 %.4f v1 %.4f r3 %.4f'%(q0.mean(),q1.mean(),qr.mean(),np.mean(np.abs(q0-q1)),q0[AER<0.4].mean(),q1[AER<0.4].mean(),qr[AER<0.4].mean()))
Z=np.random.default_rng(3).standard_normal(len(qr))
for s in (0.008,0.0147,0.02):
    for g,m,sA in ((0,0.00175,0.006),(0.05,0.0,0.004),(0.08,0.0,0.004)):
        # truth relative to R3 (R3 = st1-0.003): truth = st1 + c - m - sA z = r3 + 0.003 + c - m - sA z
        truth=qr+0.003-g*np.maximum(0,0.4-AER)-m-sA*Z
        a=np.mean(1/(1+np.abs(q0-truth)/s)); b=np.mean(1/(1+np.abs(q1-truth)/s))
        print('  s %.4f g %.2f: quality v0 %.4f v1 %.4f diff(obs) %+.4f -> sys %+.4f'%(s,g,a,b,b-a,(b-a)/4))
print('--- sensitivity of inflow/level/outflow deltas to plausible truth deviations from R3')
LR=D['level']['r3']; IR=D['inflow']['r3']; OR=D['outflow']['r3']
s=sig['inflow']
for a in (0,0.2,0.5,1.0):
    tI=IR+a*np.maximum(0,760-LR)/260
    d=np.mean(1/(1+np.abs(D['inflow']['v1']-tI)/s))-np.mean(1/(1+np.abs(D['inflow']['v0']-tI)/s))
    print('inflow truth = clock + %.1f*max(0,760-L)/260: dI %+.4f'%(a,d))
lo=LR<600
print('inflow v0-clock mean at L<600 %+.3f, L>=600 %+.3f | v1-clock L<600 %+.3f L>=600 %+.3f'%((D['inflow']['v0']-IR)[lo].mean(),(D['inflow']['v0']-IR)[~lo].mean(),(D['inflow']['v1']-IR)[lo].mean(),(D['inflow']['v1']-IR)[~lo].mean()))
for dl in (-60,-30,0,30,60):
    tL=LR+dl*np.maximum(0,700-LR)/400
    d=np.mean(1/(1+np.abs(D['level']['v1']-tL)/sig['level']))-np.mean(1/(1+np.abs(D['level']['v0']-tL)/sig['level']))
    print('level truth = R3 + %d*max(0,700-L)/400: dL %+.4f'%(dl,d))
print('--- finer inflow a grid; and dynamic (drain-rate) form')
for a in (0.05,0.1,0.15):
    tI=IR+a*np.maximum(0,760-LR)/260
    d=np.mean(1/(1+np.abs(D['inflow']['v1']-tI)/s))-np.mean(1/(1+np.abs(D['inflow']['v0']-tI)/s))
    print('a %.2f dI %+.4f'%(a,d))
# dynamic: excess only while level is falling (bank return), proportional to EMA10 drop rate below 760
dL=np.concatenate([[0],np.diff(LR)])
for a in (0.05,0.1,0.2):
    ex=a*np.maximum(0,-R3.ema(dL,10,0.0))*(LR<760)
    tI=IR+ex
    d=np.mean(1/(1+np.abs(D['inflow']['v1']-tI)/s))-np.mean(1/(1+np.abs(D['inflow']['v0']-tI)/s))
    print('dyn a %.2f mean excess %.3f dI %+.4f'%(a,ex.mean(),d))
