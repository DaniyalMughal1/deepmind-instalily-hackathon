import sys
sys.path.insert(0,'<repo>/public_top5/analysis/market')
from r9_harness import *
from r9_proxy import lead_asym
f=lambda g: (lambda r: g(B0[r['run_id']]['price']) if r['T']>100 else B0[r['run_id']]['price'])
for sig in (6.5,3.0):
  print('== vs R8 sigma',sig)
  for ku,kd in ((0.20,0.10),(0.25,0.10),(0.25,0.15),(0.30,0.15),(0.30,0.10),(0.40,0.15),(0.35,0.20)):
    compare(f(lambda p,ku=ku,kd=kd: lead_asym(p,150,ku,kd)), tag=f'u{ku} d{kd}', sig=sig)
