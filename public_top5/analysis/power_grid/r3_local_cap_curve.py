import sys, numpy as np
sys.path.insert(0,'public_top5/tools'); import localeval as L
runs=L.load_runs('power_grid'); sig=L.sigmas(runs)
C=['price_signal','reserve_dispatch','charging_allowance','interconnector']
P=[];Y=[];IC=[];T=[];D=[]
for r in runs:
    p=L.predict('models/release/st2/power_grid',r)
    A=np.array([[float(a.get(c,np.nan)) for c in C] for a in r['actions']])
    P.append(p['renewable_share']);Y.append(r['y']['renewable_share']);IC.append(A[:,3]);T.append(r['t']);D.append(A[:,1])
P,Y,IC,T,D=map(np.concatenate,(P,Y,IC,T,D))
s=sig['renewable_share']
def S(pp,m): return (1/(1+np.abs(pp-Y)/s))[m].mean()
late=T>1150
base_all=S(P,np.ones(len(P),bool)); base_late=S(P,late)
print('n',len(P),'late',late.sum())
print('a      k    bite  dAll(sys-eq)  dLate(sys-eq)')
for k in [0.2,0.25,0.3,0.36,0.45]:
  for a in [0.20,0.18,0.16,0.14,0.12,0.10,0.08,0.06]:
    pp=np.minimum(P,a+k*IC)
    print('%.2f %.2f %.4f %+.5f %+.5f'%(a,k,(pp<P).mean(),(S(pp,np.ones(len(P),bool))-base_all)/3,(S(pp,late)-base_late)/3))
