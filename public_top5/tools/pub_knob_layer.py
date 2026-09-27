

# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH knob layer (pub_knob)
# Appended verbatim by public_top5/tools/mkvariant.py. Per-observable post-hoc ops applied after every other layer.
# Op types: affine (a*y + b), ctrl_scale (y * (1 - c * clip((x0 - x) / span, 0, 1))), floor, cap,
# cap_linear (min(y, a + k*x)), blend_alt ((1 - w) * y + w * alt), where alt comes from ./alt/ (forecast, never predict).
# Optional per op: gate {control, lo, hi, ref}, t_min (first step index), lo / hi (output clip),
# only_root_rows (apply only where no earlier layer changed the root output of this observable).
_PK_ALT = {}


def _pk_ctrl(actions, c, ref):
    out = np.empty(len(actions), dtype=float)
    for i, a in enumerate(actions):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        out[i] = v if math.isfinite(v) else float(ref)
    return out


def _pk_alt_forecast(dirname, actions, initial):
    import importlib.util
    d = Path(__file__).with_name(dirname)
    if dirname not in _PK_ALT:
        sp = importlib.util.spec_from_file_location("pk_alt_" + dirname, str(d / "predict.py"))
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        _PK_ALT[dirname] = (mod, json.loads((d / "model.json").read_text()))
    mod, am = _PK_ALT[dirname]
    with np.errstate(all="ignore"):
        return mod.forecast(am, actions, initial)


def _pub_knob(st, actions, initial, out):
    n = len(actions)
    t = np.arange(n)
    alt_cache = {}
    for op in st.get("ops", []):
        k = op["obs"]
        if k not in out:
            continue
        y = np.asarray(out[k], dtype=float)
        mask = t >= int(op.get("t_min", 0))
        if op.get("only_root_rows"):
            if "_root" not in alt_cache:
                alt_cache["_root"] = forecast(dict(_MODEL, structure=None), actions, initial)
            mask = mask & (y == np.asarray(alt_cache["_root"][k], dtype=float))
        g = op.get("gate")
        if g:
            xg = _pk_ctrl(actions, g["control"], g.get("ref", 0.0))
            mask = mask & (xg >= g.get("lo", -np.inf)) & (xg <= g.get("hi", np.inf))
        typ = op.get("type", "affine")
        if typ == "affine":
            z = op.get("a", 1.0) * y + op.get("b", 0.0)
        elif typ == "ctrl_scale":
            x = _pk_ctrl(actions, op["control"], op.get("ref", op["x0"]))
            f = np.clip((op["x0"] - x) / op["span"], 0.0, 1.0)
            z = y * (1.0 - op["c"] * f)
        elif typ == "floor":
            z = np.maximum(y, op["v"])
        elif typ == "cap":
            z = np.minimum(y, op["v"])
        elif typ == "cap_linear":
            x = _pk_ctrl(actions, op["control"], op.get("ref", 1.0))
            z = np.minimum(y, op["a"] + op["k"] * x)
        elif typ == "blend_alt":
            dn = op.get("alt_dir", "alt")
            if dn not in alt_cache:
                alt_cache[dn] = _pk_alt_forecast(dn, actions, initial)
            z = (1.0 - op["w"]) * y + op["w"] * np.asarray(alt_cache[dn][k], dtype=float)
        else:
            continue
        if "lo" in op:
            z = np.maximum(z, op["lo"])
        if "hi" in op:
            z = np.minimum(z, op["hi"])
        out[k] = np.where(mask, z, y)
    return out


_LAYERS["pub_knob"] = _pub_knob
