"""Calibrate the r4 bite estimator against known public deltas: R2 -> R3 (TR-S1 ovg speeds, public +0.0137) and
st4 -> R2 (st7 V0 flows, public +0.0107). Estimator = 4-category mean of the expected gain under
'truth = new + local residual of new on its written local steps'."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402
from r4_mimic_regimes import episodes  # noqa: E402

OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
EPS = episodes()


def pred_eps(folder):
    m = LE.load(folder)
    out = []
    for kind, init, sched in EPS:
        rows = m.predict(dict(init), list(sched), {})
        out.append({o: np.array([r[o] for r in rows]) for o in OBS4})
    return out


def est(old, new, label):
    po = [LE.predict(old, r) for r in runs]
    pn = [LE.predict(new, r) for r in runs]
    resid, loc = {o: [] for o in OBS4}, {o: [0.0, 0] for o in OBS4}
    for r, a, b in zip(runs, po, pn):
        for o in OBS4:
            w = (a[o] != b[o]) & ~np.isnan(r['y'][o])
            resid[o].append((r['y'][o] - b[o])[w])
            loc[o][0] += float((1 / (1 + np.abs(b[o][w] - r['y'][o][w]) / sig[o]) - 1 / (1 + np.abs(a[o][w] - r['y'][o][w]) / sig[o])).sum())
            loc[o][1] += int(w.sum())
    resid = {o: np.concatenate(v) for o, v in resid.items()}
    tot_local = sum(v[0] for v in loc.values()) / sum(r['T'] for r in runs) / 4
    EO, EN = pred_eps(old), pred_eps(new)
    by = {}
    for (kind, init, sched), a, b in zip(EPS, EO, EN):
        d = by.setdefault(kind, [0, 0.0, 0.0])
        d[0] += len(sched)
        for o in OBS4:
            w = a[o] != b[o]
            if not w.any() or not len(resid[o]):
                continue
            rs = resid[o][np.linspace(0, len(resid[o]) - 1, min(len(resid[o]), 200)).astype(int)]
            tn = b[o][w][:, None] + rs[None, :]
            g = (1 / (1 + np.abs(b[o][w][:, None] - tn) / sig[o]) - 1 / (1 + np.abs(a[o][w][:, None] - tn) / sig[o])).mean(1)
            d[1] += float(g.sum())
            # pessimistic: truth = midpoint of old and new (half the change is right)
            tm = 0.5 * (a[o][w] + b[o][w])
            d[2] += float((1 / (1 + np.abs(b[o][w] - tm) / sig[o]) - 1 / (1 + np.abs(a[o][w] - tm) / sig[o])).sum())
    n4 = sum(v[0] for k, v in by.items() if k != 'runner')
    g4 = sum(v[1] for k, v in by.items() if k != 'runner') / n4 / 4
    print(f"{label:34s} local all {tot_local:+.4f} | " + ' '.join(f"{k[:5]} {v[1]/v[0]/4:+.4f}" for k, v in by.items()) + f" | 4cat {g4:+.4f}")
    return g4


if __name__ == '__main__':
    est('models/release/top5/R2/traffic', 'models/release/top5/R3/traffic', 'R2->R3 TR-S1 ovg (pub +0.0137)')
    est('models/release/st4/traffic', 'models/release/top5/R2/traffic', 'st4->R2 st7 V0 flows (pub +0.0107)')
