# W1-market: the low-load price level late in a run

**Design.** Continue the E103L long run (`egplHGfE15iAsTeOgDxQ6deuEa854OvP`) from t = 1151 with **130 steps of
lambda = 0.25 on the corridor**: interest 0.025, tax 0.0125.

| Item | Value |
|---|---|
| Credits | 130 (the cap is 174; the 44 unused credits are left on purpose, see "Budget") |
| `actions_sha256` | `0bc19f27c9380f1d09e5611134217de0d160c31a9e7598deb8dce2c4a4122ae9` |
| `forecast_sha256` | `28ceec48942ecb1abcfb033b59b95e70f3868a11325e9027ee57cd8c60c2963b` |
| Fallback (fresh reset, only if the extension is refused) | 170 steps of the same action, `actions_sha256` `c3032cc92dea6f8218e8c84845a06144a3c7e4e3831579e445e62684ac70fb53` |

The first extension action (t = 1151) is the 1-step continuation probe. If the gateway refuses to continue the run, no
extension step is spent and the fallback is used.

## Question

Late in a run, where does the sustained on-corridor market price settle at low load (lambda 0.25)? Three levels are on
the table:
- **H0, the incumbent:** about 84.5. This is the saturated-filter level of st2 and st1.
- **H1, lane A:** about 88.9, from the kinked level law in the built `market_price_desat` layer.
- **H2, lane B:** about 90.3, from the linear level law in the other built layer.

**Why this question.** The strategy audit named two market reads: lambda about 0.9 and lambda about 0.25, both
pre-registered by Round 5 lane B. They are among the issues that block the built `market_price_desat` layer.

No run on file has ever held a low on-corridor load:
- The only on-corridor interior holds are lambda 0.5 (300 steps) and lambda 0.78 (137 steps), both in E103L.
- Tax 0.0125 has never been sent. The lowest tax observed above zero, other than 0.0003, is 0.0236
  (`work/controls_seen.py`).

At lambda 0.25 the price models disagree by 4.4 to 5.8 units, about 0.6 to 0.75 sigma (sigma = 7.74):

| Model | Sustained level at lambda 0.25 |
|---|---|
| incumbent (st2 / st1) | 84.53 |
| lane A | 88.90 |
| lane B | 90.29 |

Sources: `structure/r5/market/diag/d15_deploy_shape_and_reserve.json`, `structure/r5/market/{A,B}/deploy_params.json`
and `structure/r5/r5_records.json`.

## The starting state and its transient

The E103L tail (`data/runs/market/egplHGfE15iAsTeOgDxQ6deuEa854OvP.jsonl`):
- **t 1067-1131:** low loads (lambda 0.43, then 0.19, then 0.05). The price recovered quickly, from 76.0 to 88.2.
- **t 1132-1150:** the last APRBS action, (0.0904, 0.0355) held for 19 steps (lambda 0.81).
  - Price peaked at 89.98 (t 1143) and was 88.40 at t 1150. It had just started to fall, which matches the 15-20-step
    onset delay under tax (memo section 2).
  - Depth was 50.65 and still relaxing.
  - Volume was 1.99.

**The committed-order dip.** The closest recorded analog is E103L's 20-step (0.092, 0.038) pulse
(`structure/r5/market/diag/d06_recovery_compare.json`). After that pulse the price fell 2.2 below its pulse-end value,
bottoming 15 steps after the pulse ended, and then recovered by about +5.6 over the next 60 steps. So the extension
should dip to about 86 near t 1165. After that:
- Under H1 or H2, the price climbs back to 88.9-90.3.
- Under H0, it drifts down to 84.5.

**Every model starts about 10 units low.** At t = 1150 the models forecast:

| Model | Price forecast at t 1150 |
|---|---|
| st2 | 78.71 |
| lane A | 79.66 |
| lane B | 81.35 |
| observed | 88.40 |

None of them catches the fast real recovery at t 1078-1131. Their open-loop forecasts of the extension are therefore
dominated by this starting error. This is why the decision rules below use the **observed level**, not model-vs-model
price scores.

## Why this schedule answers the question within the budget

**The hold starts at once.** The current price (88.4) already sits between the hypotheses. Starting the hold now
avoids paying for a long approach.

