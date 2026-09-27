exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_ev.py').read())
import importlib.util, types
src=open('models/release/top5/R2/wildlife/predict.py').read()
assert "KNIFE_HALF = 0.2 " in src
def modload(s,name):
    mod=types.ModuleType(name); mod.__file__=str(Path('models/release/top5/R2/wildlife/predict.py').resolve())
    exec(compile(s,mod.__file__,'exec'),mod.__dict__); return mod
from pathlib import Path
nok=modload(src.replace("KNIFE_HALF = 0.2 ","KNIFE_HALF = 0.0 "),'nok')
PY=['prey_north','prey_south']
GM={'prey_north':5.9854428475668575,'prey_south':5.720266281002329}
for r in runs:
    rows=nok.predict(dict(r['initial']),list(r['actions']),{})
    P[r['run_id']]['noknife']={o:np.array([x[o] for x in rows]) for o in r['y']}
def knife(r,o): q=ctrl(r,'hunting_quota'); return (q>=5-1e-12)&(np.abs(q-GM[o])<0.2)
for o in PY:
    for r in runs:
        m=(r['t']>=100)&knife(r,o)
        if m.sum()==0: continue
        print(o,r['exp'],'knife rows',m.sum(),' '.join('%s %.4f'%(k,np.mean(1/(1+np.abs(P[r['run_id']][k][o][m]-r['y'][o][m])/SIG[o]))) for k in ['base','l1v0','noknife']))
        t=r['t'][m]
        for i in range(0,m.sum(),4):
            ii=np.where(m)[0][i]
            print('    t %d obs %.1f base %.1f l1v0 %.1f noknife %.1f'%(ii+1,r['y'][o][ii],P[r['run_id']]['base'][o][ii],P[r['run_id']]['l1v0'][o][ii],P[r['run_id']]['noknife'][o][ii]))
# total effect of noknife on all rows
for r in runs:
    d={o:np.abs(P[r['run_id']]['noknife'][o]-P[r['run_id']]['base'][o]).sum() for o in PY}
    print(r['exp'],'changed rows N %d S %d'%((P[r['run_id']]['noknife']['prey_north']!=P[r['run_id']]['base']['prey_north']).sum(),(P[r['run_id']]['noknife']['prey_south']!=P[r['run_id']]['base']['prey_south']).sum()))
