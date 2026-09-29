import sys, json, time, importlib.util
import numpy as np
ROOT='<repo>/'
sys.path.insert(0, ROOT+'public_top5/tools'); import pubsched as PS
meta=json.load(open(ROOT+'static/kit_meta.json'))['market']
census=json.load(open(ROOT+'static/census_summary.json'))['market']['stats']
def load(folder,name):
    spec=importlib.util.spec_from_file_location(name, ROOT+folder+'/predict.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m, json.load(open(ROOT+folder+'/model.json'))
F={'R8':'models/release/top5/R8/market','A':'models/release/top5/candW/market/w1_lead_k30',
   'BonA':'models/release/top5/candW/market/w2_leadtilt_onA','Balone':'models/release/top5/candW/market/w2_leadtilt_alone'}
M={k: load(v,'m_'+k) for k,v in F.items()}
rng=np.random.default_rng(20260930)
res={}; tmax={k:0 for k in F}
for e in range(40):
    kind=['sustained','order','recovery','composition'][e%4]
    init={k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in ('price','volume','depth')}
    sched=PS.public_like(meta,4000,rng,kind=kind)
    out={}
    for k,(mod,model) in M.items():
        t=time.time(); o=mod.predict(list(sched), dict(init)) if hasattr(mod,'predict') and False else mod.forecast(model, list(sched), dict(init)); dt=time.time()-t
        tmax[k]=max(tmax[k],dt); out[k]=np.asarray(o['price'],float)
        for ob in ('volume','depth'):
            if k!='R8': assert np.array_equal(np.asarray(o[ob]), np.asarray(out.setdefault('_'+ob, o[ob]))), ob
        if k=='R8': out['_volume']=o['volume']; out['_depth']=o['depth']
    for pair in (('A','R8'),('BonA','A'),('Balone','R8')):
        d=np.abs(out[pair[0]]-out[pair[1]])
        r=res.setdefault(pair,{}).setdefault(kind,[])
        r.append((float((d>0.05).mean()), float((d>1.0).mean()), float((d>3.0).mean()), float(d.mean()), float((out[pair[0]]-out[pair[1]]).mean())))
print('max runtime per 4000-step episode (s):', {k: round(v,3) for k,v in tmax.items()})
summ={}
for pair,byk in res.items():
    print('==', pair[0], 'vs', pair[1])
    allr=[]
    for kind,rows in byk.items():
        a=np.array(rows).mean(0); allr+=rows
        print(f'  {kind:12s} frac|d|>0.05 {a[0]:.3f}  >1 {a[1]:.3f}  >3 {a[2]:.3f}  mean|d| {a[3]:.3f}  mean d {a[4]:+.3f}')
    a=np.array(allr).mean(0); summ['%s_vs_%s'%pair]=[round(float(x),4) for x in a]
    print(f'  {"ALL":12s} frac|d|>0.05 {a[0]:.3f}  >1 {a[1]:.3f}  >3 {a[2]:.3f}  mean|d| {a[3]:.3f}  mean d {a[4]:+.3f}')
json.dump({'runtime_max_s':tmax,'summary':summ},open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/mkt_w/expo.json','w'),indent=1)
