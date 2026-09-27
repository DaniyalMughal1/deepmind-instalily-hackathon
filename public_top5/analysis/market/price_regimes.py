"""Price residual (pred - truth) of the public-max base by control regime and time since last change. Read-only."""
import sys, json
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R1/market'
runs = L.load_runs('market')
rows = []
for r in runs:
    p = L.predict(BASE, r)
    ir = np.array([a['interest_rate'] for a in r['actions']]) / .1
    tx = np.array([a['transaction_tax'] for a in r['actions']]) / .05
    since = np.zeros(r['T'], int)
    for i in range(1, r['T']):
        since[i] = 0 if (ir[i] != ir[i - 1] or tx[i] != tx[i - 1]) else since[i - 1] + 1
    for i in range(10, r['T']):
        rows.append((r['exp'], i + 1, ir[i], tx[i], since[i], p['price'][i] - r['y']['price'][i], p['volume'][i] - r['y']['volume'][i]))
A = np.array([x[1:] for x in rows], float); ex = np.array([x[0] for x in rows])
t, ir, tx, since, e, ev = A.T
lam = (ir + tx) / 2
def show(name, m):
    if m.sum() == 0: return
    per = {x: round(float(np.median(e[m & (ex == x)])), 2) for x in np.unique(ex[m])}
    print(f'{name:34s} n={int(m.sum()):5d} med={np.median(e[m]):6.2f} mean={np.mean(e[m]):6.2f}  per-run {per}')
show('r (ir=0,tx=0)', (ir == 0) & (tx == 0))
show('p (ir=1,tx=1)', (ir == 1) & (tx == 1))
show('ir only (tx=0, ir>0)', (tx == 0) & (ir > 0))
show('tax only (ir=0, tx>0)', (ir == 0) & (tx > 0))
show('interior joint 0<lam<0.9, both>0', (ir > 0) & (tx > 0) & (lam < 0.9))
show('near p (lam>=0.9)', lam >= 0.9)
for a, b in ((0, 20), (20, 60), (60, 150), (150, 10000)):
    show(f'since change {a}-{b}', (since >= a) & (since < b))
for a, b in ((10, 100), (100, 300), (300, 600), (600, 900), (900, 1150), (1150, 1300)):
    show(f't {a}-{b}', (t > a) & (t <= b))
