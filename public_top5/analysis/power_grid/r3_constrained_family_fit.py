import numpy as np
Z=np.load('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/tl40.npz')
P,A,T=Z['P'],Z['A'],Z['T']
d=A[:,1]; ic=A[:,3]
chord=105+np.maximum(ic-0.44,0)*(45/0.56)
sat=(d>=105-1e-6)&(d>=chord-1e-6)
rng=np.random.default_rng(1)
def sc(e,s): return 1/(1+np.abs(e)/s)
def cap(a,k=0.36): return np.minimum(P,a+k*ic)
def dcap(a0,m): return np.where(d>0.5,np.minimum(cap(0.12),a0+0.36*ic-m*np.minimum(d,105)),cap(0.12))
cands={'a.10':cap(.10),'a.08':cap(.08),'a.06':cap(.06),'d12m4':dcap(.12,.0004),'d12m6':dcap(.12,.0006),'d12m8':dcap(.12,.0008),'d11m4':dcap(.11,.0004),'d13m8':dcap(.13,.0008),'d12m10':dcap(.12,.001)}
for k,v in cands.items(): print(k,'bite %.4f cut %.4f'%((v<P).mean(),(P-v).mean()))
obs=np.array([0.0008,0.0023])
res=[]
def fpw(ic,kind):
    if kind=='lin': return 0.163+0.22*ic
    # piecewise from data: 0->.163, .1->.198, .2->.222, .288->.26, 1->.38
    return np.interp(ic,[0,0.1,0.2,0.288,1.0],[0.163,0.198,0.222,0.26,0.38])
for fk in ['lin','pw']:
  for g in np.linspace(0,1,21):
    for pw in [0.5,1.0,1.5,2.0]:
      for nz in [0.0,0.03]:
        noise=rng.normal(0,nz,len(P)) if nz else 0
        Y=np.where(sat,P,np.minimum(P,np.maximum(0.03,fpw(ic,fk)*(1-g*(np.minimum(d,105)/105)**pw))))+noise
        for s in [0.10,0.145]:
            b=sc(P-Y,s)
            v=np.array([(sc(cap(.16)-Y,s)-b).mean()/3,(sc(cap(.12)-Y,s)-b).mean()/3])
            if v[0]<=0 or v[1]<=0: continue
            m=float((v@obs)/(v@v))
            if not 0.5<=m<=2.0: continue
            err=np.sqrt(((m*v-obs)**2).sum())
            l75=fpw(0.6,fk)*(1-g*(75/105)**pw); l19=fpw(0.288,fk)*(1-g*(18.8/105)**pw)
            cv={k:m*((sc(p-Y,s)-b).mean()/3)-0.0023 for k,p in cands.items()}
            res.append((err,fk,g,pw,nz,s,m,l75,l19,cv))
good=[r for r in res if r[0]<0.0002 and 0.17<=r[7]<=0.23 and 0.18<=r[8]<=0.235]
print(len(res),'fits;',len(good),'good & locally consistent (d75 truth .17-.23, d19 .18-.235)')
for r in sorted(good,key=lambda x:x[0])[:25]:
    e,fk,g,pw,nz,s,m,l75,l19,cv=r
    print('err %.5f f=%s g %.2f pw %.1f nz %.2f sig %.3f m %.2f l75 %.3f l19 %.3f |'%(e,fk,g,pw,nz,s,m,l75,l19),' '.join('%s %+.4f'%(k,x) for k,x in cv.items()))
for k in cands:
    xs=np.array([r[9][k] for r in good]); print('%-7s vs a.12 (good set): mean %+.4f min %+.4f p25 %+.4f p75 %+.4f max %+.4f'%(k,xs.mean(),xs.min(),np.percentile(xs,25),np.percentile(xs,75),xs.max()))
