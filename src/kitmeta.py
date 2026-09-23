"""Parse kit/briefs.md into static/kit_meta.json.

Per system: observables, intervention bounds, reference recovery action r,
reference pulse action p, and the prior scale class used to size the pilot.
The gateway's brief() is authoritative once fetched; this lets everything that
doesn't need credentials (templates, schedules, harness) work today.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = [
    "epidemic", "market", "traffic", "power_grid", "supply_chain",
    "wildlife", "reservoir", "ad_auction", "social_contagion", "hospital_queue",
]
# Prior scale class (plan §5): autonomous / seasonal systems get the longer pilot.
PRIOR_CLASS = {s: "MEDIUM" for s in SYSTEMS}
PRIOR_CLASS.update({s: "SLOW" for s in ("epidemic", "wildlife", "social_contagion", "reservoir")})


def parse(text):
    sections = re.split(r"^## ", text, flags=re.M)[1:]
    meta = {}
    for sec in sections:
        name = sec.split("\n", 1)[0].strip()
        if name not in SYSTEMS:
            continue
        obs_line = re.search(r"^Observables: (.+?)\.\s*$", sec, flags=re.M)
        observables = [o.strip() for o in obs_line.group(1).split(",")]
        bounds = {}
        for row in re.finditer(r"^\| (\w+) \| ([-\d.]+) \| ([-\d.]+) \|\s*$", sec, flags=re.M):
            bounds[row.group(1)] = [float(row.group(2)), float(row.group(3))]
        r = json.loads(re.search(r"Reference recovery action: `(\{.+?\})`", sec).group(1))
        p = json.loads(re.search(r"Reference pulse action: `(\{.+?\})`", sec).group(1))
        assert set(r) == set(bounds) == set(p), name
        for c in bounds:
            lo, hi = bounds[c]
            assert lo <= r[c] <= hi and lo <= p[c] <= hi, (name, c)
        meta[name] = {
            "observables": observables,
            "bounds": bounds,
            "controls": list(bounds),
            "r": r,
            "p": p,
            "prior_class": PRIOR_CLASS[name],
        }
    missing = set(SYSTEMS) - set(meta)
    if missing:
        raise ValueError(f"briefs.md missing systems: {sorted(missing)}")
    return meta


def load():
    return json.loads((ROOT / "static" / "kit_meta.json").read_text())


if __name__ == "__main__":
    meta = parse((ROOT / "kit" / "briefs.md").read_text())
    out = ROOT / "static" / "kit_meta.json"
    out.write_text(json.dumps(meta, indent=2) + "\n")
    for s, m in meta.items():
        print(f"{s:17s} obs={len(m['observables'])} controls={len(m['controls'])} class={m['prior_class']}")
