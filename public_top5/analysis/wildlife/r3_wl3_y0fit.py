exec(open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_ev.py').read())
PR=['predator_north','predator_south']; out={}
for o in PR:
    X=[];Y=[]
    for r in runs:
        t=r['t'][:100].astype(float); e=np.exp(-t/20.0)
        X.append(np.column_stack([e, r['initial'][o]*e])); Y.append(r['y'][o][:100]-P[r['run_id']]['base'][o][:100])
    cf,*_=np.linalg.lstsq(np.vstack(X),np.concatenate(Y),rcond=None)
    out[o]={'k':float(cf[1]),'ref':float(-cf[0]/cf[1])}
json.dump(out,open('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/wl3_y0.json','w'),indent=1); sys.stdout.write(json.dumps(out)+'\n')
