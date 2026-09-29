"""R9 market lane: build the price-lead extension candidates on the R8 public-max folder (writes only new folders
under models/release/top5/cand9/market/; never touches R8).

  r9_lead_k35         R8 with the market_price_lead_r8 gain k 0.15 -> 0.35 (tau 150, t0 100 unchanged; model.json only)
  r9_lead_k50         R8 with k 0.15 -> 0.50 (model.json only)
  r9_leadasym_u70d25  R8 with the lead entry replaced by market_price_lead_asym_r9 (new layer appended to predict.py):
                      q = p + k_s (p - E), E = EMA_150(p) seeded at p[100], k_s = 0.70 when p > E (price above its trend,
                      recoveries) and 0.25 when p < E (sell-offs); k_up == k_dn reproduces market_price_lead_r8 exactly.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / 'models/release/top5/R8/market'
OUT = ROOT / 'models/release/top5/cand9/market'

LAYER = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 R9 candidate layer: market_price_lead_asym_r9
# Asymmetric price phase lead. Same as market_price_lead_r8 (after the reset head, t > t0: q = p + k (p - E), E = EMA_tau(p)
# seeded at p[t0 - 1]) but the gain depends on the side of the trend: k_up where p > E (price above its slow trend), k_dn
# where p < E. k_up == k_dn is exactly market_price_lead_r8. Zero in any steady hold (E -> p); price only; t <= t0 rows
# unchanged; output clipped to [lo, hi]; on any failure the incoming price is kept.
def _make_market_price_lead_asym_r9():
    def apply(st, actions, initial, out):
        new = dict(out)
        try:
            n = len(actions)
            t0 = int(st["t0"])
            if n <= t0 or "price" not in out:
                return new
            p = np.asarray(out["price"], dtype=float)
            if p.shape != (n,) or not np.all(np.isfinite(p)):
                return new
            q = p.copy()
            e = float(p[t0 - 1])
            kt, ku, kd = 1.0 / float(st["tau"]), float(st["k_up"]), float(st["k_dn"])
            for i in range(t0, n):
                e += (p[i] - e) * kt
                d = p[i] - e
                q[i] = p[i] + (ku if d > 0.0 else kd) * d
            q = np.clip(q, st["lo"], st["hi"])
            if np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS["market_price_lead_asym_r9"] = _make_market_price_lead_asym_r9()
'''


def lead_index(model):
    idx = [i for i, s in enumerate(model['structure']) if s['kind'] == 'market_price_lead_r8']
    assert len(idx) == 1 and idx[0] == len(model['structure']) - 1, idx
    return idx[0]


def write(name, model, code):
    dst = OUT / name
    assert not dst.exists(), dst
    dst.mkdir(parents=True)
    (dst / 'predict.py').write_text(code)
    (dst / 'model.json').write_text(json.dumps(model, indent=1))
    for p in dst.iterdir():
        p.chmod(0o644)
    print('built', dst.relative_to(ROOT))


def main():
    code = (BASE / 'predict.py').read_text()
    base = json.loads((BASE / 'model.json').read_text())
    i = lead_index(base)
    for name, k, note in (
        ('r9_lead_k35', 0.35, 'R9 lead gain 0.15 -> 0.35 (tau 150, t0 100). Public proxy calibrated on the 5 known public price '
                              'deltas: +0.0044 system [+0.0005, +0.0056]; local sigma-6.5 price -0.0027 (W1 +0.072)'),
        ('r9_lead_k50', 0.50, 'R9 lead gain 0.15 -> 0.50 (tau 150, t0 100). Public proxy +0.0069 system [-0.0009, +0.0092]; '
                              'local sigma-6.5 price -0.0164 (W1 +0.093)'),
    ):
        m = json.loads(json.dumps(base))
        m['structure'][i]['k'] = k
        m['structure'][i]['note'] = note
        write(name, m, code)
    assert 'market_price_lead_asym_r9' not in code
    m = json.loads(json.dumps(base))
    old = m['structure'][i]
    m['structure'][i] = {"kind": "market_price_lead_asym_r9", "t0": old['t0'], "tau": old['tau'], "k_up": 0.70, "k_dn": 0.25,
                         "lo": old['lo'], "hi": old['hi'],
                         "note": "R9 asymmetric price lead replacing market_price_lead_r8 (k 0.15): k_up 0.70 where p > EMA150(p), "
                                 "k_dn 0.25 where p < EMA150(p), t > 100. Public proxy +0.0068 system [-0.0014, +0.0077]; "
                                 "local sigma-6.5 price +0.0000 (W1 +0.088, L101-800 -0.015)"}
    write('r9_leadasym_u70d25', m, code.rstrip('\n') + '\n' + LAYER)


if __name__ == '__main__':
    main()
