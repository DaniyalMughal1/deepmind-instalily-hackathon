"""Build the Round-4 traffic candidates under models/release/top5/cand4/traffic/<name>/ (new folders only).

Base: models/release/top5/R3/traffic (public 0.7338). Each candidate = base + ONE appended layer (source text from
public_top5/analysis/traffic/r4_<layer>_layer.py, verbatim) + one structure entry appended after traffic_speed_load_ovg:
  r4_starve    traffic_route_starve, parts flow_starved + flow_other + speed_other (route-starved settled holds:
               starved route = green-share capacity kappa*share, other route = demand q/2 and TR-S1 speed law)
  r4_perroute  traffic_route_starve, parts flow_other + speed_other only (per-route guard, no capacity write)
  r4_relax     traffic_hold_relax, parts speed_load + flow_load + drain (transit-lag relaxation between modelled
               steady states)
Prints each folder's sha (mkvariant.folder_sha, the ledger algorithm). Refuses to overwrite.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import mkvariant  # noqa: E402

BASE = ROOT / 'models/release/top5/R3/traffic'
OUT = ROOT / 'models/release/top5/cand4/traffic'
AN = ROOT / 'public_top5/analysis/traffic'
BANNED = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")

base_model = json.loads((BASE / 'model.json').read_text())
OVG = [s for s in base_model['structure'] if s['kind'] == 'traffic_speed_load_ovg'][0]
GATE = [s for s in base_model['structure'] if s['kind'] == 'traffic_empty_gate'][0]
COMMON = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'a', 'b', 'bounds', 'controls', 'ref', 'q2_min', 'q2_max',
                              'route_guard_frac', 'ov_win', 'ov_q2', 'v_lo', 'v_hi', 'K')}

STARVE = dict(COMMON, kind='traffic_route_starve', enabled=True, cap_frac=1.0, q2_other_max=17.5,
              parts=['flow_starved', 'flow_other', 'speed_other'],
              note='R4: per-route min(q/2, kappa*share) on route-starved settled holds; TR-S1 law on the unstarved route')
PERROUTE = dict(STARVE, parts=['flow_other', 'speed_other'],
                note='R4: per-route guard: unstarved route of a route-starved settled hold gets demand q/2 and the TR-S1 law')
RELAX = dict(COMMON, kind='traffic_hold_relax', enabled=True,
             v_empty={'a': GATE['v_fresh']['a'], 'b': GATE['v_fresh']['b']},
             lag_v=5, tau_v=6.0, lag_v0=5, tau_r=3.3, lag_f=10, tau_f=1.0, lag_vd=12, tau_vd=3.0, lag_fd=11, tau_fd=2.0,
             parts=['speed_load', 'flow_load', 'drain'],
             note='R4: transit-lag relaxation between modelled steady states (TR-S1/demand_flow loaded state, empty state)')

CANDS = {
    'r4_starve': ('r4_starve_layer.py', STARVE),
    'r4_perroute': ('r4_starve_layer.py', PERROUTE),
    'r4_relax': ('r4_relax_layer.py', RELAX),
}


def build(name, layer_file, entry):
    out = OUT / name
    if out.exists():
        sys.exit(f'refusing: {out} exists')
    out.mkdir(parents=True)
    src = (BASE / 'predict.py').read_text()
    layer = (AN / layer_file).read_text()
    assert f"_LAYERS['{entry['kind']}']" in layer and entry['kind'] not in src
    new_src = src.rstrip('\n') + '\n\n\n' + layer
    for b in BANNED:
        assert b not in new_src, b
    (out / 'predict.py').write_text(new_src)
    model = json.loads((BASE / 'model.json').read_text())
    model['structure'] = list(model['structure']) + [entry]
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    return mkvariant.folder_sha(out)


if __name__ == '__main__':
    names = sys.argv[1:] or list(CANDS)
    for nm in names:
        lf, entry = CANDS[nm]
        sha = build(nm, lf, entry)
        sys.stdout.write(json.dumps({'out': f'models/release/top5/cand4/traffic/{nm}', 'folder_sha': sha}) + '\n')
