import sys
sys.path.insert(0, 'public_top5/analysis/ad_auction')
from r4_conv_model import *
th = np.load(sys.argv[1])
DP = prep_data('pred')
F = 'models/release/top5/R3/ad_auction'
for lam in (0.0, 0.5, 0.7, 0.85, 1.0):
    res = {}
    for run in DP:
        r = run['r']; g = np.clip(gm(th, run), 0, 15); b = le.predict(F, r)['conversions']
        p = lam * g + (1 - lam) * b
        y = r['y']['conversions']; ok = ~np.isnan(y)
        sc = 1 / (1 + np.abs(p - y)[ok] / PSIG['conversions'])
        res[r['exp']] = sc.mean()
        if r['exp'] == 'E103L':
            res['late'] = sc[r['t'][ok] > 1150].mean()
    print(lam, {k: round(float(v), 4) for k, v in res.items()})
