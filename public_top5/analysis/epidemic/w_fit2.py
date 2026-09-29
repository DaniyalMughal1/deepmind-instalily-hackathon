exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ep_w/fit1.py').read())
import itertools
ST3=dict(ST); ST3['kind']='epidemic_seirs_hv3'
DEF={'xc':1.0,'xm':1.0,'kx':0.0,'tc':1.0,'tm':1.0}
def mk(x,names):
    st=dict(ST3); p=dict(ST3['p'])
    for k,v in zip(names,x): p[k]=float(v)
    st['p']=p; return st
def rowscore(st,sig,tmin=0):
    out={}
    for r in runs:
        o=run_layer(st,r); m=r['t']>tmin
        out[r['exp']]=sum(float(np.sum(1/(1+np.abs(o[k][m]-r['y'][k][m])/sig[k]))) for k in sig)/2
    return out
def resid_log(x,names,R):
    st=mk(x,names); return np.concatenate([np.log(np.maximum(run_layer(st,r)['daily_cases'],1))-np.log(np.maximum(r['y']['daily_cases'],1)) for r in R])
def resid_lin(x,names,R,tmin):
    st=mk(x,names); out=[]
    for r in R:
        o=run_layer(st,r); m=r['t']>tmin
        out.append((o['daily_cases'][m]-r['y']['daily_cases'][m])/10.0); out.append((o['hospital_load'][m]-r['y']['hospital_load'][m])/5.0)
    return np.concatenate(out)
S1={'daily_cases':10.0,'hospital_load':5.0}; S2={'daily_cases':5.0,'hospital_load':2.5}
B1=rowscore(ST3,S1); B2=rowscore(ST3,S2)
def report(tag,st):
    a=rowscore(st,S1); b=rowscore(st,S2)
    print('  ',tag,'rows@10/5',{e:round(a[e]-B1[e],1) for e in a},'tot %.1f'%sum(a[e]-B1[e] for e in a),'| @5/2.5 tot %.1f'%sum(b[e]-B2[e] for e in b))
import sys
mode=sys.argv[1]
if mode=='lag':
    for names in (['tc'],['tc','kc'],['tc','kc','km'],['tc','tm','kc','km'],['tm','km']):
        x0=[{'tc':5.0,'tm':3.0}.get(k,ST3['p'].get(k,DEF.get(k))) for k in names]
        bnd=([1.0 if k in('tc','tm') else -np.inf for k in names],[200 if k in('tc','tm') else np.inf for k in names])
        f=least_squares(resid_log,x0,args=(names,runs),bounds=bnd,max_nfev=200)
        print(names,np.round(f.x,4),'cost %.4f'%f.cost); report('fit-all',mk(f.x,names))
        # leave-one-run-out
        tot=0
        for ex in ['E101A','E101B','E103L','E102A','E102B','P1']:
            R=[r for r in runs if r['exp']!=ex]
            g=least_squares(resid_log,x0,args=(names,R),bounds=bnd,max_nfev=200)
            a=rowscore(mk(g.x,names),S1); tot+=a[ex]-B1[ex]
            print('     loro',ex,np.round(g.x,3),'held-out rows %.1f'%(a[ex]-B1[ex]))
        print('   loro total %.1f'%tot)
if mode=='end':
    SETS={'core':['logb0','logsig','loggam','logom','logiota'],'core+ctl':['logb0','logsig','loggam','logom','logiota','km','kc','kv'],'om_iota':['logom','logiota'],'b0_om':['logb0','logom']}
    for sname,names in SETS.items():
        x0=[ST3['p'][k] for k in names]
        for tr,te in [(['E103L'],['P1']),(['P1'],['E103L']),(['E103L','P1'],[])]:
            R=[r for r in runs if r['exp'] in tr]
            f=least_squares(resid_lin,x0,args=(names,R,100),loss='soft_l1',max_nfev=300)
            st=mk(f.x,names); a=rowscore(st,S1,100); b=rowscore(st,S1,0)
            B100=rowscore(ST3,S1,100)
            print(sname,tr,np.round(np.array(f.x)-np.array(x0),4),'t>100 rows',{e:round(a[e]-B100[e],1) for e in a},'| all-rows',{e:round(b[e]-B1[e],1) for e in b})
