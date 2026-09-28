"""R5 lane (copy of r4_selloff_loro on the R4 base): leave-one-instance-out check of the R3-lane interest-only sell-off stock (price -= EMA_tau_s(S),
S = min(cap, S(1 - 1/tau_out) + r_in z), z = clip((a - b - 0.5)/0.5, 0, 1)) on the R4 base (after irdom). The three interest-only
instances are E102A, E102B and E103L (t 787-1150); W1 is scored separately. The grid is the R3 lane's. Read-only."""
import itertools
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market'); import r5_harness as H  # noqa: E402

GRID = list(itertools.product((0.3, 0.5, 0.7), (50, 100, 200, 400), (10.0, 15.0), (5.0, 10.0)))


def D(r, r_in, tau_out, cap, tau_s):
    a, b = H.ctrl(r)
    z = np.clip((a - b - 0.5) / 0.5, 0, 1)
    out, s, d = np.empty(len(z)), 0.0, 0.0
    for i, v in enumerate(z):
        s = min(cap, s * (1 - 1 / tau_out) + r_in * v); d += (s - d) / tau_s; out[i] = d
    return out


INST = {'E102A': lambda r: np.full(r['T'], r['exp'] == 'E102A'), 'E102B': lambda r: np.full(r['T'], r['exp'] == 'E102B'),
        'E103L': lambda r: (r['exp'] == 'E103L') & (r['t'] > 786) & (r['t'] <= 1150)}
W1 = lambda r: r['t'] > 1150  # noqa: E731
CACHE = {}


def gain(prm, maskfn):
    num, den = 0.0, 0
    for r in H.RUNS:
        m = maskfn(r) & ~np.isnan(r['y']['price'])
        if not m.any():
            continue
        key = (r['run_id'], prm)
        if key not in CACHE:
            CACHE[key] = D(r, *prm)
        b = H.BASE_OUT[r['run_id']]['price']; y = r['y']['price']
        g = 1 / (1 + np.abs(b - CACHE[key] - y) / 6.5) - 1 / (1 + np.abs(b - y) / 6.5)
        num += float(g[m].sum()); den += int(m.sum())
    return num / den


for held in INST:
    train = [k for k in INST if k != held]
    best = max(GRID, key=lambda p: np.mean([gain(p, INST[k]) for k in train]))
    print(f'held {held}: best-on-others {best} train {np.mean([gain(best, INST[k]) for k in train]):+.4f} HELD {gain(best, INST[held]):+.4f} W1 {gain(best, W1):+.4f}')
