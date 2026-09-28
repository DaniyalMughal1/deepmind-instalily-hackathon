"""Build R7 wildlife food-surplus rebound candidates (never modifies bases):
  cand6/wildlife/r6_food_rebound   A: R5 public-max + wl_food_r7 (prey_north + prey_south), appended last (prey only)
  cand6/wildlife/r7_noknife_onA    B on A: r6_food_rebound + gated prey law on the knife-edge band (gmax -> -1000)
  cand6/wildlife/r7_noknife_alone  B alone: byte-identical copy of cand5/wildlife/r6_prey_noknife_onA (R5 + noknife)
  (scratch placement variants r7x_* are built only under the scratchpad for the placement check)
Parameters: r7_wl_food_fit.py all (soft_l1 least squares on q<5 rows within 120 steps of a q>=5 row, all runs);
recursion restricted to reference-like rows (q<=0.5, h>=0.9, c<=0.1); the early-only fit (t<=1150) gives, out of
sample on t>1150, prey_north .8493 -> .8645 and prey_south .7793 -> .7871."""
import sys, json, shutil
from pathlib import Path
sys.path.insert(0, 'public_top5/tools')
import mkvariant as mk
ROOT = Path('.').resolve()
C = ROOT / 'models/release/top5/cand6/wildlife'
P = json.loads((ROOT / 'public_top5/analysis/wildlife/r7_wl_food_params_all.json').read_text())
LAYER = '''


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 wildlife food-surplus rebound (wl_food_r7)
# Prey post-crash rebound through a regional food surplus S in [0, 1] (brief: food renewal shares a finite resource).
# S fills while this chain's prey forecast x is low and is eaten down once prey return (S(-1) = 0):
#   S += a (1 - S) clip((thx - x) / 10, 0, 1) - b S (x / K)^m,   clipped to [0, 1]
# On reference-like rows (q <= q_max, h >= h_min, c <= c_max) a rebound recursion runs, restarted from the previous
# output row at each entry into such a block:
#   z += r z (1 - (z / (ke (1 + M S)))^theta) - min(q, e z) - dh (1 - h) z - dc c z,   ke = K (1 - kh (1 - h)),  z >= fl
# and the output is y + min(1, S / sw) (z - y) (identity when S = 0). Other rows keep the incoming output.
# Any failure or non-finite value keeps the incoming output for that observable.
def _wfr_ctrl(actions, c, ref, lo, hi):
    return np.clip(_pk_ctrl(actions, c, ref), lo, hi)


def _wl_food_r7(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = _wfr_ctrl(actions, "hunting_quota", 0.0, 0.0, 8.0)
    h = _wfr_ctrl(actions, "habitat_protection", 1.0, 0.0, 1.0)
    c = _wfr_ctrl(actions, "corridor_access", 0.0, 0.0, 1.0)
    for o, pr in st["params"].items():
        if o not in out:
            continue
        try:
            yc = np.asarray(out[o], dtype=float)
            y = yc.copy()
            r_, th, Mx, a, b, thx, sw, mm = [float(pr[k]) for k in ("r", "theta", "M", "a", "b", "thx", "sw", "m")]
            K, kh, e, dh, dc, fl = [float(pr[k]) for k in ("K", "kh", "e", "dh", "dc", "fl")]
            S = 0.0
            z = None
            qr, hr, cr = [float(v) for v in st.get("ref_gate", [0.5, 0.9, 0.1])]
            for i in range(n):
                if q[i] <= qr and h[i] >= hr and c[i] <= cr:
                    if z is None:
                        z = float(y[i - 1]) if i > 0 else float(yc[0])
                    ke = K * (1.0 - kh * (1.0 - h[i]))
                    kf = ke * (1.0 + Mx * S)
                    zr = max(z, 0.0) / kf
                    z = max(fl, z + r_ * z * (1.0 - zr ** th) - min(q[i], e * z) - dh * (1.0 - h[i]) * z - dc * c[i] * z)
                    y[i] = yc[i] + min(1.0, S / sw) * (z - yc[i])
                else:
                    z = None
                xi = float(y[i])
                ramp = min(max((thx - xi) / 10.0, 0.0), 1.0)
                S = S + a * (1.0 - S) * ramp - b * S * (max(xi, 0.0) / K) ** mm
                S = min(max(S, 0.0), 1.0)
            if np.all(np.isfinite(y)):
                res[o] = y
        except Exception:
            res[o] = out[o]
    return res


_LAYERS["wl_food_r7"] = _wl_food_r7
'''
def entry(regions):
    m0 = json.loads((ROOT / 'models/release/top5/R5/wildlife/model.json').read_text())
    g = [l for l in m0['structure'] if l.get('kind') == 'wildlife_gated_qh'][0]
    names = ["r", "theta", "M", "a", "b", "thx", "sw", "m"]
    params = {}
    for o in regions:
        d = dict(zip(names, [float(v) for v in P[o]]))
        gp = g['params'][o]
        d.update(K=float(g['K'][o]), kh=float(gp['kh']), e=float(gp['e']), dh=float(gp['dh']), dc=float(gp['dc']), fl=float(gp['fl']))
        params[o] = d
    return {"kind": "wl_food_r7", "ref_gate": [0.5, 0.9, 0.1], "params": params,
            "fit": "soft_l1 lstsq (f_scale 0.3 sigma) on q<5 rows <=120 steps after a q>=5 row, all 6 runs, R5 chain prey, recursion on reference rows only; "
                   "early-only fit (t<=1150) out of sample t>1150: prey_north .8493 -> .8645, prey_south .7793 -> .7871; K / kh / e / dh / dc / fl from wildlife_gated_qh"}
