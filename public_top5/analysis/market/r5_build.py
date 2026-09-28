"""Build the market R5/R6 candidate folders (never modifies a base). Writes only models/release/top5/cand5/market/<name>/.

  r5_selloff        R4 public-max + market_price_selloff_r5 (appended LAST, after irdom): interest-only sell-off stock.
                    z = clip((ir/0.1 - tax/0.05 - th)/(1 - th), 0, 1); S = min(cap, S (1 - 1/tau_out) + r_in z);
                    D = EMA_tau_s(S) (both from 0 at reset); price -= D. Price only. D = 0 whenever z = 0 on every step.
                    (th, r_in, tau_out, cap, tau_s) = (0.5, 0.8, 75, 10, 10); LOIO on the 3 interest-only instances
                    (E102A, E102B, E103L t787-1150) all positive (r5_combo.py / r5_selloff_grid.py).
  r5_selloff20      r5_selloff with k_max 20: only the first 20 steps of each contiguous interest-dominant episode charge
                    the stock (every local instance is <= 20 steps, so local rows are identical to r5_selloff); a
                    sustained interest-dominant hold decays back to the incumbent price (no unsupported long-hold level).
  r6_anchor_onA20   r5_selloff20 + market_price_anchor, LAST.
  r5_selloffslow    PICK A. As r5_selloff20 with (r_in, tau_out, cap, tau_s, k_max) = (1.2, 75, 15, 30, 20): the crash builds
                    over ~30 steps after interest-dominance onset (LOIO over the three instances selects tau_s 30).
  r6_anchor_onAslow r5_selloffslow + market_price_anchor, LAST (PICK B on A).
  r6_anchor_onA     r5_selloff + market_price_anchor (reset anchor, tau 20.57, from cand4/market/r4_anchor), LAST.
  r6_anchor_alone   R4 public-max + market_price_anchor, LAST.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import mkvariant as MV  # noqa: E402

BASE = ROOT / 'models/release/top5/R4/market'
OUTD = ROOT / 'models/release/top5/cand5/market'
FORBID = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")

SELLOFF_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 R5 candidate layer: market_price_selloff_r5
# Interest-only sell-off stock. z = clip((ir/ir_p - tax/tax_p - th) / (1 - th), 0, 1) (interest well above the corridor);
# S = min(cap, S (1 - 1/tau_out) + r_in z), D = EMA_tau_s(S), both from 0 at reset; price -= D. Price only; bounded by cap
# and decays with tau_out once interest dominance ends. Optional k_max > 0: only the first k_max steps of each contiguous
# z > 0 episode charge S (a sustained interest-dominant hold decays back to the incumbent price). z = 0 on every step ->
# output returned unchanged.
def _make_market_price_selloff_r5():
    def path(st, actions):
        a = _control(st, actions, "interest_rate") / st["ir_p"]
        b = _control(st, actions, "transaction_tax") / st["tax_p"]
        z = np.clip((a - b - st["th"]) / (1.0 - st["th"]), 0.0, 1.0)
        out = np.empty(len(z))
        s, d, run = 0.0, 0.0, 0
        keep, ks = 1.0 - 1.0 / st["tau_out"], 1.0 / st["tau_s"]
        kmax = int(st.get("k_max", 0))
        for i, v in enumerate(z):
            run = run + 1 if v > 0.0 else 0
            if kmax > 0 and run > kmax:
                v = 0.0
            s = min(st["cap"], s * keep + st["r_in"] * v)
            d += (s - d) * ks
            out[i] = d
        return z, out

    def apply(st, actions, initial, out):
        new = dict(out)
        try:
            n = len(actions)
            if n == 0 or "price" not in out:
                return new
            acts = [a if isinstance(a, dict) else {} for a in actions]
            z, d = path(st, acts)
            if not np.any(z > 0.0):
                return new
            p = np.asarray(out["price"], dtype=float)
            q = np.clip(p - d, st["lo"], st["hi"])
            if q.shape == (n,) and np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS["market_price_selloff_r5"] = _make_market_price_selloff_r5()
'''
SELLOFF_ST = {"kind": "market_price_selloff_r5", "bounds": {"interest_rate": [0.0, 0.1], "transaction_tax": [0.0, 0.05]},
              "ref": {"interest_rate": 0.0, "transaction_tax": 0.0}, "ir_p": 0.1, "tax_p": 0.05,
              "th": 0.5, "r_in": 0.8, "tau_out": 75.0, "cap": 10.0, "tau_s": 10.0,
              "lo": 53.32634717121269, "hi": 123.56805971898214,
              "note": "interest-only sell-off stock; LOIO positive on E102A/E102B/E103L(t787-1150)"}

ANCHOR_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 R6 candidate layer: market_price_anchor
# Reset anchor: price + gain * (y0 - price[0]) * (1 + t/tau) exp(-t/tau), t = 1..n (critically damped), y0 = initial
# price reading clipped to [y0_lo, y0_hi]. Price only; no effect after ~6 tau.
def _make_market_price_anchor():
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
            h = (1.0 + t / st["tau"]) * np.exp(-t / st["tau"])
            q = np.clip(p + st["gain"] * (y0 - p[0]) * h, st["lo"], st["hi"])
            if q.shape == (n,) and np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            pass
        return new
    return apply


_LAYERS["market_price_anchor"] = _make_market_price_anchor()
'''
ANCHOR_ST = {"kind": "market_price_anchor", "tau": 20.57, "gain": 1.0, "y0_lo": 80.0, "y0_hi": 120.0,
             "lo": 53.32634717121269, "hi": 123.56805971898214, "note": "reset anchor, critically damped tau fit on six resets"}


def build(base, name, layers):
    out = OUTD / name
    MV.copy_model(base, out)
    for p in out.rglob("*"):
        if p.is_file():
            p.chmod(0o644)
    src = (out / 'predict.py').read_text()
    model = json.loads((out / 'model.json').read_text())
    for code, st in layers:
        src += code
        model['structure'] = list(model['structure']) + [dict(st)]
    for f in FORBID:
        assert f not in src, f
    (out / 'predict.py').write_text(src)
    (out / 'model.json').write_text(json.dumps(model))
    return out, MV.folder_sha(out)


SELLOFF20_ST = dict(SELLOFF_ST, k_max=20, note="interest-only sell-off stock, charge limited to the first 20 steps of each "
                    "interest-dominant episode; LOIO positive on E102A/E102B/E103L(t787-1150)")
SELLOFF_SLOW_ST = dict(SELLOFF_ST, r_in=1.2, tau_out=75.0, cap=15.0, tau_s=30.0, k_max=20,
                       note="interest-only sell-off stock, slow build-up (tau_s 30), charge limited to the first 20 steps of each "
                       "interest-dominant episode; LOIO (r5_selloff_grid2.py) held E102A +0.18 E102B +0.16 E103L +0.10")
BUILDS = {'r5_selloffslow': (BASE, [(SELLOFF_SRC, SELLOFF_SLOW_ST)]),
          'r6_anchor_onAslow': (OUTD / 'r5_selloffslow', [(ANCHOR_SRC, ANCHOR_ST)]),
'r5_selloff': (BASE, [(SELLOFF_SRC, SELLOFF_ST)]),
          'r6_anchor_onA': (OUTD / 'r5_selloff', [(ANCHOR_SRC, ANCHOR_ST)]),
          'r6_anchor_alone': (BASE, [(ANCHOR_SRC, ANCHOR_ST)]),
          'r5_selloff20': (BASE, [(SELLOFF_SRC, SELLOFF20_ST)]),
          'r6_anchor_onA20': (OUTD / 'r5_selloff20', [(ANCHOR_SRC, ANCHOR_ST)])}

if __name__ == '__main__':
    OUTD.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:]:
        base, layers = BUILDS[name]
        out, sha = build(base, name, layers)
        sys.stdout.write(f'{out.relative_to(ROOT)} {sha}\n')

if False:
    for name, base, layers in (('r5_selloff', BASE, [(SELLOFF_SRC, SELLOFF_ST)]),
                               ('r6_anchor_onA', OUTD / 'r5_selloff', [(ANCHOR_SRC, ANCHOR_ST)]),
                               ('r6_anchor_alone', BASE, [(ANCHOR_SRC, ANCHOR_ST)])):
        out, sha = build(base, name, layers)
        sys.stdout.write(f'{out.relative_to(ROOT)} {sha}\n')
