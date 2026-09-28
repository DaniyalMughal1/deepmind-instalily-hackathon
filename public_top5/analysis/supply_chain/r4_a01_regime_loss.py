"""R4: where the R3 public-max base (st2 + retail x0.70 + sc_clear_fixed) still loses score locally, by regime and observable
(read-only). Regimes: reset (order 0 since reset), load (order > 0; pulse-like = recv < 0.7, else interior), post-load
order-0 split by steps since the last order (k). Prints per-regime row count, mean score and summed loss share
(loss = 1 - score, summed over rows, as a fraction of the total loss of that observable)."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

BASE = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R3/supply_chain'
runs = le.load_runs('supply_chain'); sig = le.sigmas(runs)
OBS = list(sig)
rows = []
for r in runs:
    p = le.predict(BASE, r)
    oq = np.array([a['order_quantity'] for a in r['actions']]); rc = np.array([a['receiving_effort'] for a in r['actions']])
    since, seen = 10 ** 6, False
    for t in range(r['T']):
        if oq[t] > 0:
            since, seen = 0, True
        else:
            since += 1
        if oq[t] > 0:
            reg = 'load_pulse(rc<0.7)' if rc[t] < 0.7 else 'load_hi_recv'
        elif not seen:
            reg = 'reset'
        else:
            reg = 'post k<=10' if since <= 10 else ('post k 11-30' if since <= 30 else ('post k 31-62' if since <= 62 else 'post k>62'))
        if not np.isfinite(r['y']['shipments'][t]):
            continue
        rows.append((r['exp'], t + 1, reg) + tuple(1 / (1 + abs(p[o][t] - r['y'][o][t]) / sig[o]) for o in OBS)
                    + tuple(p[o][t] - r['y'][o][t] for o in OBS))
R = np.array([x[2] for x in rows]); T = np.array([x[1] for x in rows])
S = np.array([x[3:6] for x in rows]); E = np.array([x[6:9] for x in rows])
for lab, sel in (('ALL rows', np.ones(len(R), bool)), ('LATE t>1150', T > 1150)):
    print('==', lab, 'n', sel.sum(), 'score', ' '.join('%s %.4f' % (o[:8], S[sel, i].mean()) for i, o in enumerate(OBS)), 'sys %.4f' % S[sel].mean())
    L = (1 - S[sel]).sum(0)
    for reg in sorted(set(R[sel])):
        m = sel & (R == reg)
        print('  %-20s n %4d | score %s | loss share %s | med err %s' % (reg, m.sum(), ' '.join('%.3f' % v for v in S[m].mean(0)),
              ' '.join('%.2f' % v for v in (1 - S[m]).sum(0) / L), ' '.join('%7.1f' % v for v in np.median(E[m], 0))))
