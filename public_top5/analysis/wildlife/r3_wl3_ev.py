import sys, json
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le
runs = le.load_runs('wildlife')
SIG = le.sigmas(runs)
F = {'base':'models/release/top5/R2/wildlife','st4':'models/release/st4/wildlife','l1v0':'models/release/l1v0/wildlife',
     'l2v1':'models/release/l2v1/wildlife','l2v0':'models/release/l2v0/wildlife','st2':'models/release/st2/wildlife',
     'R1':'models/release/top5/R1/wildlife'}
P = {r['run_id']:{k: le.predict(f, r) for k,f in F.items()} for r in runs}
def ctrl(r,c): return np.array([float(a[c]) for a in r['actions']])
def evaluate(cands, obs_list, masks, ksig=(1.0,0.4)):
    """cands: {name: fn(P,r)->{obs:arr}}; masks: {name: fn(r)->bool arr}"""
    for ks in ksig:
        print('--- sigma x%.1f'%ks)
        print('%-26s'%'mask/cand'+''.join('%11s'%c[:11] for c in cands)+'     n')
        for mn,mf in masks.items():
            vals={c:[] for c in cands}; n=0
            for r in runs:
                m=mf(r)
                if m.sum()==0: continue
                for c,fn in cands.items():
                    pr=fn(P[r['run_id']],r)
                    for o in obs_list:
                        y=r['y'][o]; ok=m&~np.isnan(y)
                        vals[c].append(1/(1+np.abs(pr[o][ok]-y[ok])/(ks*SIG[o])))
                n+=int((m&~np.isnan(r['y'][obs_list[0]])).sum())
            if n==0: continue
            print('%-26s'%mn+''.join('%11.4f'%np.mean(np.concatenate(vals[c])) for c in cands)+'  %5d'%n)
