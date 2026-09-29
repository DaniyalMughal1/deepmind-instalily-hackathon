import json, shutil
from pathlib import Path
ROOT=Path('<repo>')
LAYER='''

# ------------------------------------------------------------------ PUBLIC_TOP5 R8 candidate layer: market_price_lead_r8
# Price phase lead (momentum / performance-chasing): after the reset head (t > t0) the price is pushed ahead of its own
# slow trend, q_t = p_t + k (p_t - E_t), E_t = EMA_tau(p) seeded at p_{t0}. Zero in any steady hold (E -> p); active
# only around load transitions. Price only; t <= t0 rows unchanged; output clipped to [lo, hi].
def _make_market_price_lead_r8():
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
            kt, k = 1.0 / float(st["tau"]), float(st["k"])
            for i in range(t0, n):
                e += (p[i] - e) * kt
                q[i] = p[i] + k * (p[i] - e)
            q = np.clip(q, st["lo"], st["hi"])
            if np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS["market_price_lead_r8"] = _make_market_price_lead_r8()
'''
ENTRY={"kind":"market_price_lead_r8","t0":100,"tau":150.0,"k":0.15,"lo":53.32634717121269,"hi":123.56805971898214,
       "note":"R8 price phase lead after the reset head (t>100): q = p + 0.15 (p - EMA150(p)); local sigma-6.5 price +0.0135 pooled (P1 +0.039, E103L +0.011, W1 +0.051, E103L801-1150 -0.006); short runs untouched"}
for src,name in (('models/release/top5/cand6/market/r7_volspike_alone','r8_pricelead_onA'),('models/release/top5/R5/market','r8_pricelead_alone')):
    dst=ROOT/'models/release/top5/cand7/market'/name
    assert not dst.exists(), dst
    dst.mkdir(parents=True)
    code=(ROOT/src/'predict.py').read_text()
    assert 'market_price_lead_r8' not in code
    (dst/'predict.py').write_text(code.rstrip('\n')+'\n'+LAYER)
    m=json.loads((ROOT/src/'model.json').read_text())
    m['structure'].append(ENTRY)
    (dst/'model.json').write_text(json.dumps(m, indent=1))
    print('built', dst)
