import sys, json, math, time, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0,'public_top5/tools'); import localeval as le
runs=le.load_runs('epidemic')
B='models/release/top5/R3/epidemic'
ST=json.load(open(B+'/model.json'))['structure'][0]
P=ST['p']
PRED=[le.predict(B,r) for r in runs]
def ctrl(r):
    A=r['actions']; return [a['school_closure'] for a in A],[a['mask_mandate'] for a in A],[a['vaccination_rate'] for a in A]
b0=math.exp(P['logb0']); sg=math.exp(P['logsig']); gm=math.exp(P['loggam']); om=math.exp(P['logom']); io=math.exp(P['logiota'])
km=P['km']; kc=P['kc']; kv=P['kv']; N=math.exp(P['logN']); kap=math.exp(P['logkap']); S00=P['S0']
def locked(th, cl, mk, vr, c0, n):
    """main SEIRS (identical to layer) + locked 2-group partition. returns young onset share per step."""
    py=th['py']; po=1-py; kyy=th['kyy']; kyo=th['kyo']; phi=th['phi']; psi=th['psi']; kmy=th['kmy']; koo=th.get('koo',1.0)
    S=S00; E=c0/(N*sg); I=kap*E
    if S+E+I>1.0:
        f=max(1.0-S,0.0)/(E+I) if E+I>0 else 0.0; E*=f; I*=f
    R=max(0.0,1.0-S-E-I)
    f0=th['f0']; u=th['u']
    ey=E*f0; eo=E-ey; iy=I*f0; ioo=I-iy
    sy=S*py*u/(py*u+po); so=S-sy
    ry=max(py-sy-ey-iy,0.0); ro=max(po-so-eo-ioo,0.0)
    sh=[0.0]*n
    for t in range(n):
        c=cl[t]; m=mk[t]
        beta=b0*(1.0-km*m)*(1.0-kc*c)
        inf=beta*S*(I+io)
        if inf>S: inf=S
        elif inf<0: inf=0.0
        vac=kv*vr[t]*S
        if vac>S-inf: vac=S-inf
        onset=sg*E; rec=gm*I; wan=om*R
        # partition
        Kyy=kyy*(1-phi*c); Kyo=kyo*(1+psi*c); Koy=Kyo*py/po
        xy=iy/py+io; xo=ioo/po+io
        py_=sy*(1-kmy*km*m)*(Kyy*xy+Kyo*xo); po_=so*(1-km*m)*(Koy*xy+koo*xo)
        tot=py_+po_
        fy=py_/tot if tot>0 else py
        infy=min(inf*fy,sy); info=min(inf-infy,so)
        vy=vac*sy/S if S>0 else 0.0; vo=vac-vy
        vy=min(vy,sy-infy); vo=min(vo,so-info)
        ony=sg*ey; ono=sg*eo
        sh[t]=ony/(ony+ono) if ony+ono>0 else py
        sy+=-infy-vy+om*ry; ey+=infy-ony; ry+=gm*iy-om*ry; iy+=ony-gm*iy
        so+=-info-vo+om*ro; eo+=info-ono; ro+=gm*ioo-om*ro; ioo+=ono-gm*ioo
        S+=-inf-vac+wan; E+=inf-onset; I+=onset-rec; R+=rec-wan
    return sh
def hmodel(C,h0,c0,sh,th,cap=ST['cap'],ab=ST['wl_ab'],d=8):
    a=th['a']; rho=1-th['invT']; r=th['r']
    n=len(C); H=h0; W=0.0; out=np.empty(n)
    for t in range(n):
        j=t-1-d
        if j>=0: cj=C[j]*(1-(1-r)*sh[j])
        elif j==-1: cj=c0*(1-(1-r)*th['f0'])
        else: cj=0.0
        hn=rho*H+a*cj+W
        if hn>cap: W=(hn-cap)*(1-ab); hn=cap
        else: W=0.0
        H=hn; out[t]=hn
    return np.clip(out,0,cap)
