# epidemic — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"daily_cases": [100.0, 240.0], "hospital_load": [25.0, 65.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- SEIR-type model with 3 age groups; dead time 2–6 ticks.
- Closure *redistributes* contacts toward older ages, so hospital load per case rises. Masks act uniformly.
- Bed cap with a waiting list, giving a flat top in hospital_load.
- Vaccination is limited by clinic availability, which falls with hospital load.
- A first wave likely appears in every episode; the tail depends on waning vs burnout.

| Mechanism (inferred from "behavior, developing immunity and postponed gatherings") | Signature if active | Separating experiment |
|---|---|---|
| A Behavior memory (compliance lag / fatigue) | Slower growth-rate response to mask steps than the incubation lag; undershoot after release; drift within holds | ★ **Mask-only vs closure-only pulse** at matched y0 and timing (brief) |
| B Developing immunity | Vaccination effect starts late and continues after the stop | ★ **Vaccination before vs after a restriction pulse** (brief) |
| C Postponed-gathering backlog | Rebound overshoot after closure, growing with pulse length | Long run: short vs long closure pulse |

- **Pilot:** r-hold of 200 steps (natural course).
- **Risks:** rebound-timing ill-conditioning; waning timescale beyond any run; bed cap unidentified if never hit.

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- First wave from reset peaks ~522 cases at t=17; hospital_load flat-tops at ~155 for ~48 ticks (bed cap binding - supports H4). Second smaller wave ~t=170 under r. Restriction pulse cuts cases to ~20 within ~28 ticks; release -> rebound wave (cases ~190 at t~320). r2 plateau far from r1 (autonomous dynamics + possible post-restriction memory). G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- C1: masks cut cases more than closure during the pulse (t11-40 mean 278 vs 403); after release 128 vs 98. hospital/cases ratio LOWER under closure (0.69 vs 0.90) -> evidence AGAINST the 'closure shifts infections older' structural hypothesis. Twin head: y0 memory > 60 steps on cases (155->91->8 sigma_n). Mechanisms A/B/C: undecided (ablation pending).
- Long-run sections, L2 v0 score: {'twin_head': 0.7089, 'interior_hold': 0.7752, 'r_anchor': 0.7708, 'recovery_ladder': 0.6404, 'oat_block': 0.5259, 'aprbs': 0.6728}
- L2 v1 CV 0.6977 vs v0-refit 0.7623 vs persistence 0.5557 (FC 0.7204, LORO 0.684); exported: corridor (v0 architecture refit on all runs; per-control lost CV).
