"""Parity: traffic_route_starve layer (embedded source) vs the r4_starve lab function on local runs + mimic schedules."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4_starve import starve  # noqa: E402
from r4lab import runs, preds, OVG  # noqa: E402
from r4_relax_bite import EPS, BASEP  # noqa: E402

NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r4_starve_layer.py').read(), NS)
LAY = NS['_LAYERS']['traffic_route_starve']
ST = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'a', 'b', 'bounds', 'controls', 'ref', 'q2_min', 'q2_max',
                          'route_guard_frac', 'ov_win', 'ov_q2', 'v_lo', 'v_hi', 'K')}
ST.update(kind='traffic_route_starve', enabled=True, cap_frac=1.0, q2_other_max=17.5,
          parts=['flow_starved', 'flow_other', 'speed_other'])
if __name__ == '__main__':
    fn = starve()
    bad = 0
    cases = [(r['initial'], r['actions'], p) for r, p in zip(runs, preds)] + [(i, s, p) for (k, i, s), p in zip(EPS, BASEP)]
    for init, acts, p in cases:
        a = LAY(ST, acts, init, {o: np.asarray(v, float) for o, v in p.items()})
        b = fn({'actions': acts}, p, None)
        for o in p:
            if not np.allclose(a[o], b[o], atol=1e-9):
                bad += 1
    print('parity mismatches', bad, 'of', len(cases) * 4)