**Length: 130 steps, read on the last 40 (t 1241-1280).** The length is built from the recorded time constants:
- **Trough of the committed-order dip:** about 15 steps after the pre-load (d06).
- **Approach to the level after the trough:** about 20-50 steps, the time to close 63% of the gap in four recorded
  recoveries (d06):
  - P1 after its 60-step p pulse: 51 steps;
  - E103L after the (0.092, 0.038) pulse: about 43 steps;
  - E103L after the (0.07, 0.035) pulse: about 36 steps;
  - E103L after the 300-step midpoint hold: about 21 steps.

  From a trough near 86, the gap to the level is at most 4.5 units. By t = 1241 (76 steps after the trough) the
  remaining approach error is 0 to 0.9 units.
- **Ringing:** at the low interest of 0.025 it is expected to be the fast-damped kind. At lambda 0.5 the half-period was
  38 steps and the ringing settled within one cycle (memo section 1.6).
- **Window:** the last 40 steps, the same statistic lane B pre-registered, plus an OLS slope guard.

**Side reads on the same rows, at no extra cost:**
- **Depth** has a control memory of about 25 steps (pole 0.873). Tax 0.0125 is the first read of `market_depth`'s
  curvature between tax 0 and 0.024:

  | Depth model | Forecast |
  |---|---|
  | square-root law (deployed, k ≈ 0.52) | 66.07 |
  | k = 1 | 77.9 |
  | l2v0 corridor model | 80.0 |

- **Volume**, with a pole of 0.69, tests whether the R5-diag zero-tax interest trade channel (H3) exists at tax 0.0125
  and whether it persists beyond 20 steps. Nothing on file answers either.

## Budget: why 130 and not 174

**Why the lambda 0.9 read is left out of this wave.** At high interest the price rings with a period of about 100 steps
and slow damping. In the E103L lambda-0.78 hold it went from a peak of 79.8 to a trough of 71.7 and back to 78.3 over
t 916-1021. So a lambda-0.9 hold needs:
- about 40-60 steps of fall;
- then a window of at least one full period (about 100 steps) to read a level that the ringing phase does not bias.

That is about 150 steps. Any lambda-0.9 block that fits beside the lambda-0.25 hold (44-84 steps) would end inside the
first trough. It would read "floor" whatever the truth, which makes it a biased test.

**The lambda 0.9 read also carries little decision value now:**
- Under monotonicity, E103L already brackets lambda 0.9. The lambda-0.78 hold averaged 76.1 over a full ringing cycle,
  and the p block that followed read 75.4-76.4. P1's p pulse was still falling at 74.6-75.8. Lane B's pre-registered
  "≤ 77 means floor" verdict is therefore close to settled.
- Lane A's correction at lambda 0.9 is only +0.79 over the incumbent, so the read cannot change A's shape.
- Lane B's linear primary is already rejected. It overshoots the lambda-0.78 hold at steady state by +2.16, and its own
  rule (iii) fails.

No other block in the 44 remaining credits would have a sealed question and decision. The user's rule is not to pad
the design, so they stay in the reserve: 94 + 44 = 138 credits for Sunday's wave 2.

## Hypotheses and predicted signatures

All windows are the observed extension rows. The full statements and the evidence cited for each are in
`design.json`.

| id | Observable, window | Predicted value | Predicted range | Source of the value |
|---|---|---|---|---|
| H0_incumbent_curve | price mean, t 1241-1280 | 84.53 | [83.5, 85.5], slope within ±0.03 per step | incumbent 4,000-step level (d15; B `P_inc`) |
| H1_kinked_level_law_laneA | price mean, t 1241-1280 | 88.6 | [88.0, 89.3] | 94.983 − 24.315 × 0.25 = 88.90, minus an approach residual of 0-0.6 |
| H2_linear_level_law_laneB | price mean, t 1241-1280 | 89.9 | [89.3, 90.9] | 90.29, minus an approach residual of 0-0.9 |
| H3_depth_sqrt_tax_law | depth mean, t 1191-1280 | 66.07 | [64.1, 68.1] | memo section 1.2; st2 `market_depth` |
| H3b_depth_linear_in_tax | depth mean, t 1191-1280 | 77.9 | [75.9, 80.1] | k = 1 (memo section 1.2); l2v0 forecasts 80.0 |
| H4_volume_trade_floor | volume mean, t 1191-1280 | 1.83 | [1.72, 1.88] | R5 diag: no excess at tax ≥ 0.025 (interior 1.78; 0.78 hold 1.85) |
| H4b_volume_interest_excess_persists | volume mean, t 1191-1280 | 2.0 | [1.95, 2.10] | R5 diag H3: floor plus b(ir/0.1), with b 0.5-1.0 |

