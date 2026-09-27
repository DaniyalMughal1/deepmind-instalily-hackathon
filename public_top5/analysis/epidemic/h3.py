import sys; sys.path.insert(0,'public_top5/analysis/epidemic')
from hsim import *
PW=np.array([30,70,200,850,2850])/4000
def pw(w): return float(sum(PW[i]*v for i,v in enumerate(w.values())))
def show(label,fn):
    a,per,w=evaluate(fn,4.0); b,per6,w6=evaluate(fn,6.0)
    print(f"{label:22s} all4 {a:.4f} all6 {b:.4f} pubw4 {pw(w):.4f} per4 {per} w {list(w.values())[:3]}")
for ab in [0,0.02,0.03,0.04,0.05,0.06,0.07,0.08,0.1,0.12,0.15]:
    show(f'ab {ab}',lambda C,h0,c0,r,ab=ab: basefn(C,h0,c0,r,ab=ab))
for wc in [0,20,50,100,200,400]:
    show(f'wcap {wc}',lambda C,h0,c0,r,wc=wc: basefn(C,h0,c0,r,wcap=wc))
