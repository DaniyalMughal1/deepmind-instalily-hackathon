"""Build the traffic speed candidates under models/release/top5/cand/traffic/<name>/ (new folders only).

Base: models/release/top5/R2/traffic (st7 V0, public 0.7201). Each candidate = base + ONE appended speed layer:
  trs1          TR-S1 traffic_speed_load, the Shadow lane's sealed deploy block (FIT_DEPLOY, q2 in [3, 17.5],
                shared route guard 0.9, K 25); apply-side source text copied verbatim from the Shadow layer.py
                (same embedding as the Shadow trs1_common.factory_text()).
  trs1_ovg      same law and constants + overload-recency guard: no write until >= 60 steps after the last
                overloaded step (ramp > 0 and q/2 > kappa * min(sig, 1 - sig) or q/2 > q2_max).
  trs1_ovg_k15  trs1_ovg with the settle clock K = 15 instead of 25.
The layer writes speed_a / speed_b only; its mask reads actions only (never the incoming flows), so its output on the
st7 base equals its output on the st4 base it was sealed on (st4 / st7 speeds are byte-identical).
"""
import json
import shutil
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5' / 'tools'))
import mkvariant  # noqa: E402

LANE = Path('<shadow-lab>/structure/r6/sat/traffic_speed_load')
BASE = ROOT / 'models/release/top5/R2/traffic'
OUT = ROOT / 'models/release/top5/cand/traffic'
EMBED = "# ---- {kind}: apply-side code of the Shadow lane structure/r6/sat/traffic_speed_load/layer.py{note} ----\n"

src = (LANE / 'layer.py').read_text()
APPLY = src[src.index('KIND = '):src.index('# ---- fit side')].rstrip() + '\n'
assert APPLY.count('\ndef apply(') == 1

OLD_Q = '''    m &= (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"]))
    return m, q2
'''
NEW_Q = '''    m &= (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"]))
    ov_win = st.get("ov_win")
    if ov_win is not None and len(q2):
        # overload-recency guard: a loaded hold entered from an overloaded state first drains its queue
        over = (ramp > RAMP_EPS) & ((q2 > kappa * np.minimum(sig, 1.0 - sig)) | (q2 > float(st.get("ov_q2", st["q2_max"]))))
        idx = np.where(over, np.arange(len(q2)), -10 ** 9)
        m &= (np.arange(len(q2)) - np.maximum.accumulate(idx)) >= int(ov_win)
    return m, q2
'''
assert APPLY.count(OLD_Q) == 1


def factory(kind, apply_text, note=''):
    return ("\n\n" + EMBED.format(kind=kind, note=note) + f"def _make_{kind}():\n    import math\n\n    import numpy as np\n\n"
            + textwrap.indent(apply_text, "    ", lambda line: line.strip() != "") + "    return apply\n\n\n"
            f"_LAYERS['{kind}'] = _make_{kind}()\n")


def build(name, kind, apply_text, block_extra, note=''):
    out = OUT / name
    if out.exists():
        sys.exit(f'refusing: {out} exists')
    out.mkdir(parents=True)
    for f in ('predict.py', 'model.json'):
        shutil.copy2(BASE / f, out / f)
        (out / f).chmod(0o644)
    (out / 'predict.py').write_text((BASE / 'predict.py').read_text() + factory(kind, apply_text, note))
    model = json.loads((BASE / 'model.json').read_text())
    blk = json.loads((LANE / 'deploy_params.json').read_text())
    blk['kind'] = kind
    blk.update(block_extra)
    model['structure'] = list(model['structure']) + [blk]
    (out / 'model.json').write_text(json.dumps(model))
    sha = mkvariant.folder_sha(out)
    sys.stdout.write(json.dumps({'out': str(out.relative_to(ROOT)), 'folder_sha': sha}) + '\n')


if __name__ == '__main__':
    build('trs1', 'traffic_speed_load', APPLY, {})
    ovg = APPLY.replace(OLD_Q, NEW_Q)
    note = ' + overload-recency guard (ov_win)'
    build('trs1_ovg', 'traffic_speed_load_ovg', ovg, {'ov_win': 60, 'ov_q2': 17.5}, note)
    build('trs1_ovg_k15', 'traffic_speed_load_ovg', ovg, {'ov_win': 60, 'ov_q2': 17.5, 'K': 15}, note)
