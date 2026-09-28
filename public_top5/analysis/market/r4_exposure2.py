"""R4 lane: synthetic public exposure of the BUILT candidate folders (through predict()): mean |delta| price and volume
per category and family, and the implied public system gain = (eff_price*|dp| + eff_vol*|dv|)/3 using the local hit
efficiencies from r4_efficiency (an assumption: public rows are hit as efficiently as the local ones). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L  # noqa: E402
sys.path.insert(0, 'public_top5/analysis/market'); import r4_pubconsist as PC  # noqa: E402

EFF = {'r4_irdom': (0.0336, 0.3915), 'r4_anchor': (0.0363, 0.0), 'r4_ircoord2': (-0.0066, 0.1377)}
base = L.load('models/release/top5/R3/market')
for fam in sys.argv[1:] or ['mimic', 'mimic1', 'runner']:
    eps = PC.episodes(fam)
    B = [base.predict({'price': y0, 'volume': 100.0, 'depth': 100.0}, acts, {}) for kind, acts, y0 in eps]
    for c, (ep, ev) in EFF.items():
        mod = L.load('models/release/top5/cand4/market/' + c)
        per = {}
        for (kind, acts, y0), b in zip(eps, B):
            v = mod.predict({'price': y0, 'volume': 100.0, 'depth': 100.0}, acts, {})
            dp = np.mean([abs(x['price'] - y['price']) for x, y in zip(v, b)])
            dv = np.mean([abs(x['volume'] - y['volume']) for x, y in zip(v, b)])
            per.setdefault(kind, []).append((dp, dv))
        allp = np.mean([x[0] for v in per.values() for x in v]); allv = np.mean([x[1] for v in per.values() for x in v])
        print(f'{fam:7s} {c:12s} ' + ' '.join(f'{k}: |dp| {np.mean([x[0] for x in v]):.3f} |dv| {np.mean([x[1] for x in v]):.4f};' for k, v in per.items()) +
              f'  => implied system {(ep * allp + ev * allv) / 3:+.4f}', flush=True)
