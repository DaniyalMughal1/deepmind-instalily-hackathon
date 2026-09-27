"""Base speed loss by regime (local runs), with late / W2 split. loss = 1 - score, averaged over the regime rows."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from speedlab import *  # noqa

base_mod = LE.load(BASE)
gate = [s for s in base_mod._MODEL['structure'] if s['kind'] == 'traffic_empty_gate'][0]
# reuse the gate's masks by re-running its logic
def gate_masks(actions):
    n = len(actions)
    ramp = np.array([a['ramp_metering'] for a in actions]); sg = np.array([a['signal_timing'] for a in actions])
    closed = ramp <= 1e-9
    fresh = np.cumprod(closed).astype(bool)
    out = {}
    for k, share in (('a', sg), ('b', 1 - sg)):
        credit = np.minimum(1.0, share / 0.5)
        dr = np.zeros(n, bool); clock = 0.0
        for t in range(n):
            clock = clock + credit[t] if closed[t] else 0.0
            dr[t] = closed[t] and clock >= 50
        out[k] = (fresh, dr & ~fresh)
    return out

tab = {}
for r, p, c in zip(runs, preds, CTX):
    A = c['A']; ramp = A[:, C.index('ramp_metering')]; sg = A[:, C.index('signal_timing')]
    q2 = c['q2']; since = c['since']
    gm = gate_masks(r['actions'])
    over = q2 > DEP['kappa'] * np.minimum(sg, 1 - sg)
    for o, k in (('speed_a', 'a'), ('speed_b', 'b')):
        fresh, dr = gm[k]
        reg = np.where(fresh, 'fresh', np.where(dr, 'drained', np.where(ramp <= 1e-9, 'draining',
              np.where(since < 25, 'load_trans', np.where(over, 'load_over', np.where(c['m'], 'load_qual', 'load_other'))))))
        s = score_rows(p[o], r, o)
        grp = 'W2' if r['exp'].startswith('W2') else ('late' if False else 'hist')
        for g in np.unique(reg):
            sel = reg == g
            for tag, ss in (('all', sel), ('late', sel & (r['t'] > 1150)), ('W2', sel if r['exp'].startswith('W2') else sel & False)):
                if ss.sum():
                    d = tab.setdefault((g, tag), [0, 0.0, 0.0])
                    d[0] += int(ss.sum()); d[1] += float(np.nansum(1 - s[ss])); d[2] += float(np.nansum(np.abs(p[o][ss] - r['y'][o][ss])))
tot = sum(v[1] for (g, t), v in tab.items() if t == 'all')
print(f"{'regime':12s} {'tag':5s} {'n':>5s} {'meanloss':>8s} {'MAE':>6s} {'share_of_loss':>12s}")
for (g, t), v in sorted(tab.items()):
    print(f"{g:12s} {t:5s} {v[0]:5d} {v[1]/v[0]:8.3f} {v[2]/v[0]:6.2f} {v[1]/tot if t=='all' else float('nan'):12.3f}")
