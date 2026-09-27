import sys; sys.path.insert(0,'public_top5/analysis/reservoir'); sys.path.insert(0,'build')
from rlib import *
from _runner import schedule
s=sig['quality']
def corr(actions,g,th,tau):
    a=np.array([float(x.get('aeration',1.0)) for x in actions]); ea=M.ema(np.clip(a,0,1),tau,1.0)
    return -g*np.maximum(0.0,th-ea)
meta=json.load(open('static/kit_meta.json'))['reservoir']; census=json.load(open('static/census_summary.json'))['reservoir']['stats']
rng=np.random.default_rng(11); SCH=[]
for ep in range(16):
    init={k: float(rng.uniform(census[k]['quantiles']['min'],census[k]['quantiles']['max'])) for k in meta['observables']}
    SCH.append(schedule(meta,4000,rng))
for g,th,tau in [(0.04,0.5,60),(0.06,0.5,60),(0.08,0.4,60),(0.04,0.4,60),(0.03,0.5,60)]:
    out=[]
    for r in runs:
        p=pred(BASE,r)['quality']+corr(r['actions'],g,th,tau); y=r['y']['quality']
        e=p-y; es=smooth_err(e,15)
        out.append((r['exp'],np.mean(1/(1+np.abs(e)/s)),np.mean(1/(1+np.abs(es)/s)), r['T']))
    raw=sum(o[1]*o[3] for o in out)/sum(o[3] for o in out); dn=sum(o[2]*o[3] for o in out)/sum(o[3] for o in out)
    late=[]
    r=[r for r in runs if r['exp']=='E103L'][0]; L=r['t']>1150
    p=pred(BASE,r)['quality']+corr(r['actions'],g,th,tau); e=p-r['y']['quality']
    C=np.concatenate([corr(sc,g,th,tau) for sc in SCH])
    print('g %.2f th %.2f tau %d: all raw %.4f dn %.4f | late raw %.4f dn %.4f | per-run dn %s | test-like: frac rows touched %.2f mean corr %+.4f mean|corr| on touched %.4f'%(
        g,th,tau,raw,dn,np.mean(1/(1+np.abs(e[L])/s)),np.mean(1/(1+np.abs(smooth_err(e,15)[L])/s)),' '.join('%s:%.4f'%(o[0],o[2]) for o in out),np.mean(C<0),C.mean(),np.abs(C[C<0]).mean()))
out=[]
for r in runs:
    p=pred(BASE,r)['quality']; y=r['y']['quality']; e=p-y
    out.append((r['exp'],np.mean(1/(1+np.abs(e)/s)),np.mean(1/(1+np.abs(smooth_err(e,15))/s)),r['T']))
print('base: all raw %.4f dn %.4f per-run dn %s'%(sum(o[1]*o[3] for o in out)/1930,sum(o[2]*o[3] for o in out)/1930,' '.join('%s:%.4f'%(o[0],o[2]) for o in out)))
