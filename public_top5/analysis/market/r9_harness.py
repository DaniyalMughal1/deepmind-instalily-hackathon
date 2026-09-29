"""R9 market lane harness (read-only): R8 outputs and the R8 chain without its final lead layer (B0) on every local run, the lead transform, and a per-segment compare() at public-like sigma (price 6.5, volume 0.5, depth 9)."""
import sys, json, importlib.util
import numpy as np
ROOT='<repo>/'
sys.path.insert(0, ROOT+'public_top5/tools')
import localeval as L
BASE='models/release/top5/R8/market'
SIG={'price':6.5,'volume':0.5,'depth':9.0}
RUNS=L.load_runs('market')
spec=importlib.util.spec_from_file_location('r8m', ROOT+BASE+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
MODEL=json.load(open(ROOT+BASE+'/model.json'))
PRE=json.loads(json.dumps(MODEL)); PRE['structure']=[s for s in PRE['structure'] if s['kind']!='market_price_lead_r8']
LEAD=[s for s in MODEL['structure'] if s['kind']=='market_price_lead_r8'][0]
LO,HI=LEAD['lo'],LEAD['hi']
def fc(model, actions, initial):
    return {k: np.asarray(v,float) for k,v in M.forecast(model, list(actions), dict(initial)).items()}
B8={r['run_id']: fc(MODEL, r['actions'], r['initial']) for r in RUNS}
B0={r['run_id']: fc(PRE, r['actions'], r['initial']) for r in RUNS}
def lead(p,tau,k,t0=100,lo=LO,hi=HI):
    out=p.copy()
    if len(p)<=t0: return out
    e=p[t0-1]
    for i in range(t0,len(p)):
        e+=(p[i]-e)/tau; out[i]=p[i]+k*(p[i]-e)
    return np.clip(out,lo,hi)
SEGS=(('P1', lambda r: np.full(r['T'], r['exp']=='P1')),
      ('L101-800', lambda r: (r['t']>100)&(r['t']<=800)&(r['exp']=='E103L')),
      ('L801-1150', lambda r: (r['t']>800)&(r['t']<=1150)&(r['exp']=='E103L')),('W1', lambda r: r['t']>1150),
      ('short', lambda r: np.full(r['T'], r['T']<=100)))
def compare(fn, obs='price', tag='', base=B8, sig=None, verbose=True):
    s=sig or SIG[obs]
    pb,pc,seg=[],[],{}
    for r in RUNS:
        b=base[r['run_id']][obs]; c=np.asarray(fn(r),float); y=r['y'][obs]; m=~np.isnan(y)
        sb=1/(1+np.abs(b-y)/s); sc=1/(1+np.abs(c-y)/s)
        pb.append(sb[m]); pc.append(sc[m])
        for k,f in SEGS:
            mk=f(r)&m
            if mk.any(): seg.setdefault(k,[0,0]); seg[k][0]+=float((sc-sb)[mk].sum()); seg[k][1]+=int(mk.sum())
    d=float(np.concatenate(pc).mean()-np.concatenate(pb).mean())
    out={'pooled':d, **{k:v[0]/v[1] for k,v in seg.items()}}
    if verbose: print(f'{tag:34s} pooled {d:+.5f} | '+' '.join(f'{k}:{v[0]/v[1]:+.4f}' for k,v in seg.items()), flush=True)
    return out
