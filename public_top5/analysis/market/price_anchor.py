"""Initial-price memory: residual e_i(t) = truth - base pred vs d0_i = initial price - base pred(t=1). Read-only."""
import sys, json
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = 'models/release/top5/R1/market'
runs = L.load_runs('market')
E, D = [], []
for r in runs:
    p = L.predict(BASE, r)
    d0 = r['initial']['price'] - p['price'][0]
    e = r['y']['price'] - p['price']
    E.append(e); D.append(d0)
    print(r['exp'], 'init %.2f pred1 %.2f d0 %.2f' % (r['initial']['price'], p['price'][0], d0),
          'e(t) at 1,5,10,20,30,40,50,60,75:', [round(float(e[t - 1]), 1) for t in (1, 5, 10, 20, 30, 40, 50, 60, 75)])
D = np.array(D)
print('per-t regression slope g(t) = sum(e d0)/sum(d0^2) and with intercept:')
for t in (1, 3, 5, 10, 15, 20, 25, 30, 40, 50, 60, 75):
    e = np.array([x[t - 1] for x in E])
    g0 = float((e * D).sum() / (D * D).sum())
    A = np.column_stack([np.ones(len(D)), D]); c = np.linalg.lstsq(A, e, rcond=None)[0]
    print(t, 'g(no icpt)=%.3f  icpt=%.2f g=%.3f' % (g0, c[0], c[1]))
