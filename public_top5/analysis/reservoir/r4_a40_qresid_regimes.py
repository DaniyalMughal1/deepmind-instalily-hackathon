import sys; sys.path.insert(0,'public_top5/tools'); sys.path.insert(0,'public_top5/analysis/reservoir')
import numpy as np, localeval as le
from rlib import smooth_err
runs=le.load_runs('reservoir')
F='models/release/top5/R3/reservoir'
import importlib.util
spec=importlib.util.spec_from_file_location('m',F+'/predict.py'); M=importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
rows=[]
for r in runs:
    p=le.predict(F,r); e=p['quality']-r['y']['quality']; ed=smooth_err(e,15)
    ea=M.ema(np.array([a['aeration'] for a in r['actions']]),60,1.0)
    for i in range(r['T']):
        rows.append((r['exp'],i+1,ea[i],e[i],ed[i]))
import collections
def summ(sel,name):
    v=np.array([x[4] for x in rows if sel(x)])
    if len(v)==0: return
    print('%-40s n %4d dn-err mean %+.4f med %+.4f sd %.4f | pct10/90 %+.4f %+.4f'%(name,len(v),v.mean(),np.median(v),v.std(),*np.percentile(v,[10,90])))
summ(lambda x: x[1]>30,'all t>30')
summ(lambda x: x[1]>30 and x[2]>=0.4,'t>30 EMA60aer>=0.4')
summ(lambda x: x[1]>30 and x[2]<0.4,'t>30 EMA60aer<0.4')
for ex in ('P1','E103L'):
    for lo,hi in ((31,120),(121,420),(421,660),(661,948),(949,1085),(1086,1150),(1151,1205),(1206,1280),(201,260),(261,350)):
        summ(lambda x: x[0]==ex and lo<=x[1]<=hi, '%s t%d-%d'%(ex,lo,hi))
for ex in ('E101A','E101B','E102A','E102B'):
    summ(lambda x: x[0]==ex and x[1]>10, ex+' t>10')
