"""R4: where the built candidates change rows. Local: fraction of rows changed and mean score gain per changed row (per
observable). Test-like 4,000-step schedules (build/_runner.schedule, 40 episodes, census-range initials): fraction changed
split by the hold kind that is active (r / pulse-toward-p / interior), mean base and variant level on changed rows."""
import sys, json
sys.path.insert(0, 'public_top5/tools'); sys.path.insert(0, 'build')
import numpy as np
import localeval as le
from _runner import schedule

BASE = 'models/release/top5/R3/supply_chain'
C = 'models/release/top5/cand4/supply_chain/'
runs = le.load_runs('supply_chain'); sig = le.sigmas(runs)
for c, obs in (('r4_ship_floor', 'shipments'), ('r4_sup_drain', 'inventory_supplier')):
    ch, gain, N = 0, [], 0
    for r in runs:
        pb, pv = le.predict(BASE, r)[obs], le.predict(C + c, r)[obs]
        y = r['y'][obs]; ok = np.isfinite(y); m = ok & (pb != pv)
        N += ok.sum(); ch += m.sum()
        gain.append(1 / (1 + np.abs(pv[m] - y[m]) / sig[obs]) - 1 / (1 + np.abs(pb[m] - y[m]) / sig[obs]))
    g = np.concatenate(gain)
    print('LOCAL %-14s %-18s changed %.3f of rows, gain/changed row %+.3f (frac of changed rows worse %.2f)' % (c, obs, ch / N, g.mean(), (g < 0).mean()))
meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
rb_mod, mods = le.load(BASE), {c: le.load(C + c) for c in ('r4_ship_floor', 'r4_sup_drain')}
rng = np.random.default_rng(20260928)
R, P = meta['r'], meta['p']
stats = {}
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    kind = np.array(['r' if all(a[c] == R[c] for c in R) else ('pulse' if all((a[c] - R[c]) * (P[c] - R[c]) >= 0 for c in R) and abs(a['order_quantity']) >= 56 else 'int') for a in sch])
    b = rb_mod.predict(dict(init), list(sch), {})
    for c, obs in (('r4_ship_floor', 'shipments'), ('r4_sup_drain', 'inventory_supplier')):
        v = mods[c].predict(dict(init), list(sch), {})
        yb = np.array([x[obs] for x in b]); yv = np.array([x[obs] for x in v])
        for kd in ('r', 'pulse', 'int'):
            m = kind == kd
            s = stats.setdefault((c, kd), [0, 0, [], []])
            s[0] += m.sum(); s[1] += (m & (yb != yv)).sum(); s[2].append(yb[m & (yb != yv)]); s[3].append(yv[m & (yb != yv)])
for (c, kd), s in sorted(stats.items()):
    bb, vv = np.concatenate(s[2]), np.concatenate(s[3])
    print('TESTLIKE %-14s kind %-6s rows %.3f of all, changed %.3f of kind rows | changed rows: base %.1f -> var %.1f' % (c, kd, s[0] / 160000, s[1] / max(s[0], 1),
          bb.mean() if len(bb) else np.nan, vv.mean() if len(vv) else np.nan))
