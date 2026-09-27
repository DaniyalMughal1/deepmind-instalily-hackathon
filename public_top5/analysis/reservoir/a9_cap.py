import sys; sys.path.insert(0,'public_top5/tools')
import numpy as np, localeval as le, json
runs=le.load_runs('reservoir'); sig=le.sigmas(runs)
B='models/release/top5/R1/reservoir'
st=json.load(open(B+'/model.json'))['structure']
Lcap=st['Lcap']
X=[];Yl=[];O=[];PO=[];REQ=[];IN=[];TT=[];EX=[]
for r in runs:
    p=le.predict(B,r); y=r['y']
    req=np.array([a['release_rate']+a['irrigation_allocation'] for a in r['actions']])
    m=(p['level']>=Lcap-1e-6)
    # need also previous step at cap (steady)
    m2=m.copy(); m2[1:]&=m[:-1]; m2[0]=False
    for i in np.where(m2)[0]:
        Yl.append(y['level'][i]); O.append(y['outflow'][i]); PO.append(p['outflow'][i]); REQ.append(req[i]); IN.append(y['inflow'][i]); TT.append(r['t'][i]); EX.append(r['exp'])
Yl=np.array(Yl);O=np.array(O);PO=np.array(PO);REQ=np.array(REQ);IN=np.array(IN)
spill=O-np.minimum(REQ, 99)
print('n at cap', len(Yl), 'by run', {e:EX.count(e) for e in set(EX)})
print('truth level - Lcap: mean %.2f median %.2f sd %.2f'%(np.mean(Yl-Lcap),np.median(Yl-Lcap),np.std(Yl-Lcap)))
print('truth outflow - pred: mean %+.3f'%np.mean(O-PO))
A=np.column_stack([np.ones_like(spill),spill])
c,*_=np.linalg.lstsq(A,Yl,rcond=None)
print('level ~ %.2f + %.3f*spill(truth)  resid sd %.2f'%(c[0],c[1],np.std(Yl-A@c)))
sp_pred=PO-REQ
A=np.column_stack([np.ones_like(sp_pred),sp_pred])
c2,*_=np.linalg.lstsq(A,Yl,rcond=None)
print('level ~ %.2f + %.3f*spill(pred)  resid sd %.2f'%(c2[0],c2[1],np.std(Yl-A@c2)))
for lo,hi in [(0,4),(4,6),(6,8),(8,10),(10,12)]:
    mm=(sp_pred>=lo)&(sp_pred<hi)
    if mm.sum(): print(' pred spill %2d-%2d n %4d  truthL-Lcap %+.2f  outflow err(p-t) %+.3f'%(lo,hi,mm.sum(),np.mean(Yl[mm]-Lcap),np.mean(PO[mm]-O[mm])))
# Level noise estimate: diff sd in non-cap regimes
for r in runs:
    d=np.diff(r['y']['level']); print(r['exp'],'level diff sd %.2f'%np.std(np.diff(d))/1 if False else '', end='')
