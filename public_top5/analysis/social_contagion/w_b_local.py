"""W social_contagion: W2 follow-up axis grid (tauR, sb, k1w, Na, g) on A (k1c A_K1C) and alone (on R9b k1c 0.30).
Local deltas (x1e4) vs the own base by subset at 1.0x / 0.5x local sigma, plus public_like exposure vs the own base
(mean delta a/b, bite at 0.5x sigma), 5 episodes per category.
Usage: w_b_local.py [A_K1C]"""
import json
import sys

import numpy as np

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import pubsched as ps  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

META = json.load(open('static/kit_meta.json'))['social_contagion']
KEYS = ('train', 'late', 'e101', 'p1', 'noinc', 'all')
a = float(sys.argv[1]) if len(sys.argv) > 1 else 0.25
T9 = dict(S.TH0, k1c=0.30)
A = dict(S.TH0, k1c=a)
rng = np.random.default_rng(31)
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition'):
    for _ in range(5):
        EPS.append((kind, S.controls(ps.public_like(META, 4000, rng, kind)), S.y0_clip(rng.normal(S.M['y0_mu'], S.M['y0_sd']))))


def expo(th, base):
    d = [S.pred(th, U, y0) - S.pred(base, U, y0) for _, U, y0 in EPS]
    m = np.mean([x.mean(0) for x in d], 0)
    bite = np.mean([np.minimum(np.abs(x) / (0.5 * S.SIG[None, :]), 1).mean() for x in d])
    return f'pub d {m[0]:+.2f}/{m[1]:+.2f} bite {bite:.4f}'


def row(th, base, bsc):
    out = []
    for k in (1.0, 0.5):
        sp = S.scores(th, k)
        out.append(' '.join(f'{key}:{1e4 * (sp[key] - bsc[k][key]):+5.0f}' for key in KEYS))
    return ' | '.join(out) + ' || ' + expo(th, base)


GRID = [('tauR', f) for f in (0.8, 0.85, 0.9, 0.95)] + [('sb', f) for f in (1.05, 1.1, 1.2)] + \
       [('k1', f) for f in (1.0146, 1.039)] + [('g', f) for f in (0.8, 0.9)] + [('tb', f) for f in (1.1, 1.2)]
for label, base in (('onA', A), ('alone', T9)):
    bsc = {k: S.scores(base, k) for k in (1.0, 0.5)}
    if label == 'onA':
        print(f'A k1c={a} vs R9b', row(A, T9, {k: S.scores(T9, k) for k in (1.0, 0.5)}), flush=True)
    for name, f in GRID:
        th = dict(base)
        th[name] = base[name] * f
        print(f'{label:5s} {name:5s} x{f:<6} ({th[name]:.4f})', row(th, base, bsc), flush=True)
