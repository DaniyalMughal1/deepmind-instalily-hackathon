import sys, time; sys.path.insert(0,sys.argv[0].rsplit('/',1)[0])
from proxy import *
seed=int(sys.argv[1]) if len(sys.argv)>1 else 7
eps=episodes(40,seed)
C='models/release/top5/candW/reservoir/'
F={'R8':FOLD['R8'],'A':C+'w1_capaer040','BonA':C+'w2_inlow_onA','Balone':C+'w2_inlow_alone'}
t0=time.time(); P=preds(eps,F); dt=(time.time()-t0)/(4*len(eps))
st=json.load(open(FOLD['R8']+'/model.json'))['structure'][0]; cap0,cap1=st['cap0'],st['cap1']
M8=load(FOLD['R8'],'m8y')
X=[M8.ema(np.array([a['aeration'] for a in acts]),150.0,1.0) for _,_,acts in eps]
reqs=[np.array([a['release_rate']+a['irrigation_allocation'] for a in acts]) for _,_,acts in eps]
def pathoff(req, inflow, L0, off, capf=None, crest=3.4):
    c,k,tauG,goff,Lcap=st['c'],st['k'],st['tauG'],st['goff'],st['Lcap']
    n=len(req); L,G=float(L0),float(L0)+goff; lv=np.empty(n); of=np.empty(n); lp=np.empty(n)
    for i in range(n):
        lp[i]=L
        cp=(cap0+cap1*(L-800) if capf is None else capf(L))+off[i]
        deliv=max(0.0,min(req[i],cp)); Ln=L+inflow[i]-deliv-c*L-k*(L-G); G+=(L-G)/tauG
        sp=max(0.0,Ln-Lcap); L=min(max(Ln-sp,0.0),Lcap); lv[i]=L; of[i]=deliv+sp
    return np.where(np.abs(lv-Lcap)<1e-6, lv+crest, lv), of, lp
LT={'U-0.25':(lambda j: np.full(4000,-0.25),None),'AER0.45':(lambda j: 0.35*0.45-1.2*0.45*(1-X[j]),None),
    'HH':(lambda j: np.zeros(4000), lambda L: 17.18*(0.5+0.5*L/1000)),'U0(refuted)':(lambda j: np.zeros(4000),None)}
IT={'in0':lambda lp: 0*lp,'inPlat.08':lambda lp: 0.08*np.clip((700-lp)/100,0,1),'inLin':lambda lp: 0.03*np.maximum(0,850-lp)/100,'inPlat.04':lambda lp: 0.04*np.clip((700-lp)/100,0,1)}
print('runtime per episode %.3fs'%dt)
for lh,(fn,capf) in LT.items():
    for ih,ifn in IT.items():
        TR=[]
        for j,(kind,init,acts) in enumerate(eps):
            L0=min(max(init['level'],0),st['Lcap'])
            clock=P['R8'][j]['inflow']  # clock + bankret as base inflow truth
            lv,of,lp=pathoff(reqs[j],clock,L0,fn(j),capf)
            TR.append({'level':lv,'outflow':of,'inflow':clock+ifn(lp),'quality':P['R8'][j]['quality']})
        sg={o:np.std(np.concatenate([t[o] for t in TR])) for o in ['level','inflow','outflow']}
        def S(nm): return sum(np.mean([np.mean(1/(1+np.abs(P[nm][j][o]-TR[j][o])/sg[o])) for j in range(len(eps))]) for o in sg)/4
        s8=S('R8')
        print('%-12s %-10s sL %4.0f sI %.2f sO %.2f | A %+.4f BonA-A %+.4f Balone %+.4f'%(lh,ih,sg['level'],sg['inflow'],sg['outflow'],S('A')-s8,S('BonA')-S('A'),S('Balone')-s8))
# exposure
ch=np.mean([np.mean(np.abs(P['A'][j]['level']-P['R8'][j]['level'])>1e-9) for j in range(len(eps))])
chB=np.mean([np.mean(np.abs(P['Balone'][j]['inflow']-P['R8'][j]['inflow'])>1e-9) for j in range(len(eps))])
big=np.mean([np.mean(np.abs(P['A'][j]['level']-P['R8'][j]['level'])>10) for j in range(len(eps))])
dm=np.concatenate([P['A'][j]['level']-P['R8'][j]['level'] for j in range(len(eps))])
print('A level rows changed %.3f, |dL|>10 %.3f, mean dL %+.1f p95 %.1f; B inflow rows changed %.3f'%(ch,big,dm.mean(),np.percentile(dm,95),chB))
