import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R1/reservoir'
for r in runs:
    p=le.predict(B,r)
    A={c:np.array([a[c] for a in r['actions']]) for c in r['actions'][0]}
    print(r['exp'], r['T'], 'init', {k:round(v,3) for k,v in r['initial'].items()})
    for c,v in A.items(): print('   ctl',c, 'uniq', np.unique(v)[:10], 'mean', v.mean().round(3))
    q=r['y']['quality']; print('   quality truth: min %.4f max %.4f frac==1 %.3f frac>0.999 %.3f'%(np.nanmin(q),np.nanmax(q),np.nanmean(q==1.0),np.nanmean(q>0.999)))
    pq=p['quality']; print('   quality pred:  min %.4f max %.4f frac==1 %.3f'%(pq.min(),pq.max(),np.mean(pq==1.0)))
    for o in r['y']:
        e=p[o]-r['y'][o]; s=1/(1+np.abs(e)/sig[o])
        print('   %-8s score %.4f mederr %+.4f meanerr %+.4f'%(o,np.nanmean(s),np.nanmedian(e),np.nanmean(e)))
