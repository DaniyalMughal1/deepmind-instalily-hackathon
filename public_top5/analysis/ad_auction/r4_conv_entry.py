"""Write the ad_conv_funnel structure entry (JSON) from a fitted theta vector (.npy, gm2 NAMES order)."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
KN = [2, 3, 5, 8, 11, 14, 17, 20, 24, 28, 33, 40, 48]
PN = ['e0', 'a', 'u', 'alpha', 'delta', 'F', 'b', 'hs', 'bp', 'kc', 'tc']


def entry(theta, blend=1.0, note=""):
    m = json.loads((ROOT / "models/release/top5/R3/ad_auction/model.json").read_text())
    rs = [s for s in m["structure"] if s["kind"] == "ad_auction_reach"][0]
    conv = {k: float(v) for k, v in zip(PN, theta[:11])}
    conv["h"] = [float(abs(v)) for v in theta[11:]]
    return {"kind": "ad_conv_funnel", "bounds": rs["bounds"], "ref": rs["ref"], "edges": rs["edges"],
            "reach": {k: float(rs["par"][k]) for k in ("c", "g", "beta", "kappa", "tau")},
            "knots": KN, "dmax": 49, "conv": conv, "hi": 15.0, "blend": float(blend),
            "note": note or "PUBLIC_TOP5 R4: conversions from per-audience purchase funnel (prep, convertible pool, "
                            "fulfillment delay kernel, saturating capacity) driven by the final spend"}


if __name__ == "__main__":
    th = np.load(sys.argv[1])
    blend = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    Path(sys.argv[2]).write_text(json.dumps(entry(th, blend)))
