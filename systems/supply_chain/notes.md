# supply_chain — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"inventory_retail": [80.0, 120.0], "inventory_supplier": [80.0, 120.0], "shipments": [20.0, 35.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- Supplier stock = 2 hidden class stocks in fixed shares.
- Dispatch = min(order × mix, class stock).
- FIFO **integer delay lines**.
- lead_time_buy is probably rush handling (verify its direction in the pilot).
- A rework loop; overflow is counted in shipments.
- **The largest integrator-drift risk of all ten systems.**

| Mechanism (named) | Signature | Experiment |
|---|---|---|
| A Congested transport + rework | Superlinear clearing time; a second arrival wave after rushed bursts | ★ **Rush before vs after dispatch** (brief) |
| B Machine heat/wear | Inflow declines under a production 1.5 hold; a maintenance pause restores more than an idle pause | Long run: hold, then maintenance pause vs idle pause at fixed mix (brief) |
| C Adaptive production commitments | Inflow lags and persists after order steps at fixed effort | ★ **Equal orders in opposite production sequences** (brief) |

- The OAT block in the long run finds the integer dead times and whether retail has sales.

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- Under r (order 0): shipments 0; retail drains 84->56->28->2->0 in 4 ticks (~28/tick outflow = sales/demand); supplier stock rises to a cap ~365 within ~25 ticks. Pulse: shipments ~18.5, then delayed deliveries keep arriving ~55 ticks after orders stop (burst to ~56); retail peaks ~416 at t~194 then drains. Supplier stock returns exactly to 361 (no long memory). Delay lines confirmed. G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- Twin head: retail reading relaxes within steps (y0 irrelevant after ~20); late shipment divergence at t61-120 (10 sigma_n) needs a look. Contrasts show effects beyond the corridor null on all observables (per-control effects); mechanism attribution pending ablation.
- Long-run sections, L2 v0 score: {'twin_head': 0.8437, 'interior_hold': 0.3547, 'r_anchor': 0.5514, 'recovery_ladder': 0.5993, 'oat_block': 0.7569, 'aprbs': 0.5301}
- L2 v1 CV 0.7329 vs v0-refit 0.7027 vs persistence 0.627 (FC 0.6444, LORO 0.7861); exported: per_control.
