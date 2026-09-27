import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
st=BASE['structure']
late=lambda r,p: r['t']>1150
nonlate=lambda r,p: r['t']<=1150
print('cap0    dn_level_all  dn_level_late dn_level_<=1150 | dn_out_all dn_out_late | per-run dn level')
for d in [-1.0,-0.6,-0.4,-0.2,0,0.2]:
    m=mod(st_cap0=st['cap0']+d)
    W={'level':15,'outflow':5}
    a=dn_scores(m,obs=['level','outflow'],W=W); b=dn_scores(m,late,obs=['level','outflow'],W=W); c=dn_scores(m,nonlate,obs=['level'],W=W)
    pr=[]
    for r in runs:
        p=pred(m,r); e=smooth_err(p['level']-r['y']['level'],15); pr.append(np.mean(1/(1+np.abs(e)/sig['level'])))
    print('%+.1f  %.5f %.5f %.5f | %.5f %.5f | %s'%(d,a['level'],b['level'],c['level'],a['outflow'],b['outflow'],' '.join('%.4f'%x for x in pr)))
