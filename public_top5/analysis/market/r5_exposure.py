"""R5 lane: local hit efficiency (pooled local price gain per unit mean |delta| at sigma 6.5) and synthetic public
exposure (mean |dp| on 40 4,000-step episodes per family, r4_pubconsist) of the R5/R6 candidates vs their bases,
and the implied system gain eff * |dp| / 3 (assumes public rows are hit as efficiently as local ones). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L  # noqa: E402
sys.path.insert(0, 'public_top5/analysis/market'); import r4_pubconsist as PC  # noqa: E402

C = "models/release/top5/cand5/market/"
PAIRS = [('models/release/top5/R4/market', C + 'r5_selloffslow'), (C + 'r5_selloffslow', C + 'r6_anchor_onAslow')]
OLD = [(C + 'r5_selloff', C + 'r5_selloff20'), ('models/release/top5/R4/market', C + 'r5_selloff20'), (C + 'r5_selloff20', C + 'r6_anchor_onA20'), ('models/release/top5/R4/market', C + 'r5_selloff'), (C + 'r5_selloff', C + 'r6_anchor_onA'),
         ('models/release/top5/R4/market', C + 'r6_anchor_alone')]
runs = L.load_runs('market')
for base, cand in PAIRS:
    d, g = [], []
    for r in runs:
        y = r['y']['price']; m = ~np.isnan(y)
        pb = L.predict(base, r)['price']; pc = L.predict(cand, r)['price']
        d.append(np.abs(pc - pb)[m]); g.append((1 / (1 + np.abs(pc - y) / 6.5) - 1 / (1 + np.abs(pb - y) / 6.5))[m])
    d, g = np.concatenate(d), np.concatenate(g)
    eff = g.mean() / d.mean()
    mb, mc = L.load(base), L.load(cand)
    line = f'{cand.split("/")[-1]:16s} local mean|d| {d.mean():.3f} gain {g.mean():+.4f} eff {eff:+.4f} |'
    for fam in ('mimic', 'mimic1', 'runner'):
        per = {}
        for kind, acts, y0 in PC.episodes(fam):
            init = {'price': y0, 'volume': 100.0, 'depth': 100.0}
            b = mb.predict(dict(init), acts, {}); v = mc.predict(dict(init), acts, {})
            per.setdefault(kind, []).append(np.mean([abs(x['price'] - z['price']) for x, z in zip(v, b)]))
        allp = np.mean([x for v in per.values() for x in v])
        line += f' {fam}: |dp| {allp:.3f} (' + ','.join(f'{k[:4]} {np.mean(v):.2f}' for k, v in per.items()) + f') => {eff * allp / 3:+.4f};'
    sys.stdout.write(line + '\n')
