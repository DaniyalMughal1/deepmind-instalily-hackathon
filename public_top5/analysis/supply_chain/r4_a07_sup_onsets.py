"""R4: every local load onset with order >= 35: receiving, supplier before onset (base output), whether the built r4_sup_drain
candidate changes the supplier there, and truth / base / candidate supplier over the first 25 load steps (read-only)."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

BASE = 'models/release/top5/R3/supply_chain'
CAND = 'models/release/top5/cand4/supply_chain/r4_sup_drain'
runs = le.load_runs('supply_chain'); S = le.sigmas(runs)['inventory_supplier']
for r in runs:
    pb, pv = le.predict(BASE, r)['inventory_supplier'], le.predict(CAND, r)['inventory_supplier']
    y = r['y']['inventory_supplier']
    oq = np.array([a['order_quantity'] for a in r['actions']]); rc = np.array([a['receiving_effort'] for a in r['actions']])
    for t in range(r['T']):
        if oq[t] >= 35 and (t == 0 or oq[t - 1] <= 0):
            e = t
            while e < r['T'] and oq[e] > 0:
                e += 1
            w = slice(t, min(e + 10, t + 25))
            ch = bool(np.any(pv[w] != pb[w]))
            sb = np.mean(1 / (1 + np.abs(pb[w] - y[w]) / S)); sv = np.mean(1 / (1 + np.abs(pv[w] - y[w]) / S))
            print('%-5s t%4d q %4.1f recv %.2f pre %5.1f len %3d changed %-5s score base %.3f cand %.3f' % (r['exp'], t + 1, oq[t], rc[t], pb[t - 1] if t else r['initial']['inventory_supplier'], e - t, ch, sb, sv))
            print('      truth', ' '.join('%.0f' % v for v in y[w][:25]))
            print('      cand ', ' '.join('%.0f' % v for v in pv[w][:25]))
