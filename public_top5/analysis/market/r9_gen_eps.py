"""R9: synthetic 4,000-step episodes (pubsched.public_like or build/_runner.schedule) with the price of every historical chain variant (st2, st6, R3, R4, R7 = R8 minus lead), cached as npz in R9_CACHE (default: session scratchpad). Usage: r9_gen_eps.py public_like 80 11 ; r9_gen_eps.py runner 40 12"""
import sys, json, time
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
sys.path.insert(0, ROOT+'build')
import pubsched as PS
from _runner import schedule
meta=json.load(open(ROOT+'static/kit_meta.json'))['market']
census=json.load(open(ROOT+'static/census_summary.json'))['market']['stats']
def strip(kinds):
    m=json.loads(json.dumps(MODEL)); m['structure']=[s for s in m['structure'] if s['kind'] not in kinds]; return m
V={'st2':strip({'market_price_desat','pub_knob','market_price_irdom','market_price_selloff_r5','market_price_lead_r8'}),
   'st6':strip({'pub_knob','market_price_irdom','market_price_selloff_r5','market_price_lead_r8'}),
   'R3':strip({'market_price_irdom','market_price_selloff_r5','market_price_lead_r8'}),
   'R4':strip({'market_price_selloff_r5','market_price_lead_r8'}),
   'R7':PRE}
fam=sys.argv[1]; N=int(sys.argv[2]); seed=int(sys.argv[3])
rng=np.random.default_rng(seed)
out={k:[] for k in V}; kinds=[]; lams=[]; t=time.time()
for e in range(N):
    init={k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in ('price','volume','depth')}
    if fam=='public_like':
        kind=['sustained','order','recovery','composition'][e%4]
        sched=PS.public_like(meta,4000,rng,kind=kind)
    else:
        kind='runner'; sched=schedule(meta,4000,rng)
    kinds.append(kind)
    a=np.array([[x['interest_rate'],x['transaction_tax']] for x in sched]); lams.append(a)
    for k,m in V.items():
        out[k].append(fc(m, sched, init)['price'])
np.savez_compressed(f'/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/eps_{fam}_{seed}.npz', kinds=np.array(kinds), acts=np.array(lams), **{k:np.array(v) for k,v in out.items()})
print('done', fam, N, time.time()-t)
