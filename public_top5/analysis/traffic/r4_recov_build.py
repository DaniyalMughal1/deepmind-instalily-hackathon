"""Build the Round-4 traffic recovery-cycle candidate(s) under models/release/top5/cand4/traffic/<name>/ (new folders only).

Base: models/release/top5/R3/traffic (public 0.7338). Candidate = base + ONE appended layer (source text from
public_top5/analysis/traffic/r4_recov_layer.py, verbatim) + one structure entry appended after traffic_speed_load_ovg:
  r4_recov   traffic_recovery_cycle: empty-network pulse response (P1 template, TR-S1 intensity scaling, arrival lags,
             starved-route capacity flow) + post-pulse discharge (per-route discharge length, hold / ramp / jump speed
             shape, discharge flows) on recovery-box pulses and the r-like closures after them; carry-over pulses
             continue from the equivalent pulse age.
Prints each folder's sha (mkvariant.folder_sha, the ledger algorithm). Refuses to overwrite.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
sys.path.insert(0, str(ROOT / 'public_top5' / 'analysis' / 'traffic'))
import mkvariant  # noqa: E402

BASE = ROOT / 'models/release/top5/R3/traffic'
OUT = ROOT / 'models/release/top5/cand4/traffic'
AN = ROOT / 'public_top5/analysis/traffic'
BANNED = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_", "open(")


def entry(**kw):
    from r4_recov_lab import RECOV
    e = dict(RECOV, **kw)
    e['note'] = ('R4: deterministic empty-network recovery cycle: box pulses (all controls >= 0.65 toward p) from an '
                 'empty/modelled network replay the P1 pulse template (TR-S1 intensity k) and the r-closure after them '
                 'replays the discharge (D_x, hold/ramp/jump speeds, discharge flows); templates/levels from P1, E101-E103')
    return e


CANDS = {'r4_recov': dict(carry=True, e_a=2.0, clean_pad=2)}


def build(name, kw):
    out = OUT / name
    if out.exists():
        sys.exit(f'refusing: {out} exists')
    src = (BASE / 'predict.py').read_text()
    layer = (AN / 'r4_recov_layer.py').read_text()
    assert "_LAYERS['traffic_recovery_cycle']" in layer and 'traffic_recovery_cycle' not in src
    new_src = src.rstrip('\n') + '\n\n\n' + layer
    for b in BANNED:
        assert b not in layer, b
    for b in BANNED[:-1]:
        assert b not in new_src, b
    model = json.loads((BASE / 'model.json').read_text())
    model['structure'] = list(model['structure']) + [entry(**kw)]
    out.mkdir(parents=True)
    (out / 'predict.py').write_text(new_src)
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    return mkvariant.folder_sha(out)


if __name__ == '__main__':
    names = sys.argv[1:] or list(CANDS)
    for nm in names:
        sha = build(nm, CANDS[nm])
        sys.stdout.write(json.dumps({'out': f'models/release/top5/cand4/traffic/{nm}', 'folder_sha': sha}) + '\n')
