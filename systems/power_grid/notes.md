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

### 2026-09-24 P1 pilot (r->p->r)
- Large damped oscillation even under constant r: load 63-170, frequency 48.97-51.14 Hz (mean ~50.2-50.5, not 50.0). Pulse: load overshoot ~2.6x the step (TCL rebound candidate A); renewable_share 0.38->0.05 immediately at interconnector 0.2 and only returns to ~0.35 (derating/thermal memory candidate C). Period not pinned by the 80-tick r1 window. G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- Initial load reading seeds a fast state (arms with y0 114 vs 93 differ by 18 at t=1, decay tau~6); identical y0 -> identical trajectories (deterministic). C1: short price pulse -> large rebound oscillation (load 64-130) -> strong support for A (TCL synchronization). C2: second dispatch identical with or without recharge (renewable 0.072 both, load 103 both) -> evidence AGAINST B (reserve depletion) in this regime. Frequency ~51.7 Hz under dispatch 150.
- Long-run sections, L2 v0 score: {'twin_head': 0.7828, 'interior_hold': 0.594, 'r_anchor': 0.7359, 'recovery_ladder': 0.6525, 'oat_block': 0.6525, 'aprbs': 0.555}
- L2 v1 CV 0.7658 vs v0-refit 0.6509 vs persistence 0.5536 (FC 0.7207, LORO 0.7928); exported: per_control.
