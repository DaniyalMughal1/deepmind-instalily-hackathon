"""R9 checks for cand9 social folders (vs the R8 public-max base):
  parity   r9_kEc037's soc_r9_srcx with kEc = kE is bit-identical to R8 (local runs + public-like episodes);
           r9_srcx_sim reproduces every candidate folder on the local runs
  scores   folder predictions on local runs, deltas vs R8 (x1e4) at local sigma, 0.5 x and 0.22 x local:
           train = E103L t<=1150, late = W1 continuation t>1150 (out-of-time), e101 / p1 = out-of-run with incentive,
           noinc = E102A/B + W2 (out-of-run, no incentive), other = all non-E103L runs, all
  runtime  worst wall time of predict() per 4,000-step public-like episode (12 episodes)
  source   forbidden strings in predict.py
Usage: r9_check.py"""
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

R8 = 'models/release/top5/R8/social_contagion'
C = 'models/release/top5/cand9/social_contagion/'
NAMES = ['r9_k1c030', 'r9_kEc037', 'r9_k1c030_k1w041']
META = json.load(open('static/kit_meta.json'))['social_contagion']
runs = le.load_runs('social_contagion')
OBS = S.OBS


def preds(mod, acts_list, y0s):
    out = []
    for acts, y0 in zip(acts_list, y0s):
        rows = mod.predict({'adopters_a': float(y0[0]), 'adopters_b': float(y0[1])}, list(acts), {})
        out.append(np.array([[r[o] for o in OBS] for r in rows]))
    return out


def score(P, k):
    acc = {}
    for r, p in zip(runs, P):
        Y = np.column_stack([r['y'][o] for o in OBS])
        Sc = 1 / (1 + np.abs(p - Y) / (k * S.SIG[None, :]))
        for key, m in S.masks(r).items():
            ok = m & ~np.isnan(Sc[:, 0])
            acc.setdefault(key, []).append(Sc[ok])
    return {key: float(np.mean(np.vstack(v))) for key, v in acc.items() if sum(len(x) for x in v)}


if __name__ == '__main__':
    acts_loc = [r['actions'] for r in runs]
    y0_loc = [[r['initial'][o] for o in OBS] for r in runs]
    rng = np.random.default_rng(99)
    acts_pub, y0_pub = [], []
    for kind in ('sustained', 'order', 'recovery', 'composition'):
        for _ in range(3):
            acts_pub.append(ps.public_like(META, 4000, rng, kind))
            y0_pub.append(list(rng.normal(S.M['y0_mu'], S.M['y0_sd'])))
    base = le.load(R8)
    B_loc, B_pub = preds(base, acts_loc, y0_loc), preds(base, acts_pub, y0_pub)
    # parity of the new layer at kEc = kE
    mod = le.load(C + 'r9_kEc037')
    m = json.loads(Path(C + 'r9_kEc037', 'model.json').read_text())
    m['structure'][-1]['theta']['kEc'] = m['structure'][-1]['theta']['kE']
    mod._MODEL = m
    d = max(float(np.max(np.abs(a - b))) for a, b in zip(preds(mod, acts_loc + acts_pub, y0_loc + y0_pub), B_loc + B_pub))
    print('parity soc_r9_srcx(kEc=kE) vs R8 max|d| =', d)
    mod._MODEL = None   # le.load caches the module: reload model.json from disk for the scored run below
    bases = {k: score(B_loc, k) for k in (1.0, 0.5, 0.22)}
    for n in NAMES:
        f = C + n
        mod = le.load(f)
        P_loc = preds(mod, acts_loc, y0_loc)
        th = json.loads(Path(f, 'model.json').read_text())['structure'][-1]['theta']
        simd = max(float(np.max(np.abs(S.pred(th, U, y0) - p))) for (r, U, Y, y0), p in zip(S.DATA, P_loc))
        t_max = 0.0
        for acts, y0 in zip(acts_pub, y0_pub):
            t0 = time.perf_counter()
            mod.predict({'adopters_a': float(y0[0]), 'adopters_b': float(y0[1])}, list(acts), {})
            t_max = max(t_max, time.perf_counter() - t0)
        src = Path(f, 'predict.py').read_text()
        bad = [s for s in ('print(', 'pickle.', 'sklearn', 'joblib', 'subprocess', 'np.NaN', 'np.float_') if s in src]
        bad += re.findall(r"open\([^)]*['\"]w['\"]", src)
        print(f'{n}: sim-vs-folder max|d| {simd:.2e}  runtime worst {t_max:.3f}s/4000 steps  forbidden {bad or "none"}')
        for k in (1.0, 0.5, 0.22):
            s = score(P_loc, k)
            print(f'   k={k:<4}', {kk: round(1e4 * (s[kk] - bases[k][kk])) for kk in s}, flush=True)
    t_max = 0.0
    for acts, y0 in zip(acts_pub, y0_pub):
        t0 = time.perf_counter()
        base.predict({'adopters_a': float(y0[0]), 'adopters_b': float(y0[1])}, list(acts), {})
        t_max = max(t_max, time.perf_counter() - t0)
    print(f'R8 runtime worst {t_max:.3f}s/4000 steps')
