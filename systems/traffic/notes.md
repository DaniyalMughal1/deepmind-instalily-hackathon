# traffic — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"flow_a": [30.0, 45.0], "flow_b": [30.0, 45.0], "speed_a": [30.0, 45.0], "speed_b": [30.0, 45.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- 2 routes × 2 classes, with approach, junction and exit buffers.
- The junction is split by the signal; clearance moves the shared crew from junction to exits.
- Spillback across routes.
- Speed = an EMA of journey times plus the class mix.

**First: resolve control semantics from the pilot plots.** Direction of ramp_metering (r=0, p=1) and toll (r=5, p=0). Does r empty the network?

| Mechanism (named) | Signature | Experiment |
|---|---|---|
| A Route learning | Split shift survives a full drain | Long run: bias → drain → re-probe |
| B Crew fatigue / switching | Drift under an exit-loaded hold with clearance 1; toggling 5/5 vs 30/30 at equal crew-hours differs | Long run: toggle-spacing block |
| C Persistent spillback fronts | Slow recovery with capacity drop after overload; vanishes after a full drain | ★ **Clearance vs signal reversal after stopping arrivals** (brief) |

- ★ Second contrast: **toll vs ramp preparations with similar totals** (brief).

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- r = empty network: flows ~0, speeds free-flow ~49. Pulse: speeds fall to ~9/16 (tau90 19-32); flows bursty (flow_b mean 9, sd 12, 0-39); post-pulse discharge burst to ~59 on flow_a. speed_b recovers in ~30 ticks; speed_a stays ~2.5 below pre-pulse after 120 ticks (-23 sigma): persistent memory candidate (spillback / route learning / speed reporting). ramp_metering vs toll direction unresolved (both change in r->p) -> OAT block. G1=SLOW (unsettled under stress).
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- SEMANTICS RESOLVED (C2 prep): ramp_metering admits demand (ramp 1 -> flows ~13; toll 0 with ramp 0 -> flows 0). r empties the network because ramp=0. Twin head: flows replicate within noise (deterministic, y0-irrelevant); speeds carry ~20-step y0 memory (reporting filter).
- Long-run sections, L2 v0 score: {'twin_head': 0.9525, 'interior_hold': 0.7568, 'r_anchor': 0.8517, 'recovery_ladder': 0.7095, 'oat_block': 0.799, 'aprbs': 0.6065}
- L2 v1 CV 0.7009 vs v0-refit 0.667 vs persistence 0.3824 (FC 0.6328, LORO 0.7417); exported: per_control.
