"""Campaign-block residuals (base, and tie l0.6) vs recent campaign load: is there a credibility / fatigue signal?"""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le
runs = le.load_runs('social_contagion')
FB = 'models/release/best_public/social_contagion'
FC = 'models/release/top5/cand/social_contagion/soc_tie_l06'
for r in runs:
    pb, pc = le.predict(FB, r), le.predict(FC, r)
    A = r['actions']
    seed = np.array([a['seeding'] for a in A])
    inc = np.array([a['incentive'] for a in A])
    s0 = 0
    for i in range(1, r['T'] + 1):
        if i == r['T'] or A[i] != A[s0]:
            if seed[s0] > 0 and i - s0 >= 8:
                load100 = seed[max(0, s0 - 100):s0].sum()
                load300 = seed[max(0, s0 - 300):s0].sum()
                gap = s0 - (np.nonzero(seed[:s0] > 0)[0].max() + 1) if (seed[:s0] > 0).any() else s0
                # growth over the block: truth vs model
                ya, yb = r['y']['adopters_a'][s0:i], r['y']['adopters_b'][s0:i]
                ga = ya[-1] - ya[0]
                gpa = pb['adopters_a'][i - 1] - pb['adopters_a'][s0]
                a = A[s0]
                print(f"{r['exp']:6s} t{s0+1:5d}-{i:5d} s{a['seeding']:.1f} i{a['incentive']:.1f} b{a['bridge_outreach']:.2f} gap {gap:4d} load100 {load100:6.0f} load300 {load300:6.0f} | a growth truth {ga:+6.1f} base {gpa:+6.1f} | err_a base {np.nanmean(pb['adopters_a'][s0:i]-ya):+6.1f} cand {np.nanmean(pc['adopters_a'][s0:i]-ya):+6.1f} err_b base {np.nanmean(pb['adopters_b'][s0:i]-yb):+6.1f}")
            s0 = i
