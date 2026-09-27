import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R1/reservoir'
P={r['run_id']:le.predict(B,r) for r in runs}
s=sig['quality']
print('sigma q',s)
def curve(sel=lambda r: np.ones(r['T'],bool), sg=s):
    out=[]
    for d in np.arange(0.006,-0.0121,-0.0015):
        sc=[];w=[]
        for r in runs:
            m=sel(r); e=P[r['run_id']]['quality'][m]+d-r['y']['quality'][m]
            sc.append(np.mean(1/(1+np.abs(e)/sg))); w.append(m.sum())
        out.append((round(-0.003+d,4), np.average(sc,weights=w), np.mean(sc)))
    return out
print('shift(abs intercept delta vs st1)  pooled  per-run-mean')
for a,b,c in curve(): print('%+.4f  %.4f  %.4f   sys-equiv pooled %+.4f'%(a,b,c,b/4))
print('late only t>1150')
for a,b,c in curve(lambda r: r['t']>1150): print('%+.4f  %.4f'%(a,b))
print('E103L t in 300..1150')
for a,b,c in curve(lambda r: (r['t']>300)&(r['t']<=1150) if r['T']>1000 else np.zeros(r['T'],bool)): print('%+.4f  %.4f'%(a,b))
print('short runs (not E103L)')
for a,b,c in curve(lambda r: np.ones(r['T'],bool) if r['T']<1000 else np.zeros(r['T'],bool)): print('%+.4f  %.4f'%(a,b))
