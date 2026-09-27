import sys, numpy as np
sys.path.insert(0,'public_top5/tools'); import localeval as le
runs=le.load_runs('epidemic')
B='models/release/top5/R1/epidemic'
C={n:'models/release/top5/cand/epidemic/'+n for n in ['wl_drain05','early_lag5','d8p5']}
C['base']=B
S={'daily_cases':10.0,'hospital_load':4.0}
S6={'daily_cases':10.0,'hospital_load':6.0}
W=[(0,30),(30,100),(100,300),(300,1150),(1150,9999)]
PW=np.array([30,70,200,850,2850])/4000
def ev(f,S):
    per=[];tot={o:[] for o in S};win={o:{w:[] for w in W} for o in S}
    for r in runs:
        p=le.predict(f,r); rs=[]
        for o in S:
            sc=1/(1+np.abs(p[o]-r['y'][o])/S[o]); tot[o].append(sc); rs.append(sc.mean())
            for w in W:
                m=(r['t']>w[0])&(r['t']<=w[1])
                if m.any(): win[o][w].append(sc[m])
        per.append(np.mean(rs))
    allm=np.mean([np.mean(np.concatenate(v)) for v in tot.values()])
    wm={o:[float(np.mean(np.concatenate(win[o][w]))) for w in W] for o in S}
    pubw=np.mean([np.dot(PW,wm[o]) for o in S])
    return allm,np.array(per),pubw,wm
res={k:ev(f,S) for k,f in C.items()}
res6={k:ev(f,S6) for k,f in C.items()}
b=res['base'];b6=res6['base']
for k in C:
    a=res[k];a6=res6[k]
    print(f"{k:12s} all(s_h4) {a[0]:.4f} d{a[0]-b[0]:+.4f} | pubw4 {a[2]:.4f} d{a[2]-b[2]:+.4f} | pubw6 d{a6[2]-b6[2]:+.4f} | per-run d {np.round(a[1]-b[1],4)} | H win d {np.round(np.array(a[3]['hospital_load'])-np.array(b[3]['hospital_load']),4)} | C win d {np.round(np.array(a[3]['daily_cases'])-np.array(b[3]['daily_cases']),4)}")
