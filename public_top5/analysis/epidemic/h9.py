import sys; sys.path.insert(0,'public_top5/analysis/epidemic')
from hsim import *
def hpath_ramp(C, h0, c0, a, invT, d, cap, de, K, q=0.0, ab=0.0):
    n=len(C); rho=1-invT; H=h0; W=0.0; out=np.empty(n); pre=q*c0
    def Cj(j): return C[j] if j>=0 else (c0 if j==-1 else pre)
    for t in range(n):
        dt=de+(d-de)*min(1.0,t/K) if K>0 else d
        k0=int(math.floor(dt)); f=dt-k0
        cj=(1-f)*Cj(t-1-k0)+f*Cj(t-2-k0)
        hn=rho*H+a*cj+W
        if hn>cap:
            W=(hn-cap)*(1-ab); hn=cap
        else: W=0.0
        H=hn; out[t]=hn
    return np.clip(out,0,cap)
import math
PW=np.array([30,70,200,850,2850])/4000
def show(label,fn):
    a,per,w=evaluate(fn,4.0)
    print(f"{label:24s} all4 {a:.4f} per {per} w {list(w.values())}")
if __name__=='__main__':
  for ab in [0.0,0.05]:
    show(f'base ab{ab}',lambda C,h0,c0,r,ab=ab: hpath_ramp(C,h0,c0,ST['a'],ST['invT'],8,ST['cap'],8,0,ab=ab))
    for de in [3,4,5,6]:
        for K in [15,30,60,100]:
            show(f'ramp de{de} K{K} ab{ab}',lambda C,h0,c0,r,de=de,K=K,ab=ab: hpath_ramp(C,h0,c0,ST['a'],ST['invT'],8,ST['cap'],de,K,ab=ab))
