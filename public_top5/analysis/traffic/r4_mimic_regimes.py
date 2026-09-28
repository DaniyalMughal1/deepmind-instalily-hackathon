"""Regime fractions of speed-steps on test-like 4,000-step schedules (category_mimic x4 + _runner.schedule), R3 base."""
import json
import sys
from collections import Counter
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'src')
sys.path.insert(0, 'build')
from r4lab import ctx, regime, MOD  # noqa: E402
from schedules import category_mimic  # noqa: E402
from _runner import schedule  # noqa: E402

meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']


def episodes(n_per=6, seed=7):
    rng = np.random.default_rng(seed)
    out = []
    for kind in ('sustained', 'order', 'recovery', 'composition'):
        for _ in range(n_per):
            init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
            out.append((kind, init, category_mimic(meta, kind, 4000, rng)))
    for _ in range(n_per):
        init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
        out.append(('runner', init, schedule(meta, 4000, rng)))
    return out


if __name__ == '__main__':
    EPS = episodes()
    by = {}
    for kind, init, sched in EPS:
        c = ctx(sched)
        cnt = by.setdefault(kind, Counter())
        for k in ('a', 'b'):
            cnt.update(regime(c, k))
    for kind, cnt in by.items():
        tot = sum(cnt.values())
        print(f"{kind:12s} " + ' '.join(f"{g}:{v/tot:.3f}" for g, v in sorted(cnt.items())))
