"""Lagged pacing effect on conversions: conv * (1 - c * EMA_tau(1 - f)); per-run gains."""
import sys
import numpy as np
exec(open('public_top5/analysis/ad_auction/pacing.py').read().split("print('spend replica ok')")[0])


def ema(x, tau):
    out = np.empty_like(x)
    s = 0.0
    a = 1.0 / tau
    for i, v in enumerate(x):
        s += (v - s) * a
        out[i] = s
    return out


def gains(c, tau):
    res = {}
    allb, alln = [], []
    for R in rows:
        r = R['run']
        cv, y = R['p']['conversions'], r['y']['conversions']
        z = cv * (1 - c * ema(1 - R['f'], tau))
        sb = 1 / (1 + np.abs(cv - y) / sig['conversions'])
        sn = 1 / (1 + np.abs(z - y) / sig['conversions'])
        ok = ~np.isnan(sb)
        res[r['exp']] = float(np.mean(sn[ok]) - np.mean(sb[ok]))
        if r['exp'] == 'E103L':
            m = ok & (r['t'] > 1150)
            res['late'] = float(np.mean(sn[m]) - np.mean(sb[m]))
        allb.append(sb[ok]); alln.append(sn[ok])
    res['pooled'] = float(np.mean(np.concatenate(alln)) - np.mean(np.concatenate(allb)))
    return res


for tau in (1, 5, 10, 20, 40):
    for c in (0.25, 0.5, 1.0):
        g = gains(c, tau)
        print(f"tau {tau:3d} c {c:.2f} " + ' '.join(f"{k}:{v:+.4f}" for k, v in g.items()))
