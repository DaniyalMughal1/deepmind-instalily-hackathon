import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le, json, math
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R1/reservoir'
st=json.load(open(B+'/model.json'))['structure']
for r in runs:
    p=le.predict(B,r); y=r['y']['inflow']; e=y-p['inflow']; t=r['t']
    print(r['exp'], 'resid mean %+.4f sd %.4f'%(np.nanmean(e), np.nanstd(e)), 'lag1 autocorr %.3f'%np.corrcoef(e[1:],e[:-1])[0,1])
r=[r for r in runs if r['exp']=='E103L'][0]
y=r['y']['inflow']; t=r['t'].astype(float)
# windowed fit of sinusoid w/ model period
P=st['P']
for a0 in range(0,1280,160):
    sl=slice(a0,min(a0+160,1280)); tt=t[sl]; w=2*np.pi*tt/P
    X=np.column_stack([np.ones_like(tt),np.sin(w),np.cos(w)])
    c,*_=np.linalg.lstsq(X,y[sl],rcond=None)
    amp=np.hypot(c[1],c[2]); ph=math.atan2(c[2],c[1])
    print('win %4d-%4d mean %.3f amp %.3f phase %+.3f'%(a0+1,sl.stop,c[0],amp,ph))
# global fit of P by grid, excluding t<15
m=t>15
best=[]
for PP in np.arange(67.4,68.1,0.005):
    w=2*np.pi*t[m]/PP
    X=np.column_stack([np.ones(m.sum()),np.sin(w),np.cos(w)])
    c,res,*_=np.linalg.lstsq(X,y[m],rcond=None)
    best.append((float(np.sum((X@c-y[m])**2)),PP,c))
best.sort(key=lambda z:z[0])
print('best P E103L', [(round(b[1],3),round(b[0],3)) for b in best[:5]])
# pooled all runs (phase locked to reset): 
T=[];Y=[]
for rr in runs:
    mm=rr['t']>15; T.append(rr['t'][mm].astype(float)); Y.append(rr['y']['inflow'][mm])
T=np.concatenate(T);Y=np.concatenate(Y)
best=[]
for PP in np.arange(67.4,68.1,0.0025):
    w=2*np.pi*T/PP
    X=np.column_stack([np.ones_like(T),np.sin(w),np.cos(w),np.sin(2*w),np.cos(2*w)])
    c,*_=np.linalg.lstsq(X,Y,rcond=None)
    best.append((float(np.sum((X@c-Y)**2)),PP,c))
best.sort(key=lambda z:z[0])
print('best P pooled', [(round(b[1],4),round(b[0],3)) for b in best[:5]], 'coef', np.round(best[0][2],4))
rss0=best[0][0]; n=len(Y); s2=rss0/(n-5)
# approx SE via curvature
Ps=np.array([b[1] for b in best]); R=np.array([b[0] for b in best])
o=np.argsort(Ps); Ps=Ps[o]; R=R[o]
i=np.argmin(R); k=np.polyfit(Ps[i-8:i+9],R[i-8:i+9],2)
print('curv SE of P ~ %.4f'%math.sqrt(2*s2/(2*k[0])), 'resid sd', math.sqrt(s2))
