"""R9: local deltas vs R8 (x1e4) at sigma_pub = 0.5 x local (persistence/l2v1 anchor estimate, r9_sigcal.py) for the
k1c line and the other campaign-axis candidates.  Usage: r9_k05_local.py"""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_sim as S  # noqa: E402

T = S.TH0
K = 0.5
B = S.scores(T, K)
print('R8 at k=0.5', {k: round(v, 4) for k, v in B.items()})
C = [('k1c=0.404 (R5)', dict(T, k1c=T['k1'])), ('k1c=0.32', dict(T, k1c=0.32)), ('k1c=0.30', dict(T, k1c=0.30)),
     ('k1c=0.28', dict(T, k1c=0.28)), ('k1c=0.26', dict(T, k1c=0.26)), ('k1c=0.24', dict(T, k1c=0.24)),
     ('k1c=0.30 k1w=0.41', dict(T, k1c=0.30, k1=0.41)), ('kEc=0.36', dict(T, kEc=0.36)),
     ('breach kc=.005 tauC=8.92', dict(T, kc=0.005, tauC=8.92)),
     ('k1c=0.32+breach', dict(T, k1c=0.32, kc=0.005, tauC=8.92)), ('k1c=0.30+breach', dict(T, k1c=0.30, kc=0.005, tauC=8.92))]
for tag, th in C:
    s = S.scores(th, K)
    print(f'{tag:26s}', {k: round(1e4 * (s[k] - B[k])) for k in s}, flush=True)
