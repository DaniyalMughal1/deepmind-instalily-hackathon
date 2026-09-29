"""R7: local + public-like-schedule evaluation of structure edits on the R5 public-max base (read-only).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/supply_chain/r7_eval.py
Local: score deltas vs base (all rows, t > 1150). Public-like: bite = mean over steps and observables of
min(|variant - base| / sigma, 1) on 4,000-step episodes from public_top5/tools/pubsched.py families, plus the share of rows
changed per observable."""
import copy
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402

BASE = 'models/release/top5/R5/supply_chain'
AN = Path('public_top5/analysis/supply_chain')
RUNS = le.load_runs('supply_chain')
SIG = le.sigmas(RUNS)
OBS = list(SIG)
MOD = le.load(BASE)
for f in ('r5_ret_layer.py', 'r7_ret_bal_layer.py'):
    exec(compile((AN / f).read_text(), f, 'exec'), MOD.__dict__)
MOD._LAYERS['sc_ret_post'] = MOD._make_sc_ret_post()
MOD._LAYERS['sc_ret_bal'] = MOD._make_sc_ret_bal()
MODEL = json.loads(Path(BASE, 'model.json').read_text())
META = json.loads(Path('static/kit_meta.json').read_text())['supply_chain']


def with_layers(layers, retail_a=None, model=None):
    m = copy.deepcopy(model or MODEL)
    ch = m['structure']
    m['structure'] = ch[:-1] + [dict(L) for L in layers] + ch[-1:]
    if retail_a is not None:
        m['structure'][-1]['ops'][0]['a'] = retail_a
    return m


def fc(model, actions, initial):
    with np.errstate(all='ignore'):
        out = MOD.forecast(model, list(actions), dict(initial))
    return {o: np.asarray(out[o], float) for o in OBS}


def local(model, ref, late=1150):
    d_all, d_late = {o: [] for o in OBS}, {o: [] for o in OBS}
    per = {}
    for r in RUNS:
        a, b = fc(model, r['actions'], r['initial']), fc(ref, r['actions'], r['initial'])
        ok = np.isfinite(r['y'][OBS[0]])
        dd = []
        for o in OBS:
            sa = 1 / (1 + np.abs(a[o] - r['y'][o]) / SIG[o])
            sb = 1 / (1 + np.abs(b[o] - r['y'][o]) / SIG[o])
            d = (sa - sb)[ok]
            d_all[o].append(d)
            d_late[o].append(d[r['t'][ok] > late])
            dd.append(d.mean())
        per[r['exp']] = np.mean(dd)
    al = [np.concatenate(d_all[o]).mean() for o in OBS]
    lt = [np.concatenate(d_late[o]).mean() for o in OBS]
    return np.mean(al), al, np.mean(lt), lt, per


EPIS = {}


def episodes(fam, n_ep=24, seed=11):
    key = (fam, n_ep, seed)
    if key not in EPIS:
        rng = np.random.default_rng(seed)
        init = dict(RUNS[0]['initial'])
        eps = []
        for _ in range(n_ep):
            acts = ps.FAMILIES[fam](META, 4000, rng)
            eps.append((acts, init))
        EPIS[key] = eps
    return EPIS[key]


def bite(model, ref, fam, n_ep=24, sig=None):
    sig = sig or SIG
    b, ch = {o: [] for o in OBS}, {o: [] for o in OBS}
    for acts, init in episodes(fam, n_ep):
        a, r = fc(model, acts, init), fc(ref, acts, init)
        for o in OBS:
            d = np.abs(a[o] - r[o])
            b[o].append(np.minimum(d / sig[o], 1).mean())
            ch[o].append((d > 1e-9).mean())
    return np.mean([np.mean(b[o]) for o in OBS]), {o: round(float(np.mean(ch[o])), 3) for o in OBS}


def row(label, model, ref=None, fams=('public_like', 'runner'), n_ep=24):
    ref = ref or MODEL
    al, alo, lt, lto, per = local(model, ref)
    s = '%-30s all %+.5f (%s) late %+.5f (%s)' % (label, al, ' '.join('%+.4f' % x for x in alo), lt,
                                                   ' '.join('%+.4f' % x for x in lto))
    for f in fams:
        bt, ch = bite(model, ref, f, n_ep)
        s += ' | %s bite %.4f ch %s' % (f, bt, ch['inventory_retail'] if ch['inventory_retail'] else ch)
    print(s, ' per', ' '.join('%s %+.4f' % (k, v) for k, v in per.items()), flush=True)


if __name__ == '__main__':
    RP = dict(kind='sc_ret_post', D=27.7, W=1.0)
    row('retpost', with_layers([RP]))
    row('retail x0.55', with_layers([], retail_a=0.55))
    row('retpost + x0.55', with_layers([RP], retail_a=0.55))
    for mode in ('cap', 'set'):
        for slack in (0.0, 20.0):
            if mode == 'set' and slack:
                continue
            row('bal %s slack %g' % (mode, slack), with_layers([dict(kind='sc_ret_bal', MODE=mode, SLACK=slack)]))
