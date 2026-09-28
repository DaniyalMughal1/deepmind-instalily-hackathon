"""R5 lane: bank-return mechanism. When the bank head G sits well above the pool L (drawdown), observed inflow gains
beta*max(0, G-L-th) and the same water enters the level balance (wl=1) or not (wl=0). Fit on t <= 1150 rows, check
t > 1150 (E103L continuation, out-of-sample) and per run. Local sigma scores for level/inflow (and public-proxy sigma
level 20 / inflow 0.5). Read-only."""
import sys, json; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
F='models/release/top5/R3/reservoir'
M=le.load(F)
st=json.load(open(F+'/model.json'))['structure'][0]
def path(r, beta, th, wl):
    L0=M._reservoir_level0(st,r['initial']); n=r['T']
    inflow=M._clock(st,n,L0)
    req=M._control(st,r['actions'],'release_rate')+M._control(st,r['actions'],'irrigation_allocation')
    L,G=float(L0),float(L0)+st['goff']; lv=np.empty(n); of=np.empty(n); inf=np.empty(n)
    for i in range(n):
        ex=beta*max(0.0,G-L-th)
        deliv=max(0.0,min(req[i],st['cap0']+st['cap1']*(L-800.0)))
        Ln=L+inflow[i]+wl*ex-deliv-st['c']*L-st['k']*(L-G)
        G+=(L-G)/st['tauG']
        spill=max(0.0,Ln-st['Lcap']); L=min(max(Ln-spill,0.0),st['Lcap'])
        lv[i],of[i],inf[i]=L,deliv+spill,inflow[i]+ex
    at=np.abs(lv-st['Lcap'])<1e-6
    lv=np.where(at,lv+3.4,lv)
    return lv,of,inf
PS={'level':20.0,'inflow':0.5,'outflow':1.0}
def evalv(beta,th,wl):
    res={}
    for r in runs:
        lv,of,inf=path(r,beta,th,wl)
        for o,p in (('level',lv),('inflow',inf),('outflow',of)):
            e=p-r['y'][o]
            for tag,m in (('fit',r['t']<=1150),('late',r['t']>1150)):
                if m.sum()==0: continue
                a=res.setdefault((o,tag),[0,0,0]); a[0]+=np.sum(1/(1+np.abs(e[m])/sig[o])); a[1]+=np.sum(1/(1+np.abs(e[m])/PS[o])); a[2]+=m.sum()
            k=(o,r['exp']); a=res.setdefault(k,[0,0,0]); a[0]+=np.sum(1/(1+np.abs(e)/sig[o])); a[1]+=np.sum(1/(1+np.abs(e)/PS[o])); a[2]+=len(e)
    return {k:(v[0]/v[2],v[1]/v[2]) for k,v in res.items()}
b=evalv(0,0,0)
chk=[]
for wl in (0,1):
  for th in (10,20,30):
    for beta in (0.005,0.01,0.02,0.04):
        v=evalv(beta,th,wl)
        fit=sum((v[(o,'fit')][1]-b[(o,'fit')][1]) for o in ('level','inflow','outflow'))/4
        late=sum((v[(o,'late')][1]-b[(o,'late')][1]) for o in ('level','inflow','outflow'))/4
        chk.append((fit,late,wl,th,beta,v))
chk.sort(key=lambda x:-x[0])
for fit,late,wl,th,beta,v in chk[:8]:
    print('wl %d th %2d beta %.3f | pubproxy sys fit %+.5f late %+.5f | '%(wl,th,beta,fit,late)+' '.join('%s/%s %+.4f'%(o[:3],t,v[(o,t)][1]-b[(o,t)][1]) for o in ('level','inflow','outflow') for t in ('fit','late')))
    print('     per-run level/inflow pubproxy: '+' '.join('%s %+.4f/%+.4f'%(e,v[('level',e)][1]-b[('level',e)][1],v[('inflow',e)][1]-b[('inflow',e)][1]) for e in ('P1','E103L','E101A','E101B','E102A','E102B')))
