"""Shared helpers for supply_chain lane analysis: evaluate in-memory model.json edits on local runs (read-only)."""
import copy
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402

BASE = 'models/release/top5/R2/supply_chain'
RUNS = le.load_runs('supply_chain')
SIG = le.sigmas(RUNS)
MOD = le.load(BASE)
MODEL = json.loads(Path(BASE, 'model.json').read_text())
OBS = list(SIG)


def variant(edit_fn):
    m = copy.deepcopy(MODEL)
    edit_fn(m)
    return m


def preds(model, run):
    with np.errstate(all='ignore'):
        out = MOD.forecast(model, list(run['actions']), dict(run['initial']))
    return {o: np.asarray(out[o], float) for o in OBS}


def scores(model, sel=None):
    """Per run and observable: mean score arrays over selected rows. sel(run) -> bool mask."""
    res = {}
    for r in RUNS:
        p = preds(model, r)
        ok = np.isfinite(r['y'][OBS[0]])
        m = ok & (sel(r) if sel else True)
        res[r['exp']] = {o: 1 / (1 + np.abs(p[o][m] - r['y'][o][m]) / SIG[o]) for o in OBS}
    return res


def summary(model, ref, label, sel=None):
    a, b = scores(model, sel), scores(ref, sel)
    line = []
    tot = {o: [np.concatenate([a[e][o] for e in a]), np.concatenate([b[e][o] for e in b])] for o in OBS}
    sysd = np.mean([tot[o][0].mean() - tot[o][1].mean() for o in OBS])
    parts = ' '.join('%s %+.4f' % (o[:8], tot[o][0].mean() - tot[o][1].mean()) for o in OBS)
    per = ' '.join('%s %+.4f' % (e, np.mean([a[e][o].mean() - b[e][o].mean() for o in OBS]) if len(a[e][OBS[0]]) else 0.0) for e in a)
    print('%-28s sys %+.5f | %s | per-run(sys) %s' % (label, sysd, parts, per))
    return sysd
