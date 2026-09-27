exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_law3.py').read().split("run([('Ec',6),('Ec',40)]")[0])
BLOCKS=[('P1',150,350),('E103L',150,420),('E103L',421,600),('E103L',601,876),('E103L',877,1150),('E103L',1151,1350)]
SPECS={'rule E6+E40':[('Ec',6),('Ec',40)],'E6+D':[('Ec',6),('D',(100,10,40))],'E6+E40+D':[('Ec',6),('Ec',40),('D',(100,10,40))],
       'E6+E20+D':[('Ec',6),('Ec',20),('D',(100,10,40))]}
res={k:[] for k in list(SPECS)+['base','l1v0','l2v1']}
print('%-22s'%'block'+''.join('%12s'%k for k in res))
allfit={}
for bi,(e,lo,hi) in enumerate(BLOCKS):
    row={}
    for k,spec in SPECS.items():
        sc=[]
        for o in PR:
            Xf=[];Yf=[]
            for bj,(e2,lo2,hi2) in enumerate(BLOCKS):
                if bj==bi: continue
                r=R[e2]; m=(r['t']>=lo2)&(r['t']<=hi2)
                Xf.append(F_(r,r['y'][PAIR[o]],spec)[m]); Yf.append(r['y'][o][m])
            cf,*_=np.linalg.lstsq(np.vstack(Xf),np.concatenate(Yf),rcond=None)
            r=R[e]; m=(r['t']>=lo)&(r['t']<=hi)
            pr=F_(r,P[r['run_id']]['base'][PAIR[o]],spec)@cf
            sc.append(np.mean(1/(1+np.abs(pr[m]-r['y'][o][m])/(0.4*SIG[o]))))
        row[k]=np.mean(sc)
    r=R[e]; m=(r['t']>=lo)&(r['t']<=hi)
    for k in ['base','l1v0','l2v1']:
        row[k]=np.mean([np.mean(1/(1+np.abs(P[r['run_id']][k][o][m]-r['y'][o][m])/(0.4*SIG[o]))) for o in PR])
    for k in res: res[k].append(row[k])
    print('%-22s'%('%s %d-%d'%(e,lo,hi))+''.join('%12.4f'%row[k] for k in res))
print('%-22s'%'MEAN (sigma x0.4)'+''.join('%12.4f'%np.mean(res[k]) for k in res))
# all-data refit coefficients
for k,spec in SPECS.items():
    for o in PR:
        Xf=[];Yf=[]
        for e2,lo2,hi2 in BLOCKS:
            r=R[e2]; m=(r['t']>=lo2)&(r['t']<=hi2)
            Xf.append(F_(r,r['y'][PAIR[o]],spec)[m]); Yf.append(r['y'][o][m])
        cf,*_=np.linalg.lstsq(np.vstack(Xf),np.concatenate(Yf),rcond=None)
        print('all-data refit',k,o,np.round(cf,4).tolist(),'rmse %.4f'%np.sqrt(np.mean((np.vstack(Xf)@cf-np.concatenate(Yf))**2)))
