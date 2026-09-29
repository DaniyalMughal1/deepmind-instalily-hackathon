"""R9 VALIDATION of the public-proxy method on LOCAL truth: calibrate T = lead(R7; kT, tauT) + b + c*noise on the 5 local deltas (desat, +2, +4, selloff, lead) and compare its predicted lead-gain curve with the actual local curve. Result: posterior kT 0.18-0.20, predicted k.5 -0.016 / k.7 -0.042 vs actual -0.016 / -0.041 (method recovers the local optimum)."""
# Validation: apply the proxy-calibration method to LOCAL runs (truth known). Does it infer kT ~ local optimum (~0.2)?
import sys, functools, json
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
shape=sys.argv[1]
def strip(kinds):
    m=json.loads(json.dumps(MODEL)); m['structure']=[s for s in m['structure'] if s['kind'] not in kinds]; return m
VM={'st2':strip({'market_price_desat','pub_knob','market_price_irdom','market_price_selloff_r5','market_price_lead_r8'}),
   'st6':strip({'pub_knob','market_price_irdom','market_price_selloff_r5','market_price_lead_r8'}),
   'R3':strip({'market_price_irdom','market_price_selloff_r5','market_price_lead_r8'}),
   'R4':strip({'market_price_selloff_r5','market_price_lead_r8'}),'R7':PRE}
m=[~np.isnan(r['y']['price']) for r in RUNS]
Y=np.concatenate([r['y']['price'][mm] for r,mm in zip(RUNS,m)])
VAR={k: np.concatenate([fc(v,r['actions'],r['initial'])['price'][mm] for r,mm in zip(RUNS,m)]) for k,v in VM.items()}
VAR['st6+4']=VAR['st6']+4
PL=[B0[r['run_id']]['price'] for r in RUNS]
def S(p): return float(np.mean(1/(1+np.abs(p-Y)/6.5)))
@functools.lru_cache(None)
def LD(tau,k): return np.concatenate([lead(p,tau,k,100)[mm] for p,mm in zip(PL,m)]) if k>0 else VAR['R7']
OBS={'desat':S(VAR['st6'])-S(VAR['st2']),'+2':S(VAR['R3'])-S(VAR['st6']),'+4':S(VAR['st6+4'])-S(VAR['st6']),'selloff':S(VAR['R7'])-S(VAR['R4']),'lead':S(LD(150,.15))-S(VAR['R7'])}
print('LOCAL observed deltas (truth known):', {k:round(v,4) for k,v in OBS.items()})
CANDS=[(150,.15),(150,.25),(150,.35),(150,.5),(150,.7),(100,.35),(250,.25)]
print('LOCAL actual cand deltas vs R8:', {f't{a}k{b}':round(S(LD(a,b))-S(LD(150,.15)),4) for a,b in CANDS})
res=np.concatenate([(r['y']['price']-B8[r['run_id']]['price'])[~np.isnan(r['y']['price'])] for r in RUNS]); res=res-np.median(res)
grid=np.linspace(-80,80,3201)
def gfun(c,sig):
    if shape=='emp': e=c*res
    else: e=np.random.default_rng(0).laplace(0,c,8000)
    out=np.empty(len(grid))
    for i in range(0,len(grid),200):
        d=grid[i:i+200,None]; out[i:i+200]=np.mean(1/(1+np.abs(d+e[None,:])/sig),axis=1)
    return out
W={'desat':.006,'+2':.003,'+4':.003,'selloff':.003,'lead':.002}
rows=[]
cs={'emp':(0.25,0.5,0.75,1.0,1.25,1.5,2.0),'lap':(0.5,1,1.5,2,2.5,3,4)}[shape]
for sig in (4.5,6.5,9.0):
    G={c:gfun(c,sig) for c in cs}
    for kT in (0,.15,.25,.4,.6,.8,1.0,1.3,1.7,2.2):
        for tauT in (60,100,150,250,400):
            if kT==0 and tauT!=150: continue
            Td=LD(tauT,kT)
            for b in np.arange(-3,3.01,0.5):
                T=Td+b
                for c in cs:
                    g=G[c]; Sx={k: np.interp(v-T,grid,g).mean() for k,v in VAR.items()}
                    I={'desat':Sx['st6']-Sx['st2'],'+2':Sx['R3']-Sx['st6'],'+4':Sx['st6+4']-Sx['st6'],'selloff':Sx['R7']-Sx['R4']}
                    SC={cd: np.interp(LD(*cd)-T,grid,g).mean() for cd in CANDS}
                    I['lead']=SC[(150,.15)]-Sx['R7']
                    err=sum(((I[k]-OBS[k])/W[k])**2 for k in OBS)
                    rows.append((err,sig,kT,tauT,b,c,I,{cd:SC[cd]-SC[(150,.15)] for cd in CANDS}))
rows.sort(key=lambda x:x[0])
for r in rows[:8]:
    print(f"err{r[0]:6.2f} sig{r[1]} kT{r[2]:.2f} tauT{r[3]:3d} b{r[4]:+.1f} c{r[5]} | "+' '.join(f"{k}:{v:+.4f}" for k,v in r[6].items()))
    print('     pred cand d vs R8:', ' '.join(f"t{a}k{b}:{v:+.4f}" for (a,b),v in r[7].items()))
errs=np.array([r[0] for r in rows]); w=np.exp(-(errs-errs.min())/2); w/=w.sum()
print('posterior mean kT', float(np.sum(w*np.array([r[2] for r in rows]))))
for cd in CANDS:
    v=np.array([r[7][cd] for r in rows]); mm_=float(np.sum(w*v)); print(f'  pred t{cd[0]}k{cd[1]}: {mm_:+.4f}')
