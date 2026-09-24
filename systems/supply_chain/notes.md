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
