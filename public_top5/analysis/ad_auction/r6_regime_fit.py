"""B: reach law params fitted for the score on pulse-family rows (E103L early pulses); out-of-run check on P1's pulse."""
import sys, json
sys.path.insert(0, '/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ad')
import numpy as np
from scipy.optimize import minimize
from reach2 import DATA, path, SS, ST

def pulse(d):
    return (d['bid'] >= 4.05 - 1e-9) & (d['cap'] >= 76 - 1e-9) & (d['br'] >= 0.7075 - 1e-9) & (d['br'] <= 0.775 + 1e-9)

def sc(p, d, m):
    return 1 / (1 + np.abs(path(p, d, 0.0)[m] - d['y'][m]) / SS)

TR = [d for d in DATA if d['exp'] == sys.argv[1]] if len(sys.argv) > 1 else [d for d in DATA if d['exp'] == 'E103L']
def neg(lp):
    p = np.exp(lp)
    if p[1] > 3 or p[4] > 500 or p[4] < 2: return 1.0
    return -float(np.mean(np.concatenate([sc(p, d, d['e'] & pulse(d)) for d in TR])))

p0 = [float(ST['par'][k]) for k in ('c', 'g', 'beta', 'kappa', 'tau')]
best = None
for x0 in (p0, [p0[0], p0[1], p0[2], 0.2, 40.0]):
    s = minimize(neg, np.log(x0), method='Nelder-Mead', options=dict(maxfev=800, xatol=1e-4, fatol=1e-6))
    if best is None or s.fun < best.fun: best = s
p = np.exp(best.x).tolist()
for d in DATA:
    m = (d['e'] | d['l']) & pulse(d)
    if m.sum():
        print(d['exp'], 'pulse rows', int(m.sum()), 'base', round(float(np.mean(sc(p0, d, m))), 4), 'fit', round(float(np.mean(sc(p, d, m))), 4))
print('par', np.round(p, 4).tolist())
json.dump({'0.0': p}, open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ad/pulse_%s.json' % (sys.argv[1] if len(sys.argv) > 1 else 'E103L'), 'w'))
