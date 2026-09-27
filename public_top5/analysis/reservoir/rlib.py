"""Helpers: evaluate modified reservoir model dicts in-process (read-only)."""
import sys, json, copy, importlib.util
sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
B='models/release/top5/R1/reservoir'
spec=importlib.util.spec_from_file_location('rbase', B+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
BASE=json.load(open(B+'/model.json'))
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
def pred(model, r):
    out=M.forecast(model, r['actions'], r['initial'])
    return {k:np.asarray(v,float) for k,v in out.items()}
def scores(model, sel=None, obs=None, sg=None):
    sg=sg or sig
    res={}
    for o in (obs or list(sig)):
        S=[];N=[]
        for r in runs:
            p=pred(model,r); m=np.ones(r['T'],bool) if sel is None else sel(r,p)
            if m.sum()==0: continue
            S.append(np.sum(1/(1+np.abs(p[o][m]-r['y'][o][m])/sg[o]))); N.append(m.sum())
        res[o]=sum(S)/max(1,sum(N))
    return res
def mod(**kw):
    m=copy.deepcopy(BASE)
    for k,v in kw.items():
        if k.startswith('st_'): m['structure'][k[3:]]=v
        elif k.startswith('int_'): m['obs'][k[4:]]['intercept']=v
    return m

def smooth_err(e, w):
    """centered moving average of the error series (edges: shrinking window)."""
    if w <= 1: return e
    k=np.ones(w)
    num=np.convolve(np.nan_to_num(e), k, 'same'); den=np.convolve((~np.isnan(e)).astype(float), k, 'same')
    return num/np.maximum(den,1)
def dn_scores(model, sel=None, obs=None, sg=None, W=None, predfn=None):
    """'denoised' emulation of noiseless scoring: score on the smoothed error series."""
    sg=sg or sig; W=W or {'level':15,'inflow':1,'outflow':1,'quality':15}
    res={}
    for o in (obs or list(sig)):
        S=0;N=0
        for r in runs:
            p=(predfn or pred)(model,r); m=np.ones(r['T'],bool) if sel is None else sel(r,p)
            if m.sum()==0: continue
            e=smooth_err(p[o]-r['y'][o], W[o])
            S+=np.sum(1/(1+np.abs(e[m])/sg[o])); N+=m.sum()
        res[o]=S/max(1,N)
    return res
