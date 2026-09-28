"""R4: inventory_supplier and inventory_retail under load and after the last order, R3 base vs truth by steps since onset (j)
and receiving bin / steps since last order (k) (read-only). Per-case listing of the supplier path under load."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

BASE = 'models/release/top5/R3/supply_chain'
runs = le.load_runs('supply_chain')
for obs in ('inventory_supplier', 'inventory_retail'):
    recs = []
    for r in runs:
        p = le.predict(BASE, r)[obs]; y = r['y'][obs]
        oq = np.array([a['order_quantity'] for a in r['actions']]); rc = np.array([a['receiving_effort'] for a in r['actions']])
        j, k, cur = -1, 10 ** 6, 0
        for t in range(r['T']):
            if oq[t] > 0:
                j = j + 1 if cur else 0; cur += 1; k = -1
            else:
                k = 0 if cur else (k + 1 if k < 10 ** 6 else k); cur = 0; j = -1
            recs.append((r['exp'], j, k, rc[t], p[t], y[t]))
    J = np.array([x[1] for x in recs]); K = np.array([x[2] for x in recs]); RC = np.array([x[3] for x in recs])
    P = np.array([x[4] for x in recs]); Y = np.array([x[5] for x in recs]); E = np.array([x[0] for x in recs])
    print('==', obs, 'UNDER LOAD truth/base by j')
    for lo, hi in ((0, 0.45), (0.45, 0.75), (0.75, 1.2), (1.2, 2)):
        out = []
        for a, b in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 25), (25, 60), (60, 400)):
            m = (J >= a) & (J < b) & (RC >= lo) & (RC < hi)
            if m.sum():
                out.append('j%d-%d %4.0f/%4.0f(%d)' % (a, b, Y[m].mean(), P[m].mean(), m.sum()))
        print('  recv %.2f-%.2f: ' % (lo, hi) + ' '.join(out))
    print('==', obs, 'POST-LOAD truth/base by k')
    print('  ' + ' '.join('k%d-%d %4.0f/%4.0f(%d)' % (a, b, Y[(K >= a) & (K < b)].mean(), P[(K >= a) & (K < b)].mean(), ((K >= a) & (K < b)).sum())
                          for a, b in ((0, 1), (1, 2), (2, 3), (3, 6), (6, 15), (15, 30), (30, 60), (60, 80), (80, 200))))
