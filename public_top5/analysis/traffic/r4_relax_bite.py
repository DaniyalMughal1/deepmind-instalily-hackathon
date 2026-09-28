"""Bite of traffic_hold_relax variants on test-like 4,000-step schedules (category_mimic x4 + _runner.schedule):
written fraction per observable, mean |new - base| on written steps, and expected system-equivalent gain under
'truth = new + local residual' (residuals = truth - new on the variant's written local steps, per observable)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4_relax_lab import relax, runs, preds, CTX, sig  # noqa: E402
from r4_mimic_regimes import episodes  # noqa: E402
from r4lab import MOD  # noqa: E402

OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
EPS = episodes()
BASEP = []
for kind, init, sched in EPS:
    rows = MOD.predict(dict(init), list(sched), {})
    BASEP.append({o: np.array([r[o] for r in rows]) for o in OBS4})


def local_resid(fn):
    res = {o: [] for o in OBS4}
    absd = {o: [] for o in OBS4}
    for r, p, c in zip(runs, preds, CTX):
        new = fn(r, p, c)
        for o in OBS4:
            w = new[o] != p[o]
            ok = w & ~np.isnan(r['y'][o])
            res[o].append((r['y'][o] - new[o])[ok])
            absd[o].append(np.abs(new[o] - p[o])[ok])
    return {o: np.concatenate(v) for o, v in res.items()}, {o: float(np.mean(np.concatenate(v))) if len(np.concatenate(v)) else 0 for o, v in absd.items()}


def bite(fn, label):
    resid, labsd = local_resid(fn)
    by = {}
    for (kind, init, sched), p in zip(EPS, BASEP):
        r = {'actions': sched, 'initial': init, 'T': len(sched)}
        new = fn(r, p, None)
        b = by.setdefault(kind, {'n': 0, 'w': {o: 0 for o in OBS4}, 'absd': {o: 0.0 for o in OBS4}, 'gain': 0.0})
        b['n'] += len(sched)
        for o in OBS4:
            w = new[o] != p[o]
            b['w'][o] += int(w.sum())
            if w.any():
                b['absd'][o] += float(np.abs(new[o][w] - p[o][w]).sum())
                rs = resid[o] if len(resid[o]) else np.zeros(1)
                rs = rs[np.linspace(0, len(rs) - 1, min(len(rs), 200)).astype(int)]
                tn = new[o][w][:, None] + rs[None, :]
                g = (1 / (1 + np.abs(new[o][w][:, None] - tn) / sig[o]) - 1 / (1 + np.abs(p[o][w][:, None] - tn) / sig[o])).mean(1)
                b['gain'] += float(g.sum())
    print(f"== {label}  local |new-base| on written: " + ' '.join(f"{o}:{v:.2f}" for o, v in labsd.items())
          + "  local resid MAE: " + ' '.join(f"{o}:{np.mean(np.abs(v)):.2f}" for o, v in resid.items() if len(v)))
    tot_n, tot_g = 0, 0.0
    for k, v in by.items():
        s = f"  {k:12s} wr " + ' '.join(f"{o[0]}{o[-1]}:{v['w'][o]/v['n']:.3f}" for o in OBS4)
        s += " |d| " + ' '.join(f"{v['absd'][o]/max(v['w'][o],1):5.2f}" for o in OBS4)
        s += f"  sys-equiv {v['gain']/v['n']/4:+.4f}"
        print(s)
        if k != 'runner':
            tot_n += v['n']; tot_g += v['gain']
    print(f"  4-category mean sys-equiv {tot_g/tot_n/4:+.4f}")


if __name__ == '__main__':
    bite(relax(), 'speed_load')
    bite(relax(parts=['flow_load'], tau_f=1.0), 'flow_load')
    bite(relax(parts=['drain']), 'drain')
    bite(relax(parts=['speed_load', 'flow_load'], tau_f=1.0), 'speed+flow load')
    bite(relax(parts=['speed_load', 'flow_load', 'drain'], tau_f=1.0), 'speed+flow+drain')
