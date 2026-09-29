import sys
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
from r9_proxy import lead_asym
f=lambda g: (lambda r: g(B0[r['run_id']]['price']) if r['T']>100 else B0[r['run_id']]['price'])
A={rid: {**B8[rid], 'price': (lead(B0[rid]['price'],150,.30) if len(B0[rid]['price'])>100 else B0[rid]['price'])} for rid in B8}
for sig in (6.5,3.0):
  print('== vs A (k0.30), sigma',sig)
  for ku,kd in ((0.40,0.20),(0.45,0.25),(0.45,0.30),(0.40,0.30),(0.50,0.30),(0.35,0.25),(0.30,0.20),(0.20,0.40),(0.25,0.35)):
    compare(f(lambda p,ku=ku,kd=kd: lead_asym(p,150,ku,kd)), tag=f'u{ku} d{kd}', base=A, sig=sig)
  for tau,k in ((200,0.30),(100,0.30),(200,0.25),(120,0.30)):
    compare(f(lambda p,tau=tau,k=k: lead(p,tau,k)), tag=f'tau{tau} k{k}', base=A, sig=sig)
  print('== vs R8, sigma',sig)
  for ku,kd in ((0.30,0.15),(0.40,0.20),(0.45,0.25),(0.45,0.15),(0.15,0.30)):
    compare(f(lambda p,ku=ku,kd=kd: lead_asym(p,150,ku,kd)), tag=f'u{ku} d{kd}', sig=sig)
