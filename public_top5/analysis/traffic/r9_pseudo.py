"""R8/R9 pseudo-truth transfer: on public_like episodes (seed 11, 8 per category) put a local-evidence truth on drain rows
and score folder pairs with sigma = f x local sigma.  Truth: (i) ramp == 0 runs after non-overloaded loads (R7's
'drain' law, local 3/3 route a 48.9; route b 47.0-48.3): speeds v_empty (b: v_empty - db) from s >= 30, flows 0 from
s >= 20; (ii) after OVERLOADED loads, route not over its own capacity (fast route, local 4/4): speed v_empty from drain
clock >= 34, flow 0 from clock >= 24; over-capacity route (slow): flow 0 from clock >= 45 (speed plateau unknown, not
scored).  Only rows with a truth are scored; the gain is averaged over ALL row-obs (category-balanced)."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402
import pubsched as PS  # noqa: E402

O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']
M = json.load(open('models/release/top5/R7/traffic/model.json'))
ST = {s['kind']: s for s in M['structure']}
T = ST['traffic_demand_flow']
D0, D5, KAP = T['D0'], T['D5'], T['kappa']
VE = ST['traffic_empty_gate']['v_fresh']
C = ["signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort"]


def truth(acts, db):
    A = np.array([[float(a[c]) for c in C] for a in acts])
    ramp, toll, sg = A[:, 3], A[:, 2], np.clip(A[:, 0], .1, .9)
    q2 = ramp * D0 * (D5 / D0) ** (np.clip(toll, 0, 5) / 5) / 2
    g = np.minimum(sg, 1 - sg)
    n = len(A)
    over = (ramp > 1e-9) & ((q2 > KAP * g) | (q2 > 17.5))
    empty = ramp <= 1e-9
    y = {o: np.full(n, np.nan) for o in O4}
    tag = np.full(n, '', dtype=object)
    share = {'a': sg, 'b': 1 - sg}
    t = 1
    while t < n:
        if empty[t] and not empty[t - 1]:
            e = t
            while e < n and empty[e]:
                e += 1
            s = np.arange(e - t)
            for k in ('a', 'b'):
                if not over[t - 1]:
                    y['speed_' + k][t:e] = np.where(s >= 30, VE[k] - (db if k == 'b' else 0.0), np.nan)
                    y['flow_' + k][t:e] = np.where(s >= 20, 0.0, np.nan)
                    tag[t:e] = 'nonover'
                else:
                    clk = np.cumsum(np.minimum(1.0, share[k][t:e] / 0.5))
                    if q2[t - 1] <= KAP * share[k][t - 1]:
                        y['speed_' + k][t:e] = np.where(clk >= 34, VE[k], np.nan)
                        y['flow_' + k][t:e] = np.where(clk >= 24, 0.0, np.nan)
                    else:
                        y['flow_' + k][t:e] = np.where(clk >= 45, 0.0, np.nan)
            t = e
            continue
        t += 1
    return y


rng = np.random.default_rng(11)
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition'):
    for _ in range(8):
        init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in O4}
        EPS.append((kind, init, PS.public_like(meta, 4000, rng, kind)))
cache = {}


def pred(folder, i):
    if (folder, i) not in cache:
        kind, init, acts = EPS[i]
        rows = LE.load(folder).predict(dict(init), list(acts), {})
        cache[(folder, i)] = {o: np.array([r[o] for r in rows]) for o in O4}
    return cache[(folder, i)]


if __name__ == '__main__':
    pairs = [x.split(':') for x in sys.argv[1:] if ':' in x]
    for db in (0.0, 0.8):
        Y = [truth(acts, db) for _, _, acts in EPS]
        for a, b in pairs:
            out = []
            for f in (1.0, 0.5, 0.25, 0.1):
                res = {}
                for i, (kind, init, acts) in enumerate(EPS):
                    pa, pb = pred(a, i), pred(b, i)
                    g = 0.0
                    for o in O4:
                        m = np.isfinite(Y[i][o])
                        s = sig[o] * f
                        g += np.sum(1 / (1 + np.abs(pb[o][m] - Y[i][o][m]) / s) - 1 / (1 + np.abs(pa[o][m] - Y[i][o][m]) / s))
                    res.setdefault(kind, []).append(g / (4 * len(acts)))
                out.append(f"f{f}: {np.mean([np.mean(v) for v in res.values()]):+.4f} (" + ' '.join(f"{k[:4]} {np.mean(v):+.4f}" for k, v in res.items()) + ")")
            print(f"db {db} {a.split('/')[-1]} -> {b.split('/')[-1]}: " + ' | '.join(out))
