import sys, itertools
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
from r9_proxy import lead_asym
KS=[0.0,0.15,0.2,0.25,0.3,0.35,0.4,0.5]
def curve(fn_of_k, sig):
    return {k: compare(lambda r,k=k: fn_of_k(r,k), sig=sig, verbose=False) for k in KS}
pub={0.0:-0.0132,0.15:0.0,0.5:-0.0033}
for sig in (6.5,3.0):
    C=curve(lambda r,k: lead(B0[r['run_id']]['price'],150,k) if r['T']>100 else B0[r['run_id']]['price'], sig)
    segs=['P1','L101-800','L801-1150','W1']
    print('sigma',sig)
    for a,b in itertools.combinations(segs,2):
        A=np.array([[C[k][a]-C[0.15][a], C[k][b]-C[0.15][b]] for k in (0.0,0.5)]); y=np.array([pub[0.0],pub[0.5]])
        try: w=np.linalg.solve(A,y)
        except Exception: continue
        if (w<0).any(): print(f'  {a}+{b}: negative weights {w.round(3)}'); continue
        pred={k: w[0]*(C[k][a]-C[0.15][a])+w[1]*(C[k][b]-C[0.15][b]) for k in KS}
        kb=max(pred,key=pred.get)
        print(f'  {a}+{b}: w {w.round(3)} | '+' '.join(f'k{k}:{pred[k]/3:+.4f}' for k in KS)+f' | best k{kb}')
