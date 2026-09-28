import sys, json, math, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0,'public_top5/tools'); import localeval as le
runs=le.load_runs('epidemic')
B='models/release/top5/R3/epidemic'
ST=json.load(open(B+'/model.json'))['structure'][0]
PRED=[le.predict(B,r) for r in runs]
def hmodel(C,h0,c0,th,U=None,cap=ST['cap'],ab=0.05,d=8):
    a=th.get('a',ST['a']); rho=1-th.get('invT',ST['invT'])
    n=len(C); L=int(th.get('L',6)); kg=th.get('kg',0.0); gmax=th.get('gmax',0.06)
    lc=np.log(np.maximum(np.concatenate([[c0],C]),1.0))  # lc[j+1] = log C[j]
    mult=np.ones(n)
    for j in range(n):
        j0=max(j-L,-1)
        g=(lc[j+1]-lc[j0+1])/max(j-j0,1)
        g=max(-gmax,min(gmax,g))
        mult[j]=1-kg*g
    if U is not None and 'ks' in th:
        x=0.0
        for j in range(n):
            x+=th['as']*(U[j]-x); mult[j]*=1+th['ks']*x
    H=h0; W=0.0; out=np.empty(n)
    for t in range(n):
        j=t-1-d
        cj=C[j]*mult[j] if j>=0 else (c0 if j==-1 else 0.0)
        hn=rho*H+a*cj+W
        if hn>cap: W=(hn-cap)*(1-ab); hn=cap
        else: W=0.0
        H=hn; out[t]=hn
    return np.clip(out,0,cap)
def seg(r,H,S=4.0):
    s=1/(1+np.abs(H-r['y']['hospital_load'])/S); return s
def report(th,label):
    for src in ('obs','pred'):
        out={}
        for i,r in enumerate(runs):
            C=np.asarray(r['y']['daily_cases'] if src=='obs' else PRED[i]['daily_cases'])
            U=np.array([a['school_closure'] for a in r['actions']])
            s=seg(r,hmodel(C,r['initial']['hospital_load'],r['initial']['daily_cases'],th,U))
            if r['exp']=='E103L':
                out['E100-1150']=round(float(s[(r['t']>100)&(r['t']<=1150)].mean()),4); out['Elate']=round(float(s[r['t']>1150].mean()),4)
            elif r['exp']=='P1': out['P1>100']=round(float(s[r['t']>100].mean()),4)
            else: out.setdefault('short',[]).append(float(s[r['t']>30].mean()))
        out['short']=round(float(np.mean(out['short'])),4)
        print(f"{label:30s} {src} {out}")
def fit(keys,x0,lo,hi,fixed,train):
    def res(x):
        th=dict(fixed); th.update(dict(zip(keys,x))); out=[]
        for r in runs:
            m=train(r)
            if not m.any(): continue
            U=np.array([a['school_closure'] for a in r['actions']])
            H=hmodel(np.asarray(r['y']['daily_cases']),r['initial']['hospital_load'],r['initial']['daily_cases'],th,U)
            e=(H-r['y']['hospital_load'])[m]; out.append(np.sign(e)*np.sqrt(np.abs(e)+1e-6))
        return np.concatenate(out)
    sol=least_squares(res,x0,bounds=(lo,hi),max_nfev=300,x_scale='jac')
    th=dict(fixed); th.update(dict(zip(keys,sol.x))); return th
report({},'base')
trE=lambda r: (r['t']>100)&(r['t']<=1150)&(r['exp']=='E103L')
for L in (4,6,10):
    th=fit(['kg'],[2.0],[-10],[20],{'L':L},trE); print('L',L,'kg',round(th['kg'],3)); report(th,f'growth L{L} (E-train)')
for kg in (2.0,3.0,4.0):
    report({'L':6,'kg':kg},f'growth L6 kg{kg} fixed')
th=fit(['kg','a'],[2.0,ST['a']],[-10,0.02],[20,0.1],{'L':6},trE); print(th); report(th,'growth+a')
th=fit(['kg','ks','as'],[2.0,0.2,0.1],[-10,-1,0.01],[20,2,1],{'L':6},trE); print(th); report(th,'growth+closure')
