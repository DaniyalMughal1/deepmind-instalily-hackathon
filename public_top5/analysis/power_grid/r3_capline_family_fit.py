import numpy as np
Z=np.load('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/tl40.npz')
P,A,T=Z['P'],Z['A'],Z['T']
d=A[:,1]; ic=A[:,3]
def cap(a,k=0.36): return np.minimum(P,a+k*ic)
def sc(e,s): return 1/(1+np.abs(e)/s)
rng=np.random.default_rng(3)
Nz=rng.normal(0,1,len(P))
obs=np.array([0.0008,0.0015])
C={a:cap(a) for a in [0.16,0.12,0.11,0.10,0.09,0.08,0.06]}
res=[]
for s in [0.07,0.10,0.145]:
  for at in np.arange(0.02,0.17,0.01):
    for kt in [0.36,0.30,0.45]:
      for tau in [0.0,0.02,0.04]:
        y=np.minimum(P,at+kt*ic)+tau*Nz
        base=sc(P-y,s)
        G={a:(sc(p-y,s)-base).mean()/3 for a,p in C.items()}
        v=np.array([G[0.16],G[0.12]-G[0.16]])
        if v[0]<=0 or v[1]<=0: continue
        m=float((v@obs)/(v@v))
        if not (0.4<=m<=2.5): continue
        err=np.sqrt(((m*v-obs)**2).sum())
        res.append((err,s,at,kt,tau,m,{a:m*(G[a]-G[0.12]) for a in [0.11,0.10,0.09,0.08,0.06]}))
res.sort(key=lambda x:x[0])
print('best fits (err<0.00015):')
good=[r for r in res if r[0]<0.00015]
for e,s,at,kt,tau,m,g in good[:40]:
    print('err %.5f sig %.3f a_t %.2f k_t %.2f tau %.2f m %.2f | vs a.12: '%(e,s,at,kt,tau,m)+' '.join('%.2f:%+.4f'%(a,x) for a,x in g.items()))
print(len(good),'good fits')
for a in [0.11,0.10,0.09,0.08,0.06]:
    xs=np.array([r[6][a] for r in good]); print('a=%.2f vs a.12: mean %+.4f min %+.4f p25 %+.4f p75 %+.4f max %+.4f'%(a,xs.mean(),xs.min(),np.percentile(xs,25),np.percentile(xs,75),xs.max()))
