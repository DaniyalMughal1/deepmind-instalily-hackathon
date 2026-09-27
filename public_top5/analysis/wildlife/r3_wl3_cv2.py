exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_law3.py').read().split("run([('Ec',6),('Ec',40)]")[0])
BLOCKS=[('P1',150,350),('E103L',150,420),('E103L',421,600),('E103L',601,876),('E103L',877,1150),('E103L',1151,1350)]
SPECS={'full':[('Ec',6),('Ec',40),('D',(100,10,40))],'E6D':[('Ec',6),('D',(100,10,40))]}
def cvpred(bi,spec,o):
    Xf=[];Yf=[]
    for bj,(e2,lo2,hi2) in enumerate(BLOCKS):
        if bj==bi: continue
        r=R[e2]; m=(r['t']>=lo2)&(r['t']<=hi2)
        Xf.append(F_(r,r['y'][PAIR[o]],spec)[m]); Yf.append(r['y'][o][m])
    cf,*_=np.linalg.lstsq(np.vstack(Xf),np.concatenate(Yf),rcond=None)
    e,lo,hi=BLOCKS[bi]; r=R[e]
    return F_(r,P[r['run_id']]['base'][PAIR[o]],spec)@cf
for ks in (1.0,0.4):
    names=['base','l2v1','full','E6D','full+E6D','full+l2v1','full+base','full+l1v0']
    acc={k:[] for k in names}
    for bi,(e,lo,hi) in enumerate(BLOCKS):
        r=R[e]; m=(r['t']>=lo)&(r['t']<=hi); p=P[r['run_id']]
        for o in PR:
            fu=cvpred(bi,SPECS['full'],o); ed=cvpred(bi,SPECS['E6D'],o)
            preds={'base':p['base'][o],'l2v1':p['l2v1'][o],'full':fu,'E6D':ed,'full+E6D':(fu+ed)/2,'full+l2v1':(fu+p['l2v1'][o])/2,'full+base':(fu+p['base'][o])/2,'full+l1v0':(fu+p['l1v0'][o])/2}
            for k in names:
                acc[k].append(np.mean(1/(1+np.abs(preds[k][m]-r['y'][o][m])/(ks*SIG[o]))))
    print('sigma x%.1f block-CV mean over 6 blocks x 2 obs:'%ks, '  '.join('%s %.4f'%(k,np.mean(v)) for k,v in acc.items()))
    print('   late block only:', '  '.join('%s %.4f'%(k,np.mean(v[-2:])) for k,v in acc.items()))