def build(out, src, pos, regions=("prey_north", "prey_south")):
    out = Path(out)
    assert not out.exists(), out
    shutil.copytree(src, out, ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
    pp = out / 'predict.py'
    pp.write_text(pp.read_text() + LAYER)
    mp = out / 'model.json'
    m = json.loads(mp.read_text())
    st = m['structure']
    e = entry(regions)
    if pos == 'pre_pred':
        k = [i for i, l in enumerate(st) if l.get('kind') == 'wl_pred_slew'][0]
        st.insert(k, e)
    else:
        st.append(e)
    mp.write_text(json.dumps(m))
    return mk.folder_sha(out)
if __name__ == '__main__':
    A = C / 'r6_prey_noknife_onA'
    R5 = ROOT / 'models/release/top5/R5/wildlife'
    if len(sys.argv) > 1 and sys.argv[1] == 'scratch':
        S = Path(sys.argv[2])
        for pos in ('pre_pred', 'end'):
            for reg, tag in ((("prey_north",), 'n'), (("prey_north", "prey_south"), 'ns')):
                print(pos, tag, build(S / f'r7x_{pos}_{tag}', R5, pos, reg))
    else:
        print('r6_food_rebound', build(C / 'r6_food_rebound', R5, 'end'))
        out = C / 'r7_noknife_onA'
        assert not out.exists()
        shutil.copytree(C / 'r6_food_rebound', out, ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
        m = json.loads((out / 'model.json').read_text())
        g = [l for l in m['structure'] if l.get('kind') == 'wildlife_gated_qh']
        assert len(g) == 1
        g[0]['gmax'] = {'prey_north': -1000.0, 'prey_south': -1000.0}
        (out / 'model.json').write_text(json.dumps(m))
        print('r7_noknife_onA', mk.folder_sha(out))
        out = C / 'r7_noknife_alone'
        assert not out.exists()
        shutil.copytree(ROOT / 'models/release/top5/cand5/wildlife/r6_prey_noknife_onA', out, ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
        print('r7_noknife_alone', mk.folder_sha(out))
