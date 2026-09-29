import sys, json, math, numpy as np
ROOT='<repo>'
sys.path.insert(0,ROOT+'/public_top5/tools')
import localeval as le
from scipy.optimize import least_squares
src=open(ROOT+'/models/release/top5/R6/epidemic/predict.py').read()+open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ep_w/hv3_src.py').read()
ns={'__file__':ROOT+'/models/release/top5/R6/epidemic/predict.py','__name__':'m'}
exec(compile(src,'m','exec'),ns)
L=ns['_LAYERS']
runs=le.load_runs('epidemic')
ST=json.load(open(ROOT+'/models/release/top5/R6/epidemic/model.json'))['structure'][0]
def run_layer(st, r, kind='epidemic_seirs_hv3'):
    out={'daily_cases':np.zeros(r['T']),'hospital_load':np.zeros(r['T'])}
    return L[kind](st, r['actions'], r['initial'], out)
# neutrality check
for r in runs:
    a=run_layer(ST,r,'epidemic_seirs_hv2s0'); st=dict(ST); st['kind']='epidemic_seirs_hv3'; b=run_layer(st,r)
    assert np.array_equal(a['daily_cases'],b['daily_cases']) and np.array_equal(a['hospital_load'],b['hospital_load'])
print('neutral ok')
SIG={'daily_cases':10.0,'hospital_load':5.0}
LS=le.sigmas(runs)
def mkst(x, names):
    st=dict(ST); p=dict(ST['p'])
    for k,v in zip(names,x): p[k]=float(v)
    st['p']=p; return st
def score(st, sig=SIG, which=None):
    res={}
    for r in runs:
        o=run_layer(st,r)
        res[r['exp']]={k:float(np.mean(1/(1+np.abs(o[k]-r['y'][k])/sig[k]))) for k in sig}
    return res
def resid(x,names,excl=None):
    st=mkst(x,names); out=[]
    for r in runs:
        if excl and r['exp']==excl: continue
        o=run_layer(st,r)
        out.append(np.log(np.maximum(o['daily_cases'],1))-np.log(np.maximum(r['y']['daily_cases'],1)))
    return np.concatenate(out)
