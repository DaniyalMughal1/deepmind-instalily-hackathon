import sys, json, shutil
from pathlib import Path
sys.path.insert(0,'public_top5/tools')
import mkvariant as mk
ROOT=Path('.').resolve()
SP=Path('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad')
coef=json.loads((SP/'wl3_coef.json').read_text())['all']
y0=json.loads((SP/'wl3_y0.json').read_text())
layer=(SP/'wl_pred_law_layer.py').read_text()
base=ROOT/'models/release/top5/R2/wildlife'
def build(name, y0shift, law_on):
    out=ROOT/'models/release/top5/cand/wildlife'/name
    mk.copy_model(base,out)
    for p in out.rglob('*'):
        if p.is_file(): p.chmod(0o644)
    (out/'predict.py').write_text((out/'predict.py').read_text()+layer)
    m=json.loads((out/'model.json').read_text())
    entry={"kind":"wl_pred_law","prey_of":{"predator_north":"prey_north","predator_south":"prey_south"},
           "corridor_bounds":[0.0,1.0],"tau_c":[6.0,40.0],"tau_s":[10.0,40.0],"X0":100.0,
           "coef":coef,"coef_order":["b_ema6_corridor","b_ema40_corridor","g_starvation","a"],
           "t_a":100,"t_b":150,"lo":1.3,"hi":2.6,"law_on":law_on,
           "fit":"lstsq on observed prey, E103L t=150..1350 + P1 t=150..350 (n=1402); pre-W1 fit validated OOS on t=1151..1350"}
    if y0shift:
        entry["y0_shift"]={"tau":20.0,"k":{o:y0[o]['k'] for o in y0},"ref":{o:y0[o]['ref'] for o in y0},"y0_lo":6.0,"y0_hi":17.0,
                           "fit":"lstsq of (obs - incoming) on exp(-t/20), y0 exp(-t/20), t<=100, all 6 runs (LOO-CV t<=100: N .706->.880, S .774->.887)"}
    m['structure'].append(entry)
    (out/'model.json').write_text(json.dumps(m))
    return out, mk.folder_sha(out)
for args in (("pred_law",False,True),("pred_y0",True,False)):
    out,sha=build(*args)
    sys.stdout.write('%s %s\n'%(out.relative_to(ROOT),sha))