## Sealed forecasts (`forecast.json`, open-loop from the E103L header)

| Model (folder sha256, first 12 characters) | Price t 1151 | Price mean t 1241-1280 | Volume mean t 1191-1280 | Depth mean t 1191-1280 |
|---|---|---|---|---|
| st2_best_public (`0f60bbd1a83f`) | 77.37 | 81.84 | 1.830 | 66.07 |
| st1_prev_public (`b4a2b69fcd9e`) | 77.37 | 81.84 | 2.143 | 66.07 |
| l2v0_pre_depth (`169929f19e78`) | 77.37 | 81.84 | 2.143 | 80.01 |
| r5A_price_desat_kinked (`750c93dcc801`) | 78.36 | 85.08 | 1.830 | 66.07 |
| r5B_price_desat_linear (`069fec6d49d0`) | 80.05 | 86.57 | 1.830 | 66.07 |

**Folder hashes.** Each hash follows the convention of Production `build/make.py`, checked independently with
`shadow/common.py` in `work/verify.py`.
- The st2, st1 and l2v0 hashes equal the ledger's built records for their public ZIPs (`work/ledger_check.py`).
- st2's hash equals `models/best_known.json`.

**The two candidate layers.** They are byte-identical sealed copies of `structure/r5/market/A` and `B` (`layer.py` plus
`deploy_params.json`, with source sha256s asserted). They are applied unchanged on st2's output. Lane B's clip gate is
open throughout the extension, because the root's tau-300 filter has been saturated since t 213.

## Decision rules (the exact computations are in `design.json`)

Notation: L is the mean observed price over t 1241-1280, and S is its OLS slope per step.

