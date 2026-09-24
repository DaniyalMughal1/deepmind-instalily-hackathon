# social_contagion — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"adopters_a": [30.0, 70.0], "adopters_b": [20.0, 55.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- An onboarding queue limited by a shared workforce.
- Churn goes to a refractory pool, then returns (echoes).
- A plateau under holds; a dead time before first onboarding.

| Mechanism (from "credibility, incentive expectations and cross-community relationships") | Signature | Experiment |
|---|---|---|
| A Credibility | An identical later campaign gets a smaller pool-normalized response after an overload | Long run: seeding 4 → overload 10 → seeding 4 |
| B Incentive expectations | Undershoot after the incentive stops; repeat gain depends on rest length | ★ **Incentive before vs after recruitment** (brief) |
| C Cross-community ties | b keeps rising after bridge → 0, decaying slowly | ★ **Local vs bridge campaign** (brief) |

- **Risk:** the saturation plateau is never reached in our runs. The long run needs one long campaign hold.

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- Steady growth under r (a: ~40->77 over 200 ticks, unsettled); pulse accelerates to ~195; after the pulse a sharp churn drop to ~55 then slow regrowth -> strong memory (-93 sigma) + autonomous S-curve dynamics. G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- Twin head: long y0 memory (adopters_b 135->83->46 sigma_n over 120 steps). C2: b keeps rising after the bridge campaign stops (slope +1.04/step vs -0.17 local) -> signature of C (cross-community ties).
- Long-run sections, L2 v0 score: {'twin_head': 0.7633, 'interior_hold': 0.4593, 'r_anchor': 0.6081, 'recovery_ladder': 0.7601, 'oat_block': 0.7093, 'aprbs': 0.5259}
- L2 v1 CV 0.7369 vs v0-refit 0.6593 vs persistence 0.5255 (FC 0.6845, LORO 0.7684); exported: per_control.
