exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_ev.py').read())
from scipy.signal import lfilter
import itertools
PR=['predator_north','predator_south']
PAIR={'predator_north':'prey_north','predator_south':'prey_south'}
R={r['exp']:r for r in runs}
def ema(x,tau,x0=0.0):
    a=np.exp(-1/tau); return lfilter([1-a],[1,-a],x,zi=[a*x0])[0]
def F_(r,prey,spec):
    c=ctrl(r,'corridor_access'); cols=[]
    for kind,arg in spec:
        if kind=='Ec': cols.append(ema(c,arg))
        if kind=='D':
            X0,t1,t2=arg; s=np.clip((X0-prey)/X0,0,None); cols.append(ema(ema(s,t1),t2))
    cols.append(np.ones(len(c)))
    return np.column_stack(cols)
FIT=(('E103L',150,1150),('P1',150,350))
def run(spec,label):
    tot_in=0; oos=0; oos4=0; coefs={}
    for o in PR:
        Xf=[];Yf=[]
        for e,lo,hi in FIT:
            r=R[e]; m=(r['t']>=lo)&(r['t']<=hi)
            Xf.append(F_(r,r['y'][PAIR[o]],spec)[m]); Yf.append(r['y'][o][m])
        Xf=np.vstack(Xf);Yf=np.concatenate(Yf)
        cf,*_=np.linalg.lstsq(Xf,Yf,rcond=None); coefs[o]=cf
        tot_in+=np.mean((Xf@cf-Yf)**2)/2
        r=R['E103L']; m=r['t']>1150
        pr=F_(r,P[r['run_id']]['base'][PAIR[o]],spec)@cf
        oos+=np.mean(1/(1+np.abs(pr[m]-r['y'][o][m])/SIG[o]))/2
        oos4+=np.mean(1/(1+np.abs(pr[m]-r['y'][o][m])/(0.4*SIG[o])))/2
    print('%-40s in-rmse %.4f OOS %.4f sx.4 %.4f  N %s S %s'%(label,np.sqrt(tot_in),oos,oos4,np.round(coefs[PR[0]],3),np.round(coefs[PR[1]],3)))
    return coefs
run([('Ec',6),('Ec',40)],'rule E6+E40 (no starvation)')
run([('Ec',6)],'E6 only')
run([('Ec',6),('D',(100,10,40))],'E6 + D(100,10,40)')
run([('Ec',6),('Ec',40),('D',(100,10,40))],'E6+E40+D(100,10,40)')
run([('Ec',6),('Ec',20),('D',(100,10,40))],'E6+E20+D')
run([('Ec',3),('Ec',10),('D',(100,10,40))],'E3+E10+D')
for X0,t1,t2 in [(60,10,40),(80,10,40),(100,10,40),(100,20,30),(120,10,40),(80,20,20),(100,6,60)]:
    run([('Ec',6),('D',(X0,t1,t2))],'E6 + D(%d,%d,%d)'%(X0,t1,t2))
# what does E40 correlate with?
r=R['E103L']; m=(r['t']>=150)&(r['t']<=1150)
X=F_(r,r['y']['prey_north'],[('Ec',6),('Ec',40),('D',(100,10,40))])[m]
print('corr E40 vs D (E103L fit rows):',np.round(np.corrcoef(X[:,1],X[:,2])[0,1],3),' E6 vs E40', np.round(np.corrcoef(X[:,0],X[:,1])[0,1],3))
