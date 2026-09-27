import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
# error (denoised) vs steps since leaving cap, and vs steps before reaching cap
bins=[(0,5),(5,10),(10,20),(20,40),(40,80),(80,160),(160,400)]
acc={b:[] for b in bins}; pre={b:[] for b in bins}; atc=[]
for r in runs:
    p=pred(BASE,r); e=smooth_err(p['level']-r['y']['level'],9)
    cap=p['level']>=L0-1e-6
    last=None
    for i in range(r['T']):
        if cap[i]: last=i; atc.append(e[i]); continue
        if last is not None:
            s=i-last
            for b in bins:
                if b[0]<=s<b[1]: acc[b].append((r['exp'],e[i]))
    # before reaching cap: steps until next cap
    nxt=None
    for i in range(r['T']-1,-1,-1):
        if cap[i]: nxt=i; continue
        if nxt is not None:
            s=nxt-i
            for b in bins:
                if b[0]<=s<b[1]: pre[b].append((r['exp'],e[i]))
print('at cap: n %d mean err(pred-truth) %+.2f'%(len(atc),np.mean(atc)))
for b in bins:
    v=[x for _,x in acc[b]]; w=[x for _,x in pre[b]]
    print('since exit %-10s n %4d mean %+6.2f | before entry n %4d mean %+6.2f'%(b,len(v),np.mean(v) if v else np.nan,len(w),np.mean(w) if w else np.nan))
