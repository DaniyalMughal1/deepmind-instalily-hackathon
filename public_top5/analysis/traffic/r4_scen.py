"""Scenario analysis on test-like schedules: expected system-equivalent gain of a variant over the R3 base under
explicit truth hypotheses on the written steps (truth = f(new, base)). Sigma = local sigma (public sigma may be smaller)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4_relax_bite import EPS, BASEP  # noqa: E402
from r4lab import sig  # noqa: E402

OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')


def scen(fn, label, hyps):
    NEW = []
    for (kind, init, sched), p in zip(EPS, BASEP):
        NEW.append(fn({'actions': sched, 'initial': init, 'T': len(sched)}, p, None))
    for hname, tf in hyps.items():
        by = {}
        for (kind, init, sched), p, new in zip(EPS, BASEP, NEW):
            d = by.setdefault(kind, [0, 0.0])
            d[0] += len(sched)
            for o in OBS4:
                w = new[o] != p[o]
                if not w.any():
                    continue
                t = tf(o, new[o][w], p[o][w])
                d[1] += float((1 / (1 + np.abs(new[o][w] - t) / sig[o]) - 1 / (1 + np.abs(p[o][w] - t) / sig[o])).sum())
        n4 = sum(v[0] for k, v in by.items() if k != 'runner')
        g4 = sum(v[1] for k, v in by.items() if k != 'runner') / n4 / 4
        print(f"{label:22s} {hname:34s} " + ' '.join(f"{k[:5]} {v[1]/v[0]/4:+.4f}" for k, v in by.items()) + f" | 4cat {g4:+.4f}")


HYPS = {
    'truth=new': lambda o, n, b: n,
    'truth=new, flows*0.8': lambda o, n, b: n * 0.8 if o.startswith('flow') else n,
    'truth=new, flows*0.6': lambda o, n, b: n * 0.6 if o.startswith('flow') else n,
    'truth=new, flows*1.2, speeds-3': lambda o, n, b: n * 1.2 if o.startswith('flow') else n - 3,
    'truth=new+/-3 (speed) +/-2 (flow)': lambda o, n, b: n + np.where(np.arange(len(n)) % 2, 1, -1) * (2 if o.startswith('flow') else 3),
    'truth=midpoint(new,base)': lambda o, n, b: 0.5 * (n + b),
    'truth=0.25 new + 0.75 base': lambda o, n, b: 0.25 * n + 0.75 * b,
    'truth=base': lambda o, n, b: b,
}

if __name__ == '__main__':
    from r4_starve import starve
    from r4_relax_lab import relax
    scen(starve(), 'starve all', HYPS)
    scen(starve(speeds=False, flows_starved=True, flows_other=False), 'starve cap-flow only', HYPS)
    scen(relax(parts=['speed_load', 'flow_load', 'drain'], tau_f=1.0), 'relax all', HYPS)
