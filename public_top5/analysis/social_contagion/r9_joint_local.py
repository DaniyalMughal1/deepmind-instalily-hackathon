"""R9 local check of joint source-split candidates on R8 (deltas vs R8 x1e4, local sigma / 0.22 x local), plus
fits of (k1c, k1w=k1 of the relationship pipeline) and (k1c, kEc, k1w) on train and on all rows.
Usage: r9_joint_local.py"""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_local as L  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

T = S.TH0
for keys in (['train'], ['all']):
    th = L.fit(['k1c', 'k1'], keys, [0.32, 0.41], [1e-4, 1e-4], [2.0, 2.0])
    L.rep(f"fit k1c+k1w on {keys[0]} k1c={th['k1c']:.4f} k1w={th['k1']:.4f}", th)
    th = L.fit(['k1c', 'k1', 'kEc'], keys, [0.32, 0.41, 0.35], [1e-4, 1e-4, 1e-4], [2.0, 2.0, 3.0])
    L.rep(f"fit k1c+k1w+kEc on {keys[0]} k1c={th['k1c']:.4f} k1w={th['k1']:.4f} kEc={th['kEc']:.4f}", th)
for k1c, k1w in ((0.31, 0.419), (0.30, 0.42), (0.30, 0.41), (0.32, 0.415), (0.30, 0.404), (0.338, 0.419)):
    L.rep(f'grid k1c={k1c} k1w={k1w}', dict(T, k1c=k1c, k1=k1w))
for k1c, kEc in ((0.32, 0.35), (0.30, 0.35), (0.338, 0.35), (0.338, 0.36)):
    L.rep(f'grid k1c={k1c} kEc={kEc}', dict(T, k1c=k1c, kEc=kEc))
