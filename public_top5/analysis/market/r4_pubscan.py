"""R4 lane: fast public-consistency scan. Caches the 40 synthetic episodes + base variant prices (st2, st6) per family,
then scores many truth candidates: model-A-type laws with shifted r-level / slope / slow-recovery, against the observed
public price deltas (desat +0.0312, +2 +0.0126, +4 -0.0054). Read-only (cache in scratchpad)."""
import pickle as _pk  # noqa: F401  (scratch analysis only; never in a candidate)
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/analysis/market')
import r4_pubconsist as PC  # noqa: E402
import r4_truths as TR  # noqa: E402

SCR = Path('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/mk')


def cache(family):
    f = SCR / f'eps_{family}.npz'
    if f.exists():
        d = np.load(f, allow_pickle=True)
        return list(d['eps']), d['st2'], d['st6']
    eps = PC.episodes(family)
    st2, st6 = [], []
    for kind, acts, y0 in eps:
        V = PC.variant_prices(acts, y0)
        st2.append(V['st2']); st6.append(V['st6'])
    st2, st6 = np.array(st2), np.array(st6)
    E = np.empty(len(eps), dtype=object)
    for i, e in enumerate(eps):
        E[i] = e
    np.savez(f, eps=E, st2=st2, st6=st6)
    return eps, st2, st6


def S(p, y):
    return (1 / (1 + np.abs(p - y) / 6.5)).mean()


def implied(truths, eps, st2, st6):
    d = {'lvl': [], 'desat': [], '+2': [], '+4': []}
    for i, T in enumerate(truths):
        s2, s6, s62, s64 = S(st2[i], T), S(st6[i], T), S(st6[i] + 2, T), S(st6[i] + 4, T)
        d['lvl'].append(s62); d['desat'].append(s6 - s2); d['+2'].append(s62 - s6); d['+4'].append(s64 - s6)
    return {k: round(float(np.mean(v)), 4) for k, v in d.items()}


if __name__ == '__main__':
    P = TR.params()
    for fam in sys.argv[1:] or ['mimic']:
        eps, st2, st6 = cache(fam)
        print(fam, 'episodes', len(eps))
        base = P['A']
        for dPr in (0.0, 2.0, 3.0, 4.0, 5.0):
            for sf in (1.0, 1.15):
                Q = dict(base); Q['Pr'] = base['Pr'] + dPr; Q['s1'] = base['s1'] * sf
                T = [TR.sim(Q, acts, y0) for kind, acts, y0 in eps]
                print(f'  A Pr+{dPr} s1x{sf}', implied(T, eps, st2, st6), flush=True)
        print('  OBSERVED desat +0.0312, +2 +0.0126, +4 -0.0054')
