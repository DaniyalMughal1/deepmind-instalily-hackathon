"""R4: 'if the local throughput physics holds' proxy for the public shipments gain of the floor candidates (read-only).
On test-like schedules (build/_runner.schedule, 40 episodes) a proxy truth replaces shipments on the rows the floor touches:
proxy = min(55 * recv, 32 * prod, C) with C drawn per hold from U(C_LO, C_HI) (local loads: 24-37), post-stop rows (k < 4)
proxy = max(20, base). Other rows: proxy = base (no change, zero gain). Prints the system-level gain (shipments gain / 3)
split by hold kind, for local sigma 15.66 and a tighter 11.9 (test-like SD of base shipments). Also a pessimistic proxy where
interior loads (not pulse-like) deliver only half the floor."""
import json
import sys

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'build')
import numpy as np  # noqa: E402
import localeval as le  # noqa: E402
from _runner import schedule  # noqa: E402

BASE = 'models/release/top5/R3/supply_chain'
C = 'models/release/top5/cand4/supply_chain/'
meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
OBS = meta['observables']
R, P = meta['r'], meta['p']
mb = le.load(BASE)
mods = {c: le.load(C + c) for c in ('r4_ship_tput', 'r4_ship_tput_core')}
rng = np.random.default_rng(7)
acc = {}
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in OBS}
    sch = schedule(meta, 4000, rng)
    b = np.array([x['shipments'] for x in mb.predict(dict(init), list(sch), {})])
    kinds, proxy_hi, proxy_lo = [], np.array(b), np.array(b)
    cval, prev = None, None
    since = 10 ** 6
    for t, a in enumerate(sch):
        if a is not prev:
            cval = rng.uniform(24, 34)
            prev = a
        if a['order_quantity'] > 0:
            since = -1
            pulse = all((a[c] - R[c]) * (P[c] - R[c]) >= 0 for c in R) and a['order_quantity'] >= 56
            kinds.append('pulse' if pulse else 'int')
            tr = min(55 * a['receiving_effort'], 32 * a['production_effort'], cval)
            proxy_hi[t] = tr
            proxy_lo[t] = tr if pulse else 0.5 * tr
        else:
            since = since + 1 if since < 10 ** 6 else since
            kinds.append('post' if since < 4 else 'r')
            if since < 4:
                proxy_hi[t] = proxy_lo[t] = max(20.0, b[t])
    kinds = np.array(kinds)
    for c, m in mods.items():
        v = np.array([x['shipments'] for x in m.predict(dict(init), list(sch), {})])
        ch = v != b
        for sg in (15.66, 11.9):
            for tag, px in (('phys', proxy_hi), ('pess', proxy_lo)):
                g = np.where(ch, 1 / (1 + np.abs(v - px) / sg) - 1 / (1 + np.abs(b - px) / sg), 0.0)
                for kd in ('pulse', 'int', 'post'):
                    acc.setdefault((c, sg, tag, kd), []).append(g[kinds == kd].sum() / 4000)
for (c, sg, tag, kd), v in sorted(acc.items()):
    pass
for c in mods:
    for sg in (15.66, 11.9):
        for tag in ('phys', 'pess'):
            parts = {kd: np.mean(acc[(c, sg, tag, kd)]) / 3 for kd in ('pulse', 'int', 'post')}
            print('%-18s sigma %5.2f %-4s system gain %+.4f | %s' % (c, sg, tag, sum(parts.values()), ' '.join('%s %+.4f' % kv for kv in parts.items())))
