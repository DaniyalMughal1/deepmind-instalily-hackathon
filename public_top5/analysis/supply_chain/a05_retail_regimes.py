"""Local retail residuals of R2 by regime: hold kind (r / p-like / interior), time since hold start, time since last load (read-only)."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

runs = le.load_runs('supply_chain'); sig = le.sigmas(runs); S = sig['inventory_retail']
C = ['order_quantity', 'lead_time_buy', 'product_mix', 'production_effort', 'receiving_effort', 'maintenance']
R = dict(lead_time_buy=1.0, maintenance=1.0, order_quantity=0.0, product_mix=0.5, production_effort=1.0, receiving_effort=1.5)
Pp = dict(lead_time_buy=0.2, maintenance=0.0, order_quantity=80.0, product_mix=0.8, production_effort=1.5, receiving_effort=0.35)
recs = []
for r in runs:
    p = le.predict('models/release/st2/supply_chain', r)['inventory_retail']
    y = r['y']['inventory_retail']
    U = np.array([[a[c] for c in C] for a in r['actions']])
    lam = np.mean([(U[:, i] - R[c]) / (Pp[c] - R[c]) for i, c in enumerate(C)], axis=0)
    since_switch = np.zeros(r['T'], int); since_load = np.full(r['T'], 9999)
    for t in range(r['T']):
        since_switch[t] = 0 if t == 0 or np.any(U[t] != U[t - 1]) else since_switch[t - 1] + 1
        since_load[t] = 0 if U[t, 0] > 0 else (since_load[t - 1] + 1 if t else 9999)
    for t in range(r['T']):
        if not np.isfinite(y[t]):
            continue
        kind = 'r' if lam[t] == 0 else ('p' if lam[t] > 0.69 else ('int' if U[t, 0] > 0 else 'other0'))
        recs.append((r['exp'], t + 1, kind, since_switch[t], since_load[t], p[t], y[t]))
exp = np.array([x[0] for x in recs]); T = np.array([x[1] for x in recs]); K = np.array([x[2] for x in recs])
SW = np.array([x[3] for x in recs]); SL = np.array([x[4] for x in recs]); Pst = np.array([x[5] for x in recs]); Y = np.array([x[6] for x in recs])


def rep(m, lab):
    if m.sum() == 0:
        return
    out = []
    for a in (1.0, 0.85, 0.7, 0.55, 0.4, 0.2, 0.0):
        out.append(np.mean(1 / (1 + np.abs(a * Pst[m] - Y[m]) / S)))
    b = out[2]
    print('%-40s n=%4d runs=%-22s pred0.7 %6.1f truth %6.1f med(y) %6.1f frac y<20 %.2f | ' % (lab, m.sum(), ','.join(sorted(set(exp[m])))[:22], 0.7 * Pst[m].mean(), Y[m].mean(), np.median(Y[m]), (Y[m] < 20).mean())
          + ' '.join('%+.4f' % (v - b) for v in out))


print('scale grid 1.0 0.85 0.7 0.55 0.4 0.2 0.0 (delta vs 0.7)')
for k in ('r', 'p', 'int', 'other0'):
    rep(K == k, 'kind ' + k)
rep((K == 'r') & (SL < 9999) & (SL <= 60), 'r, <=60 after load')
rep((K == 'r') & (SL < 9999) & (SL > 60), 'r, >60 after load')
rep((K == 'r') & (Pst > 0), 'r, pred>0')
rep((K == 'r') & (Pst == 0), 'r, pred==0')
for k in ('p', 'int'):
    rep((K == k) & (SW < 30), k + ' first 30 of hold')
    rep((K == k) & (SW >= 30), k + ' after 30 of hold')
rep(T > 1150, 'late all')
for k in ('r', 'p', 'int'):
    rep((K == k) & (T > 1150), 'late ' + k)
