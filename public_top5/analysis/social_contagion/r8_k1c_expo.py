"""Exposure of cand8 social candidates vs their base on public-like (pubsched.public_like, per category) and runner
schedules: bite = mean over steps of min(|delta|/sigma, 1) averaged over observables, at local sigma and 0.22 x local;
split by regime label; plus folder shas and worst-case runtime per 4,000-step episode."""
import json
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le
import pubsched as ps
from mkvariant import folder_sha

meta = json.load(open('static/kit_meta.json'))['social_contagion']
sig = le.sigmas(le.load_runs('social_contagion'))
S = np.array([sig['adopters_a'], sig['adopters_b']])
C = 'models/release/top5/cand8/social_contagion/'
R5 = 'models/release/top5/R5/social_contagion'
pairs = [('r8_k1c', R5), ('r9_breach_onA', C + 'r8_k1c'), ('r9_breach_alone', R5)]


def run(folder, acts, y0):
    rows = le.load(folder).predict({'adopters_a': y0[0], 'adopters_b': y0[1]}, acts, {})
    return np.array([[r['adopters_a'], r['adopters_b']] for r in rows])


for name, base in pairs:
    print(name, 'folder_sha', folder_sha(__import__('pathlib').Path(C + name))[:16])
    for fam, kinds in (('public_like', ['sustained', 'order', 'recovery', 'composition']), ('runner', [None])):
        for kind in kinds:
            rng = np.random.default_rng(11)
            b1, b2, sd, byreg, tmax = [], [], [], {}, 0.0
            for ep in range(10):
                acts = ps.public_like(meta, 4000, rng, kind) if fam == 'public_like' else ps.FAMILIES['runner'](meta, 4000, rng)
                y0 = (float(rng.uniform(40, 56)), float(rng.uniform(22, 50)))
                t0 = time.time()
                V = run(C + name, acts, y0)
                tmax = max(tmax, time.time() - t0)
                B = run(base, acts, y0)
                d = np.abs(V - B) / S[None, :]
                b1.append(np.minimum(d, 1).mean())
                b2.append(np.minimum(d / 0.22, 1).mean())
                sd.append((V - B).mean(0))
                labs, _ = ps.regimes('social_contagion', meta, acts)
                labs = np.array(labs)
                for l in set(labs):
                    byreg.setdefault(l, []).append(np.minimum(d[labs == l], 1).mean(1).sum() / 4000)
            print(f"  {fam}:{kind or 'all':12s} bite_loc {np.mean(b1):.4f} bite_pub {np.mean(b2):.4f} mean_delta a/b "
                  f"{np.mean([x[0] for x in sd]):+.2f}/{np.mean([x[1] for x in sd]):+.2f} by_regime "
                  + ' '.join(f"{k}:{np.sum(v) / 10:.4f}" for k, v in sorted(byreg.items())) + f" tmax {tmax:.3f}s", flush=True)