def args(r,i,src):
    c0=min(max(r['initial']['daily_cases'],0),ST['c0_hi']); h0=min(max(r['initial']['hospital_load'],0),ST['cap'])
    C=r['y']['daily_cases'] if src=='obs' else PRED[i]['daily_cases']
    return np.asarray(C,float),h0,c0
WINS=[(0,30),(30,300),(300,1150),(1150,9999)]
SH={}
def run_all(th,src):
    out=[]
    for i,r in enumerate(runs):
        C,h0,c0=args(r,i,src); cl,mk,vr=ctrl(r)
        sh=locked(th,cl,mk,vr,c0,r['T'])
        out.append((hmodel(C,h0,c0,sh,th),np.array(sh)))
    return out
def evaluate(th,src='obs',S=4.0,label='',quiet=False):
    acc={w:[] for w in WINS}; per=[]
    for (H,sh),r in zip(run_all(th,src),runs):
        y=r['y']['hospital_load']; s=1/(1+np.abs(H-y)/S)
        for w in WINS:
            m=(r['t']>w[0])&(r['t']<=w[1])
            if m.any(): acc[w].append(s[m])
        m=r['t']>30; per.append(round(float(s[m].mean()),3))
    ws=[round(float(np.mean(np.concatenate(v))),4) for w,v in acc.items()]
    if not quiet: print(f"{label:24s} {src} {ws} per(t>30) {per}",flush=True)
    return ws
NEUTRAL=dict(py=0.3,kyy=1.0,kyo=1.0,phi=0.0,psi=0.0,kmy=1.0,u=1.0,f0=0.3,r=1.0,a=ST['a'],invT=ST['invT'])
def fit(keys,x0,lo,hi,train_fn,fixed=None,src='obs',nfev=400):
    fixed=dict(NEUTRAL if fixed is None else fixed)
    def res(x):
        th=dict(fixed); th.update(dict(zip(keys,x))); out=[]
        for (H,sh),r in zip(run_all(th,src),runs):
            m=train_fn(r); e=(H-r['y']['hospital_load'])[m]
            out.append(np.sign(e)*np.sqrt(np.abs(e)+1e-6))
        return np.concatenate(out)
    sol=least_squares(res,x0,bounds=(lo,hi),max_nfev=nfev,x_scale='jac')
    th=dict(fixed); th.update(dict(zip(keys,sol.x))); return th, sol.cost, sol.nfev, sol.status
if __name__=='__main__':
    tr=lambda r: (r['t']>30)&(r['t']<=1150)
    evaluate(NEUTRAL,'obs',label='neutral'); evaluate(NEUTRAL,'pred',label='neutral')
    keys=['kyy','kyo','phi','psi','kmy','u','f0','r','a','invT']
    lo=[0.2,0.02,0,-0.5,0,0.3,0.05,0.0,0.02,0.03]
    hi=[8,3,1,3,1.5,2,0.9,1.5,0.2,0.15]
    rng=np.random.default_rng(0)
    best=None
    starts=[[2.0,0.5,0.7,0.3,0.5,1.0,0.3,0.3,0.07,ST['invT']]]
    for k in range(5):
        starts.append([rng.uniform(l+0.1*(h-l),h-0.1*(h-l)) for l,h in zip(lo,hi)])
    for x0 in starts:
        x0[-2]=0.07; x0[-1]=ST['invT']
        t0=time.time()
        th,c,nf,stt=fit(keys,x0,lo,hi,tr)
        print('fit',{k:round(float(v),4) for k,v in th.items()},'cost',round(c,1),'nfev',nf,'st',stt,f"{time.time()-t0:.0f}s",flush=True)
        evaluate(th,'obs',label='locked'); evaluate(th,'pred',label='locked')
        if best is None or c<best[1]: best=(th,c)
    json.dump(best[0],open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/locked_best.json','w'))
