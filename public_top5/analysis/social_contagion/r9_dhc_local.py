"""R9 local check: campaign-sourced promise-breach churn dHc (vs dH = 0.0408) on R8 (deltas vs R8 x1e4).
Usage: r9_dhc_local.py"""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_local as L  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

T = S.TH0
L.rep('parity dHc=dH+1e-12', dict(T, dHc=T['dH'] * (1 + 1e-12)))
for m in (0.5, 0.75, 1.25, 1.5, 2.0):
    L.rep(f'dHc = {m} x dH', dict(T, dHc=T['dH'] * m))
for keys in (['train'], ['all']):
    th = L.fit(['dHc'], keys, [T['dH']], [1e-5], [1.0])
    L.rep(f"fit dHc on {keys[0]} dHc={th['dHc']:.4f}", th)
    th = L.fit(['dHc', 'k1c'], keys, [T['dH'], 0.32], [1e-5, 1e-4], [1.0, 2.0])
    L.rep(f"fit dHc+k1c on {keys[0]} dHc={th['dHc']:.4f} k1c={th['k1c']:.4f}", th)
