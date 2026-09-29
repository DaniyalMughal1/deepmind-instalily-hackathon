import json, hashlib, os
from pathlib import Path
ROOT=Path('<repo>'); SP=Path('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ep_w')
BASE=ROOT/'models/release/top5/R6/epidemic'
OUT=ROOT/'models/release/top5/candW/epidemic'
src=(BASE/'predict.py').read_text(); M=json.loads((BASE/'model.json').read_text())
HV3=(SP/'hv3_src.py').read_text(); BL=(SP/'blend_src.py').read_text()
pend=json.loads((SP/'pend.json').read_text())['E103L']
TC=2.2008
def write(name, pysrc, model, note):
    d=OUT/name
    assert not d.exists(), d
    d.mkdir(parents=True)
    model=json.loads(json.dumps(model)); model['note']=note
    (d/'predict.py').write_text(pysrc); (d/'model.json').write_text(json.dumps(model))
def st_blend(wmax, base_kind='epidemic_seirs_hv2s0', tc=None):
    m=json.loads(json.dumps(M)); s=m['structure'][0]
    assert s['kind']=='epidemic_seirs_hv2s0'
    s['kind']='epidemic_endblend'; s['base_kind']=base_kind; s['p_end']=pend; s['wmax']=wmax; s['t0']=100.0; s['tr']=100.0
    if tc is not None: s['p']['tc']=tc
    return m
def st_lag():
    m=json.loads(json.dumps(M)); s=m['structure'][0]; s['kind']='epidemic_seirs_hv3'; s['p']['tc']=TC; return m
write('e1_endblend', src+BL, st_blend(1.0), 'W e1: R6 + endemic-phase blend (p_end fitted on E103L t>100, logb0/logsig/loggam/logom/logiota; w 0->1 over t 100..200)')
write('e2_endblend_w05', src+BL, st_blend(0.5), 'W e2: R6 + endemic-phase blend at half weight (wmax 0.5)')
write('e3_schoollag', src+HV3, st_lag(), 'W e3: R6 with hv3 layer: school-closure effect first-order lag tc 2.2 steps (everything else hv2s0)')
write('e3_schoollag_onE1', src+HV3+BL, st_blend(1.0,'epidemic_seirs_hv3',TC), 'W e3 on e1: endemic blend over hv3 base with school lag tc 2.2 (both passes)')
for n in ['e1_endblend','e2_endblend_w05','e3_schoollag','e3_schoollag_onE1']:
    d=OUT/n; h=hashlib.sha256()
    for f in sorted(d.iterdir()): h.update(f.name.encode()); h.update(f.read_bytes())
    print(n, h.hexdigest())
