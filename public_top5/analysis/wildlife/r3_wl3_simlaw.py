import sys, json
sys.path.insert(0,'public_top5/tools')
import numpy as np
from scipy.signal import lfilter
eps=np.load('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_sim.npy',allow_pickle=True)
COEF={'predator_north':[-0.6116,0.4809,-0.6671,2.355],'predator_south':[-0.6622,0.3767,-0.6146,2.3884]}
PAIR={'predator_north':'prey_north','predator_south':'prey_south'}
def ema(x,tau,x0=0.0):
    a=np.exp(-1/tau); return lfilter([1-a],[1,-a],x,zi=[a*x0])[0]
stats={o:{'dl':[], 'd1':[], 'd2':[], 'agree':[], 'c':[], 'q':[], 'prey':[]} for o in PAIR}
for init,sched,P in eps:
    c=np.array([a['corridor_access'] for a in sched]); q=np.array([a['hunting_quota'] for a in sched])
    for o,po in PAIR.items():
        s=np.clip((100-P['base'][po])/100,0,None)
        X=np.column_stack([ema(c,6),ema(c,40),ema(ema(s,10),40),np.ones(4000)])
        law=X@np.array(COEF[o])
        sl=slice(1000,4000)
        b=P['base'][o][sl]; L=law[sl]
        stats[o]['dl'].append(L-b); stats[o]['d1'].append(P['l1v0'][o][sl]-b); stats[o]['d2'].append(P['l2v1'][o][sl]-b)
        stats[o]['c'].append(c[sl]); stats[o]['q'].append(q[sl]); stats[o]['prey'].append(P['base'][po][sl])
for o in PAIR:
    dl=np.concatenate(stats[o]['dl']); d1=np.concatenate(stats[o]['d1']); d2=np.concatenate(stats[o]['d2'])
    c=np.concatenate(stats[o]['c']); q=np.concatenate(stats[o]['q']); pr=np.concatenate(stats[o]['prey'])
    print(o,'t>1000: mean|law-base| %.3f mean(law-base) %+.3f  frac|d|>0.2 %.3f'%(np.abs(dl).mean(),dl.mean(),np.mean(np.abs(dl)>0.2)))
    print('   sign agreement law vs l1v0 (where |dl|>0.1): %.2f ; vs l2v1: %.2f'%(np.mean(np.sign(dl[np.abs(dl)>0.1])==np.sign(d1[np.abs(dl)>0.1])),np.mean(np.sign(dl[np.abs(dl)>0.1])==np.sign(d2[np.abs(dl)>0.1]))))
    print('   corr(law-base, l1v0-base) %.2f  corr(law-base, l2v1-base) %.2f'%(np.corrcoef(dl,d1)[0,1],np.corrcoef(dl,d2)[0,1]))
    for nm,m in (('c>0.5',c>0.5),('c<=0.5',c<=0.5),('q>=5',q>=5),('q<5',q<5),('prey<30',pr<30),('prey>100',pr>100)):
        print('   %-9s frac %.2f  mean(law-base) %+.3f mean|.| %.3f | mean(l1v0-base) %+.3f mean(l2v1-base) %+.3f'%(nm,m.mean(),dl[m].mean(),np.abs(dl[m]).mean(),d1[m].mean(),d2[m].mean()))
