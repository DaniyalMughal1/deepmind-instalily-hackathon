import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
def crest_pred(dL, tau=0.0, dO=0.0):
    def f(model, r):
        p=pred(model, r)
        cap=p['level']>=L0-1e-6
        lift=np.where(cap, dL, 0.0)
        if tau>0:
            last=None
            for i in range(r['T']):
                if cap[i]: last=i
                elif last is not None: lift[i]=dL*np.exp(-(i-last)/tau)
        p=dict(p); p['level']=p['level']+lift
        if dO: p['outflow']=p['outflow']+np.where(cap,dO,0.0)
        return p
    return f
late=lambda r,p: r['t']>1150
print('variant               dn_level  raw_level  dn_outflow raw_outflow | per-run dn level')
base_dn=None
for name,fn in [('base',None),('cap+2',crest_pred(2)),('cap+3',crest_pred(3)),('cap+3.4',crest_pred(3.4)),('cap+4',crest_pred(4)),
                ('cap+3.4 tail5',crest_pred(3.4,5)),('cap+3.4 tail10',crest_pred(3.4,10)),('cap+3.4 tail20',crest_pred(3.4,20)),
                ('cap+3.4 out-0.1',crest_pred(3.4,0,-0.1))]:
    a=dn_scores(BASE,obs=['level','outflow'],predfn=fn); 
    b={}
    for o in ['level','outflow']:
        S=0;N=0
        for r in runs:
            p=(fn or pred)(BASE,r); S+=np.sum(1/(1+np.abs(p[o]-r['y'][o])/sig[o])); N+=r['T']
        b[o]=S/N
    pr=[]
    for r in runs:
        p=(fn or pred)(BASE,r); e=smooth_err(p['level']-r['y']['level'],15); pr.append(np.mean(1/(1+np.abs(e)/sig['level'])))
    print('%-20s %.5f  %.5f  %.5f  %.5f | %s'%(name,a['level'],b['level'],a['outflow'],b['outflow'],' '.join('%.4f'%x for x in pr)))
