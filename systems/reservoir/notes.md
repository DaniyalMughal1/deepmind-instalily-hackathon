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

### 2026-09-24 P1 pilot (r->p->r)
- inflow is an exogenous sinusoid: period 67.75 ticks, amplitude 2.2, R^2=0.992 over the whole run including the pulse (independent of actions). The 365 prior is rejected; the long run will cover ~17 periods. Phase vs reset still to test (twin head). Level rises from ~460 to spill cap ~955 within ~100 ticks; once full, outflow ~ release + spill tracks inflow. Pulse requests 20/tick but delivers ~15 (screens/availability); level drains ~4.9/tick and refills after. Quality drifts 0.95->0.93. G1=SLOW (clock).
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.
