"""R9 public proxy: calibrate a symmetric-lead truth T = lead(R7; kT, tauT) + b + noise (noise = c * local R8 residuals, plus Gaussian offsets or a wide Laplace mixture) on the 5 known public PRICE deltas (desat +0.0312, +2 +0.0126, +4 -0.0054, selloff +0.0021, lead +0.0132) over synthetic public-like episodes, then score candidate lead transforms vs R8 (posterior-weighted). Usage: r9_proxy.py public_like mix|gauss ; r9_proxy.py runner mix"""
# Public proxy (calibrated on the 5 known public price deltas); evaluates candidate price transforms of the R7 chain.
import sys, functools, json
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
import os; SP=os.environ.get('R9_CACHE','/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/')
def lead_asym(p,tau,ku,kd,t0=100):
    out=p.copy()
    if len(p)<=t0: return out
    e=p[t0-1]
    for i in range(t0,len(p)):
        e+=(p[i]-e)/tau; d=p[i]-e; out[i]=p[i]+(ku if d>0 else kd)*d
    return np.clip(out,LO,HI)
TRANS={
 'R8':lambda p: lead(p,150,.15),
 'k25':lambda p: lead(p,150,.25), 'k35':lambda p: lead(p,150,.35), 'k40':lambda p: lead(p,150,.40), 'k50':lambda p: lead(p,150,.5),
 'k70':lambda p: lead(p,150,.7), 'k100':lambda p: lead(p,150,1.0),
 'asym35_15':lambda p: lead_asym(p,150,.35,.15), 'asym50_15':lambda p: lead_asym(p,150,.5,.15), 'asym50_25':lambda p: lead_asym(p,150,.5,.25),
 'asym70_25':lambda p: lead_asym(p,150,.7,.25), 'asym70_35':lambda p: lead_asym(p,150,.7,.35),
}
def run(fam, mode, drop=()):
    E=np.load(SP+('eps_public_like_11.npz' if fam=='public_like' else 'eps_runner_12.npz'))
    PL=list(E['R7']); P7=np.concatenate(PL)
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
    @functools.lru_cache(None)
    def LD(tau,k): return np.concatenate([lead(p,tau,k,100) for p in PL]) if k>0 else P7
    OBS={'desat':0.0312,'+2':0.0126,'+4':-0.0054,'selloff':0.0021,'lead':0.0132}
    W={'desat':.006,'+2':.003,'+4':.003,'selloff':.003,'lead':.002}
    for d in drop: OBS.pop(d)
    rows=[]
    xs=(0,2,3,4,6) if mode=='gauss' else (0,.2,.35,.5,.65)
    for c in (0.5,0.75,1.0,1.25,1.5,2.0):
        for x in xs:
            g=gfun(c,x)
            for kT in (0.15,.25,.4,.6,.8,1.0,1.3,1.7):
                for tauT in (100,150,250):
                    Td=LD(tauT,kT)
                    for b in np.arange(-1.5,1.51,0.5):
                        T=Td+b
                        Sx={k: np.interp(v-T,grid,g).mean() for k,v in VAR.items()}
                        SC={n: np.interp(v-T,grid,g).mean() for n,v in CAND.items()}
                        I={'desat':Sx['st6']-Sx['st2'],'+2':Sx['R3']-Sx['st6'],'+4':Sx['st6+4']-Sx['st6'],'selloff':Sx['R7']-Sx['R4'],'lead':SC['R8']-Sx['R7']}
                        err=sum(((I[k]-OBS[k])/W[k])**2 for k in OBS)
                        rows.append((err,kT,tauT,b,c,x,{n:SC[n]-SC['R8'] for n in CAND}))
    errs=np.array([r[0] for r in rows]); w=np.exp(-(errs-errs.min())/2); w/=w.sum(); kts=np.array([r[1] for r in rows])
    out={'fam':fam,'mode':mode,'drop':list(drop),'kT_mean':float(np.sum(w*kts)),'cands':{}, 'cond':{}}
    for n in CAND:
        v=np.array([r[6][n] for r in rows]); m=float(np.sum(w*v)); out['cands'][n]=(m, float(np.sqrt(np.sum(w*(v-m)**2))))
    for kT in (0.25,0.4,0.6,1.0):
        rr=[r for r in rows if r[1]==kT]; rr.sort(key=lambda r:r[0]); out['cond'][kT]={'err':rr[0][0], **{n: rr[0][6][n] for n in CAND}}
    return out
if __name__=='__main__':
    fam,mode=sys.argv[1],sys.argv[2]; drop=tuple(x for x in (sys.argv[3].split(',') if len(sys.argv)>3 else []) if x)
    o=run(fam,mode,drop)
    json.dump(o, open(SP+f'proxy_{fam}_{mode}_{"-".join(drop) or "all"}.json','w'), indent=1)
    print(fam,mode,drop,'kT_mean',round(o['kT_mean'],3))
    for n,(m,s) in o['cands'].items(): print(f'  {n:10s} price {m:+.4f} sd {s:.4f}  system {m/3:+.4f}')
    for kT,d in o['cond'].items(): print('  cond kT',kT,'err',round(d['err'],2),' '.join(f"{n}:{d[n]/3:+.4f}" for n in TRANS if n!='R8'))
