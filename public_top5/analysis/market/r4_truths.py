"""R4 lane: candidate price 'truth' laws refitted on all local rows (r4_pricefit2 A/C/D, r4_pricefit3 E) as
schedule -> price simulators, cached to the scratchpad; then the public-consistency table (r4_pubconsist).
Read-only apart from the scratchpad cache."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/analysis/market')
import r4_pricefit2 as F2  # noqa: E402
import r4_pricefit3 as F3  # noqa: E402
import r4_pubconsist as PC  # noqa: E402

CACHE = Path('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/mk/truth_params.json')


def params():
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    fm, _ = F2.masks('none')
    P = {v: {k: float(x) for k, x in F2.fit(v, fm).items()} for v in ('A', 'C', 'D')}
    P['E'] = {k: float(x) for k, x in F3.fit('E', fm).items()}
    CACHE.write_text(json.dumps(P))
    return P


def ab(acts):
    a = np.array([min(max(float(x['interest_rate']), 0), .1) / .1 for x in acts])
    b = np.array([min(max(float(x['transaction_tax']), 0), .05) / .05 for x in acts])
    return a, b


def sim(P, acts, y0):
    a, b = ab(acts)
    x = a + P.get('wb', 0.0) * b
    out = np.empty(len(a))
    p, v, m1, m2 = y0, 0.0, 0.0, 0.0
    k1, k2 = 1.0 / P['t1'], 1.0 / P.get('t2', 300.0)
    rho0, drho = P.get('rho0', P.get('rho')), P.get('drho', 0.0)
    for i in range(len(a)):
        m1 += (x[i] - m1) * k1; m2 += (x[i] - m2) * k2
        F = P['Pr'] - P['s1'] * m1 - P.get('s2', 0.0) * m2
        v = (rho0 - drho * b[i]) * v + P['k'] / (1.0 + P['cb'] * b[i]) * (F - p)
        p += v
        out[i] = p
    return out


if __name__ == '__main__':
    P = params()
    for fam in sys.argv[1:] or ['mimic', 'runner']:
        for name in ('A', 'C', 'D', 'E'):
            out, per = PC.implied(lambda acts, y0: sim(P[name], acts, y0), fam)
            print(fam, name, out, flush=True)
            print('    ', per, flush=True)
    print('OBSERVED public: desat +0.0312, +2 +0.0126, +4 -0.0054')
