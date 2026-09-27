"""Local deltas of the built candidate folders vs R2 (through predict(), i.e. from disk): all rows, late rows, per run."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

runs = le.load_runs('supply_chain'); sig = le.sigmas(runs)
BASE = 'models/release/top5/R2/supply_chain'
C = 'models/release/top5/cand/supply_chain/'
for c in ('drain_mult0', 'clear_fixed', 'retail_x055'):
    for lab, fn in (('all', lambda r: np.ones(r['T'], bool)), ('late>1150', lambda r: r['t'] > 1150), ('t>1000', lambda r: r['t'] > 1000)):
        d = {o: [] for o in sig}; per = {}
        for r in runs:
            pb, pv = le.predict(BASE, r), le.predict(C + c, r)
            m = fn(r) & np.isfinite(r['y']['shipments'])
            if not m.any():
                continue
            dd = {o: (1 / (1 + np.abs(pv[o][m] - r['y'][o][m]) / sig[o]) - 1 / (1 + np.abs(pb[o][m] - r['y'][o][m]) / sig[o])) for o in sig}
            for o in sig:
                d[o].append(dd[o])
            per[r['exp']] = np.mean([dd[o].mean() for o in sig])
        obs = {o: np.concatenate(d[o]).mean() for o in sig}
        print('%-12s %-9s sys %+.5f | ship %+.4f sup %+.4f ret %+.4f | per-run %s' % (c, lab, np.mean(list(obs.values())), obs['shipments'], obs['inventory_supplier'], obs['inventory_retail'],
              ' '.join('%s %+.4f' % kv for kv in per.items())))
