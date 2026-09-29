"""R9: local deltas vs R8 (x1e4) at 0.5 x local sigma for the kEc and widened-split (k1c + relationship k1) options.
Usage: r9_k05_local2.py"""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_sim as S  # noqa: E402

T = S.TH0
for K in (0.5, 0.22):
    B = S.scores(T, K)
    for tag, th in [('k1c=0.30', dict(T, k1c=0.30)), ('k1c=0.29', dict(T, k1c=0.29)), ('kEc=0.37', dict(T, kEc=0.37)),
                    ('kEc=0.38', dict(T, kEc=0.38)), ('k1c=0.30 k1w=0.41', dict(T, k1c=0.30, k1=0.41)),
                    ('k1c=0.29 k1w=0.41', dict(T, k1c=0.29, k1=0.41)), ('k1c=0.3105 k1w=0.4188', dict(T, k1c=0.3105, k1=0.4188)),
                    ('k1c=0.30 k1w=0.415', dict(T, k1c=0.30, k1=0.415))]:
        s = S.scores(th, K)
        print(f'k={K} {tag:24s}', {k: round(1e4 * (s[k] - B[k])) for k in s}, flush=True)
