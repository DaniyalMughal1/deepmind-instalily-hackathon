"""R4: shipments under load and after the last order, R3 base vs truth (read-only).
(1) under load: truth / base by steps since load onset (j) and receiving bin; (2) post-load: truth / base by steps since the
last order (k), per case. Used to design the r4 shipments laws."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

BASE = 'models/release/top5/R3/supply_chain'
runs = le.load_runs('supply_chain')
recs = []
for r in runs:
    p = le.predict(BASE, r)['shipments']; y = r['y']['shipments']
    oq = np.array([a['order_quantity'] for a in r['actions']]); rc = np.array([a['receiving_effort'] for a in r['actions']])
    j, k, cur, last = -1, 10 ** 6, 0, 0
    for t in range(r['T']):
        if oq[t] > 0:
            j = j + 1 if (t and oq[t - 1] > 0) else 0
            k = -1
            cur += 1; last = cur
        else:
            j = -1; cur = 0
            k = k + 1 if k < 10 ** 6 else k
            if t and oq[t - 1] > 0:
                k = 0
        recs.append((r['exp'], t + 1, j, k, rc[t], oq[t], last, p[t], y[t]))
E = np.array([x[0] for x in recs]); J = np.array([x[2] for x in recs]); K = np.array([x[3] for x in recs])
RC = np.array([x[4] for x in recs]); L = np.array([x[6] for x in recs]); P = np.array([x[7] for x in recs]); Y = np.array([x[8] for x in recs])
print('UNDER LOAD by j (steps since onset), recv bins: mean truth / mean base (n)')
for lo, hi in ((0, 0.45), (0.45, 0.75), (0.75, 1.2), (1.2, 2)):
    out = []
    for a, b in ((0, 3), (3, 6), (6, 12), (12, 25), (25, 60), (60, 400)):
        m = (J >= a) & (J < b) & (RC >= lo) & (RC < hi)
        if m.sum():
            out.append('j%d-%d %5.1f/%5.1f(%d)' % (a, b, Y[m].mean(), P[m].mean(), m.sum()))
    print('  recv %.2f-%.2f: ' % (lo, hi) + ' '.join(out))
print('POST-LOAD by k (0 = first order-0 step): mean truth / mean base (n), all cases')
for a, b in ((0, 3), (3, 6), (6, 10), (10, 15), (15, 20), (20, 30), (30, 40), (40, 50), (50, 62), (62, 80)):
    m = (K >= a) & (K < b)
    print('  k%3d-%3d truth %5.1f med %5.1f base %5.1f n %3d  | L<=30: %5.1f/%5.1f  L>30: %5.1f/%5.1f' % (a, b, Y[m].mean(), np.median(Y[m]), P[m].mean(), m.sum(),
          Y[m & (L <= 30)].mean(), P[m & (L <= 30)].mean(), Y[m & (L > 30)].mean() if (m & (L > 30)).any() else np.nan, P[m & (L > 30)].mean() if (m & (L > 30)).any() else np.nan))
