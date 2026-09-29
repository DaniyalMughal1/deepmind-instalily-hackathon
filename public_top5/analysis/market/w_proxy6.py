"""R9 proxy recalibrated with the 6th public constraint (k 0.15 -> 0.50: price channel -0.0033). Symmetric truth lead(R7; kT, tauT)+b + noise."""
import sys, functools, json
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
from r9_proxy import lead_asym
SP='/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/'
fam,mode=sys.argv[1],sys.argv[2]; STR=int(sys.argv[3]) if len(sys.argv)>3 else 4
E=np.load(SP+('eps_public_like_11.npz' if fam=='public_like' else 'eps_runner_12.npz'))
PL=list(E['R7'])
sub=lambda arrs: np.concatenate([a[::STR] for a in arrs])
P7=sub(PL)
VAR={k: sub(list(E[k])) for k in ('st2','st6','R3','R4','R7')}; VAR['st6+4']=VAR['st6']+4
TRANS={'R8':lambda p: lead(p,150,.15),'k50':lambda p: lead(p,150,.5),
 'k20':lambda p: lead(p,150,.20),'k25':lambda p: lead(p,150,.25),'k30':lambda p: lead(p,150,.30),'k35':lambda p: lead(p,150,.35),'k40':lambda p: lead(p,150,.40),
 't100k30':lambda p: lead(p,100,.30),'t200k30':lambda p: lead(p,200,.30),'t250k25':lambda p: lead(p,250,.25),'t100k25':lambda p: lead(p,100,.25),
 'u45d15':lambda p: lead_asym(p,150,.45,.15),'u45d25':lambda p: lead_asym(p,150,.45,.25),'u35d25':lambda p: lead_asym(p,150,.35,.25),
 'u30d15':lambda p: lead_asym(p,150,.30,.15),'u20d40':lambda p: lead_asym(p,150,.20,.40),'u25d35':lambda p: lead_asym(p,150,.25,.35)}
CAND={n: sub([f(p) for p in PL]) for n,f in TRANS.items()}
res=np.concatenate([(r['y']['price']-B8[r['run_id']]['price'])[~np.isnan(r['y']['price'])] for r in RUNS]); res=res-np.median(res)
grid=np.linspace(-80,80,1601)
rng=np.random.default_rng(1); RS=rng.choice(res,12000); Z=rng.normal(0,1,12000); LW=rng.laplace(0,12,12000); U=rng.random(12000)
def gfun(c,x,sig=6.5):
    e=c*RS+x*Z if mode=='gauss' else np.where(U<x, LW, c*RS)
    out=np.empty(len(grid))
    for i in range(0,len(grid),100):
        d=grid[i:i+100,None]; out[i:i+100]=np.mean(1/(1+np.abs(d+e[None,:])/sig),axis=1)
    return out
TD={}
for kT in (0.15,.25,.4,.6,.8,1.0,1.3):
    for tauT in (100,150,250):
        TD[('s',kT,kT,tauT)]=sub([lead(p,tauT,kT) for p in PL])
for ku,kd in ((0.7,0.15),(1.0,0.15),(1.5,0.25),(0.4,0.15),(0.15,0.6),(0.25,1.0)):
    TD[('a',ku,kd,150)]=sub([lead_asym(p,150,ku,kd) for p in PL])
OBS={'desat':0.0312,'+2':0.0126,'+4':-0.0054,'selloff':0.0021,'lead':0.0132,'k50':-0.0033}
W={'desat':.006,'+2':.003,'+4':.003,'selloff':.003,'lead':.002,'k50':.002}
rows=[]
xs=(0,2,3,4,6) if mode=='gauss' else (0,.2,.35,.5,.65)
for c in (0.5,0.75,1.0,1.5,2.0):
    for x in xs:
        g=gfun(c,x)
        for key,Td in TD.items():
            for b in np.arange(-1.5,1.51,0.5):
                T=Td+b
                Sx={k: np.interp(v-T,grid,g).mean() for k,v in VAR.items()}
                SC={n: np.interp(v-T,grid,g).mean() for n,v in CAND.items()}
                I={'desat':Sx['st6']-Sx['st2'],'+2':Sx['R3']-Sx['st6'],'+4':Sx['st6+4']-Sx['st6'],'selloff':Sx['R7']-Sx['R4'],'lead':SC['R8']-Sx['R7'],'k50':SC['k50']-SC['R8']}
                err=sum(((I[k]-OBS[k])/W[k])**2 for k in OBS)
                rows.append((err,key,float(b),c,x,I,{n:SC[n]-SC['R8'] for n in CAND}))
rows.sort(key=lambda r:r[0])
errs=np.array([r[0] for r in rows]); w=np.exp(-(errs-errs.min())/2); w/=w.sum()
out={'fam':fam,'mode':mode,'best':[(r[0],r[1],r[2],r[3],r[4],r[5]) for r in rows[:8]],'cands':{}}
print(fam,mode,'best err',round(rows[0][0],2))
for r in rows[:8]: print(f" err{r[0]:6.2f} {r[1]} b{r[2]:+.1f} c{r[3]} x{r[4]} |",' '.join(f"{k}:{v:+.4f}" for k,v in r[5].items()))
print(' P(sym)', float(w[np.array([r[1][0]=='s' for r in rows])].sum()))
for n in CAND:
    v=np.array([r[6][n] for r in rows]); m=float(np.sum(w*v)); s=float(np.sqrt(np.sum(w*(v-m)**2)))
    top=float(np.mean([r[6][n] for r in rows[:20]]))
    out['cands'][n]=(m/3,s/3,top/3)
    print(f'  {n:8s} system {m/3:+.4f} sd {s/3:.4f}  top20 {top/3:+.4f}')
json.dump(out,open(SP+f'mkt_w/proxy6_{fam}_{mode}.json','w'),indent=1,default=str)
