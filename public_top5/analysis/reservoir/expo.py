import sys, json, importlib.util; sys.path.insert(0,'public_top5/tools')
import numpy as np, pubsched as ps
meta=json.load(open('static/kit_meta.json'))['reservoir']
census=json.load(open('static/census_summary.json'))['reservoir']['stats']
def load(folder,name):
    spec=importlib.util.spec_from_file_location(name, folder+'/predict.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def episodes(n=40, seed=7, T=4000):
    rng=np.random.default_rng(seed); eps=[]
    for i in range(n):
        kind=["sustained","order","recovery","composition"][i%4]
        acts=ps.public_like(meta,T,rng,kind)
        init={k: float(rng.uniform(census[k]["quantiles"]["min"], census[k]["quantiles"]["max"])) for k in ["level","inflow","outflow","quality"]}
        eps.append((kind,init,acts))
    return eps
if __name__=='__main__':
    M=load('models/release/top5/R8/reservoir','r8')
    model=json.load(open('models/release/top5/R8/reservoir/model.json'))
    st=model['structure'][0]
    eps=episodes()
    from collections import Counter
    C=Counter(); N=0; Ls=[]
    percat={}
    for kind,init,acts in eps:
        out=M.forecast(model,acts,init)
        L=np.asarray(out['level']); o=np.asarray(out['outflow'])
        req=np.array([a['release_rate']+a['irrigation_allocation'] for a in acts])
        Lp=np.concatenate([[init['level']],L[:-1]-np.where(np.isclose(L[:-1],st['Lcap']+3.4),3.4,0)])
        cap=st['cap0']+st['cap1']*(Lp-800)
        lim=req>cap
        atc=np.isclose(L,st['Lcap']+3.4)
        aer=np.array([a['aeration'] for a in acts])
        d=dict(atcap=atc, caplim=lim, L_lt700=L<700, L_lt600=L<600, L_lt500=L<500, L_lt400=L<400, lowaer=aer<0.4, reqhi=req>=14, early300=np.arange(4000)<300)
        for k,v in d.items(): C[k]+=v.sum(); percat.setdefault(kind,Counter())[k]+=v.sum()
        N+=4000; Ls.append(L)
    print({k: round(v/N,4) for k,v in C.items()})
    for k,c in percat.items(): print(k,{kk: round(v/(N/4),3) for kk,v in c.items()})
    Ls=np.concatenate(Ls); print('level quantiles', np.percentile(Ls,[1,5,10,25,50]).round(1))
