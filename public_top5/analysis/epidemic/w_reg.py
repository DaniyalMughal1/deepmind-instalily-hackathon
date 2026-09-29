import sys; sys.path.insert(0,'public_top5/tools')
import localeval as le, numpy as np
runs=le.load_runs('epidemic')
F=sys.argv[1] if len(sys.argv)>1 else 'models/release/top5/R6/epidemic'
SIG={'daily_cases':10.0,'hospital_load':5.0}
def regime(a):
    s,m,v=a['school_closure'],a['mask_mandate'],a['vaccination_rate']/0.003
    on=[x>1e-9 for x in (s,m,v)]
    if not any(on): return 'r'
    if all(x>=0.7-1e-9 for x in (s,m,v)): return 'p'
    if sum(on)==1: return 'single_'+['s','m','v'][on.index(True)]
    return 'multi'
agg={}
for r in runs:
    p=le.predict(F,r)
    A=r['actions']
    age=np.zeros(r['T'],int)
    for t in range(1,r['T']):
        age[t]=0 if A[t]!=A[t-1] else age[t-1]+1
    for t in range(r['T']):
        g=regime(A[t]); ab='a<30' if age[t]<30 else 'a>=30'
        for o in SIG:
            e=p[o][t]-r['y'][o][t]
            k=(g,o); agg.setdefault(k,[]).append((e,1/(1+abs(e)/SIG[o]),r['exp'],ab))
for k in sorted(agg):
    E=np.array([x[0] for x in agg[k]]);S=np.array([x[1] for x in agg[k]])
    exps=sorted(set(x[2] for x in agg[k]))
    print('%-10s %-14s n%5d bias %+6.2f mae %5.2f score@sig %.3f runs %s'%(k[0],k[1],len(E),E.mean(),np.abs(E).mean(),S.mean(),','.join(exps)))
