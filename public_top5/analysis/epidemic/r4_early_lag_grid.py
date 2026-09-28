import sys, json, math, numpy as np
sys.path.insert(0,'public_top5/tools'); import localeval as le
runs=le.load_runs('epidemic')
B='models/release/top5/R3/epidemic'
ST=json.load(open(B+'/model.json'))['structure'][0]
mod=le.load(B)
fn=mod._LAYERS['epidemic_seirs_hv2']
cells={c.cell_contents.__name__:c.cell_contents for c in fn.__closure__ if callable(c.cell_contents) and hasattr(c.cell_contents,'__name__')}
hosp=cells['hosp_path']
PRED=[le.predict(B,r) for r in runs]
W=[(0,15),(15,30),(30,100),(100,300),(300,1150),(1150,9999)]
def ev(kw,src='pred',S=4.0):
    acc={w:[] for w in W}
    for i,r in enumerate(runs):
        C=PRED[i]['daily_cases'] if src=='pred' else r['y']['daily_cases']
        c0=min(max(r['initial']['daily_cases'],0),ST['c0_hi']); h0=min(max(r['initial']['hospital_load'],0),ST['cap'])
        H=np.clip(np.array(hosp(list(C),h0,c0,ST['a'],ST['invT'],kw.get('d',8.0),ST['cap'],kw.get('q',0.0),kw.get('ab',0.05),kw.get('de'),kw.get('K',0.0))),0,ST['cap'])
        s=1/(1+np.abs(H-r['y']['hospital_load'])/S)
        for w in W:
            m=(r['t']>w[0])&(r['t']<=w[1])
            if m.any(): acc[w].append(s[m])
    return np.array([np.mean(np.concatenate(v)) for v in acc.values()])
PW=np.array([15,15,70,200,850,2850])/4000
b=ev({})
print('base', np.round(b,4))
for kw in [{'de':5,'K':100},{'de':5,'K':50},{'de':6,'K':30},{'de':5,'K':30},{'de':4,'K':30},{'de':6,'K':60},{'q':0.5},{'q':1.0},{'q':1.0,'de':6,'K':30},{'ab':0.08},{'ab':0.1},{'ab':0.12},{'ab':0.15},{'ab':0.03}]:
    v=ev(kw)
    print(kw, np.round(v-b,4), 'pubw-weighted H delta', round(float((v-b)@PW),5), ' -> system', round(float((v-b)@PW)/2,5))
