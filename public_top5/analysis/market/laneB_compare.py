"""Compare the deployed kinked desat law (st6, s=24.26, floor at P_p) with lane-B's linear law (s_lin = P_r - P_p) and
intermediate slopes, all with the +2 knob, on local rows (public-like sigma 6.5). Scratch copies only (tmp dir)."""
import sys, json, shutil, tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = Path('models/release/top5/R1/market')
runs = L.load_runs('market'); SIG = {'price': 6.5, 'volume': 0.5, 'depth': 9.0}
m = json.loads((BASE / 'model.json').read_text())
ds = [s for s in m['structure'] if s['kind'] == 'market_price_desat'][0]
grid, Pinc = np.array(ds['grid']), np.array(ds['P_inc'])
Pr, Pp = ds['P_r'], ds['P_p']
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1]))
def variant(tag, G):
    d = tmp / tag; d.mkdir()
    shutil.copy(BASE / 'predict.py', d / 'predict.py')
    mm = json.loads(json.dumps(m))
    for s in mm['structure']:
        if s['kind'] == 'market_price_desat': s['G'] = [float(v) for v in G]
    (d / 'model.json').write_text(json.dumps(mm))
    return str(d.relative_to(Path.cwd())) if str(d).startswith(str(Path.cwd())) else str(d)
def evalf(folder):
    res = {}
    for name, fn in (('all_t11', lambda r: r['t'] > 10), ('E103L_t41_1150', lambda r: (r['t'] > 40) & (r['t'] <= 1150) & (r['exp'] == 'E103L')),
                     ('W1', lambda r: r['t'] > 1150), ('short_t11', lambda r: (r['t'] > 10) & (r['T'] <= 300))):
        sc = []
        for r in runs:
            p = L.predict(folder, r)['price']; mk = fn(r) & ~np.isnan(r['y']['price'])
            sc.append(1 / (1 + np.abs(p - r['y']['price'])[mk] / SIG['price']))
        res[name] = round(float(np.mean(np.concatenate(sc))), 4)
    return res
print('deployed kinked', evalf(str(BASE)))
for s in (18.77, 21.0, 24.26, 27.0):
    G = np.maximum(Pr - s * grid, Pp) - Pinc
    print('kinked s=%.2f' % s, evalf(variant('k%.0f' % (s * 100), G)))
Glin = Pr + (Pp - Pr) * grid - Pinc
print('laneB linear (P_r->P_p)', evalf(variant('lin', Glin)))
print('no desat (G=0)', evalf(variant('zero', 0 * grid)))
