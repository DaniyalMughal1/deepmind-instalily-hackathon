"""R6: local evaluation of in-memory structure edits on the R5 public-max base (read-only). Execs layer sources from this
folder into the base predict module, so the candidate folder need not exist yet.
  .venv/bin/python public_top5/analysis/supply_chain/r6_eval.py
"""
import copy
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402

BASE = 'models/release/top5/R5/supply_chain'
AN = Path('public_top5/analysis/supply_chain')
RUNS = le.load_runs('supply_chain')
SIG = le.sigmas(RUNS)
OBS = list(SIG)
MOD = le.load(BASE)
for f in ('r5_ret_layer.py', 'r6_supmid_layer.py'):
    exec(compile((AN / f).read_text(), f, 'exec'), MOD.__dict__)
MODEL = json.loads(Path(BASE, 'model.json').read_text())


def with_layers(layers, retail_a=None, model=None):
    m = copy.deepcopy(model or MODEL)
    ch = m['structure']
    m['structure'] = ch[:-1] + [dict(L) for L in layers] + ch[-1:]
    if retail_a is not None:
        m['structure'][-1]['ops'][0]['a'] = retail_a
    return m


def preds(model, run):
    with np.errstate(all='ignore'):
        out = MOD.forecast(model, list(run['actions']), dict(run['initial']))
    return {o: np.asarray(out[o], float) for o in OBS}


def table(model, ref, label, late=1150, seg=None):
    rows = []
    for r in RUNS:
        a, b = preds(model, r), preds(ref, r)
        ok = np.isfinite(r['y'][OBS[0]])
        for o in OBS:
            sa = 1 / (1 + np.abs(a[o] - r['y'][o]) / SIG[o])
            sb = 1 / (1 + np.abs(b[o] - r['y'][o]) / SIG[o])
            rows.append((r['exp'], o, r['t'][ok], (sa - sb)[ok]))
    def agg(sel):
        tot = []
        for o in OBS:
            v = np.concatenate([d[sel(e, t)] for (e, oo, t, d) in rows if oo == o])
            tot.append(v.mean() if len(v) else 0.0)
        return np.mean(tot), tot
    al, alo = agg(lambda e, t: np.ones(len(t), bool))
    lt, lto = agg(lambda e, t: t > late)
    out = '%-34s all %+.5f (%s) | late %+.5f (%s)' % (label, al, ' '.join('%+.4f' % x for x in alo), lt, ' '.join('%+.4f' % x for x in lto))
    if seg:
        s, so = agg(lambda e, t: (e == 'E103L') & (t >= seg[0]) & (t <= seg[1]))
        out += ' | seg %d-%d %+.4f sup %+.4f' % (seg[0], seg[1], s, so[1])
    print(out)
    return al, lt


if __name__ == '__main__':
    CAP = MODEL['structure'][0]['cap']
    base = MODEL
    SM = dict(kind='sc_sup_mid', cap=CAP)
    table(with_layers([SM]), base, 'sup_mid default', seg=(1316, 1390))
    for kd in (0.15, 0.2, 0.25, 0.3):
        for g in (8.0, 12.0, 16.0):
            table(with_layers([dict(SM, K_D=kd, G=g)]), base, 'sup_mid K_D %.2f G %.0f' % (kd, g), seg=(1316, 1390))
