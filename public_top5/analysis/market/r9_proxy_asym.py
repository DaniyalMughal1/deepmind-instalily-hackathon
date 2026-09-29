"""R9 public proxy with ASYMMETRIC truth hypotheses T = lead_asym(R7; kTu, kTd, tauT) + b + noise; same constraints and candidates as r9_proxy.py."""
# Proxy with ASYMMETRIC truth: T = lead_asym(P7; kTu, kTd, tauT) + b + noise. Same 5 public constraints.
import sys, functools, json
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
from r9_proxy import lead_asym, TRANS
import os; SP=os.environ.get('R9_CACHE','/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/')
fam,mode=sys.argv[1],sys.argv[2]
E=np.load(SP+('eps_public_like_11.npz' if fam=='public_like' else 'eps_runner_12.npz'))
PL=list(E['R7'])
VAR={k: np.concatenate(list(E[k])) for k in ('st2','st6','R3','R4','R7')}; VAR['st6+4']=VAR['st6']+4
CAND={n: np.concatenate([f(p) for p in PL]) for n,f in TRANS.items()}
res=np.concatenate([(r['y']['price']-B8[r['run_id']]['price'])[~np.isnan(r['y']['price'])] for r in RUNS]); res=res-np.median(res)
grid=np.linspace(-80,80,1601)
rng=np.random.default_rng(1); RS=rng.choice(res,12000); Z=rng.normal(0,1,12000); LW=rng.laplace(0,12,12000); U=rng.random(12000)
def gfun(c,x,sig=6.5):
    e=c*RS+x*Z if mode=='gauss' else np.where(U<x, LW, c*RS)
    out=np.empty(len(grid))
    for i in range(0,len(grid),100):
        d=grid[i:i+100,None]; out[i:i+100]=np.mean(1/(1+np.abs(d+e[None,:])/sig),axis=1)
    return out
OBS={'desat':0.0312,'+2':0.0126,'+4':-0.0054,'selloff':0.0021,'lead':0.0132}
W={'desat':.006,'+2':.003,'+4':.003,'selloff':.003,'lead':.002}
TD={}
for kd in (0.15,0.25,0.4):
    for ku in (0.4,0.7,1.0,1.5,2.2,3.0):
        for tauT in (100,150,250):
            TD[(ku,kd,tauT)]=np.concatenate([lead_asym(p,tauT,ku,kd) for p in PL])
rows=[]
xs=(0,2,3,4,6) if mode=='gauss' else (0,.2,.35,.5,.65)
for c in (0.5,0.75,1.0,1.25,1.5,2.0):
    for x in xs:
        g=gfun(c,x)
        for key,Td in TD.items():
            for b in np.arange(-1.5,1.51,0.5):
                T=Td+b
                Sx={k: np.interp(v-T,grid,g).mean() for k,v in VAR.items()}
                SC={n: np.interp(v-T,grid,g).mean() for n,v in CAND.items()}
                I={'desat':Sx['st6']-Sx['st2'],'+2':Sx['R3']-Sx['st6'],'+4':Sx['st6+4']-Sx['st6'],'selloff':Sx['R7']-Sx['R4'],'lead':SC['R8']-Sx['R7']}
                err=sum(((I[k]-OBS[k])/W[k])**2 for k in OBS)
                rows.append((err,key,b,c,x,I,{n:SC[n]-SC['R8'] for n in CAND}))
rows.sort(key=lambda r:r[0])
print(fam,mode,'ASYM truth; best err',round(rows[0][0],2))
for r in rows[:6]:
    print(f"err{r[0]:6.2f} kTu{r[1][0]} kTd{r[1][1]} tauT{r[1][2]} b{r[2]:+.1f} c{r[3]} x{r[4]} |", ' '.join(f"{k}:{v:+.4f}" for k,v in r[5].items()))
errs=np.array([r[0] for r in rows]); w=np.exp(-(errs-errs.min())/2); w/=w.sum()
for kd in (0.15,0.25,0.4):
    sel=np.array([r[1][1]==kd for r in rows]); print(f' posterior P(kTd={kd}) {float(w[sel].sum()):.3f}')
print(' posterior mean kTu', float(np.sum(w*np.array([r[1][0] for r in rows]))))
for n in CAND:
    v=np.array([r[6][n] for r in rows]); m=float(np.sum(w*v)); print(f'  {n:10s} system {m/3:+.4f} sd {float(np.sqrt(np.sum(w*(v-m)**2)))/3:.4f}')
for kd in (0.15,0.25):
    for ku in (0.7,1.5,3.0):
        rr=[r for r in rows if r[1][1]==kd and r[1][0]==ku][0]
        print(f'  cond kTu{ku} kTd{kd} err {rr[0]:.2f}:', ' '.join(f"{n}:{rr[6][n]/3:+.4f}" for n in CAND if n!='R8'))
