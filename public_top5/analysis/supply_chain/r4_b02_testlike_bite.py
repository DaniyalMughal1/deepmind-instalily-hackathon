"""R4: where each built R4 candidate changes rows on test-like 4,000-step schedules (build/_runner.schedule, 40 episodes,
census-range initials), split by the active hold kind (pulse toward p / interior with receiving >= 0.75 / interior low
receiving / r-hold by steps since the last order). Per kind: share of all rows, fraction changed, mean base -> variant on
changed rows, mean |delta| over all rows of the kind (read-only)."""
import json
import sys

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'build')
import numpy as np  # noqa: E402
import localeval as le  # noqa: E402
from _runner import schedule  # noqa: E402

BASE = 'models/release/top5/R3/supply_chain'
C = 'models/release/top5/cand4/supply_chain/'
CANDS = sys.argv[1:] or ['r4_ship_tput', 'r4_sup_drain', 'r4_retail_x055']
meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
OBS = meta['observables']
R, P = meta['r'], meta['p']
mb = le.load(BASE)
mods = {c: le.load(C + c) for c in CANDS}
rng = np.random.default_rng(20260928)
stats = {}
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in OBS}
    sch = schedule(meta, 4000, rng)
    kinds, since = [], 10 ** 6
    for a in sch:
        if a['order_quantity'] > 0:
            since = -1
            if all((a[c] - R[c]) * (P[c] - R[c]) >= 0 for c in R) and a['order_quantity'] >= 56:
                kinds.append('pulse')
            else:
                kinds.append('int_hi' if a['receiving_effort'] >= 0.75 else 'int_lo')
        else:
            since = since + 1 if since < 10 ** 6 else since
            kinds.append('r_k<4' if since < 4 else ('r_k4-62' if since < 62 else 'r_k62+'))
    kinds = np.array(kinds)
    b = mb.predict(dict(init), list(sch), {})
    for c in CANDS:
        v = mods[c].predict(dict(init), list(sch), {})
        for o in OBS:
            yb = np.array([x[o] for x in b])
            yv = np.array([x[o] for x in v])
            if not np.any(yb != yv):
                continue
            for kd in np.unique(kinds):
                m = kinds == kd
                s = stats.setdefault((c, o, kd), [0, 0, 0.0, 0.0, 0.0])
                ch = m & (yb != yv)
                s[0] += m.sum(); s[1] += ch.sum(); s[2] += yb[ch].sum(); s[3] += yv[ch].sum(); s[4] += np.abs(yv - yb)[m].sum()
N = 40 * 4000
for (c, o, kd), s in sorted(stats.items()):
    print('%-15s %-18s %-8s share %.3f changed %.3f | changed rows base %6.1f -> %6.1f | mean|d| %6.2f' % (
        c, o, kd, s[0] / N, s[1] / max(s[0], 1), s[2] / max(s[1], 1), s[3] / max(s[1], 1), s[4] / max(s[0], 1)))
