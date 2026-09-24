# power_grid — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"frequency": [49.8, 50.2], "load": [90.0, 120.0], "renewable_share": [0.2, 0.4]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- load = base(price) + TCL population + charging draw.
- Reserves are SoC integrators with a shared charging link.
- Line temperature derates the interconnector; renewables are curtailed.
- Governors set a frequency offset. **Frequency σ is probably small, so avoid any bias.**
- Filter prehistory = price 0.8.

| Mechanism (inferred from the brief) | Signature | Experiment |
|---|---|---|
| A TCL synchronization / rebound | Overshoot or oscillation after a price step; repeat pulses depend on phase | ★ **Long vs short price pulse** (price-only) |
| B Reserve depletion + shared charging | Reserve footprint vanishes at dispatch 150 / charging 0; charging draw appears in load | ★ **Charge before vs after dispatch** |
| C Interconnector thermal derating | renewable_share drifts under heavy import at a constant action | Long run: hold at price 0 + interconnector 1, then 0.2 rests |

- **Risks:** TCL phase accumulation; reserve exhaustion timing.

## Findings log
