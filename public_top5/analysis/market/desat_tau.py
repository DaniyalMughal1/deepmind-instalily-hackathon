"""Sensitivity of the deployed desat correction time constant tau (pre-declared 100) on local rows. Scratch copies."""
import sys, json, shutil, tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = Path('models/release/top5/R1/market')
runs = L.load_runs('market'); SIG = 6.5
m = json.loads((BASE / 'model.json').read_text())
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1]))
def variant(tag, tau):
    d = tmp / tag; d.mkdir(); shutil.copy(BASE / 'predict.py', d / 'predict.py')
    mm = json.loads(json.dumps(m))
    for s in mm['structure']:
        if s['kind'] == 'market_price_desat': s['tau'] = float(tau)
    (d / 'model.json').write_text(json.dumps(mm)); return str(d)
def evalf(folder):
    res = {}
    for name, fn in (('all_t11', lambda r: r['t'] > 10), ('E103L_t41_1150', lambda r: (r['t'] > 40) & (r['t'] <= 1150) & (r['exp'] == 'E103L')),
                     ('W1', lambda r: r['t'] > 1150)):
        sc = []
        for r in runs:
            p = L.predict(folder, r)['price']; mk = fn(r) & ~np.isnan(r['y']['price'])
            sc.append(1 / (1 + np.abs(p - r['y']['price'])[mk] / SIG))
        res[name] = round(float(np.mean(np.concatenate(sc))), 4)
    return res
for tau in (30, 50, 70, 100, 150, 200):
    print('tau', tau, evalf(variant('t%d' % tau, tau)))
