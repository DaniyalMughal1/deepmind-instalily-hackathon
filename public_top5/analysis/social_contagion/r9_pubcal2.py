"""R9 public-response calibration v2 (social_contagion): synthetic truth with configurable residual-noise model.

Truth H(x): R8 parameters with one campaign-axis parameter at x (hyp k1c: k1c = x; hyp kEc: k1c = k1, kEc = x;
hyp k1c_kEc: k1c = x, kEc = kE + (0.33825 - x)/2 ...).  Residual public error eps_t = c * s_t * sigma_pub * eta,
eta Gaussian or Laplace (48 stratified nodes, exact expectation over the marginal), s_t = 1 (homoscedastic) or
Y_t / mean(Y) per observable (level-proportional, --hetero level).  c: R8 public level 0.6874.  x: the R5 -> R8
public step +0.0102.  Prints the gain curve, the roots, and every candidate's delta vs R8 at each root, split by
public category.
Usage: r9_pubcal2.py [--family public_like|runner] [--sig 0.22] [--noise gauss] [--hetero none|level]
                     [--hyp k1c,kEc] [--seed 1000] [--per 10]"""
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
K1, KE, K1C8 = T0['k1'], T0['kE'], T0['k1c']
PUB_R5, PUB_R8 = 0.6772, 0.6874
KINDS = ('sustained', 'order', 'recovery', 'composition')

HYP = {
    'k1c': (lambda x: dict(T0, k1c=x), [0.40, 0.39, 0.38, 0.37, 0.36, 0.35, 0.34, 0.33825, 0.32, 0.30, 0.28, 0.26,
                                        0.23, 0.20, 0.16, 0.12, 0.08]),
    'kEc': (lambda x: dict(T0, k1c=K1, kEc=x), [0.36, 0.37, 0.38, 0.39, 0.40, 0.41, 0.42, 0.44, 0.46, 0.50, 0.55,
                                                0.60, 0.70]),
    # truth whose steady-state campaign slope is lower but whose onset response is R5's (k1c = k1, kEc raised)
    # vs one where both move: k1c = x and kEc = kE + (K1C8 - x)
    'both': (lambda x: dict(T0, k1c=x, kEc=KE + (K1C8 - x)), [0.40, 0.38, 0.36, 0.35, 0.34, 0.33825, 0.32, 0.30,
                                                              0.28, 0.25, 0.20, 0.15]),
}

CANDS = {
    'k1c=0.36': dict(T0, k1c=0.36), 'k1c=0.35': dict(T0, k1c=0.35), 'k1c=0.32': dict(T0, k1c=0.32),
    'k1c=0.30': dict(T0, k1c=0.30), 'k1c=0.28': dict(T0, k1c=0.28), 'k1c=0.27': dict(T0, k1c=0.27),
    'k1c=0.25': dict(T0, k1c=0.25), 'k1c=0.22': dict(T0, k1c=0.22), 'k1c=0.19': dict(T0, k1c=0.19),
    'kEc=0.36': dict(T0, kEc=0.36), 'kEc=0.38': dict(T0, kEc=0.38),
    'k1c=0.29': dict(T0, k1c=0.29), 'kEc=0.37': dict(T0, kEc=0.37),
    'k1c=0.30,k1w=0.41': dict(T0, k1c=0.30, k1=0.41), 'k1c=0.29,k1w=0.41': dict(T0, k1c=0.29, k1=0.41),
    'k1c=0.31,k1w=0.419': dict(T0, k1c=0.3105, k1=0.4188),
    'k1c=0.32+breach': dict(T0, k1c=0.32, kc=0.005, tauC=8.92), 'breach': dict(T0, kc=0.005, tauC=8.92),
}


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
    def __init__(self, eps, sig, noise, hetero):
        self.eps, self.sig, self.hetero = eps, sig, hetero
        q = (np.arange(48) + 0.5) / 48
        self.eta = norm.ppf(q) if noise == 'gauss' else np.where(q < 0.5, np.log(2 * q), -np.log(2 - 2 * q))
        self.cache = {}

    def paths(self, th):
        key = json.dumps({k: round(v, 10) for k, v in sorted(th.items()) if isinstance(v, float)})
        if key not in self.cache:
            self.cache[key] = [S.pred(th, U, y0) for _, U, y0 in self.eps]
        return self.cache[key]

    def score(self, th_pred, th_true, c):
        P, Y = self.paths(th_pred), self.paths(th_true)
        ybar = np.mean(np.vstack(Y), 0)
        per = []
        for p, y in zip(P, Y):
            z = (p - y) / self.sig[None, :]
            s = c * (y / ybar[None, :] if self.hetero == 'level' else np.ones_like(y))
            per.append(float(np.mean(1.0 / (1.0 + np.abs(z[..., None] + s[..., None] * self.eta)))))
        per = np.array(per)
        cats = {k: float(np.mean([v for (kk, _, _), v in zip(self.eps, per) if kk == k])) for k in KINDS}
        return float(np.mean(per)), cats


def solve_c(cal, th_true):
    f = lambda c: cal.score(dict(T0), th_true, c)[0] - PUB_R8
    if f(0.01) < 0:
        return None
    return brentq(f, 0.01, 30.0, xtol=2e-3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--family', default='public_like')
    ap.add_argument('--sig', type=float, default=0.22)
    ap.add_argument('--noise', default='gauss')
    ap.add_argument('--hetero', default='none')
    ap.add_argument('--hyp', default='k1c,kEc')
    ap.add_argument('--seed', type=int, default=1000)
    ap.add_argument('--per', type=int, default=10)
    a = ap.parse_args()
    cal = Cal(episodes(a.family, a.seed, a.per), a.sig * S.SIG, a.noise, a.hetero)
    th5 = dict(T0, k1c=K1)
    obs = PUB_R8 - PUB_R5
    tag = f'[{a.family} sig{a.sig} {a.noise} {a.hetero} seed{a.seed}]'
    for hyp in a.hyp.split(','):
        build, grid = HYP[hyp]
        rows = []
        for x in grid:
            c = solve_c(cal, build(x))
            if c is None:
                print(f'{tag} {hyp} x={x:.4f} level < 0.6874 even without residual noise', flush=True)
                break
            g8, cat8 = cal.score(dict(T0), build(x), c)
            g5, cat5 = cal.score(th5, build(x), c)
            rows.append((x, c, g8 - g5))
            print(f'{tag} {hyp} x={x:.4f} c={c:.3f} gain R5->R8 {g8 - g5:+.4f} by cat '
                  + ' '.join(f'{k[:4]}:{cat8[k] - cat5[k]:+.4f}' for k in KINDS), flush=True)
        roots = []
        for (x1, c1, g1), (x2, c2, g2) in zip(rows, rows[1:]):
            if (g1 - obs) * (g2 - obs) <= 0 and g1 != g2:
                w = (obs - g1) / (g2 - g1)
                roots.append((x1 + w * (x2 - x1), c1 + w * (c2 - c1)))
        if not roots:
            print(f'{tag} {hyp} NO ROOT (gain range {min(r[2] for r in rows):+.4f}..{max(r[2] for r in rows):+.4f})')
        for x, c in roots:
            base, _ = cal.score(dict(T0), build(x), c)
            row = {k: round(1e4 * (cal.score(th, build(x), c)[0] - base)) for k, th in CANDS.items()}
            print(f'{tag} {hyp} ROOT x*={x:.4f} c={c:.3f} cand dx1e4 {row}', flush=True)


if __name__ == '__main__':
    main()
