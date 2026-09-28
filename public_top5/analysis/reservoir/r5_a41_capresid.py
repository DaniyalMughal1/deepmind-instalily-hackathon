"""R5 lane: residual audit of the R3 public-max reservoir by regime (at-cap rows vs below-cap) and time block, per run.
Prints mean / median outflow and level error (pred - truth) so at-cap outflow (dO) and late-level (fouling) levers can be
checked for out-of-run / late support. Read-only."""
import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
F='models/release/top5/R3/reservoir'
print('local sigma',{k:round(v,4) for k,v in sig.items()})
for r in runs:
    p=le.predict(F,r)
    at=np.abs(p['level']-(937.5545048491849+3.4))<1e-6
    print(r['exp'],r['T'],'at-cap rows',int(at.sum()))
    for lo,hi in ((0,100),(100,300),(300,600),(600,900),(900,1150),(1150,1300),(1300,1500)):
        m=(r['t']>lo)&(r['t']<=hi)
        if m.sum()==0: continue
        for tag,mm in (('cap',m&at),('below',m&~at)):
            if mm.sum()<5: continue
            eo=p['outflow'][mm]-r['y']['outflow'][mm]; el=p['level'][mm]-r['y']['level'][mm]; ei=p['inflow'][mm]-r['y']['inflow'][mm]
            print('  t%4d-%4d %-5s n %4d | out err mean %+.3f med %+.3f | level err mean %+.2f med %+.2f | inflow med %+.3f | L %.0f'%(lo,hi,tag,mm.sum(),eo.mean(),np.median(eo),el.mean(),np.median(el),np.median(ei),r['y']['level'][mm].mean()))
