"""R9 public-response calibration (social_contagion): synthetic truth on public-like 4,000-step schedules.

Truth hypothesis H(x) = R8 parameters with one campaign-axis parameter moved to x (k1c, or kEc with k1c = k1, ...);
every other public model error is a zero-mean per-step residual eps ~ c*sigma_pub*(Gaussian | Laplace), sigma_pub =
0.22 x local sigma.  (The expected per-step score depends only on the marginal of eps, so i.i.d. draws are exact for
the central estimate.)  c is set so the R8 public level is 0.6874.  x is solved so the R5 -> R8 step (k1c 0.404 ->
0.33825) gains the observed +0.0102; the calibrated truth then prices each candidate relative to R8.
Episodes: pubsched.public_like, 10 per category per seed, y0 ~ N(model y0_mu, y0_sd) clipped to the envelope.
Usage: r9_pubcal.py [n_seeds]"""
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
SPUB = 0.22 * S.SIG
T0 = S.TH0
K1 = T0['k1']
PUB_R5, PUB_R8 = 0.6772, 0.6874


def episodes(seed, per_kind=10, n=4000):
    rng = np.random.default_rng(seed)
    out = []
    for kind in ('sustained', 'order', 'recovery', 'composition'):
        for _ in range(per_kind):
            U = S.controls(ps.public_like(META, n, rng, kind))
            y0 = S.y0_clip(rng.normal(S.M['y0_mu'], S.M['y0_sd']))
            out.append((kind, U, y0))
    return out


_TAB = {}


def table(c, shape):
    key = (round(c, 6), shape)
    if key not in _TAB:
        _TAB[key] = _table(c, shape)
    return _TAB[key]


def _table(c, shape):
    """g(z) = E 1/(1 + |z + c*eta|), z in sigma units, eta unit Gaussian or unit-scale Laplace (stratified nodes)."""
    q = (np.arange(600) + 0.5) / 600
    eta = norm.ppf(q) if shape == 'gauss' else np.where(q < 0.5, np.log(2 * q), -np.log(2 - 2 * q))
    z = np.linspace(-60, 60, 24001)
    g = np.array([np.mean(1.0 / (1.0 + np.abs(zz + c * eta))) for zz in z])
    return z, g


class Cal:
    def __init__(self, eps):
        self.eps = eps
        self.cache = {}

    def paths(self, th):
        key = json.dumps({k: round(v, 10) for k, v in sorted(th.items()) if isinstance(v, float)})
        if key not in self.cache:
            self.cache[key] = [S.pred(th, U, y0) for _, U, y0 in self.eps]
        return self.cache[key]

    def score(self, th_pred, th_true, tab):
        z, g = tab
        P, Y = self.paths(th_pred), self.paths(th_true)
        per = [np.mean(np.interp((p - y) / SPUB[None, :], z, g)) for p, y in zip(P, Y)]
        return float(np.mean(per)), per


def solve_c(cal, th_true, shape, target=PUB_R8):
    f = lambda c: cal.score(dict(T0), th_true, table(c, shape))[0] - target
    lo, hi = 0.02, 20.0
    if f(lo) < 0:
        return None
    return brentq(f, lo, hi, xtol=2e-3)


HYP = {
    # name: (builder(x) -> truth theta, scan grid for x)
    'k1c': (lambda x: dict(T0, k1c=x), np.round(np.concatenate([np.arange(0.40, 0.335, -0.01), [0.33825],
                                                                 np.arange(0.32, -0.001, -0.03)]), 5)),
    'kEc': (lambda x: dict(T0, k1c=K1, kEc=x), np.round(np.concatenate([np.arange(0.36, 0.44, 0.01),
                                                                         np.arange(0.46, 0.9, 0.06)]), 4)),
}


def calibrate(cal, hyp, shape, verbose=True):
    """Scan x: c(x) from the R8 level, gain(x) = R8 - R5 under that truth; interpolate x at the observed gain."""
    build, grid = HYP[hyp]
    th5 = dict(T0, k1c=K1)
    rows = []
    for x in grid:
        c = solve_c(cal, build(x), shape)
        if c is None:
            break
        tab = table(c, shape)
        g = cal.score(dict(T0), build(x), tab)[0] - cal.score(th5, build(x), tab)[0]
        rows.append((float(x), c, g))
        if verbose:
            print(f'   {hyp} {shape} x={x:.3f} c={c:.3f} gain R5->R8 {g:+.4f}', flush=True)
    obs = PUB_R8 - PUB_R5
    roots = []
    for (x1, c1, g1), (x2, c2, g2) in zip(rows, rows[1:]):
        if (g1 - obs) * (g2 - obs) <= 0 and g1 != g2:
            w = (obs - g1) / (g2 - g1)
            roots.append((x1 + w * (x2 - x1), c1 + w * (c2 - c1)))
    return roots, rows


CANDS = {
    'R8': dict(T0),
    'k1c=0.32': dict(T0, k1c=0.32), 'k1c=0.30': dict(T0, k1c=0.30), 'k1c=0.29': dict(T0, k1c=0.29),
    'k1c=0.28': dict(T0, k1c=0.28), 'k1c=0.27': dict(T0, k1c=0.27), 'k1c=0.25': dict(T0, k1c=0.25),
    'kEc=0.36': dict(T0, kEc=0.36), 'kEc=0.38': dict(T0, kEc=0.38), 'kEc=0.40': dict(T0, kEc=0.40),
}


if __name__ == '__main__':
    nseed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    for seed in range(nseed):
        cal = Cal(episodes(1000 + seed))
        for hyp in HYP:
            for shape in ('gauss', 'laplace'):
                roots, rows = calibrate(cal, hyp, shape)
                if not roots:
                    print(f'seed {seed} {hyp:4s} {shape:7s} no root', flush=True)
                for x, c in roots:
                    tab = table(c, shape)
                    base, _ = cal.score(dict(T0), HYP[hyp][0](x), tab)
                    row = {k: round(1e4 * (cal.score(th, HYP[hyp][0](x), tab)[0] - base)) for k, th in CANDS.items()}
                    print(f'seed {seed} {hyp:4s} {shape:7s} x*={x:.4f} c={c:.3f} R8={base:.4f} cand dx1e4 {row}', flush=True)
