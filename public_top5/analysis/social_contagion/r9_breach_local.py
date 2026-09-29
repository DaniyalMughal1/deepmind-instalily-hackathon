"""R9 local check of promise-breach credibility (kc, tauC) on R8, alone and with k1c steps (deltas vs R8 x1e4).
Usage: r9_breach_local.py"""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_local as L  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

T = S.TH0
for kc, tauC in ((0.005, 8.92), (0.0097, 8.92), (0.015, 8.92), (0.005, 20.0), (0.01, 20.0), (0.02, 20.0)):
    L.rep(f'breach kc={kc} tauC={tauC}', dict(T, kc=kc, tauC=tauC))
for keys in (['train'], ['all']):
    th = L.fit(['kc', 'tauC'], keys, [0.005, 10.0], [1e-5, 1.0], [0.5, 400.0])
    L.rep(f"fit kc+tauC on {keys[0]} kc={th['kc']:.5f} tauC={th['tauC']:.2f}", th)
for k1c in (0.32, 0.30):
    L.rep(f'k1c={k1c} + breach kc=0.005 tauC=8.92', dict(T, k1c=k1c, kc=0.005, tauC=8.92))
