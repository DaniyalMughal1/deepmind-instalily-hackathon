"""R5/R6 traffic candidates (new folders only under models/release/top5/cand5/traffic/).
  A  r5_starve     = cand4/r4_starve (R3 + traffic_route_starve layer, built on R3), note relabelled R5.
  B  r6_k15_onA    = r5_starve with settle length K=15 in traffic_demand_flow (flows) and traffic_speed_load_ovg (speeds).
  B  r6_k15_alone  = R3 with the same K=15 change.
The starve layer keeps its own K=25."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R3 = ROOT / 'models/release/top5/R3/traffic'
STARVE = ROOT / 'models/release/top5/cand4/traffic/r4_starve'
OUT = ROOT / 'models/release/top5/cand5/traffic'


def build(src, name, edit):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists; refusing to overwrite')
    d.mkdir(parents=True)
    shutil.copyfile(src / 'predict.py', d / 'predict.py')
    m = json.loads((src / 'model.json').read_text())
    edit(m)
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')
    return d


def relabel(m):
    for s in m['structure']:
        if s.get('kind') == 'traffic_route_starve':
            s['note'] = 'R5: per-route min(q/2, kappa*share) on route-starved settled holds; TR-S1 law on the unstarved route'


def k15(m):
    hit = 0
    for s in m['structure']:
        if s.get('kind') in ('traffic_demand_flow', 'traffic_speed_load_ovg'):
            s['K'] = 15
            hit += 1
    assert hit == 2, hit


if __name__ == '__main__':
    a = build(STARVE, 'r5_starve', relabel)
    build(a, 'r6_k15_onA', k15)
    build(R3, 'r6_k15_alone', k15)
