"""Local score (all rows / late rows / W2 fresh reset) for publicly scored versions -> local-vs-public mapping."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le

SYS = sys.argv[1]
VERS = sys.argv[2:]
runs = le.load_runs(SYS)
sig = le.sigmas(runs)
print('sigma', sig)


class Pers:
    pass


def pred(folder, r):
    if folder == 'persistence':
        return {o: np.full(r['T'], float(r['initial'][o])) for o in r['y']}
    return le.predict(folder, r)


for f in VERS:
    S = {o: [] for o in sig}
    L = {o: [] for o in sig}
    W = {o: [] for o in sig}
    per = []
    for r in runs:
        p = pred(f, r)
        sc = le.step_scores(p, r, sig)
        for o in sc:
            ok = ~np.isnan(sc[o])
            S[o].append(sc[o][ok])
            L[o].append(sc[o][ok & (r['t'] > 1150)])
            if 'W2' in r['exp']:
                W[o].append(sc[o][ok])
        per.append(np.nanmean([np.nanmean(v) for v in sc.values()]))
    fm = lambda D: {o[:6]: round(float(np.mean(np.concatenate(v))), 4) if sum(len(x) for x in v) else None for o, v in D.items()}
    allm = np.mean([np.mean(np.concatenate(v)) for v in S.values()])
    latem = np.mean([np.mean(np.concatenate(v)) for v in L.values()])
    print(f"{f:55s} all {allm:.4f} {fm(S)} late {latem:.4f} {fm(L)} W2 {fm(W)} runmean {np.mean(per):.4f}")
