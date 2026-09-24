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
