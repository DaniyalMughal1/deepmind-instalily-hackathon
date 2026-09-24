# hospital_queue — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"discharges": [8.0, 15.0], "queue": [30.0, 70.0], "wait_time": [2.0, 5.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- Two-stage tandem service with blocking.
- diagnostic_allocation has an interior throughput optimum.
- An overflow cap; abandonment and deterioration.
- Δqueue + discharges = net inflow (a derived target, not an identity).

| Mechanism (named) | Signature | Experiment |
|---|---|---|
| A Fatigue | Hangover after overtime under saturation; contiguous overtime worse than spaced | ★ **Equal staff-hours, different overtime spacing, at fixed staffing** (brief) |
| B Handover | Staffing step up slower than step down; alternation loss | Long run: staffing ladder at overtime 0 |
| C Returning case mix | Delayed arrival hump after a burst, suppressed by followup | ★ **Follow-up vs none after the same discharge burst** (brief) |

- **Warning:** r/p pulses move staffing and overtime together, which confounds A and B. The long run's OAT block separates them.
- The brief's "diagnostic allocation at fixed staffing" comparison goes in the OAT block.

## Findings log
