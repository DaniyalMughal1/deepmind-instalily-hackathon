import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir'); sig=le.sigmas(runs); s=sig['quality']
F='models/release/top5/R3/reservoir'
P={r['run_id']:le.predict(F,r)['quality'] for r in runs}
def pred(r,d,q0ref):
    t=np.arange(1,r['T']+1)
    return P[r['run_id']]+(r['initial']['quality']-q0ref)*d**t
def sc(r,d,q0ref,n=30):
    e=pred(r,d,q0ref)[:n]-r['y']['quality'][:n]; return np.mean(1/(1+np.abs(e)/s))
for d in (0.6,0.7,0.75,0.8,0.85,0.9):
    print('d %.2f'%d, ' '.join('%s %.3f(base %.3f)'%(r['exp'],sc(r,d,0.7958),sc(r,0,0.7958)) for r in runs), ' mean %.4f base %.4f'%(np.mean([sc(r,d,0.7958) for r in runs]),np.mean([sc(r,0,0.7958) for r in runs])))
# LORO over d and q0ref
for held in runs:
    best=None
    for d in np.arange(0.5,0.95,0.025):
        for q0 in np.arange(0.76,0.84,0.005):
            v=np.mean([sc(r,d,q0) for r in runs if r is not held])
            if best is None or v>best[0]: best=(v,d,q0)
    v,d,q0=best
    print('held %s: fit d %.3f q0ref %.3f -> held first30 %.3f vs base %.3f'%(held['exp'],d,q0,sc(held,d,q0),sc(held,0,q0)))
