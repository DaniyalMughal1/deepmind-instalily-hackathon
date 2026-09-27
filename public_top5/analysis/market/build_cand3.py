"""Build candidate price_ir_selloff from the public-max base (never modified). Base + ONE layer appended LAST (after pub_knob):
  market_price_ir_selloff: interest-only sell-off deficit. z_t = clip((ir/0.1 - tax/0.05 - th)/(1 - th), 0, 1), th = 0.5;
  S_t = min(cap, S_{t-1} (1 - 1/tau_out) + r_in z_t); D_t = EMA_tau_s(S)_t; price_t = clip(price_t - D_t, lo, hi).
  r_in 0.7 (price units per ir-only step), tau_out 100, cap 15, tau_s 10 (pipeline delay); lo/hi = desat price envelope.
  Evidence: E102A/E102B (ir-only 20-step holds -> price ~12 below model for the rest of the run) and E103L t787-801
  (15-step ir-only -> 8-13 below model over t817-905); tax-dominant or joint states are untouched (z = 0).
Writes only models/release/top5/cand/market/price_ir_selloff/."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import mkvariant as MV  # noqa: E402

BASE = ROOT / 'models/release/top5/R1/market'
OUT = ROOT / 'models/release/top5/cand/market/price_ir_selloff'
SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 candidate layer: market_price_ir_selloff
# Interest-only sell-off: z = clip((ir/ir_p - tax/tax_p - th) / (1 - th), 0, 1); S = min(cap, S (1 - 1/tau_out) + r_in z);
# D = EMA_tau_s(S); price = clip(price - D, lo, hi). Replaces 'price' only; on any failure price is kept.
def _make_market_price_ir_selloff():
    def apply(st, actions, initial, out):
        new = dict(out)
        try:
            n = len(actions)
            if n == 0 or "price" not in out:
                return new
            p = np.asarray(out["price"], dtype=float)
            if p.shape != (n,) or not np.all(np.isfinite(p)):
                return new
            a = _control(st, actions, "interest_rate") / st["ir_p"]
            b = _control(st, actions, "transaction_tax") / st["tax_p"]
            z = np.clip((a - b - st["th"]) / (1.0 - st["th"]), 0.0, 1.0)
            keep, r_in, cap, k = 1.0 - 1.0 / st["tau_out"], st["r_in"], st["cap"], 1.0 / st["tau_s"]
            D, s, d = np.empty(n), 0.0, 0.0
            for i in range(n):
                s = min(cap, s * keep + r_in * float(z[i]))
                d += (s - d) * k
                D[i] = d
            q = np.clip(p - D, st["lo"], st["hi"])
            if q.shape == (n,) and np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            pass
        return new
    return apply


_LAYERS["market_price_ir_selloff"] = _make_market_price_ir_selloff()
'''
FORBID = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")

MV.copy_model(BASE, OUT)
for f in OUT.rglob('*'):
    if f.is_file():
        f.chmod(0o644)
text = (OUT / 'predict.py').read_text() + SRC
assert not [s for s in FORBID if s in text]
(OUT / 'predict.py').write_text(text)
model = json.loads((OUT / 'model.json').read_text())
ds = [s for s in model['structure'] if s['kind'] == 'market_price_desat'][0]
model['structure'].append({"kind": "market_price_ir_selloff", "bounds": ds['bounds'], "ref": ds['ref'], "ir_p": 0.1, "tax_p": 0.05,
                           "th": 0.5, "r_in": 0.7, "tau_out": 100.0, "cap": 15.0, "tau_s": 10.0, "lo": ds['lo'], "hi": ds['hi']})
(OUT / 'model.json').write_text(json.dumps(model))
sys.stdout.write(json.dumps({"out": str(OUT.relative_to(ROOT)), "sha": MV.folder_sha(OUT)}) + '\n')
