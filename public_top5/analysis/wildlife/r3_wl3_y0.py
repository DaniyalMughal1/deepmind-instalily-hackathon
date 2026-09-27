exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_ev.py').read())
PR=['predator_north','predator_south']
TMAX=100
def design(r,o,tau):
    t=r['t'][:TMAX].astype(float); e=np.exp(-t/tau)
    return np.column_stack([e, r['initial'][o]*e]), (r['y'][o][:TMAX]-P[r['run_id']]['base'][o][:TMAX])
for tau in (20.0,28.0,35.0):
  for o in PR:
    # full fit
    X=[];Y=[]
    for r in runs:
        a,b=design(r,o,tau); X.append(a); Y.append(b)
    cf,*_=np.linalg.lstsq(np.vstack(X),np.concatenate(Y),rcond=None)
    k=cf[1]; ref=-cf[0]/cf[1]
    # LOO
    sc_b=[];sc_c=[];sc_2=[]
    for i,r in enumerate(runs):
        Xi=np.vstack([X[j] for j in range(len(runs)) if j!=i]); Yi=np.concatenate([Y[j] for j in range(len(runs)) if j!=i])
        c2,*_=np.linalg.lstsq(Xi,Yi,rcond=None)
        pc=P[r['run_id']]['base'][o][:TMAX]+X[i]@c2
        y=r['y'][o][:TMAX]
        sc_b.append(np.mean(1/(1+np.abs(P[r['run_id']]['base'][o][:TMAX]-y)/SIG[o])))
        sc_c.append(np.mean(1/(1+np.abs(pc-y)/SIG[o])))
        sc_2.append(np.mean(1/(1+np.abs(P[r['run_id']]['l2v1'][o][:TMAX]-y)/SIG[o])))
    print('tau %.0f %s k %.3f ref %.2f | LOO t<=100 base %.4f  y0corr %.4f  l2v1 %.4f | per-run y0corr %s'%(tau,o,k,ref,np.mean(sc_b),np.mean(sc_c),np.mean(sc_2),np.round(sc_c,3)))
