# ad_auction — research notes

## Documents (read 2026-09-24)
- Reset samples ONLY the initial observables, from: `{"conversions": [0.4, 1.5], "spend": [10.0, 30.0], "win_rate": [0.25, 0.5]}` (distribution within ranges not stated; census checks).
- Initial reports carry the same observation noise as research readings.
- Unobserved memory: fixed reference rule, "including any deterministic dependence on the initial observable state"; no random prehistory; same rule in public/final.
- Each phase: 40 episodes x 4000 steps = 10 sustained / 10 intervention-order / 10 recovery-spacing / 10 joint-intervention.
- No mechanism information beyond the brief. Nothing contradicts PLAN.md §8.

## Prior hypotheses and A/B/C table (from PLAN.md §8; update with evidence for/against + confidence)
**Hypotheses**
- Nested audience segments by breadth.
- win_rate is a rival-bid CDF.
- spend = min(budget_cap, …) (verify).
- Conversions come from a capacity-limited queue: a plateau, then a flat-then-drop drain.

| Mechanism | Signature | Experiment |
|---|---|---|
| A1 Rival capital reallocation | win_rate drifts at a constant action with a non-binding budget; breadth round-trip mismatch | Long run: narrow → broad → narrow hold |
| A2 Exposure fatigue | Reach depletion depends on rest length | Long run: recovery ladder |
| A3 Broad-introduction priming | Conversions/spend differ between broad → narrow and narrow → broad | ★ **Broad → narrow vs narrow → broad at equal, non-binding spend** |

- ★ Second contrast: a **static up/down sweep run** (bid, breadth, budget at ~6 ticks per level), which shows hysteresis.
- **Likely an early high scorer.**

## Findings log

### 2026-09-24 P1 pilot (r->p->r)
- win_rate ~ static map of the action (0.26 at r, 0.56 at p, tau90~23, returns exactly). Spend spikes to ~78 at pulse onset then decays to ~38 (reach depletion / rival reallocation), ends below pre-pulse (-8 sigma). Conversions build over ~40 ticks (fulfillment pipeline); post-pulse lower than before (-9 sigma): cooldown/fatigue memory. Slow upward win_rate drift during the first ~80 ticks under r. G1=SLOW.
- Initial readings of several flow-type observables do not persist (they relax within 1-20 ticks) - y0 matters little for those; pilot sigma_n estimates from first differences are provisional (overstated where real dynamics are bursty).
- Documents did not change any pilot assumption.

### 2026-09-24 P2 contrasts + P3 long run (compared with saved L2 v0 predictions)
- Twin head: y0-irrelevant, deterministic (~1 sigma_n). C1: narrow follow-up after broad introduction converts ~3x better per spend (0.99 vs 0.33) -> strong signature of A3 (broad-introduction priming).
- Long-run sections, L2 v0 score: {'twin_head': 0.9039, 'interior_hold': 0.7211, 'r_anchor': 0.908, 'recovery_ladder': 0.8598, 'oat_block': 0.7896, 'aprbs': 0.4539}
- L2 v1 CV 0.7505 vs v0-refit 0.6655 vs persistence 0.5206 (FC 0.7452, LORO 0.7545); exported: per_control.
