"""R4 power_grid: build the Round-4 candidate folders from the R3 public-max base (never modifies the base).

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r4_build.py PD_DEPLOY.json

Candidates (models/release/top5/cand4/power_grid/):
  r4_load_pd    R3 + pg_load_pd: load re-forecast by a load-only modal model on price + dispatch inputs (demand law;
                interconnector / charging do not enter demand). Parameters from r4_load_pd_deploy.py.
  r4_cap08      R3 with the gated (reserve_dispatch >= 0.5) renewable cap a 0.10 -> 0.08 (= cand/pg_cap08_disp's
                model.json on the R3 chain).
  r4_d0cap16    R3 + one pub_knob op: renewable cap a=0.16 (k 0.36) replaces a=0.12 on reserve_dispatch < 0.5 rows
                (W2 dispatch-0 curtailment line 0.163 + 0.36 ic). Implemented as a cap_linear op gated to dispatch
                [-1e9, 0.5) applied to the root prediction via the existing chain: the R2 all-row a=0.12 op is
                re-gated to dispatch >= 0.5 and a new dispatch < 0.5 op at a=0.16 is added.
Metadata (sha, edits) is written next to this script as r4_build_meta.json (outside the ZIP).
"""
import copy
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

BASE = ROOT / "models/release/top5/R3/power_grid"
OUT = ROOT / "models/release/top5/cand4/power_grid"

LAYER_SRC = '''

# ------------------------------------------------------------------ R4 PUBLIC_TOP5 power_grid layer (pg_load_pd)
# Demand law for load. The load channel is re-forecast by a load-only modal output-error model whose inputs are
# price_signal and reserve_dispatch only (u and u^2, u normalised to the bounds, as in phi()). Interconnector and
# charging allowance do not enter demand: out of sample (W2, t 1326-1420) the true load stays at 92-94 while the
# interconnector steps .288 -> .1 -> 0 -> .2, and E102A / E102B show identical load with charging 0 vs 1.
# Fitted with the src/l1.py loss on every local row (public_top5/analysis/power_grid/r4_load_pd_deploy.py).
# Median over members, clipped to the load envelope. Frequency and renewable_share are unchanged.
def _pg_load_pd(st, actions, initial, out):
    n = len(actions)
    if n == 0 or "load" not in out:
        return out
    cols = []
    for c, lo, hi in zip(st["controls"], st["u_lo"], st["u_hi"]):
        ref = float(st["r"][c])
        v = np.empty(n, dtype=float)
        for i, a in enumerate(actions):
            x = a.get(c) if isinstance(a, dict) else None
            try:
                x = ref if x is None else float(x)
            except (TypeError, ValueError):
                x = ref
            v[i] = x if math.isfinite(x) else ref
        cols.append(np.clip((v - lo) / (hi - lo if hi > lo else 1.0), -0.5, 1.5))
    U = np.column_stack(cols)
    Phi = np.hstack([U, U * U])
    ys = []
    for m in st["members"]:
        lam = np.array(m["lam_re"], dtype=float) + 1j * np.array(m["lam_im"], dtype=float)
        B = np.array(m["B_re"], dtype=float) + 1j * np.array(m["B_im"], dtype=float)
        b = np.array(m["b_re"], dtype=float) + 1j * np.array(m["b_im"], dtype=float)
        xb = np.array(m["xbar_re"], dtype=float) + 1j * np.array(m["xbar_im"], dtype=float)
        C = np.array(m["C_re"], dtype=float) + 1j * np.array(m["C_im"], dtype=float)
        V = (Phi @ B.T + b) * (1.0 - np.abs(lam))
        Z = np.column_stack([filt(lam[j], V[:, j], xb[j]) for j in range(len(lam))])
        ys.append(((Z @ C.T).real + Phi @ np.array(m["D"], dtype=float).T + np.array(m["d"], dtype=float))[:, 0])
    y = st["mu"] + st["sd"] * np.median(np.stack(ys), axis=0)
    y = np.clip(y, st["lo"], st["hi"])
    if len(y) != n or not np.all(np.isfinite(y)):
        return out
    new = dict(out)
    new["load"] = y
    return new


_LAYERS["pg_load_pd"] = _pg_load_pd
'''


