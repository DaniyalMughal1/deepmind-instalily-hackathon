"""W (Wednesday) social_contagion: joint public calibration of the k1c axis on THREE public points.
Public: R5 (k1c = k1 = 0.40423) 0.6772, R8 (k1c 0.33825) 0.6874, R9b (k1c 0.30) 0.6917.
Synthetic truth H(x) = R8 theta with k1c = x (optionally k1 = k1w_true) + residual noise c*sigma_pub*eta (48 nodes,
Gaussian or Laplace); c solved so that R9b (k1c 0.30) scores 0.6917 against H(x).  For every sigma factor and truth x
prints the implied gains R5->R8 and R8->R9b (observed +0.0102 / +0.0043); the (sig, x) pairs matching both are the
joint fit, and every candidate's delta vs R9b at those pairs is printed.
Usage: w_pubcal3.py [--family public_like|runner] [--sigs 0.35,0.45,0.55,0.7] [--noise gauss] [--hetero none]
                    [--seed 1000] [--per 10] [--k1w_true 0.40423]"""
import argparse
import json
import sys

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import pubsched as ps  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

META = json.load(open('static/kit_meta.json'))['social_contagion']
T0 = S.TH0
K1 = T0['k1']
PUB = {'R5': 0.6772, 'R8': 0.6874, 'R9': 0.6917}
KINDS = ('sustained', 'order', 'recovery', 'composition')
MODELS = {'R5': dict(T0, k1c=K1), 'R8': dict(T0), 'R9': dict(T0, k1c=0.30)}
XGRID = [0.30, 0.28, 0.26, 0.24, 0.22, 0.20, 0.18, 0.16, 0.14, 0.12, 0.10, 0.07]
CANDS = {f'k1c={v:.2f}': dict(T0, k1c=v) for v in (0.28, 0.26, 0.25, 0.24, 0.23, 0.22, 0.20, 0.18)}
CANDS.update({'k1c=0.24,k1w=0.42': dict(T0, k1c=0.24, k1=0.42), 'k1c=0.24,k1w=0.43': dict(T0, k1c=0.24, k1=0.43),
              'k1c=0.30,k1w=0.42': dict(T0, k1c=0.30, k1=0.42), 'k1c=0.24,k1w=0.39': dict(T0, k1c=0.24, k1=0.39)})


def episodes(family, seed, per_kind=10, n=4000):
    rng = np.random.default_rng(seed)
    out = []
    for kind in KINDS:
        for _ in range(per_kind):
            acts = ps.public_like(META, n, rng, kind) if family == 'public_like' else ps.FAMILIES[family](META, n, rng)
            y0 = S.y0_clip(rng.normal(S.M['y0_mu'], S.M['y0_sd']))
            out.append((kind, S.controls(acts), y0))
    return out


class Cal:
    def __init__(self, eps, noise, hetero):
        self.eps, self.hetero = eps, hetero
        q = (np.arange(48) + 0.5) / 48
        self.eta = norm.ppf(q) if noise == 'gauss' else np.where(q < 0.5, np.log(2 * q), -np.log(2 - 2 * q))
        self.cache = {}

    def paths(self, th):
        key = json.dumps({k: round(v, 10) for k, v in sorted(th.items()) if isinstance(v, float)})
        if key not in self.cache:
            self.cache[key] = [S.pred(th, U, y0) for _, U, y0 in self.eps]
        return self.cache[key]

    def score(self, th_pred, th_true, c, sig):
        P, Y = self.paths(th_pred), self.paths(th_true)
        ybar = np.mean(np.vstack(Y), 0)
        per = []
        for p, y in zip(P, Y):
            z = (p - y) / sig[None, :]
            s = c * (y / ybar[None, :] if self.hetero == 'level' else np.ones_like(y))
            per.append(float(np.mean(1.0 / (1.0 + np.abs(z[..., None] + s[..., None] * self.eta)))))
        per = np.array(per)
        cats = {k: float(np.mean([v for (kk, _, _), v in zip(self.eps, per) if kk == k])) for k in KINDS}
        return float(np.mean(per)), cats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--family', default='public_like')
    ap.add_argument('--sigs', default='0.35,0.45,0.55,0.7')
    ap.add_argument('--noise', default='gauss')
    ap.add_argument('--hetero', default='none')
    ap.add_argument('--seed', type=int, default=1000)
    ap.add_argument('--per', type=int, default=10)
    ap.add_argument('--k1w_true', type=float, default=K1)
    a = ap.parse_args()
    cal = Cal(episodes(a.family, a.seed, a.per), a.noise, a.hetero)
    tag = f'[{a.family} {a.noise} {a.hetero} seed{a.seed} k1w_true{a.k1w_true:.3f}]'
    res = []
    for sf in [float(v) for v in a.sigs.split(',')]:
        sig = sf * S.SIG
        rows = []
        for x in XGRID:
            H = dict(T0, k1c=x, k1=a.k1w_true)
            f = lambda c: cal.score(MODELS['R9'], H, c, sig)[0] - PUB['R9']
            if f(0.01) < 0:
                print(f'{tag} sig{sf} x={x:.3f}: R9 level < 0.6917 even without noise', flush=True)
                continue
            c = brentq(f, 0.01, 30.0, xtol=2e-3)
            sc = {k: cal.score(th, H, c, sig)[0] for k, th in MODELS.items()}
            g1, g2 = sc['R8'] - sc['R5'], sc['R9'] - sc['R8']
            rows.append((x, c, g1, g2))
            print(f'{tag} sig{sf} x={x:.3f} c={c:.3f} R5->R8 {g1:+.4f} (obs +0.0102) R8->R9 {g2:+.4f} (obs +0.0043)',
                  flush=True)
        # root on g1 (the larger, better-determined step), then report g2 at that root and candidate deltas
        for (x1, c1, a1, b1), (x2, c2, a2, b2) in zip(rows, rows[1:]):
            for which, (u1, u2), obs in (('g1', (a1, a2), 0.0102), ('g2', (b1, b2), 0.0043)):
                if (u1 - obs) * (u2 - obs) <= 0 and u1 != u2:
                    w = (obs - u1) / (u2 - u1)
                    x, c = x1 + w * (x2 - x1), c1 + w * (c2 - c1)
                    H = dict(T0, k1c=x, k1=a.k1w_true)
                    base = cal.score(MODELS['R9'], H, c, sig)[0]
                    other = (b1 + w * (b2 - b1)) if which == 'g1' else (a1 + w * (a2 - a1))
                    row = {k: round(1e4 * (cal.score(th, H, c, sig)[0] - base), 1) for k, th in CANDS.items()}
                    print(f'{tag} sig{sf} ROOT[{which}] x*={x:.4f} c={c:.3f} other-gain {other:+.4f} '
                          f'cand dx1e4 vs R9 {row}', flush=True)
                    res.append({'sig': sf, 'root': which, 'x': x, 'c': c, 'other': other, 'cands': row})
    print('JSON', json.dumps({'tag': tag, 'res': res}))


if __name__ == '__main__':
    main()
