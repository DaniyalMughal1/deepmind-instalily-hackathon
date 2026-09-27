import sys, json, numpy as np
sys.path.insert(0,'public_top5/tools'); import localeval as le
B='models/release/top5/R1/epidemic'
runs=le.load_runs('epidemic'); sig=le.sigmas(runs)
ST=json.load(open(B+'/model.json'))['structure'][0]
PRED=[le.predict(B,r) for r in runs]
def hpath(C, h0, c0, a, invT, w, cap, q=0.0, ab=0.0, wcap=None, mult=None):
    """w: dict lag->weight (sum 1). mult: per-step admission multiplier array or None"""
    n=len(C); rho=1-invT; H=h0; W=0.0; out=np.empty(n); pre=q*c0
    for t in range(n):
        adm=0.0
        for k,wk in w.items():
            j=t-1-k
            cj=C[j] if j>=0 else (c0 if j==-1 else pre)
            adm+=wk*cj
        if mult is not None: adm*=mult[t]
        hn=rho*H+a*adm+W
        if hn>cap:
            W=(hn-cap)*(1-ab)
            if wcap is not None: W=min(W,wcap)
            hn=cap
        else: W=0.0
        H=hn; out[t]=hn
    return np.clip(out,0,cap)
def base_args(r,i):
    c0=min(max(float(r['initial']['daily_cases']),0),ST['c0_hi']); h0=min(max(float(r['initial']['hospital_load']),0),ST['cap'])
    return PRED[i]['daily_cases'], h0, c0
def evaluate(fn, s_h=4.0, label=''):
    res={}
    tot=[]; wins={'t<=30':[], '30-100':[], '100-300':[], '300-1150':[], '>1150':[]}
    per=[]
    for i,r in enumerate(runs):
        C,h0,c0=base_args(r,i)
        H=fn(C,h0,c0,r)
        y=r['y']['hospital_load']; t=r['t']
        s=1/(1+np.abs(H-y)/s_h)
        per.append(round(float(np.mean(s)),4))
        for k,(a,b) in zip(wins,[(0,30),(30,100),(100,300),(300,1150),(1150,99999)]):
            m=(t>a)&(t<=b)
            if m.any(): wins[k].append(s[m])
        tot.append(s)
    allm=float(np.mean(np.concatenate(tot)))
    return allm, per, {k:(round(float(np.mean(np.concatenate(v))),4) if v else None) for k,v in wins.items()}
def basefn(C,h0,c0,r,d=8,**kw):
    return hpath(C,h0,c0,ST['a'],ST['invT'],{d:1.0},ST['cap'],q=ST['q'],**kw)
if __name__=='__main__':
    # sanity: equals model output
    for i,r in enumerate(runs):
        C,h0,c0=base_args(r,i); H=basefn(C,h0,c0,r)
        print('parity',r['exp'],np.max(np.abs(H-PRED[i]['hospital_load'])))
    for s_h in (4.0,6.0):
        print('s_h',s_h,'base',evaluate(basefn,s_h))
