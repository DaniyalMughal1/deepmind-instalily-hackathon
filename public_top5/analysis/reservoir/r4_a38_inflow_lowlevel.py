import sys, json; sys.path.insert(0,'public_top5/tools'); sys.path.insert(0,'public_top5/analysis/reservoir')
import numpy as np, localeval as le
from rlib import smooth_err
runs=le.load_runs('reservoir')
F='models/release/top5/R3/reservoir'
st=json.load(open(F+'/model.json'))['structure'][0]
def path(r):
    L0=min(max(r['initial']['level'],0),st['Lcap'])
    n=r['T']; t=np.arange(1,n+1)
    w=2*np.pi*t/st['P']; b,a=st['b'],st['a']
    inflow=b[0]+b[1]*np.sin(w)+b[2]*np.cos(w)+(a[0]+a[1]*L0)*0.5**(t-1)
    req=np.array([min(max(x['release_rate'],0),12)+min(max(x['irrigation_allocation'],0),8) for x in r['actions']])
    L,G=L0,L0+st['goff']; Ls=np.empty(n); Gs=np.empty(n)
    for i in range(n):
        deliv=max(0,min(req[i],st['cap0']+st['cap1']*(L-800)))
        Ln=L+inflow[i]-deliv-st['c']*L-st['k']*(L-G)
        G+=(L-G)/st['tauG']
        spill=max(0,Ln-st['Lcap']); L=min(max(Ln-spill,0),st['Lcap'])
        Ls[i]=L; Gs[i]=G
    return inflow,Ls,Gs
X=[];Y=[];INFO=[]
for r in runs:
    inflow,Ls,Gs=path(r)
    y=r['y']['inflow']; e=y-inflow
    Lt=r['y']['level']
    irr=np.array([a['irrigation_allocation'] for a in r['actions']])
    for i in range(20,r['T']):
        X.append((Gs[i]-Ls[i], Lt[i], inflow[i], irr[i])); Y.append(e[i]); INFO.append((r['exp'],i+1))
X=np.array(X); Y=np.array(Y)
print('corr resid vs k(G-L): %.3f'%np.corrcoef(X[:,0],Y)[0,1])
for lo,hi in ((-50,-5),(-5,5),(5,15),(15,30),(30,80)):
    m=(X[:,0]>=lo)&(X[:,0]<hi)
    print('G-L in [%d,%d): n %d resid mean %+.3f  k*(G-L) mean %+.3f | L mean %.0f'%(lo,hi,m.sum(),Y[m].mean(),st['k']*X[m,0].mean(),X[m,1].mean()))
for lo,hi in ((500,650),(650,760),(760,850),(850,930),(930,1000)):
  for plo,phi in ((0,9.8),(9.8,11.3),(11.3,20)):
    m=(X[:,1]>=lo)&(X[:,1]<hi)&(X[:,2]>=plo)&(X[:,2]<phi)
    if m.sum()>5: print('L [%d,%d) clock [%.1f,%.1f): n %4d resid %+.3f'%(lo,hi,plo,phi,m.sum(),Y[m].mean()))
