# reservoir — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"inflow": [8.0, 12.0], "level": [400.0, 600.0], "outflow": [4.0, 8.0], "quality": [0.78, 0.94]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- Level balance: level₊ = level + inflow − outflow − losses, with spill and dead pool.
- Inflow is periodic in t. **The census decides** whether its phase is fixed at reset (inflow0 constant up to noise) or tied to y0.
- Outflow = min(request × screen factor, available).
- Quality is a two-layer mix set by withdrawal depth, with aeration mixing and a bloom.

| Mechanism (from "groundwater, irrigated land and deposited material may return…") | Signature | Experiment |
|---|---|---|
| A Groundwater/seepage return | Mass-balance residual tracks level and its history | ★ **Equal-volume irrigation-only vs release-only windows** (separates A from B) |
| B Irrigated-land return | Delayed excess inflow plus a quality dip after irrigation only | (same pair) |
| C Deposited-material remobilization | Aeration after an unaerated stratified period transiently *lowers* quality | ★ **Deep flush → aerate vs aerate → deep flush** |

- **Long run ≥730 ticks.**
- **Risks:** the period assumption for t > 2,000 (a 1% period error gives a 0.69 rad phase error at t=4,000); level integrates small biases.

## Findings log
