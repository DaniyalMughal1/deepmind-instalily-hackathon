import sys, json, importlib.util; sys.path.insert(0,'public_top5/tools'); sys.path.insert(0,sys.argv[0].rsplit('/',1)[0])
import numpy as np
from expo import episodes, load
def path(st, req, inflow, L0, capf, crest=3.4):
    c,k,tauG,goff,Lcap=st['c'],st['k'],st['tauG'],st['goff'],st['Lcap']
    n=len(req); L,G=float(L0),float(L0)+goff
    lv=np.empty(n); of=np.empty(n)
    for i in range(n):
        deliv=max(0.0,min(req[i],capf(L)))
        Ln=L+inflow[i]-deliv-c*L-k*(L-G)
        G+=(L-G)/tauG
        sp=max(0.0,Ln-Lcap); L=min(max(Ln-sp,0.0),Lcap)
        lv[i]=L; of[i]=deliv+sp
    lv=np.where(np.abs(lv-Lcap)<1e-6, lv+crest, lv)
    return lv, of
FOLD={'R1':'models/release/top5/R1/reservoir','R3':'models/release/top5/R3/reservoir','R5':'models/release/top5/R5/reservoir','R6':'models/release/top5/R6/reservoir','R8':'models/release/top5/R8/reservoir'}
def preds(eps, folders=FOLD):
    P={}
    for nm,f in folders.items():
        M=load(f,'m_'+nm.replace('/','_')); mdl=json.load(open(f+'/model.json'))
        P[nm]=[ {k:np.asarray(v,float) for k,v in M.forecast(mdl,a,i).items()} for _,i,a in eps]
    return P
