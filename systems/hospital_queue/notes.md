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

### 2026-09-24 P1 pilot (r->p->r)
- r drains the queue to ~23 within ~10 ticks, wait ~0. Pulse: queue to ~330 (cap-like), wait ~90. After the pulse the queue drains slowly (~1.6/tick; still ~130 after 120 ticks): long post-stress memory. Discharges drop to ~3 during the pulse then recover erratically. G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- C1: after contiguous overtime discharges drop to ~5 (hangover, fatigue-like); spaced overtime ends with a slightly higher queue (316 vs 310, switching-like) -> weak evidence for both A and B; C2: no returning-case hump within 55 steps (queue 241.5 vs 238.5) -> weak evidence against C.
- Long-run sections, L2 v0 score: {'twin_head': 0.8918, 'interior_hold': 0.8299, 'r_anchor': 0.8268, 'recovery_ladder': 0.8147, 'oat_block': 0.6822, 'aprbs': 0.498}
- L2 v1 CV 0.7734 vs v0-refit 0.6977 vs persistence 0.4587 (FC 0.7343, LORO 0.7969); exported: per_control.
