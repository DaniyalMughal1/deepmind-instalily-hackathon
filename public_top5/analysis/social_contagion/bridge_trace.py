"""Step traces around bridge campaigns: truth vs base (W2 fresh reset, E103L t1180-1270, E102B)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le
F = 'models/release/best_public/social_contagion'
runs = {r['exp']: r for r in le.load_runs('social_contagion')}
for exp, a, b in (('W2-social_contagion', 0, 80), ('E103L', 1180, 1270), ('E102B', 0, 75)):
    r = runs[exp]
    p = le.predict(F, r)
    print('==', exp)
    for t in range(a, b, 3):
        act = r['actions'][t]
        print(f"t{t+1:5d} s{act['seeding']:.1f} i{act['incentive']:.1f} b{act['bridge_outreach']:.1f} | a {r['y']['adopters_a'][t]:6.1f} p {p['adopters_a'][t]:6.1f} | b {r['y']['adopters_b'][t]:6.1f} p {p['adopters_b'][t]:6.1f}")
