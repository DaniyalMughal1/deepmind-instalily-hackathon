import sys, json, math, time, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0,'public_top5/tools'); import localeval as le
runs=le.load_runs('epidemic')
B='models/release/top5/R3/epidemic'
ST=json.load(open(B+'/model.json'))['structure'][0]
mod=le.load(B)
fn=mod._LAYERS['epidemic_seirs_hv2']
cells={c.cell_contents.__name__:c.cell_contents for c in fn.__closure__ if callable(c.cell_contents) and hasattr(c.cell_contents,'__name__')}
seirs=cells['seirs_cases']; hosp=cells['hosp_path']
LO={"logb0": -3, "logsig": -3, "loggam": -4, "logom": -9, "logiota": -14, "km": 0, "kc": -0.5, "logN": 5, "S0": 0.05,
      "logkap": -3, "kv": 0, "kA": 0, "logtauA": 0, "logtauB": 0, "kC": 0, "logrho": -5}
HI = {"logb0": 1, "logsig": 0, "loggam": 0, "logom": -2, "logiota": -4, "km": 0.95, "kc": 0.9, "logN": 14, "S0": 1.0,
      "logkap": 2, "kv": 3, "kA": 0.9, "logtauA": 6, "logtauB": 5, "kC": 5, "logrho": 0}
P0=dict(ST['p'])
def ctrl(r):
    A=r['actions']; return [a['school_closure'] for a in A],[a['mask_mandate'] for a in A],[a['vaccination_rate'] for a in A]
def c0of(r): return min(max(r['initial']['daily_cases'],0.0),ST['c0_hi'])
def predC(p,r):
    cl,mk,vr=ctrl(r); return np.clip(np.array(seirs(p,cl,mk,vr,c0of(r),r['T'])),ST['c_lo'],ST['c_hi'])
def predH(C,r,ab=ST['wl_ab']):
    h0=min(max(r['initial']['hospital_load'],0),ST['cap'])
    return np.clip(np.array(hosp(list(C),h0,c0of(r),ST['a'],ST['invT'],8.0,ST['cap'],0.0,ab)),0,ST['cap'])
def report(p,label):
    rows=[]
    out={}
    for r in runs:
        C=predC(p,r); H=predH(C,r)
        sc=1/(1+np.abs(C-r['y']['daily_cases'])/10); sh=1/(1+np.abs(H-r['y']['hospital_load'])/4)
        if r['exp']=='E103L':
            for nm,m in (('Ein',(r['t']>30)&(r['t']<=1150)),('Elate',r['t']>1150)):
                out[nm]=(round(float(sc[m].mean()),4),round(float(sh[m].mean()),4))
        elif r['exp']=='P1':
            m=r['t']>30; out['P1']=(round(float(sc[m].mean()),4),round(float(sh[m].mean()),4))
        else:
            out.setdefault('sh',[]).append((sc[r['t']>30].mean(),sh[r['t']>30].mean()))
        out.setdefault('early',[]).append((sc[r['t']<=30].mean(),sh[r['t']<=30].mean()))
    out['sh']=tuple(round(float(x),4) for x in np.mean(out['sh'],0)); out['early']=tuple(round(float(x),4) for x in np.mean(out['early'],0))
    print(f"{label:28s} (C@10,H@4) {out}",flush=True)
    return out
def fit(keys,p_init,train,nfev=2000):
    x0=[p_init[k] for k in keys]; lo=[LO[k] for k in keys]; hi=[HI[k] for k in keys]
    x0=[min(max(x,l+1e-6),h-1e-6) for x,l,h in zip(x0,lo,hi)]
    def res(x):
        p=dict(p_init); p.update(dict(zip(keys,x))); out=[]
        for r in runs:
            m=train(r)
            if not m.any(): continue
            C=predC(p,r)
            out.append((np.log(np.maximum(C,1))-np.log(np.maximum(r['y']['daily_cases'],1)))[m])
        return np.concatenate(out)
    sol=least_squares(res,x0,bounds=(lo,hi),max_nfev=nfev,x_scale='jac')
    p=dict(p_init); p.update(dict(zip(keys,sol.x))); return p, sol.cost, sol.nfev
if __name__=='__main__':
    report(P0,'base st3')
    base_keys=list(P0.keys())
    tr=lambda r: r['t']<=1150
    t0=time.time(); p,c,nf=fit(base_keys,P0,tr); print('refit base cost',round(c,3),nf,f"{time.time()-t0:.0f}s"); report(p,'refit base')
    for extra,init in [({'kA':0.2,'logtauA':3.0},'A'),({'kC':0.5,'logrho':-2.5},'C'),({'kA':0.2,'logtauA':3.0,'kC':0.5,'logrho':-2.5},'A+C'),({'logtauB':3.0},'B')]:
        pi=dict(P0); pi.update(extra)
        t0=time.time(); p,c,nf=fit(base_keys+list(extra),pi,tr)
        print(init,'cost',round(c,3),nf,f"{time.time()-t0:.0f}s",{k:round(v,3) for k,v in p.items() if k in extra})
        report(p,'mech '+init)
        json.dump(p,open(f'/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/cfit_{init}.json','w'))
