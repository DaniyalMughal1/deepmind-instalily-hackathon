import sys; sys.path.insert(0,'public_top5/tools'); sys.path.insert(0,'public_top5/analysis/reservoir')
import numpy as np, localeval as le
from rlib import smooth_err
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R3/reservoir'
W={'level':15,'inflow':1,'outflow':9,'quality':15}
def table(f):
    out={}
    for r in runs:
        p=le.predict(f,r)
        for o in sig:
            e=p[o]-r['y'][o]
            out.setdefault(o,[]).append((r['exp'],r['t'],1/(1+np.abs(e)/sig[o]),1/(1+np.abs(smooth_err(e,W[o]))/sig[o])))
    return out
tb=table(B)
for c in ['r4_qvertex','r4_qaer','r4_qinit']:
    tc=table('models/release/top5/cand4/reservoir/'+c)
    print('==',c)
    sa=sl=sad=sdl=0
    for o in sig:
        A=lambda t,i: np.concatenate([x[i] for x in t[o]])
        L=np.concatenate([x[1]>1150 for x in tb[o]])
        ra=A(tc,2).mean()-A(tb,2).mean(); rl=A(tc,2)[L].mean()-A(tb,2)[L].mean()
        da=A(tc,3).mean()-A(tb,3).mean(); dl=A(tc,3)[L].mean()-A(tb,3)[L].mean()
        if abs(ra)+abs(da)>0:
            per=' '.join('%s:%+.4f'%(a[0],np.mean(a[3])-np.mean(b[3])) for a,b in zip(tc[o],tb[o]))
            print('  %-8s raw all %+.4f late %+.4f | dn all %+.4f late %+.4f | per-run dn %s'%(o,ra,rl,da,dl,per))
        sa+=ra/4; sl+=rl/4; sad+=da/4; sdl+=dl/4
    print('  system-equivalent: raw all %+.5f late %+.5f | dn all %+.5f late %+.5f'%(sa,sl,sad,sdl))
