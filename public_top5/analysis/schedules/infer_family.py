"""Schedule-family inference from the exact public deltas (read-only on every model folder).

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/schedules/infer_family.py [--episodes 24] [--out ...]

For every public_top5/experiments.jsonl row: base folder (the previous public-max, from base_version) vs variant folder
models/release/top5/R<k>/<system>.  bite = mean over steps and observables of min(|variant - base| / sigma, 1), an upper
bound on |public delta| for a schedule family (sigma = localeval convention, SD of every local reading).
  1) per hold type (all_types tagged episodes; each step credited to the hold type that produced it)
  2) per full family (pubsched.FAMILIES), with history effects included.
Writes a JSON table to --out.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402


def base_folder(row):
    s, bv = row["system"], row["base_version"]
    if bv.startswith("top5-R"):
        return f"models/release/top5/{bv[5:]}/{s}"
    return f"models/release/{bv}/{s}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=24)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--out", default=str(ROOT / "public_top5/analysis/schedules/bite_table.json"))
    ap.add_argument("--families", default=",".join(ps.FAMILIES))
    ap.add_argument("--rows", default="", help="comma list of row indices (default all)")
    a = ap.parse_args()
    meta_all = json.loads((ROOT / "static" / "kit_meta.json").read_text())
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    rows = [json.loads(x) for x in (ROOT / "public_top5/experiments.jsonl").read_text().splitlines() if x.strip()]
    sig_cache, out = {}, []
    fams = a.families.split(",")
    keep = {int(x) for x in a.rows.split(",") if x.strip()}
    for i, row in enumerate(rows):
        if keep and i not in keep:
            continue
        s = row["system"]
        bf, vf = base_folder(row), f"models/release/top5/{row['round']}/{s}"
        if not (ROOT / bf / "predict.py").is_file() or not (ROOT / vf / "predict.py").is_file():
            print("skip", row["round"], s, bf, vf, file=sys.stderr)
            continue
        meta = meta_all[s]
        obs = meta["observables"]
        if s not in sig_cache:
            sig_cache[s] = le.sigmas(le.load_runs(s))
        sig = sig_cache[s]
        bm, vm = le.load(bf), le.load(vf)
        st = census[s]["stats"]

        def run(acts, rng):
            init = {k: float(rng.uniform(st[k]["quantiles"]["min"], st[k]["quantiles"]["max"])) for k in obs}
            yb = bm.predict(dict(init), list(acts), {})
            yv = vm.predict(dict(init), list(acts), {})
            d = np.array([[min(abs(float(v[k]) - float(b[k])) / sig[k], 1.0) for k in obs] for b, v in zip(yb, yv)])
            return d.mean(1)

        rec = {"round": row["round"], "system": s, "delta": row["delta"], "base": bf, "variant": vf,
               "change": row.get("change", "")[:90], "types": {}, "families": {}}
        rng = np.random.default_rng(a.seed)
        acc = {t: [] for t in ps.HOLD_TYPES}
        for _ in range(a.episodes):
            acts, tags = ps.tagged(meta, 4000, rng)
            d = run(acts, rng)
            for t, x in zip(tags, d):
                acc[t].append(x)
        for t, xs in acc.items():
            xs = np.array(xs)
            rec["types"][t] = {"bite": float(xs.mean()) if len(xs) else None,
                               "frac": float(np.mean(xs > 0)) if len(xs) else None}
        for f in fams:
            rng = np.random.default_rng(a.seed + 1)
            ds = np.concatenate([run(ps.FAMILIES[f](meta, 4000, rng), rng) for _ in range(a.episodes)])
            rec["families"][f] = {"bite": float(ds.mean()), "frac": float(np.mean(ds > 0))}
        out.append(rec)
        print(f"{i:2d} {row['round']} {s:16s} pub {row['delta']:+.4f} | "
              + " ".join(f"{t}:{rec['types'][t]['bite']:.4f}" for t in ps.HOLD_TYPES) + " || "
              + " ".join(f"{f}:{rec['families'][f]['bite']:.4f}" for f in fams), flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
