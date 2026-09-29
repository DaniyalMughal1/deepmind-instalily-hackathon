"""W checks for candW social folders: simulator parity (folder predict vs r9_srcx_sim on local runs), folder local
scores vs own base (x1e4 at 1.0x / 0.5x local sigma by subset), runtime per 4,000-step public_like episode, and
public_like exposure vs own base (40 episodes, 10 per category): mean delta a/b, frac rows |d|>1, bite at 0.5x sigma.
Usage: w_check.py"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

C = 'models/release/top5/candW/social_contagion/'
R9 = 'models/release/top5/R9b/social_contagion'
PAIRS = [('w1_k1c025', R9), ('w2_womg_onA', C + 'w1_k1c025'), ('w2_womg_alone', R9), ('w2_womg_onA', R9)]
META = json.load(open('static/kit_meta.json'))['social_contagion']
KEYS = ('train', 'late', 'e101', 'p1', 'noinc', 'all')
KINDS = ('sustained', 'order', 'recovery', 'composition')


def th(f):
    return json.loads(Path(f, 'model.json').read_text())['structure'][-1]['theta']


def fpred(f, acts, y0):
    rows = le.load(f).predict({'adopters_a': float(y0[0]), 'adopters_b': float(y0[1])}, list(acts), {})
    return np.array([[r[o] for o in S.OBS] for r in rows])


rng = np.random.default_rng(2029)
EPS = []
for kind in KINDS:
    for _ in range(10):
        acts = ps.public_like(META, 4000, rng, kind)
        EPS.append((kind, acts, S.y0_clip(rng.normal(S.M['y0_mu'], S.M['y0_sd']))))
for f in (R9, C + 'w1_k1c025', C + 'w2_womg_onA', C + 'w2_womg_alone'):
    t = th(f)
    worst = 0.0
    for r, U, Y, y0 in S.DATA:
        P = fpred(f, r['actions'], [r['initial'][o] for o in S.OBS])
        worst = max(worst, float(np.max(np.abs(P - S.pred(t, U, y0)))))
    tmax = 0.0
    for _, acts, y0 in EPS[::5]:
        t0 = time.perf_counter()
        fpred(f, acts, y0)
        tmax = max(tmax, time.perf_counter() - t0)
    print(f'{f}: sim parity max|d| {worst:.2e}  runtime max {tmax:.3f}s/4000 steps', flush=True)
for name, base in PAIRS:
    tv, tb = th(C + name), th(base)
    s = {k: (S.scores(tv, k), S.scores(tb, k)) for k in (1.0, 0.5)}
    loc = ' | '.join(' '.join(f'{key}:{1e4 * (s[k][0][key] - s[k][1][key]):+5.0f}' for key in KEYS) for k in (1.0, 0.5))
    print(f'{name} vs {base.split("/")[-1]} local {loc}', flush=True)
    for kind in KINDS + ('all',):
        dl, fr, bt = [], [], []
        for kk, acts, y0 in EPS:
            if kind != 'all' and kk != kind:
                continue
            U = S.controls(acts)
            d = S.pred(tv, U, y0) - S.pred(tb, U, y0)
            dl.append(d.mean(0))
            fr.append((np.abs(d) > 1).any(1).mean())
            bt.append(np.minimum(np.abs(d) / (0.5 * S.SIG[None, :]), 1).mean())
        dl = np.array(dl)
        print(f'   public_like {kind:12s} d {dl[:, 0].mean():+.2f}/{dl[:, 1].mean():+.2f} frac|d|>1 {np.mean(fr):.2f} '
              f'bite {np.mean(bt):.4f}', flush=True)
