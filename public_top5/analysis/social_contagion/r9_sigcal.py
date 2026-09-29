"""R9: public sigma for social_contagion from two fixed public anchors with a proxy truth.
Truth proxy = R8 compartment trajectories on public-like 4,000-step schedules (R8 public 0.6874, far better than the
anchors, so the anchors' errors are dominated by their own misses).  Anchors: persistence (public 0.3052) and l2v1
(public 0.4509).  Prints anchor score vs k (sigma_pub = k x local sigma); the k matching each anchor is the estimate.
Usage: r9_sigcal.py [family]"""
import json
import sys

import numpy as np

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402
import r9_srcx_sim as S  # noqa: E402

fam = sys.argv[1] if len(sys.argv) > 1 else 'public_like'
META = json.load(open('static/kit_meta.json'))['social_contagion']
rng = np.random.default_rng(4242)
L2 = le.load('models/release/l2v1/social_contagion')
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition'):
    for _ in range(10):
        acts = ps.public_like(META, 4000, rng, kind) if fam == 'public_like' else ps.FAMILIES[fam](META, 4000, rng)
        y0 = S.y0_clip(rng.normal(S.M['y0_mu'], S.M['y0_sd']))
        Y = S.pred(S.TH0, S.controls(acts), y0)
        rows = L2.predict({'adopters_a': float(y0[0]), 'adopters_b': float(y0[1])}, acts, {})
        P2 = np.array([[r['adopters_a'], r['adopters_b']] for r in rows])
        EPS.append((Y, y0, P2))
for k in (0.1, 0.15, 0.2, 0.22, 0.25, 0.3, 0.35, 0.4, 0.5, 0.7, 1.0):
    s = k * S.SIG
    pers = np.mean([np.mean(1 / (1 + np.abs(Y - y0[None, :]) / s[None, :])) for Y, y0, _ in EPS])
    l2 = np.mean([np.mean(1 / (1 + np.abs(Y - P2) / s[None, :])) for Y, _, P2 in EPS])
    print(f'{fam} k={k:.2f} persistence {pers:.4f} (public 0.3052)  l2v1 {l2:.4f} (public 0.4509)', flush=True)
