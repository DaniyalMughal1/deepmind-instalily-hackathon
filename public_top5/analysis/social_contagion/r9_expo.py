"""R9 exposure of cand9 social candidates vs R8 on pubsched.public_like (10 episodes per category, 4,000 steps):
mean delta a/b, fraction of steps with |delta| > 1 adopter, bite = mean min(|delta|/sigma, 1) at 0.5 x local sigma
(sigma_pub estimate from the persistence / l2v1 anchors, r9_sigcal.py), and the share of bite on campaign+incentive
rows (seeding > 0 and incentive > 0).  Usage: r9_expo.py"""
import json
import sys

import numpy as np

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import pubsched as ps  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

META = json.load(open('static/kit_meta.json'))['social_contagion']
T = S.TH0
CANDS = {'r9_k1c030': dict(T, k1c=0.30), 'r9_kEc037': dict(T, kEc=0.37), 'r9_k1c030_k1w041': dict(T, k1c=0.30, k1=0.41),
         'R5 (for scale)': dict(T, k1c=T['k1'])}
rng = np.random.default_rng(77)
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition'):
    for _ in range(10):
        U = S.controls(ps.public_like(META, 4000, rng, kind))
        EPS.append((kind, U, S.y0_clip(rng.normal(S.M['y0_mu'], S.M['y0_sd']))))
base = [S.pred(T, U, y0) for _, U, y0 in EPS]
sig = 0.5 * S.SIG
for name, th in CANDS.items():
    row = {}
    for kind in ('sustained', 'order', 'recovery', 'composition', 'all'):
        dl, bite, ci, fr = [], [], [], []
        for (k, U, y0), b in zip(EPS, base):
            if kind != 'all' and k != kind:
                continue
            d = S.pred(th, U, y0) - b
            bt = np.minimum(np.abs(d) / sig[None, :], 1).mean(1)
            m = (U[:, 0] > 0) & (U[:, 1] > 0)
            dl.append(d.mean(0))
            bite.append(bt.mean())
            ci.append(bt[m].sum() / max(bt.sum(), 1e-12))
            fr.append((np.abs(d) > 1).any(1).mean())
        row[kind] = f"d {np.mean([x[0] for x in dl]):+.2f}/{np.mean([x[1] for x in dl]):+.2f} bite {np.mean(bite):.4f} " \
                    f"frac>1 {np.mean(fr):.2f} camp+inc share {np.mean(ci):.2f}"
    print(name)
    for k, v in row.items():
        print(f'   {k:12s} {v}', flush=True)
