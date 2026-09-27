"""clear_fixed on test-like schedules: changed rows split by preceding load length L and steps since the load; plus a
pessimistic scenario (after loads L > 150: shipments keep 12 until +80 and retail stays at 150 until +100)."""
import sys, json, importlib.util
sys.path.insert(0, 'build')
import numpy as np
from _runner import schedule

meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
SIG = {'shipments': 15.661, 'inventory_supplier': 119.0993, 'inventory_retail': 290.9532}


def load(f, n):
    sp = importlib.util.spec_from_file_location(n, f + '/predict.py'); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


B = load('models/release/top5/R2/supply_chain', 'b')
V = load('models/release/top5/cand/supply_chain/clear_fixed', 'v')
rng = np.random.default_rng(99)
N = 0
split = {}
gain_opt = {'shipments': 0.0, 'inventory_retail': 0.0}
gain_pes = {'shipments': 0.0, 'inventory_retail': 0.0}
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    rb = B.predict(dict(init), list(sch), {}); rv = V.predict(dict(init), list(sch), {})
    N += len(sch)
    L, since, cur = 0, 10 ** 6, 0
    for t, a in enumerate(sch):
        if a['order_quantity'] > 0:
            cur += 1; since = 0; L = cur
        else:
            cur = 0; since += 1
        for o in ('shipments', 'inventory_retail'):
            b, v = rb[t][o], rv[t][o]
            if b == v:
                continue
            key = (o, 'L>150' if L > 150 else 'L<=150', 'k<80' if since < 80 else 'k>=80')
            split[key] = split.get(key, 0) + 1
            tr_opt = 0.3 if o == 'shipments' else 0.0
            tr_pes = tr_opt
            if L > 150:
                if o == 'shipments' and since < 80:
                    tr_pes = 12.0
                if o == 'inventory_retail' and since < 100:
                    tr_pes = 150.0
            s = SIG[o]
            gain_opt[o] += 1 / (1 + abs(v - tr_opt) / s) - 1 / (1 + abs(b - tr_opt) / s)
            gain_pes[o] += 1 / (1 + abs(v - tr_pes) / s) - 1 / (1 + abs(b - tr_pes) / s)
for k in sorted(split):
    print(k, '%.4f of rows' % (split[k] / N))
print('optimistic (truth empty) sys %+.4f  (ship %+.4f ret %+.4f)' % ((gain_opt['shipments'] + gain_opt['inventory_retail']) / N / 3, gain_opt['shipments'] / N, gain_opt['inventory_retail'] / N))
print('pessimistic (slow clearing after L>150) sys %+.4f  (ship %+.4f ret %+.4f)' % ((gain_pes['shipments'] + gain_pes['inventory_retail']) / N / 3, gain_pes['shipments'] / N, gain_pes['inventory_retail'] / N))
