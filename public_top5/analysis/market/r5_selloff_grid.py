"""R5 lane: interest-only sell-off stock on the R4 base (after irdom), full per-instance table incl. W1 and the
unaffected runs: price -= EMA_tau_s(S), S = min(cap, S(1 - 1/tau_out) + r_in z), z = clip((a - b - th)/(1 - th), 0, 1).
Gains at sigma 6.5 on each instance's rows (E102A, E102B whole runs; E103L t787-1150; W1 t>1150). Read-only."""
import itertools
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market'); import r5_harness as H  # noqa: E402


def D(r, r_in, tau_out, cap, tau_s, th=0.5):
    a, b = H.ctrl(r)
    z = np.clip((a - b - th) / (1 - th), 0, 1)
    out, s, d = np.empty(len(z)), 0.0, 0.0
    for i, v in enumerate(z):
        s = min(cap, s * (1 - 1 / tau_out) + r_in * v); d += (s - d) / tau_s; out[i] = d
    return out


INST = {'E102A': lambda r: np.full(r['T'], r['exp'] == 'E102A'), 'E102B': lambda r: np.full(r['T'], r['exp'] == 'E102B'),
        'E103L': lambda r: (r['exp'] == 'E103L') & (r['t'] > 786) & (r['t'] <= 1150),
        'W1': lambda r: r['t'] > 1150, 'ALL': lambda r: np.ones(r['T'], bool)}


def gain(prm, maskfn):
    num, den = 0.0, 0
    for r in H.RUNS:
        m = maskfn(r) & ~np.isnan(r['y']['price'])
        if not m.any():
            continue
        b = H.BASE_OUT[r['run_id']]['price']; y = r['y']['price']
        g = 1 / (1 + np.abs(b - D(r, *prm) - y) / 6.5) - 1 / (1 + np.abs(b - y) / 6.5)
        num += float(g[m].sum()); den += int(m.sum())
    return num / den


if __name__ == '__main__':
    rows = []
    for prm in itertools.product((0.3, 0.5, 0.8), (20, 35, 50, 75, 100, 150), (6.0, 10.0, 15.0), (3.0, 5.0, 10.0)):
        g = {k: gain(prm, f) for k, f in INST.items()}
        rows.append((prm, g))
    rows.sort(key=lambda x: -min(x[1]['E102A'], x[1]['E102B'], x[1]['E103L']) - x[1]['W1'])
    for prm, g in rows[:25]:
        print(prm, ' '.join(f'{k}:{v:+.4f}' for k, v in g.items()))
