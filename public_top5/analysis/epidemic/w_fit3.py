exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ep_w/fit2.py').read().replace("mode=sys.argv[1]","mode='none'"))
exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ep_w/blend_src.py').read(), ns)
L=ns['_LAYERS']
names=['logb0','logsig','loggam','logom','logiota']
x0=[ST['p'][k] for k in names]
def fitp(tr):
    R=[r for r in runs if r['exp'] in tr]
    f=least_squares(resid_lin,x0,args=(names,R,100),loss='soft_l1',max_nfev=300)
    return dict(zip(names,map(float,f.x)))
def blend_st(pend,wmax=1.0,t0=100,tr=100,base='epidemic_seirs_hv2s0'):
    st=dict(ST); st['kind']='epidemic_endblend'; st['base_kind']=base; st['p_end']=pend; st['wmax']=wmax; st['t0']=t0; st['tr']=tr; return st
B0=rowscore(ST,S1); B0b=rowscore(ST,S2)
def rs(st,sig):
    out={}
    for r in runs:
        o=L['epidemic_endblend'](st,r['actions'],r['initial'],{'daily_cases':np.zeros(r['T']),'hospital_load':np.zeros(r['T'])})
        out[r['exp']]=sum(float(np.sum(1/(1+np.abs(o[k]-r['y'][k])/sig[k]))) for k in sig)/2
    return out
import json
res={}
for tr in (['E103L'],['E103L','P1']):
    pe=fitp(tr); res['+'.join(tr)]=pe
    for wmax in (1.0,0.5):
        for t0,trr in ((100,100),(50,100),(150,150)):
            a=rs(blend_st(pe,wmax,t0,trr),S1); b=rs(blend_st(pe,wmax,t0,trr),S2)
            print(tr,'w%.1f t0 %d tr %d'%(wmax,t0,trr),'@10/5',{e:round(a[e]-B0[e],1) for e in a},'tot %.1f | @5/2.5 tot %.1f'%(sum(a[e]-B0[e] for e in a),sum(b[e]-B0b[e] for e in b)))
json.dump(res,open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ep_w/pend.json','w'),indent=1)
print(res)
