"""Build the W1/W2 ad_auction candidates (new folders only) from the R8 public-max base.

  A        w1_ad_refgate_plat   : R8 + ref spend-law gate widened to any budget_cap (bid/breadth at reference) +
                                  ad_ref_plateau (D 0.5, tau 120) appended last
  B_onA    w2_ad_ageblend_onA   : A + ad_spend_ageblend (wmax 1.0, tau 50, breadth 0.45-0.8, bid 2-5) before the swap
  B_alone  w2_ad_ageblend_alone : R8 + the same ad_spend_ageblend layer
"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE = ROOT / "models/release/top5/R8/ad_auction"
OUT = ROOT / "models/release/top5/candW/ad_auction"
REF = {"bid": 1.5, "budget_cap": 20.0, "targeting_breadth": 0.55}


def idx(M, kind):
    return [i for i, l in enumerate(M["structure"]) if l["kind"] == kind][0]


def gate_wide(M):
    M = copy.deepcopy(M)
    M["structure"][idx(M, "ad_spend_r6_swap")]["rules"][0]["gate"]["budget_cap"] = [0.0, 100.0]
    return M


def add_plat(M, D=0.5, tau=120.0):
    M = copy.deepcopy(M)
    M["structure"].append({"kind": "ad_ref_plateau", "ref": dict(REF), "tol": 1e-6, "D": D, "tau": tau,
                           "note": "PUBLIC_TOP5 W1: reference (bid, breadth) spend approaches its long-run plateau (~12.75) "
                                   "slowly; spend += D (1 - exp(-age/tau)), clipped to [0, cap]"})
    return M


def add_blend(M, wmax=1.0, tau=50.0):
    M = copy.deepcopy(M)
    M["structure"].insert(idx(M, "ad_spend_r6_swap"), {
        "kind": "ad_spend_ageblend", "src": "_ad_spend_r6ref", "ref": dict(REF), "tol": 1e-6,
        "pulse_box": {"bid": [3.95, 5.0], "budget_cap": [76.0, 100.0], "targeting_breadth": [0.7075, 0.775]},
        "gate": {"targeting_breadth": [0.45, 0.8], "bid": [2.0, 5.0]}, "wmax": wmax, "tau": tau,
        "note": "PUBLIC_TOP5 W2: unbound interior holds (breadth 0.45-0.8, bid 2-5) move from the reach-law spend to the "
                "reference-law spend with hold age, w = wmax (1 - exp(-age/tau))"})
    return M


def write(name, M, srcs):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=False)
    (d / "model.json").write_text(json.dumps(M))
    (d / "predict.py").write_text((BASE / "predict.py").read_text() + "".join((HERE / s).read_text() for s in srcs))
    print("wrote", d)


if __name__ == "__main__":
    M0 = json.loads((BASE / "model.json").read_text())
    A = add_plat(gate_wide(M0))
    write("w1_ad_refgate_plat", A, ["w1_refplat_layer_src.py"])
    write("w2_ad_ageblend_onA", add_blend(A), ["w1_refplat_layer_src.py", "w2_ageblend_layer_src.py"])
    write("w2_ad_ageblend_alone", add_blend(M0), ["w2_ageblend_layer_src.py"])
