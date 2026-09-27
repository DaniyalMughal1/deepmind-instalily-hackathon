"""Local evaluation of the built candidates vs the R1 base: raw and denoised (smoothed-error) scores,
all rows / late rows (t>1150) / per run; system-equivalent deltas = obs delta / 4."""
import sys; sys.path.insert(0,'public_top5/tools'); sys.path.insert(0,'public_top5/analysis/reservoir')
import numpy as np, localeval as le
from rlib import smooth_err
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R1/reservoir'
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
for c in ['q_vertex','cap_crest','cap_eq']:
    tc=table('models/release/top5/cand/reservoir/'+c)
    print('==',c)
    sa=0;sl=0;sad=0
    for o in sig:
        raw_all=np.mean(np.concatenate([x[2] for x in tc[o]]))-np.mean(np.concatenate([x[2] for x in tb[o]]))
        dn_all=np.mean(np.concatenate([x[3] for x in tc[o]]))-np.mean(np.concatenate([x[3] for x in tb[o]]))
        L=np.concatenate([x[1]>1150 for x in tb[o]])
        raw_late=np.mean(np.concatenate([x[2] for x in tc[o]])[L])-np.mean(np.concatenate([x[2] for x in tb[o]])[L])
        dn_late=np.mean(np.concatenate([x[3] for x in tc[o]])[L])-np.mean(np.concatenate([x[3] for x in tb[o]])[L])
        per=' '.join('%s:%+.4f'%(a[0],np.mean(a[3])-np.mean(b[3])) for a,b in zip(tc[o],tb[o]))
        if abs(raw_all)+abs(dn_all)+abs(raw_late)>0:
            print('  %-8s raw all %+.4f late %+.4f | dn all %+.4f late %+.4f | per-run dn %s'%(o,raw_all,raw_late,dn_all,dn_late,per))
        sa+=raw_all/4; sl+=raw_late/4; sad+=dn_all/4
    print('  system-equivalent: raw all %+.5f  raw late %+.5f  dn all %+.5f'%(sa,sl,sad))