| Rule | Condition | Consequence |
|---|---|---|
| Data guard | Fewer than 30 'ok' rows in t 1241-1280 | Void. No `market_price_desat` decision from this wave. |
| D1 | L ≥ 88.0, and not S < −0.04 | The low-load law holds, out-of-run. **Round 6:** rebuild `market_price_desat` as lane A's kinked law with s refit by weighted least squares on three holds (E103L 0.5, E103L 0.78, this 0.25). Validate on these rows, then run the unchanged §7 gate. Lane B's linear primary stays rejected. If the gate passes, the layer is market's next A/B candidate. |
| D2 | L ≤ 85.5, and not S > +0.04 | The incumbent is right at low load. Keep st2. Any desat variant is restricted to lambda ≥ 0.35 before gating (lane B's pre-registered rule). Lane A's params are not shipped (they add +4.4 at lambda 0.25). No low-load price layer. |
| D3 | 85.5 < L < 88.0, or the slope guard fires | Inconclusive. Wave 2 continues the same hold for up to 60 steps, if the run can still be continued, and re-reads the last 40 steps. No build decision before then. |
| D5 | Only if D1 applies. s_hat = (94.983 − L)/0.25. | If s_hat ≥ 22.73 (L ≤ 89.30): A's slope is confirmed, so keep the kinked shape. If s_hat < 22.73: build a piecewise-linear level law through r 94.98, lambda 0.25 = L, 0.5 = 82.83 and 0.78 = 76.44, with a floor at p. |
| D6 | Dm = mean observed depth over t 1191-1280 | If \|Dm − 66.07\| ≤ 2: keep `market_depth`. If Dm ≥ 70 or Dm ≤ 62: flag `market_depth` for triage and refit its tax exponent with the tax-0.0125 point. |
| D7 | Vm = mean observed volume over t 1191-1280 | If Vm ≤ 1.88: keep `market_trade_stock`, and H3 stays unbuilt with t_min ≤ 0.0125. If Vm ≥ 1.95: H3 becomes a Round-6 volume-layer candidate (a persistent channel, with t_min > 0.0125). |

## Holdout value and pre-registered triage

**Holdout value.** These 130 rows are the only market data that will ever exist beyond t = 1150. Test episodes are
4,000 steps long and half the score comes after t 2000. Every model's forecast above is sealed, open-loop and
late-horizon: a genuine holdout.

**Triage metric.** The mean per-step score 1/(1 + |e|/sigma) over t 1151-1280, on each layer's own observables. Sigma
is the Production pooled sigma from `recipes.system_data` via `structure/boot.py sd_for`: price 7.7416, volume 5.9420,
depth 19.3048. The flag threshold is 0.02.

| Layer | Observable | Comparison | Flag if |
|---|---|---|---|
| `market_trade_stock` (st2's own layer) | volume | st2 vs st1 | st2 − st1 < −0.02 |
| `market_depth` (supplementary) | depth | st1 vs l2v0 | st1 − l2v0 < −0.02 |

**Price is not triaged between public versions.** st2, st1 and l2v0 share the same price root, so their price triage is
identically 0. Scores of lanes A and B against st2 on price are recorded for information only. Because of the starting
state error, a raising layer is expected to "win" on price even under H0.

## Fallback: only if the extension is refused

**Reset.** A fresh reset, with an optional reroll of price toward [95.0, 3.333], the same convention as
`systems/market/experiments/E103.json`. Accept the first reset with |price0 − 95| ≤ 3.33. Price's y0 memory lasts about
55-60 steps (memo section 1.4), so starting near the r level keeps that transient small.

**Schedule.** (0.025, 0.0125) for 170 steps from t = 1, which is 170 credits, within the 174 cap.

**Why 170 steps.** From the r level (about 95) the price falls 6 to 10.5 units:
- the onset delay under tax is 15-20 steps;
- the approach time constant after that is about 20-50 steps.

So the remaining error is at most about 1 unit only from about step 130, and the read window is t 131-170.

**Decision rules.** They are the same as the extension's, applied to L_fb (mean price over t 131-170), plus the depth
and volume reads over t 61-170, with two differences:
- the A/B slope split is L_fb = 89.95, because the fallback approaches the level from above;
- a law-holds verdict is flagged "early-run level only".

**The fallback forecast is computed at execution time**, from the reset's initial observation, with the same five
model folders (hashes recorded in `design.json`). Run it before sending any fallback step:

```
cd <shadow-lab> && bash shadow/run.sh reserve/wave1/market/forecast.py --fallback-initial '{"price": P0, "volume": V0, "depth": D0}'
```

This writes `forecast_fallback.json`. Two notes on the fallback forecasts:
- The l2v0 price root ignores y0: it starts at about 106 whatever the reset.
- Lane B's gate stays closed at lambda 0.25 until step 387 from a reset, so r5B equals st2 on this schedule.

## What is deliberately NOT asked

- **The lambda 0.9 level.** See "Budget": it needs about 150 steps to be free of ringing bias, it is already bracketed
  at 75.4-77 by E103L, and it cannot change lane A's shape. It is a candidate for wave 2 only if Saturday's read makes
  it matter.
- **Off-corridor sustained levels** (tax-only and interest-only holds). These are the R4 scout, R5 diag and lane A
  reserve question. It is the other big market stake, but it needs two holds of 100 steps or more. It is left for
  wave 2, which has 138 credits available.
- **The late r-level after heavy load (possible hysteresis).** E103L r plateaus reached about 94.5 early but only about
  89.6 at t 673-689. This is also why a D2 read cannot tell "the incumbent is right" from "the late-run level is lower".
  Either way the action, restricting the layer, is the same.
- **Also not asked:**
  - the depth funding-lock deficit (worth about +0.001);
  - ringing identification;
  - interest-pipeline gains;
  - the r-steps carry-over tail of lane B.

## Files

| File | Contents |
|---|---|
| `design.json` | The design, with exactly the required keys. |
| `forecast.json` | The sealed forecasts. |
| `forecast.py` | Produces `forecast.json` (deterministic: two runs give the identical sha256) and the fallback forecast. |
| `make_design.py` | Writes `design.json`. |
| `candidates/` | Sealed candidate copies. |
| `work/verify.py` | Independent checks: keys, bounds, both action hashes, the forecast hash, the Production-convention folder hashes, and that the evidence paths exist. |
| `work/ledger_check.py` | Checks the folder hashes against the ledger. |
| `work/explore.py`, `work/summarize.py`, `work/controls_seen.py`, `work/check_fallback.py` | Exploration and summaries. |

**Process.**
- All model code ran through `shadow/run.sh`: numpy 2.3.5, no network, no Production access.
- No credits were spent and no simulator was called.
- Early in the session, a few read-only `python3 -c` JSON inspections of Shadow files ran outside the wrapper. They
  used no numpy, no network and no Production path, and wrote nothing.
