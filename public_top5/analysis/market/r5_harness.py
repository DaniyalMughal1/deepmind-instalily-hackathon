"""R5 lane harness (read-only): base outputs of the R4 public-max market model on every local run, plus helpers to
score an in-memory price/volume correction per run and per segment at public-like sigma (price 6.5, volume 0.5,
depth 9). Import from other r4_*.py scripts; running it prints the base table."""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import localeval as L  # noqa: E402

BASE = 'models/release/top5/R4/market'
SIG = {'price': 6.5, 'volume': 0.5, 'depth': 9.0}
RUNS = L.load_runs('market')


def _mod(folder):
    spec = importlib.util.spec_from_file_location('r4h_' + str(abs(hash(folder))), str(ROOT / folder / 'predict.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


BMOD = _mod(BASE)
BMODEL = json.loads((ROOT / BASE / 'model.json').read_text())


def ctrl(run):
    a = np.clip(np.array([float(x['interest_rate']) for x in run['actions']]), 0, .1) / .1
    b = np.clip(np.array([float(x['transaction_tax']) for x in run['actions']]), 0, .05) / .05
    return a, b


def base_out(run):
    return BMOD.forecast(BMODEL, list(run['actions']), dict(run['initial']))


BASE_OUT = {r['run_id']: {k: np.asarray(v, float) for k, v in base_out(r).items()} for r in RUNS}


def score(pred, run, obs, mask=None):
    y = run['y'][obs]
    m = ~np.isnan(y) if mask is None else (~np.isnan(y) & mask)
    return float(np.mean(1 / (1 + np.abs(pred[m] - y[m]) / SIG[obs]))) if m.any() else float('nan')


SEGS = (('short', lambda r: np.ones(r['T'], bool) if r['T'] <= 300 else np.zeros(r['T'], bool)),
        ('E103L<=800', lambda r: (r['t'] <= 800) if r['exp'] == 'E103L' else np.zeros(r['T'], bool)),
        ('E103L801-1150', lambda r: (r['t'] > 800) & (r['t'] <= 1150) if r['exp'] == 'E103L' else np.zeros(r['T'], bool)),
        ('W1', lambda r: (r['t'] > 1150)))


def compare(fn, obs='price', verbose=True, tag=''):
    """fn(run, base_out_dict) -> new array for obs. Returns dict of deltas (per run, per segment, pooled)."""
    res, pooled_b, pooled_c = {}, [], []
    for r in RUNS:
        b = BASE_OUT[r['run_id']][obs]
        c = np.asarray(fn(r, BASE_OUT[r['run_id']]), float)
        y = r['y'][obs]; m = ~np.isnan(y)
        sb = 1 / (1 + np.abs(b - y) / SIG[obs]); sc = 1 / (1 + np.abs(c - y) / SIG[obs])
        pooled_b.append(sb[m]); pooled_c.append(sc[m])
        res[r['exp']] = float(np.mean(sc[m]) - np.mean(sb[m]))
        for name, f in SEGS:
            mk = f(r) & m
            if mk.any():
                res.setdefault('seg', {}).setdefault(name, [0.0, 0])
                res['seg'][name][0] += float(np.sum(sc[mk] - sb[mk])); res['seg'][name][1] += int(mk.sum())
    seg = {k: round(v[0] / v[1], 4) for k, v in res.pop('seg').items()}
    pooled = float(np.mean(np.concatenate(pooled_c)) - np.mean(np.concatenate(pooled_b)))
    out = {'pooled': round(pooled, 4), 'per_run': {k: round(v, 4) for k, v in res.items()}, 'seg': seg}
    if verbose:
        print(f'{tag:40s} pooled {pooled:+.4f} | ' + ' '.join(f'{k}:{v:+.4f}' for k, v in out['per_run'].items()) +
              ' | ' + ' '.join(f'{k}:{v:+.4f}' for k, v in seg.items()))
    return out


if __name__ == '__main__':
    for r in RUNS:
        o = BASE_OUT[r['run_id']]
        print(r['exp'], r['T'], {k: round(score(o[k], r, k), 4) for k in SIG})
