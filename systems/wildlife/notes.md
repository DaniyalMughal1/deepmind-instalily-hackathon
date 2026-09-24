# wildlife — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"predator_north": [8.0, 15.0], "predator_south": [8.0, 15.0], "prey_north": [70.0, 100.0], "prey_south": [70.0, 100.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- Patches, a juvenile stage, a transit delay line.
- Harvest = min(quota, exposure × prey).
- Habitat raises renewal, more in the north.
- Oscillations are possible; extinction is absorbing.

| Mechanism (inferred; no explicit "three mechanisms" sentence, so check the documents) | Signature | Experiment |
|---|---|---|
| A Shared food renewal | Two-stage habitat response; overshoot after harvest | ★ **Harvest before vs after protection** (brief) |
| B Nursery competition / juvenile lag | Echo at the maturation lag; gap-dependent repeat pulses | Long run: two short hunting pulses 25 vs 80 apart |
| C Settlement competition | Corridor-open runs lose total animals | ★ **Habitat recovery with corridors closed vs open** (brief) |

- **Risks:** phase error over 4,000 steps; unknown split of the hunting quota; extinction.

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- Prey overshoot from reset (~200 at t~20) then settle ~121 N / ~97 S; predators decline steadily from ~10-13 to ~2.3 under r (surprise: predators collapse under the recovery action). Pulse crashes prey to ~8 within ~14 ticks; recovery overshoots (+47-54% of the step, prey ~180) and relaxes over >100 ticks -> consumer-resource rebound (mechanism A candidate). G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.
