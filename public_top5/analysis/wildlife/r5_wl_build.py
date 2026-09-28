"""Build R5/R6 wildlife candidates (never modifies bases):
  cand5/wildlife/r5_pred_slew          R4 public-max + wl_pred_slew (slew-limited corridor recovery; replaces wl_pred_law)
  cand5/wildlife/r6_prey_noknife_onA   r5_pred_slew + gated prey law on the knife-edge band rows (gmax -> -1000)
  cand5/wildlife/r6_prey_noknife_alone R4 public-max + the same noknife edit
Coefficients: lstsq on observed prey, E103L t=150..1350 + P1 t=150..350 (R3 rows), spec tu 8 / td 6 / cap 1/16,
slow corridor EMA 40, starvation EMA 10 -> 40 (r5_wl_slew_cv.py block-CV winner)."""
import sys, json
from pathlib import Path
sys.path.insert(0, 'public_top5/tools')
import mkvariant as mk
exec(open('public_top5/analysis/wildlife/r5_wl_slew_cv.py').read().rsplit("\nif __name__", 1)[0])
ROOT = Path('.').resolve()
BASE = ROOT / 'models/release/top5/R4/wildlife'
C = ROOT / 'models/release/top5/cand5/wildlife'
SPEC = (8.0, 6.0, 1.0 / 16.0, 40.0, 10.0, 40.0)
coef = {o: [float(v) for v in fit(SPEC, o, BLOCKS)] for o in PAIR}
LAYER = '''


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R5 wildlife slew predator law (wl_pred_slew)
# wl_pred_law with a slew-limited fast corridor state (open corridor = fast emigration; closing = re-settlement of
# returning animals at a capped rate, so regional predator totals recover near-linearly instead of exponentially):
#   c > z: z += (c - z) / tau_up;   c <= z: z -= min((z - c) / tau_dn, cap);   z(-1) = 0
#   pred_i(t) = a_i + bf_i z(t) + bs_i EMA_ts(c) + g_i EMA_s2(EMA_s1(max(0, (X0 - prey_i) / X0)))
# Rows with 1-based t < t_a keep the incoming forecast; linear ramp to the law over t_a..t_b (as wl_pred_law).
def _wps_slew(c, tu, td, cap):
    z = np.empty(len(c), dtype=float)
    p = 0.0
    for i in range(len(c)):
        v = float(c[i])
        if v > p:
            p = p + (v - p) / tu
        else:
            p = p - min((p - v) / td, cap)
        z[i] = p
    return z


def _wl_pred_slew(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    lo_c, hi_c = st.get("corridor_bounds", [0.0, 1.0])
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), lo_c, hi_c)
    zf = _wps_slew(c, float(st["tau_up"]), float(st["tau_dn"]), float(st["cap"]))
    es = _wpl_ema(c, st["tau_slow"])
    t = np.arange(1, n + 1, dtype=float)
    w = np.clip((t - float(st["t_a"])) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    X0 = float(st["X0"])
    for o, po in st["prey_of"].items():
        if o not in out or po not in out:
            continue
        prey = np.nan_to_num(np.asarray(out[po], dtype=float), nan=X0, posinf=X0, neginf=0.0)
        s = np.clip((X0 - np.maximum(prey, 0.0)) / X0, 0.0, None)
        d = _wpl_ema(_wpl_ema(s, st["tau_s"][0]), st["tau_s"][1])
        bf, bs, g, a = [float(v) for v in st["coef"][o]]
        law = np.clip(a + bf * zf + bs * es + g * d, float(st["lo"]), float(st["hi"]))
        y0 = np.asarray(out[o], dtype=float)
        res[o] = (1.0 - w) * y0 + w * law
    return res


_LAYERS["wl_pred_slew"] = _wl_pred_slew
'''
def slew_edit(m):
    st = m['structure']
    i = [k for k, l in enumerate(st) if l.get('kind') == 'wl_pred_law']
    assert len(i) == 1 and st[i[0] + 1]['kind'] == 'wl_pred_su'
    old = st[i[0]]
    st[i[0]] = {"kind": "wl_pred_slew", "prey_of": old["prey_of"], "corridor_bounds": old["corridor_bounds"],
                "tau_up": SPEC[0], "tau_dn": SPEC[1], "cap": SPEC[2], "tau_slow": SPEC[3], "tau_s": [SPEC[4], SPEC[5]],
                "X0": 100.0, "coef": coef, "coef_order": ["b_fast_slew", "b_ema40_corridor", "g_starvation", "a"],
                "t_a": old["t_a"], "t_b": old["t_b"], "lo": old["lo"], "hi": old["hi"],
                "fit": "lstsq on observed prey, E103L t=150..1350 + P1 t=150..350; 6-block CV (sigma x0.18) +0.012/pred obs, fit<=1150 late test +0.039"}
def noknife_edit(m):
    st = [l for l in m['structure'] if l.get('kind') == 'wildlife_gated_qh']
    assert len(st) == 1
    st[0]['gmax'] = {'prey_north': -1000.0, 'prey_south': -1000.0}
def build(name, src, edit, layer=None):
    out = C / name
    mk.copy_model(src, out)
    for p in out.rglob('*'):
        if p.is_file():
            p.chmod(0o644)
    if layer:
        (out / 'predict.py').write_text((out / 'predict.py').read_text() + layer)
    m = json.loads((out / 'model.json').read_text())
    edit(m)
    (out / 'model.json').write_text(json.dumps(m))
    sys.stdout.write('%s %s\n' % (out.relative_to(ROOT), mk.folder_sha(out)))
    return out
if __name__ == '__main__':
    sys.stdout.write('coef %s\n' % json.dumps(coef))
    a = build('r5_pred_slew', BASE, slew_edit, LAYER)
    build('r6_prey_noknife_onA', a, noknife_edit)
    build('r6_prey_noknife_alone', BASE, noknife_edit)
