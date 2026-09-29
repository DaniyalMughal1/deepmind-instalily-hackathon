import sys; sys.path.insert(0,sys.argv[0].rsplit('/',1)[0])
from proxy import *
seed=int(sys.argv[1]) if len(sys.argv)>1 else 7
eps=episodes(40,seed)
P=preds(eps,{k:FOLD[k] for k in ['R5','R6','R8']})
st=json.load(open(FOLD['R8']+'/model.json'))['structure'][0]
cap0,cap1=st['cap0'],st['cap1']
reqs=[np.array([a['release_rate']+a['irrigation_allocation'] for a in acts]) for _,_,acts in eps]
aerx=[ema_ for ema_ in []]
import importlib
M8=load(FOLD['R8'],'m8x')
X=[M8.ema(np.array([a['aeration'] for a in acts]),150.0,1.0) for _,_,acts in eps]
def pathoff(st, req, inflow, L0, off, capf=None, crest=3.4):
    c,k,tauG,goff,Lcap=st['c'],st['k'],st['tauG'],st['goff'],st['Lcap']
    n=len(req); L,G=float(L0),float(L0)+goff
    lv=np.empty(n); of=np.empty(n)
    for i in range(n):
        cp=(cap0+cap1*(L-800) if capf is None else capf(L))+off[i]
        deliv=max(0.0,min(req[i],cp))
        Ln=L+inflow[i]-deliv-c*L-k*(L-G)
        G+=(L-G)/tauG
        sp=max(0.0,Ln-Lcap); L=min(max(Ln-sp,0.0),Lcap)
        lv[i]=L; of[i]=deliv+sp
    lv=np.where(np.abs(lv-Lcap)<1e-6, lv+crest, lv)
    return lv, of
def run(offfn, capf=None):
    TL=[];TO=[]
    for j,(kind,init,acts) in enumerate(eps):
        L0=min(max(init['level'],0),st['Lcap'])
        lv,of=pathoff(st,reqs[j],P['R5'][j]['inflow'],L0,offfn(j),capf); TL.append(lv); TO.append(of)
    return TL,TO
TRUTH={}
for d in [0.0,-0.2,-0.25,-0.3]: TRUTH['U%+.2f'%d]=(lambda j,d=d: np.full(4000,d),None)
for s in [0.35,0.45,0.55,1.0]: TRUTH['AER%.2f'%s]=(lambda j,s=s: 0.35*s-1.2*s*(1-X[j]),None)
TRUTH['HH']=(lambda j: np.zeros(4000), lambda L: 17.18*(0.5+0.5*L/1000))
CANDS={}
for d in [-0.2]: CANDS['cU%+.1f'%d]=lambda j,d=d: np.full(4000,d)
for s in [0.3,0.4,0.5,0.6]: CANDS['cAER%.2f'%s]=lambda j,s=s: 0.35*s-1.2*s*(1-X[j])
# candidate predictions: model path with offsets (level/outflow only), crest applied
CP={}
for nm,fn in CANDS.items():
    CP[nm]=run(fn)
base=run(lambda j: np.zeros(4000))
# sanity: base level equals R8 level
print('sanity R8 level diff', max(np.max(np.abs(base[0][j]-P['R8'][j]['level'])) for j in range(len(eps))))
rows=[]
for h,(fn,capf) in TRUTH.items():
    TL,TO=run(fn,capf)
    sL=np.std(np.concatenate(TL)); sO=np.std(np.concatenate(TO))
    def S(L,O): return (np.mean([np.mean(1/(1+np.abs(L[j]-TL[j])/sL)) for j in range(len(eps))])+np.mean([np.mean(1/(1+np.abs(O[j]-TO[j])/sO)) for j in range(len(eps))]))/4
    s5=S([p['level'] for p in P['R5']],[p['outflow'] for p in P['R5']]); s6=S([p['level'] for p in P['R6']],[p['outflow'] for p in P['R6']])
    s8=S(*base)
    line='%-8s sL %5.0f R6-R5 %+.4f |'%(h,sL,s6-s5)+' '.join('%s %+.4f'%(nm,S(*CP[nm])-s8) for nm in CANDS)
    print(line)