def copy_base(dst):
    if dst.exists():
        sys.exit(f"refusing: {dst} exists")
    dst.mkdir(parents=True)
    for p in BASE.iterdir():
        if p.name.startswith(".") or p.name == "__pycache__" or p.suffix == ".pyc":
            continue
        shutil.copy2(p, dst / p.name)
        (dst / p.name).chmod(0o644)


def main():
    pd = json.loads(Path(sys.argv[1]).read_text())
    base_model = json.loads((BASE / "model.json").read_text())
    meta = {"base": str(BASE.relative_to(ROOT)), "base_sha": folder_sha(BASE), "candidates": {}}

    # r4_load_pd
    d = OUT / "r4_load_pd"
    copy_base(d)
    m = copy.deepcopy(base_model)
    ob = m["obs"]["load"]
    layer = {"kind": "pg_load_pd", "controls": ["price_signal", "reserve_dispatch"],
             "r": {"price_signal": m["r"]["price_signal"], "reserve_dispatch": m["r"]["reserve_dispatch"]},
             "u_lo": [m["u_lo"][0], m["u_lo"][1]], "u_hi": [m["u_hi"][0], m["u_hi"][1]],
             "mu": pd["mu"], "sd": pd["sd"], "lo": ob["lo"], "hi": ob["hi"],
             "members": [{k: v for k, v in mm.items() if k != "loss"} for mm in pd["members"]],
             "fit": {"cols_of_st2_phi": pd["cols"], "n": 3, "tau_max": 300.0, "seeds": [0, 1, 2, 3, 4],
                     "rows": "all local (E103L+W1+W2, E101A/B, E102A/B, P1)"}}
    assert pd["cols"] == [0, 1, 4, 5] and m["controls"][:2] == ["price_signal", "reserve_dispatch"]
    m["structure"] = list(m["structure"]) + [layer]
    (d / "model.json").write_text(json.dumps(m))
    (d / "predict.py").write_text((BASE / "predict.py").read_text() + LAYER_SRC)
    meta["candidates"]["r4_load_pd"] = {"sha": folder_sha(d), "edit": "append pg_load_pd layer + structure entry"}

    # r4_cap08
    d = OUT / "r4_cap08"
    copy_base(d)
    m = copy.deepcopy(base_model)
    assert m["structure"][2]["ops"][0]["a"] == 0.1 and m["structure"][2]["ops"][0]["gate"]["lo"] == 0.5
    m["structure"][2]["ops"][0]["a"] = 0.08
    (d / "model.json").write_text(json.dumps(m))
    meta["candidates"]["r4_cap08"] = {"sha": folder_sha(d), "edit": "structure.2.ops.0.a 0.10 -> 0.08"}

    # r4_d0cap16
    d = OUT / "r4_d0cap16"
    copy_base(d)
    m = copy.deepcopy(base_model)
    op1 = m["structure"][1]["ops"][0]
    assert op1["a"] == 0.12 and "gate" not in op1
    op1["gate"] = {"control": "reserve_dispatch", "lo": 0.5, "hi": 1e9, "ref": 0.0}
    m["structure"][1]["ops"].append({"obs": "renewable_share", "type": "cap_linear", "control": "interconnector",
                                     "ref": 1.0, "a": 0.16, "k": 0.36,
                                     "gate": {"control": "reserve_dispatch", "lo": -1e9, "hi": 0.4999999, "ref": 0.0}})
    (d / "model.json").write_text(json.dumps(m))
    meta["candidates"]["r4_d0cap16"] = {"sha": folder_sha(d), "edit": "structure.1: a=0.12 op gated to dispatch>=0.5; new op a=0.16 on dispatch<0.5"}
    (Path(__file__).with_name("r4_build_meta.json")).write_text(json.dumps(meta, indent=1))
    sys.stdout.write(json.dumps(meta, indent=1) + "\n")


if __name__ == "__main__":
    main()
