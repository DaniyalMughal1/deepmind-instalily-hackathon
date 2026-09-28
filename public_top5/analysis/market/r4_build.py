"""Build the market Round-4 candidate folders from the NEW public-max base models/release/top5/R3/market (never
modified). Each candidate = base + ONE new layer (code appended to the candidate's predict.py, entry appended LAST to
its model.json chain). Writes only models/release/top5/cand4/market/<name>/ (and neutral-setting copies in the
scratchpad for identity checks when --neutral DIR is given). Uses mkvariant.copy_model / folder_sha as a library.

  r4_irdom      market_price_irdom (side 'ir'): interest-dominant single-control states are priced at their interest
                load. u = ir/0.1 - tax/0.05; g = clip((u - 0.4)/0.4, 0, 1); the price chain (every layer before this
                one: l2v0 root, desat, +2 knob) is re-run with tax/0.05 := tax/0.05 + u*g (the action moved onto the
                corridor at the same interest rate); volume = the deployed market_trade_stock re-run on the swapped l2v0
                price (true tax in its tax term). Depth unchanged. No fitted parameter. Exactly the base when g = 0.
  r4_anchor     market_price_anchor: price + gain*(y0 - price[0]) * (1 + t/tau) exp(-t/tau), t = 1..n, tau 20.57
                (soft-L1 fit on all six resets; 17-28 under holdouts), y0 = initial price reading clipped to [80, 120].
  r4_ircoord2   market_price_irdom (side 'both'): as r4_irdom, but tax-dominant single-control states are also moved
                onto the corridor at the same interest rate (tax-only priced like r).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import mkvariant as MV  # noqa: E402

BASE = ROOT / 'models/release/top5/R3/market'
OUTD = ROOT / 'models/release/top5/cand4/market'
FORBID = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")

IRDOM_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 R4 candidate layer: market_price_irdom
# Interest-dominant single-control states are priced at their interest load. u = ir/ir_p - tax/tax_p (side "ir": u > 0
# only; side "both": |u|), g = clip((|u| - u_lo) / (u_hi - u_lo), 0, 1). The price chain (every layer listed BEFORE this
# one in model.json) is re-run on the schedule with tax/tax_p := tax/tax_p + (ir/ir_p - tax/tax_p) * g, i.e. the action
# moved onto the corridor at the same interest rate. Volume = market_trade_stock re-run on the swapped l2v0 price with
# the TRUE actions (its tax term keeps the true tax). Depth unchanged. g = 0 on every step -> outputs returned unchanged.
_R4_IRDOM = {}


def _r4_irdom_models():
    if "sub" not in _R4_IRDOM:
        m = json.loads(Path(__file__).with_name("model.json").read_text())
        chain = m.get("structure") or []
        chain = chain if isinstance(chain, list) else [chain]
        k = [i for i, s in enumerate(chain) if s.get("kind") == "market_price_irdom"][0]
        sub = dict(m)
        sub["structure"] = list(chain[:k])
        root = dict(m)
        root["structure"] = []
        ts = [s for s in chain[:k] if s.get("kind") == "market_trade_stock"]
        _R4_IRDOM.update(sub=sub, root=root, ts=(ts[-1] if ts else None))
    return _R4_IRDOM


def _make_market_price_irdom():
    def swapped(st, actions):
        acts = [a if isinstance(a, dict) else {} for a in actions]
        a = _control(st, acts, "interest_rate") / st["ir_p"]
        b = _control(st, acts, "transaction_tax") / st["tax_p"]
        u = a - b
        x = np.abs(u) if st.get("side", "ir") == "both" else u
        g = np.clip((x - st["u_lo"]) / (st["u_hi"] - st["u_lo"]), 0.0, 1.0)
        nb = b + u * g
        return g, [{"interest_rate": float(a[i] * st["ir_p"]), "transaction_tax": float(nb[i] * st["tax_p"])}
                   for i in range(len(acts))]

    def apply(st, actions, initial, out):
        new = dict(out)
        try:
            n = len(actions)
            if n == 0 or "price" not in out:
                return new
            g, acts2 = swapped(st, actions)
            if not np.any(g > 0.0):
                return new
            M = _r4_irdom_models()
            p2 = np.asarray(forecast(M["sub"], acts2, initial)["price"], dtype=float)
            if p2.shape != (n,) or not np.all(np.isfinite(p2)):
                return new
            new["price"] = p2
            if st.get("volume", True) and M["ts"] is not None and "volume" in out:
                raw = np.asarray(forecast(M["root"], acts2, initial)["price"], dtype=float)
                acts = [a if isinstance(a, dict) else {} for a in actions]
                v = _LAYERS["market_trade_stock"](M["ts"], acts, initial or {}, {"price": raw, "volume": np.asarray(out["volume"], dtype=float)})
                v = np.asarray(v["volume"], dtype=float)
                if v.shape == (n,) and np.all(np.isfinite(v)):
                    new["volume"] = v
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS["market_price_irdom"] = _make_market_price_irdom()
'''

ANCHOR_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5 R4 candidate layer: market_price_anchor
# Reset anchor: the price starts at the reset reading. price + gain * (y0 - price[0]) * (1 + t/tau) exp(-t/tau), t = 1..n
# (critically damped relaxation), y0 = initial price reading clipped to [y0_lo, y0_hi]; missing / non-finite y0 -> price
# unchanged; output clipped to [lo, hi]. Replaces 'price' only.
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


def build(out, src, entry):
    MV.copy_model(BASE, out)
    for f in out.rglob('*'):
        if f.is_file():
            f.chmod(0o644)
    text = (out / 'predict.py').read_text() + src
    bad = [s for s in FORBID if s in text]
    assert not bad, bad
    (out / 'predict.py').write_text(text)
    model = json.loads((out / 'model.json').read_text())
    model['structure'].append(entry)
    (out / 'model.json').write_text(json.dumps(model))
    return MV.folder_sha(out)


def entries():
    base = json.loads((BASE / 'model.json').read_text())
    ds = [s for s in base['structure'] if s['kind'] == 'market_price_desat'][0]
    common = {"bounds": ds['bounds'], "ref": ds['ref'], "ir_p": 0.1, "tax_p": 0.05}
    return {
        'r4_irdom': (IRDOM_SRC, dict({"kind": "market_price_irdom", "side": "ir", "u_lo": 0.4, "u_hi": 0.8, "volume": True}, **common,
                                    note="interest-dominant single-control states priced at their interest load; zero fitted parameters")),
        'r4_anchor': (ANCHOR_SRC, {"kind": "market_price_anchor", "tau": 20.57, "gain": 1.0, "y0_lo": 80.0, "y0_hi": 120.0,
                                   "lo": ds['lo'], "hi": ds['hi'], "note": "reset anchor, critically damped tau fit on six resets"}),
        'r4_ircoord2': (IRDOM_SRC, dict({"kind": "market_price_irdom", "side": "both", "u_lo": 0.4, "u_hi": 0.8, "volume": True}, **common,
                                       note="both single-control directions moved onto the corridor at the same interest rate")),
    }


NEUTRAL = {'r4_irdom': {"u_lo": 5.0, "u_hi": 6.0}, 'r4_anchor': {"gain": 0.0}, 'r4_ircoord2': {"u_lo": 5.0, "u_hi": 6.0}}


def main():
    args = sys.argv[1:]
    neutral_dir = None
    if '--neutral' in args:
        i = args.index('--neutral'); neutral_dir = Path(args[i + 1]); args = args[:i] + args[i + 2:]
    E = entries()
    res = {}
    for name in args or list(E):
        src, entry = E[name]
        if neutral_dir is not None:
            res[name + '_neutral'] = build(neutral_dir / name, src, dict(entry, **NEUTRAL[name]))
        else:
            res[name] = build(OUTD / name, src, entry)
    sys.stdout.write(json.dumps(res, indent=1) + '\n')


if __name__ == '__main__':
    main()
