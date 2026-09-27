import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
L0=BASE['structure']['Lcap']
rows=[]
for r in runs:
    p=pred(BASE,r); e=smooth_err(p['quality']-r['y']['quality'],15)
    A={c:np.array([a[c] for a in r['actions']]) for c in BASE['controls']}
    ea={c:M.ema(A[c],30.0,BASE['r'][c]) for c in A}
    ea100={c:M.ema(A[c],100.0,BASE['r'][c]) for c in A}
    cap=p['level']>=L0-1e-6
    for i in range(20,r['T']):
        rows.append((r['exp'],r['t'][i],e[i],cap[i],ea['aeration'][i],ea['withdrawal_depth'][i],ea['release_rate'][i],ea['irrigation_allocation'][i],ea100['aeration'][i],r['y']['level'][i]))
ex=np.array([x[0] for x in rows]); X=np.array([x[1:] for x in rows],float)
t,e,cap,aer,wd,rel,irr,aer100,lev=X.T
def show(name,m):
    print('%-34s n %4d  mean dn err %+.4f  by run: %s'%(name,m.sum(),e[m].mean() if m.sum() else np.nan,
          ' '.join('%s:%+.4f(%d)'%(x,e[m&(ex==x)].mean(),(m&(ex==x)).sum()) for x in ['P1','E103L','E101A','E101B','E102A','E102B'] if (m&(ex==x)).sum()>10)))
show('all t>20',np.ones(len(e),bool))
show('at cap',cap>0); show('off cap',cap==0)
for lo,hi in [(0,0.3),(0.3,0.7),(0.7,1.01)]:
    show('aer ema30 %.1f-%.1f'%(lo,hi),(aer>=lo)&(aer<hi))
for lo,hi in [(0,0.3),(0.3,0.7),(0.7,1.01)]:
    show('aer ema100 %.1f-%.1f'%(lo,hi),(aer100>=lo)&(aer100<hi))
for lo,hi in [(0,0.3),(0.3,0.7),(0.7,1.01)]:
    show('wd ema30 %.1f-%.1f'%(lo,hi),(wd>=lo)&(wd<hi))
for lo,hi in [(0,700),(700,850),(850,2000)]:
    show('level %d-%d'%(lo,hi),(lev>=lo)&(lev<hi))
for lo,hi in [(20,100),(100,300),(300,700),(700,1150),(1150,2000)]:
    show('t %d-%d'%(lo,hi),(t>=lo)&(t<hi))
