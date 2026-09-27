import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']; st=BASE['structure']
for ex in ['P1','E103L']:
    r=[r for r in runs if r['exp']==ex][0]; p=pred(BASE,r)
    cap=p['level']>=L0-1e-6
    m=cap.copy(); m[1:]&=cap[:-1]; m[0]=False   # steady at cap
    req=np.array([a['release_rate']+a['irrigation_allocation'] for a in r['actions']])
    ei=p['inflow']-r['y']['inflow']; eo=p['outflow']-r['y']['outflow']
    # truth implied loss: inflow_t - outflow_t - dL_t
    dL=np.diff(r['y']['level'],prepend=np.nan)
    loss=r['y']['inflow']-r['y']['outflow']-dL
    print(ex,'steady-cap n',m.sum(),'inflow err %+.3f  outflow err %+.3f  truth loss(in-out-dL) %.3f  model leak c*Lcap %.3f'%(ei[m].mean(),eo[m].mean(),np.nanmean(loss[m]),st['c']*L0))
    # off-cap loss for comparison, rows with req below capacity (deliv=req)
    mo=(~cap)&(np.arange(r['T'])>5)
    print('   off-cap truth loss %.3f (mean level %.0f) model loss %.3f'%(np.nanmean(loss[mo]), r['y']['level'][mo].mean(), np.mean((p['inflow']-p['outflow']-np.diff(p['level'],prepend=np.nan))[mo][1:])))
