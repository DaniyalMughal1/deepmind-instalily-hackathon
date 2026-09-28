"""Write the ad_win_rival structure entry (JSON) from fitted params (.npy, r4_winrival_fit PN order)."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PN = ['wmax', 's', 'k', 'gam', 'lam', 'tau', 'tau_up']

if __name__ == "__main__":
    p = np.load(sys.argv[1])
    blend = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    m = json.loads((ROOT / "models/release/top5/R3/ad_auction/model.json").read_text())
    rs = [s for s in m["structure"] if s["kind"] == "ad_auction_reach"][0]
    e = {"kind": "ad_win_rival", "bounds": rs["bounds"], "ref": rs["ref"], "edges": rs["edges"],
         "reach": {k: float(rs["par"][k]) for k in ("c", "g", "beta", "kappa", "tau")},
         "win": {k: float(v) for k, v in zip(PN, p)}, "blend": blend,
         "note": "PUBLIC_TOP5 R4: win from per-audience rival pressure (rival capital leaves targeted bins), paced by "
                 "the frozen throttle; spend/conversions untouched"}
    Path(sys.argv[2]).write_text(json.dumps(e))
