"""R4 lane: public-consistency test of candidate price 'truth' laws (read-only, no truth data involved).
Observed public PRICE-score deltas (system deltas x 3; volume/depth identical across these variants):
  st6 - st2 (desat layer) = +0.0312 ; st6+2 - st6 = +0.0126 ; st6+4 - st6 = -0.0054.
For a truth candidate T and a schedule family, the implied deltas are computed on 40 synthetic 4,000-step episodes
(initial price U(90,110)), sigma 6.5. A T that reproduces all three is consistent with the public price truth on the
aspects these variants probe (level near holds, off-corridor fade, overall bias). Families: 'mimic' (Shadow
category_mimic: sustained / order / recovery / composition) and 'runner' (build/_runner.schedule)."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
sys.path.insert(0, str(H.ROOT / 'build'))
from _runner import schedule  # noqa: E402

META = json.loads((H.ROOT / 'static' / 'kit_meta.json').read_text())['market']
OBS = {'st6+2': 1.0}
TOBS = {'desat': 0.0312, '+2': 0.0126, '+4': -0.0054}


def clipa(a):
    return {c: float(min(hi, max(lo, a[c]))) for c, (lo, hi) in META['bounds'].items()}


def toward_p(lam):
    lamd = lam if isinstance(lam, dict) else {c: lam for c in META['r']}
    return clipa({c: META['r'][c] + lamd[c] * (META['p'][c] - META['r'][c]) for c in META['r']})


def mimic(kind, n, rng):
    r = dict(META['r']); cs = list(META['bounds'])
    rl = lambda: {c: float(rng.uniform(*META['bounds'][c])) for c in cs}  # noqa: E731
    out = []
    if kind == 'sustained':
        while len(out) < n:
            level = [r, toward_p(float(rng.uniform(0, 1))), rl()][int(rng.integers(0, 3))]
            out += [dict(level)] * int(rng.integers(800, 2000))
    elif kind == 'order':
        blocks = [(rl(), int(np.exp(rng.uniform(np.log(100), np.log(600))))) for _ in range(3)]
        while len(out) < n:
            for i in rng.permutation(3):
                out += [dict(blocks[i][0])] * blocks[i][1]
            out += [dict(r)] * int(rng.integers(50, 300))
    elif kind == 'order1':      # single-control pulses in both orders (E102-like), r gaps
        while len(out) < n:
            L1, L2 = [int(np.exp(rng.uniform(np.log(10), np.log(300)))) for _ in range(2)]
            first = rng.random() < 0.5
            s1 = {'interest_rate': 0.1 * rng.uniform(0.7, 1), 'transaction_tax': 0.0}
            s2 = {'interest_rate': 0.0, 'transaction_tax': 0.05 * rng.uniform(0.7, 1)}
            seq = [(s1, L1), (s2, L2)] if first else [(s2, L2), (s1, L1)]
            for s, L in seq:
                out += [dict(s)] * L
            out += [dict(r)] * int(np.exp(rng.uniform(np.log(20), np.log(400))))
    elif kind == 'recovery':
        while len(out) < n:
            out += [dict(toward_p({c: float(rng.uniform(0.7, 1.0)) for c in cs}))] * int(np.exp(rng.uniform(np.log(10), np.log(150))))
            out += [dict(r)] * int(np.exp(rng.uniform(np.log(20), np.log(600))))
    elif kind == 'composition':
        cur = dict(r)
        while len(out) < n:
            change = rng.choice(cs, size=1 if rng.random() < 0.5 else len(cs), replace=False)
            lvl = rl()
            cur = {c: (lvl[c] if c in change else cur[c]) for c in cs}
            out += [dict(cur)] * int(np.exp(rng.uniform(np.log(50), np.log(400))))
    return [clipa(a) for a in out[:n]]


def episodes(family, seed=20260928, n_per=10):
    rng = np.random.default_rng(seed)
    eps = []
    kinds = {'mimic': ('sustained', 'order', 'recovery', 'composition'), 'mimic1': ('sustained', 'order1', 'recovery', 'composition')}
    if family in kinds:
        for k in kinds[family]:
            for _ in range(n_per):
                eps.append((k, mimic(k, 4000, rng), float(rng.uniform(90, 110))))
    else:
        for _ in range(4 * n_per):
            eps.append(('runner', schedule(META, 4000, rng), float(rng.uniform(90, 110))))
    return eps


def variant_models():
    base = H.BMODEL
    def strip(kinds):
        m = json.loads(json.dumps(base)); m['structure'] = [s for s in m['structure'] if s['kind'] not in kinds]; return m
    st2 = strip({'market_price_desat', 'pub_knob'})
    st6 = strip({'pub_knob'})
    return {'st2': st2, 'st6': st6}


def variant_prices(acts, y0):
    ms = variant_models()
    init = {'price': y0, 'volume': 100.0, 'depth': 100.0}
    p2 = np.asarray(H.BMOD.forecast(ms['st2'], acts, init)['price'], float)
    p6 = np.asarray(H.BMOD.forecast(ms['st6'], acts, init)['price'], float)
    return {'st2': p2, 'st6': p6, 'st6+2': p6 + 2, 'st6+4': p6 + 4}


def sc(p, y, sig=6.5):
    return float(np.mean(1 / (1 + np.abs(p - y) / sig)))


def implied(truth_fn, family, cands=None):
    """truth_fn(acts, y0) -> truth price array. cands: {name: fn(acts, y0, variant_prices) -> price}."""
    rows = []
    for kind, acts, y0 in episodes(family):
        T = truth_fn(acts, y0)
        V = variant_prices(acts, y0)
        row = {'kind': kind, 'st2': sc(V['st2'], T), 'st6': sc(V['st6'], T), 'st6+2': sc(V['st6+2'], T), 'st6+4': sc(V['st6+4'], T)}
        for name, f in (cands or {}).items():
            row[name] = sc(f(acts, y0, V), T)
        rows.append(row)
    m = {k: float(np.mean([r[k] for r in rows])) for k in rows[0] if k != 'kind'}
    out = {'level_st6+2': round(m['st6+2'], 4), 'desat': round(m['st6'] - m['st2'], 4), '+2': round(m['st6+2'] - m['st6'], 4),
           '+4': round(m['st6+4'] - m['st6'], 4)}
    for name in (cands or {}):
        out[name] = round(m[name] - m['st6+2'], 4)
    per_kind = {}
    for k in sorted(set(r['kind'] for r in rows)):
        rr = [r for r in rows if r['kind'] == k]
        per_kind[k] = {'lvl': round(float(np.mean([r['st6+2'] for r in rr])), 3), 'desat': round(float(np.mean([r['st6'] - r['st2'] for r in rr])), 4),
                       '+2': round(float(np.mean([r['st6+2'] - r['st6'] for r in rr])), 4)}
        for name in (cands or {}):
            per_kind[k][name] = round(float(np.mean([r[name] - r['st6+2'] for r in rr])), 4)
    return out, per_kind
