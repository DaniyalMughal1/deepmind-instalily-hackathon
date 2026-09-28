"""R5 lane: r5_a42 with finer grids (g_t 0-0.08 step 0.005, th_t 0.3-0.5, m, sA) and tolerance argv[1] (system units, default 0.0003) on all three public constraints; more candidates.
(intercept shift x, deployed low-aeration g_d) candidates vs R3 (x=-0.003, g_d=0). Same payoff model as r4_a33
(G = mean 1/(1+|x - c + m + sA*Z|/s) over test-like EMA60(aeration)); constraints: R1-st1 = +0.0032, R2-R1 = -0.0332
(quality-obs units) and now R4-R3 = -0.0005 (system units = quality/4). Read-only."""
import sys, json, importlib.util; sys.path.insert(0,'build')
import numpy as np
from _runner import schedule
meta=json.load(open('static/kit_meta.json'))['reservoir']
F='models/release/top5/R3/reservoir'
spec=importlib.util.spec_from_file_location('m',F+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
rng=np.random.default_rng(7)
AER=[]
for ep in range(40):
    sch=schedule(meta,4000,rng); AER.append(M.ema(np.array([a['aeration'] for a in sch]),60,1.0))
AER=np.concatenate(AER)[::4]
Z=np.random.default_rng(3).standard_normal(len(AER))
def G(x,c,m,sA,s): return np.mean(1/(1+np.abs(x-c+m+sA*Z)/s))
print('frac rows EMA60aer<0.4: %.3f  <0.3: %.3f  mean deficit max(0,0.4-X) %.4f'%(np.mean(AER<0.4),np.mean(AER<0.3),np.mean(np.maximum(0,0.4-AER))))
CANDS=[(x,gd) for x in (-0.003,-0.0024,-0.0018) for gd in (0.0,0.01,0.015,0.02,0.025,0.03)]
tol=float(sys.argv[1]) if len(sys.argv)>1 else 0.0003
post=[];vals=[]
for s in (0.010,0.0147,0.020):
  for tht in (0.3,0.4,0.5):
    for g in np.arange(0,0.0801,0.005):
        c=-g*np.maximum(0,tht-AER)
        for m in np.arange(-0.004,0.006,0.00025):
            for sA in (0.001,0.002,0.003,0.004,0.005,0.006,0.008):
                g0,g1,g2=G(0,c,m,sA,s),G(-0.003,c,m,sA,s),G(-0.006,c,m,sA,s)
                g4=G(-0.003,c+0.04*np.maximum(0,0.4-AER),m,sA,s)
                r=np.array([(g1-g0-0.0032)/4,(g2-g1+0.0332)/4,(g4-g1)/4+0.0005])
                w=np.exp(-0.5*np.sum((r/tol)**2))
                if w<1e-6: continue
                v=[(G(x,c+gd*np.maximum(0,0.4-AER),m,sA,s)-g1)/4 for x,gd in CANDS]
                post.append((w,s,tht,g,m,sA)); vals.append(v)
W=np.array([p[0] for p in post]); W=W/W.sum(); V=np.array(vals)
print('n support', len(post))
for key,idx in (('s',1),('th',2),('g_t',3)):
    d={}
    for w,p in zip(W,post): d[p[idx]]=d.get(p[idx],0)+w
    print(key, {k:round(v,3) for k,v in sorted(d.items())})
ev=W@V; sd=np.sqrt(W@(V-ev)**2)
for (x,gd),e,sdd,lo,hi in zip(CANDS,ev,sd,np.percentile(V,10,axis=0),np.percentile(V,90,axis=0)):
    print('x %+.4f g_d %.2f  EV %+.5f sd %.5f  (unweighted p10 %+.5f p90 %+.5f)'%(x,gd,e,sdd,lo,hi))
