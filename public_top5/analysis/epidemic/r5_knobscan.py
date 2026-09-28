"""R5 epidemic lane: in-process scan of hv2 hospital knobs (d fractional, wl_ab) and the S0-vs-initial-cases slope on
the R4 public-max base, scored in local windows at public-proxy sigma (C=10, H=4) and weighted to 4,000-step public
episodes (same windows / weights as r4_eval.py). Read-only."""
import sys, copy, json; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('epidemic')
F='models/release/top5/R4/epidemic'
M=le.load(F); BASE=json.load(open(F+'/model.json'))
S={'daily_cases':10.0,'hospital_load':4.0}
W=[(0,15),(15,30),(30,60),(60,100),(100,300),(300,1150),(1150,9999)]
PW=np.array([15,15,30,40,200,850,2850])/4000
def win(model):
    acc={o:{w:[] for w in W} for o in S}
    for r in runs:
        out=M.forecast(model,list(r['actions']),dict(r['initial']))
        for o in S:
            sc=1/(1+np.abs(np.asarray(out[o])-r['y'][o])/S[o])
            for w in W:
                m=(r['t']>w[0])&(r['t']<=w[1])
                if m.any(): acc[o][w].append(sc[m])
    return {o:np.array([np.mean(np.concatenate(acc[o][w])) for w in W]) for o in S}
bw=win(BASE)
def rep(tag,model):
    cw=win(model); d={o:cw[o]-bw[o] for o in S}
    print('%-28s pubw %+.5f | late(t>1150) C %+.4f H %+.4f | 300-1150 C %+.4f H %+.4f | early H %s'%(tag,np.mean([PW@d[o] for o in S]),d['daily_cases'][6],d['hospital_load'][6],d['daily_cases'][5],d['hospital_load'][5],np.round(d['hospital_load'][:5],4)))
for dd in (7.5,8.25,8.5,9.0):
    m=copy.deepcopy(BASE); m['structure'][0]['d']=dd; rep('d=%g'%dd,m)
for wl in (0.03,0.08,0.12,0.2):
    m=copy.deepcopy(BASE); m['structure'][0]['wl_ab']=wl; rep('wl_ab=%g'%wl,m)
