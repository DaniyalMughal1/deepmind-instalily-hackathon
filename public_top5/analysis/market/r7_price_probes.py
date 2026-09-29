"""R7 market lane (read-only): price-mechanism probes vs R5 at sigma 6.5 per run/segment: input dead time, phase lead (all t, and t>100), time-since-release bias. Only the t>100 lead (tau 150, k 0.15) cleared the bar -> r8_pricelead."""
import sys, json, importlib.util
import numpy as np
sys.path.insert(0, '<repo>/public_top5/tools')
import localeval as L
ROOT='<repo>/'
BASE='models/release/top5/R5/market'
SIG={'price':6.5,'volume':0.5,'depth':9.0}
RUNS=L.load_runs('market')
spec=importlib.util.spec_from_file_location('r5m', ROOT+BASE+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
MODEL=json.load(open(ROOT+BASE+'/model.json'))
def fc(actions, initial, model=MODEL):
    return {k: np.asarray(v,float) for k,v in M.forecast(model, list(actions), dict(initial)).items()}
BO={r['run_id']: fc(r['actions'], r['initial']) for r in RUNS}
SEGS=(('short', lambda r: np.full(r['T'], r['T']<=300)),('L<=800', lambda r: (r['t']<=800)&(r['exp']=='E103L')),
      ('L801-1150', lambda r: (r['t']>800)&(r['t']<=1150)&(r['exp']=='E103L')),('W1', lambda r: r['t']>1150))
def compare(fn, obs='price', tag=''):
    pb,pc,per,seg=[],[],{},{}
    for r in RUNS:
        b=BO[r['run_id']][obs]; c=np.asarray(fn(r, BO[r['run_id']]),float); y=r['y'][obs]; m=~np.isnan(y)
        sb=1/(1+np.abs(b-y)/SIG[obs]); sc=1/(1+np.abs(c-y)/SIG[obs])
        pb.append(sb[m]); pc.append(sc[m]); per[r['exp']]=float(sc[m].mean()-sb[m].mean())
        for k,f in SEGS:
            mk=f(r)&m
            if mk.any(): seg.setdefault(k,[0,0]); seg[k][0]+=float((sc-sb)[mk].sum()); seg[k][1]+=int(mk.sum())
    d=float(np.concatenate(pc).mean()-np.concatenate(pb).mean())
    print(f'{tag:34s} pooled {d:+.4f} | '+' '.join(f'{k}:{v:+.4f}' for k,v in per.items())+' | '+' '.join(f'{k}:{v[0]/v[1]:+.4f}' for k,v in seg.items()), flush=True)
    return d

for d in (1,2,3,5,8,12):
    def fn(r,o,d=d):
        acts=[{'interest_rate':0.0,'transaction_tax':0.0}]*d+list(r['actions'])[:-d]
        return fc(acts, r['initial'])['price']
    compare(fn,'price',f'delay {d}')
def lead(p,tau,k,t0):
    out=p.copy()
    if len(p)<=t0: return out
    d=p[t0-1]
    for i in range(t0,len(p)):
        d+=(p[i]-d)/tau; out[i]=p[i]+k*(p[i]-d)
    return out
for tau in (40,80,150):
    for k in (0.15,0.3,0.5):
        compare(lambda r,o,tau=tau,k=k: lead(o['price'],tau,k,100),'price',f'lead100 tau{tau} k{k}')
