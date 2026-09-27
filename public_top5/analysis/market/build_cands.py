"""Build the market Round-3 candidate folders from the public-max base (models/release/top5/R1/market; never modified).
Each candidate = base + ONE new layer (code appended to the candidate's predict.py, entry added to its model.json).
Writes only models/release/top5/cand/market/<name>/. Does not call mkvariant main (no public_top5/variants write).

  depth_exp       market_depth_expsat: depth target T0 - B (1 - exp(-x/q)) / (1 - exp(-1/q)) + c_ir ir/ir_p, x = tax/0.05
                  (exponential saturation replacing the square-root-like power law x^0.517); same first-order stock,
                  refit on all local rows t >= 41 (fit_market recipe), reset bump refit on t < 40. Inserted right after
                  market_depth, so if it ever fails the deployed depth stays.
  price_y0anchor  market_price_y0anchor (appended LAST, after pub_knob): price + (y0 - price[0]) * clip((50 - t)/40, 0, 1),
                  y0 = initial price reading (clipped to [80, 120]); pipeline-shaped y0 memory (flat ~10 steps, gone by t 50).
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import localeval as L  # noqa: E402
import mkvariant as MV  # noqa: E402

BASE = ROOT / 'models/release/top5/R1/market'
OUTD = ROOT / 'models/release/top5/cand/market'

DEPTH_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 candidate layer: market_depth_expsat
# Depth target with exponential tax saturation: T0 - B (1 - exp(-x/q)) / (1 - exp(-1/q)) + c_ir ir/ir_p, x = tax/tax_p,
# same first-order stock (pole a) and reset bump as market_depth. Replaces 'depth' only; on any failure depth is kept.
def _make_market_depth_expsat():
    def _shape(x, q):
        x = np.clip(x, 0.0, None)
        return (1.0 - np.exp(-x / q)) / (1.0 - math.exp(-1.0 / q))

    def apply(st, actions, initial, out):
        new = dict(out)
        try:
            n = len(actions)
            if n == 0:
                return new
            ir = _control(st, actions, "interest_rate")
            tax = _control(st, actions, "transaction_tax")
            T = st["T0"] - st["B"] * _shape(tax / st["tax_p"], st["q"]) + st["c_ir"] * ir / st["ir_p"]
            d0 = min(max(_num((initial or {}).get("depth"), st["T0"]), st["lo"]), st["hi"])
            d = _depth_path(st["a"], T, d0) + _depth_bump(st["bump_g"], st["bump_tau"], n)
            d = np.clip(d, st["lo"], st["hi"])
            if d.shape == (n,) and np.all(np.isfinite(d)):
                new["depth"] = d
        except Exception:
            pass
        return new
    return apply


_LAYERS["market_depth_expsat"] = _make_market_depth_expsat()
'''

ANCHOR_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 candidate layer: market_price_y0anchor
# Price starts at the reset reading: price + (y0 - price[0]) * clip((t_end - t) / (t_end - t_flat), 0, 1), t = 1..n.
# y0 = initial price reading clipped to [y0_lo, y0_hi]; missing / non-finite y0 -> price unchanged. Replaces 'price' only.
def _make_market_price_y0anchor():
    def apply(st, actions, initial, out):
        new = dict(out)
        try:
            n = len(actions)
            if n == 0 or "price" not in out:
                return new
            p = np.asarray(out["price"], dtype=float)
            if p.shape != (n,) or not np.all(np.isfinite(p)):
                return new
            y0 = _num((initial or {}).get("price"), float("nan"))
            if not math.isfinite(y0):
                return new
            y0 = min(max(y0, st["y0_lo"]), st["y0_hi"])
            t = np.arange(1, n + 1, dtype=float)
            g = np.clip((st["t_end"] - t) / (st["t_end"] - st["t_flat"]), 0.0, 1.0)
            q = p + (y0 - p[0]) * g
            if q.shape == (n,) and np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            pass
        return new
    return apply


_LAYERS["market_price_y0anchor"] = _make_market_price_y0anchor()
'''

FORBID = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")


def fit_depth_exp(st0):
    runs = L.load_runs('market')

    def ctrl(r, c):
        lo, hi = st0['bounds'][c]
        return np.clip(np.array([float(a.get(c, 0.0)) for a in r['actions']]), lo, hi)

    def shape(x, q):
        x = np.clip(x, 0, None)
        return (1 - np.exp(-x / q)) / (1 - np.exp(-1 / q))

    def path(a, T, d0):
        y, d = np.empty(len(T)), float(d0)
        for i, v in enumerate(T):
            d = a * d + (1 - a) * v
            y[i] = d
        return y

    def law(p, r):
        a, T0, B, cir, q = p
        T = T0 - B * shape(ctrl(r, 'transaction_tax') / .05, q) + cir * ctrl(r, 'interest_rate') / .1
        return path(a, T, min(max(float(r['initial']['depth']), st0['lo']), st0['hi']))

    data = [(r, (r['t'] >= 41) & ~np.isnan(r['y']['depth'])) for r in runs]

    def res(p):
        return np.concatenate([(law(p, r) - r['y']['depth'])[m] for r, m in data])
    best = None
    for a0 in (0.8, 0.87, 0.93):
        for q0 in (0.3, 0.6, 1.5):
            s = least_squares(res, [a0, 90, 48, 0, q0], bounds=([0, 0, -200, -100, 0.02], [0.995, 200, 200, 100, 20.0]))
            if best is None or s.cost < best.cost:
                best = s
    p = best.x
    E = [((r['y']['depth'] - law(p, r))[:40], ~np.isnan(r['y']['depth'][:40])) for r in runs]

    def bump(g, tau, n):
        s = np.arange(1, n + 1, dtype=float)
        return g * (s / tau) * np.exp(1 - s / tau)

    def bres(b):
        return np.concatenate([(bump(b[0], b[1], len(e)) - e)[m] for e, m in E])
    g = least_squares(bres, [11.0, 8.0], bounds=([-50.0, 1.0], [50.0, 60.0])).x
    return {"a": float(p[0]), "T0": float(p[1]), "B": float(p[2]), "c_ir": float(p[3]), "q": float(p[4]),
            "bump_g": float(g[0]), "bump_tau": float(g[1])}


def build(name, src, entry, position):
    out = OUTD / name
    MV.copy_model(BASE, out)
    for f in out.rglob('*'):
        if f.is_file():
            f.chmod(0o644)
    text = (out / 'predict.py').read_text() + src
    bad = [s for s in FORBID if s in text]
    assert not bad, bad
    (out / 'predict.py').write_text(text)
    model = json.loads((out / 'model.json').read_text())
    chain = model['structure']
    chain.insert(len(chain) if position == 'end' else position, entry)
    (out / 'model.json').write_text(json.dumps(model))
    return MV.folder_sha(out)


def main():
    which = sys.argv[1:]
    base = json.loads((BASE / 'model.json').read_text())
    st0 = [s for s in base['structure'] if s['kind'] == 'market_depth'][0]
    res = {}
    if 'depth_exp' in which:
        prm = fit_depth_exp(st0)
        entry = {"kind": "market_depth_expsat", "tax_p": 0.05, "ir_p": 0.1, "bounds": st0['bounds'], "ref": st0['ref'],
                 **prm, "lo": st0['lo'], "hi": st0['hi'],
                 "note": "exp-saturation tax law; fit on all local rows t>=41 incl. E103L W1 (pre-W1 fit scores W1 depth .967 vs .760)"}
        res['depth_exp'] = {"sha": build('depth_exp', DEPTH_SRC, entry, 1), "params": prm}
    if 'price_y0anchor' in which:
        entry = {"kind": "market_price_y0anchor", "t_flat": 10.0, "t_end": 50.0, "y0_lo": 80.0, "y0_hi": 120.0}
        res['price_y0anchor'] = {"sha": build('price_y0anchor', ANCHOR_SRC, entry, 'end')}
    sys.stdout.write(json.dumps(res, indent=1) + '\n')


if __name__ == '__main__':
    main()
