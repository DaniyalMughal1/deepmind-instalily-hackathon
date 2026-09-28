"""R4: local scores of the built R4 candidate folders vs the R3 public-max base (read-only). System delta over all rows and
late rows (t > 1150), per-observable deltas, per-run system deltas, and a jackknife over runs (min over leave-one-run-out)."""
import sys

sys.path.insert(0, 'public_top5/tools')
import numpy as np  # noqa: E402
import localeval as le  # noqa: E402

BASE = 'models/release/top5/R3/supply_chain'
C = 'models/release/top5/cand4/supply_chain/'
CANDS = sys.argv[1:] or ['r4_ship_tput', 'r4_sup_drain', 'r4_retail_x055', 'r4_ship_floor']
runs = le.load_runs('supply_chain')
sig = le.sigmas(runs)
OBS = list(sig)


def rows(folder):
    out = []
    for r in runs:
        sc = le.step_scores(le.predict(folder, r), r, sig)
        ok = np.isfinite(r['y'][OBS[0]])
        out.append((r['exp'], r['t'][ok], {o: sc[o][ok] for o in OBS}))
    return out


B = rows(BASE)
print('base: all %.4f | %s' % (np.mean([np.concatenate([x[2][o] for x in B]).mean() for o in OBS]),
                              ' '.join('%s %.4f' % (o[:8], np.concatenate([x[2][o] for x in B]).mean()) for o in OBS)))
for c in CANDS:
    V = rows(C + c)
    d = {o: np.concatenate([v[2][o] - b[2][o] for v, b in zip(V, B)]) for o in OBS}
    t = np.concatenate([b[1] for b in B])
    ds = np.mean([d[o] for o in OBS], axis=0)
    per = {b[0]: np.mean([(v[2][o] - b[2][o]).mean() for o in OBS]) for v, b in zip(V, B)}
    ex = np.concatenate([[b[0]] * len(b[1]) for b in B])
    jk = [ds[ex != e].mean() for e in per]
    print('%-16s all %+.5f late %+.5f | %s | jackknife min %+.5f | per-run %s' % (
        c, ds.mean(), ds[t > 1150].mean(), ' '.join('%s %+.4f' % (o[:8], d[o].mean()) for o in OBS), min(jk),
        ' '.join('%s %+.4f' % kv for kv in per.items())))
