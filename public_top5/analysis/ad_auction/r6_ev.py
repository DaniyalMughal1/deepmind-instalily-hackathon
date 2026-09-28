"""Scratch evaluator: per-obs / per-run / per-segment scores at public-like sigma (k x local)."""
import sys, json
from pathlib import Path
ROOT = Path('<repo>')
sys.path.insert(0, str(ROOT / 'public_top5/tools'))
import numpy as np
import localeval as le

K = 0.2844
runs = le.load_runs('ad_auction')
sig = le.sigmas(runs)
PS = {o: sig[o] * K for o in sig}


def scores(folder, runs=runs, ps=PS):
    out = []
    for r in runs:
        p = le.predict(str(ROOT / folder) if not folder.startswith('/') else folder, r)
        sc = {o: 1.0 / (1.0 + np.abs(p[o] - r['y'][o]) / ps[o]) for o in r['y']}
        out.append((r, p, sc))
    return out


def summary(res, late=1150):
    tab = {}
    for sel in ('all', 'late', 'early'):
        row = {}
        for o in PS:
            v = []
            for r, p, sc in res:
                m = ~np.isnan(sc[o])
                if sel == 'late':
                    m &= r['t'] > late
                elif sel == 'early':
                    m &= r['t'] <= late
                v.append(sc[o][m])
            v = np.concatenate(v)
            row[o] = (round(float(v.mean()), 4) if len(v) else None, len(v))
        tab[sel] = row
    return tab


if __name__ == '__main__':
    fs = sys.argv[1:]
    R = [scores(f) for f in fs]
    for f, res in zip(fs, R):
        print(f.split('/')[-1], json.dumps(summary(res)))
        print('   per run', {r['exp']: {o: round(float(np.nanmean(sc[o])), 4) for o in sc} for r, p, sc in res})
    if len(R) == 2:
        # delta per run per obs
        for (r, p0, s0), (_, p1, s1) in zip(R[0], R[1]):
            d = {o: round(float(np.nansum(s1[o] - s0[o])), 2) for o in s0}
            dl = {o: round(float(np.nansum((s1[o] - s0[o])[r['t'] > 1150])), 2) for o in s0}
            print('  sum delta', r['exp'], d, 'late', dl)
