# market — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"depth": [80.0, 120.0], "price": [90.0, 110.0], "volume": [80.0, 120.0]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- A sticky dealer quote.
- Non-cancellable order pipelines (2–10 tick dead time).
- Slow warehouses.
- A possible no-trade band under high tax, causing price freezing and hysteresis.

| Mechanism (the brief's three "may" clauses) | Signature | Experiment |
|---|---|---|
| A Settlement funding lock | Depth dips with lagged volume, recovers after the settlement lag; compounding under short rests | ★ **Short-rest vs long-rest pulse pair** |
| B Adverse-move risk-capacity loss | Depth deficit tracks cumulative adverse moves; persistent order difference | ★ **Interest-then-tax vs tax-then-interest** |
| C Performance-chasing | Overshoot or ringing; variance above noise at constant controls | Long run: long constant hold after a joint step |

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- SURPRISE: initial volume reading (80-120) is not physical - true volume ~2, reached within ~20 ticks (explains persistence 0.18). Price drifts 105->94 over r1 (unsettled), keeps falling ~20 ticks after the pulse ends (pipeline lag), recovers to ~92 over ~120 ticks. Depth 90->40 under pulse, tau90~17 both ways, full recovery. G1=SLOW (price).
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.
