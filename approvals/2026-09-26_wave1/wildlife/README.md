# W1-wildlife: extension of E103L (Wave 1, Sat 2026-09-26)

| Field | Value |
|---|---|
| Parent run | `jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF` (exp E103L, 1,150 ok rows, still the last reset on wildlife) |
| Start | t = 1151 (continue without a reset) |
| Credits / cap | 130 / 130 (wildlife reserve 200; 70 held for wave 2) |
| actions_sha256 | `7c0374f30d311e8a26f8a51ce589895d0d89f0c494070a635dfd174b5909fad3` (unchanged by both revisions) |
| forecast_sha256 | `cbb793b36858fc3834fca7e9892cb4d040d2d3e461b94ccf2c03d97d012ea8b5` (forecast.json, unchanged by both revisions) |
| evaluate.py sha256 | `2cee925afdfa610390e742550589190fc31f44f9e464f59def4a616a54136bee` (re-sealed after review 2) |
| work/w01_dr_calib.json sha256 | `74f8e334f594433e78ecd4162193f0533f5e1ff43c1364cbcb576627840b69f9` (re-sealed after review 2) |
| design.json sha256 | `7889c1a078b3e3d493fbdd3dad672ad7d4589a888ee40228cc6a03d8e96f8bf9` (re-sealed after review 2) |
| Files | `design.json`, `forecast.json`, `forecast.py`, `make_design.py`, `evaluate.py`, `work/w01_refs.py` + `.json`, `work/w01_dr_calib.py` + `.json`; `review/` is the independent reviewer's folder |

## Question

Continuing E103L from t=1151, the design asks two things:
- After a 61-step harvest-dominated crash at (hunting_quota 8, habitat_protection 1, corridor_access 0), do prey settle at a
  protected refuge, or collapse to the harvest floor of about 7.4-8?
- After 62 exact-r steps, is the system back at the history-free r equilibrium? That means prey within 3% of K, and an exact-p
  response equal to the P1/E103L twin. The promoted `wildlife_rtail` and `wildlife_restart` layers (H=62) assume both.

This is the recorded reserve question of R5 diag H3 plus R5 lane B (`structure/r5/r5_records.json`), as refined by the strategy
audit and cut to the Wave-1 cap. No new mechanism is introduced.

## Schedule

| Block | t | Steps | Action (hunting, habitat, corridor) | Serves |
|---|---|---|---|---|
| C crash | 1151-1211 | 61 | (8, 1, 0) | refuge vs floor (DR1, DR2); predator rule (DR7); a crash longer than 60 steps for the H=62 test; q=8 mass-balance reading (DR6, information only, no steps of its own) |
| R rest | 1212-1273 | 62 | r = (0, 1, 0) | regrowth, overshoot vs time below 30 (DR5), state at s=62 (DR3), regrowth curve g for DR6 |
| P probe | 1274-1280 | 7 | p = (7, 0.1, 1) | exact-p twin after a 62-step rest (DR4), the direct test of `wildlife_restart` |

**Starting state and transient.** At t=1150 prey are 101.3/82.3 and predators 2.15/2.12. The last APRBS action,
(0, 1, 0.98), had been held for only 4 steps, so a small in-transit pool is still arriving. The memo (sec. 1.5) puts that return
at 98-110% of the drop within 15 steps (e-fold 7-9). The design handles it as follows:
- The crash starts immediately.
- DR6 (information only) uses only crash rows with t >= 1158. The remaining arrivals on its first qualifying rows
  (t=1158-1165) are 0.28-0.30 per step per region by the memo rule; the reviewer estimated about 0.5. DR6's reading guide
  includes 0.28-0.5 for this.
- The level rules use t >= 1172 (the fit) and t >= 1192 (slope and level), 20-40 steps after the transient.
- The predator prediction uses the memo's corridor rule, whose EMA6/EMA40 terms carry that open-corridor memory: 2.11/2.03 at
  t=1151-1160, rising to 2.33/2.25.

The first extension step doubles as the gateway's 1-step continuation probe. A reset would read predators of 8-15 instead of
about 2.1 (see the continuity check in `design.json` fallback).

## Why these lengths (no padding)

- **Crash 61.** Lane B defines the unverified regime of `wildlife_restart`/`wildlife_rtail` as a rest of 62-99 steps after a
  non-r block **longer than 60 steps**, so 61 is the minimum.
  - Onset: (7,1,0) from K fell about 3-6 per step (E103L t=787-801), and q=8 adds about 1 per step, so prey reach about 50 in
    10-15 steps.
  - Approach: the protected-hunting analog (6.92, 1, 0.75), E103L t=877-983, approached its level with an e-fold of 24-33 steps.
    About 45 steps below 50 is 1.5-2 e-folds.
  - Classification: the revised DR1 does not need the level to be settled. It fits the asymptote on crash steps 22-61. On the
    real analog at the same crash steps, the fit recovers 27.5/14.0 against 25.3/12.0 from all 107 steps.
  - Scope: this tests the lower edge of the risk regime. Every recorded design put the main risk at crashes of about 100 steps
    (R4 100 or more, diag H3 115, lane B 95/75), and that regime stays open. The rules now say "after a ~60-step crash".
- **Rest 62 = H.** The s=62 row (t=1273) is exactly where `wildlife_rtail` writes K and `wildlife_restart` resets memory. P1
  after its 60-step p crash covers everything before it:
  - regrowth starts at +2.6 per step and reaches K in about 22 steps;
  - the overshoot peaks at s=34-38 (+45/+50%);
  - it decays to +2.9/+2.2% at s=62.
- **Probe 7.** The sealed st4 (restart) and st2 (no restart) probe forecasts separate by 25-41 units (N) and 16-26 units (S).
  The separation is 99% saturated by k=5 (the reviewer's check). Trimming 2 credits would change the actions and both seals for
  a 1.5% saving, so the probe stays at 7.

## Hypotheses and sealed predicted signatures

Full text with evidence paths is in `design.json`. Windows use the long-run index t.

| id | Predicted signature |
|---|---|
| HB1 refuge | DR1 returns REFUGE in both regions: north m about 30-40 with A about 25-35; south m about 13-20 with A about 12-18. On the real analog at the same crash steps, DR1 gives m 33.5/14.5 and A 27.5/14.0: REFUGE |
| HB2 floor | prey_N <= 12 and prey_S <= 10 at t=1202-1211, flat at the floor. That floor was 7.95/8.29 under exact p (P1) and 7.76/7.75 under near-p (6.92, 0.12, 0.73) (E103L t=1017-1026); the minimum is 7.39 |
| HB0 incumbent plateau | st4/st2: 114.6/93.4 (t=1151-1160) and 106.9/86.1 (t=1202-1211). Falsified if prey_N < 60 |
| HB3 quota at q=8 | onset mean t=1151-1160 N in [65, 90], S in [45, 70]. Differential mass balance (DR6, information only), X-matched to the about 8 qualifying rows at X about 74 -> 51: a true 8 reads dH -0.73 to +0.69 with an E101B-like state and -2.32 to -0.60 with a late-run (oat-like) state; a true 7 reads -3.32 to -1.60 (oat-like). The ranges overlap, so it cannot separate 8 from 7 |
| HB4 below floor | prey_S < 7.0 at t=1202-1211 (l2v1 0.00, l1v0 3.18) |
| HA1 state history-free | \|prey/K - 1\| <= 0.03 at t=1273 AND on the t=1269-1273 mean (P1: +0.029/+0.022 at s=62); predators 2.35/2.34 +- 0.07 |
| HA2 food bank persists | prey outside the 3% band at t=1273, with a peak >= +0.30 K at t about 1236-1256 where n30 >= 40 |
| HA3 response history-free | probe MAE vs twin mean <= 3.0 (N) / 2.5 (S) units; twin N 105.3...47.6, S 83.2...33.2 |
| HA4 response memory | probe MAE >= 8 units, displaced toward st2 (N 127.0 -> 96.9, S 96.3 -> 66.3) |
| HA5 threshold food bank | n30 >= 40 gives peak >= +0.30; n30 <= 5 gives peak <= +0.10 (memo identity-5 table) |
| HP1 predators corridor-only | t=1192-1211 at 2.33/2.25 +- 0.10 (memo rule); starvation alternative: predator_S <= rule - 0.10 while prey_S < 20 |

## Decision rules (pre-registered; `evaluate.py` implements them exactly)

**DR1 classifier.** Per region, with t = 1150 + crash step:
- m = mean prey over t=1202-1211;
- b = OLS slope over t=1192-1211;
- A = m if b >= -0.05 per step. Otherwise A = the exponential-approach asymptote fitted on t=1172-1211, if its e-fold is <= 80
  steps. Otherwise A is undefined.

Region classes:
- north REFUGE: 18 <= m <= 60 and 15 <= A <= 60;
- south REFUGE: 10 < m <= 50 and 10 <= A <= 50;
- FLOOR: m <= 12 (north) or m <= 10 (south);
- north NO_CRASH: m > 60.

A REFUGE region with b < -0.15 per step is marked `level_provisional`: its A is then only an upper bound on the settled level.
On the real analog, north b = -0.28 and the 61-step A of 27.5 exceeds the 107-step fit of 25.3.

Power at 0.5% noise (`work/w01_dr_calib.json`):

| True world | DR1 outcome |
|---|---|
| analog-fit refuge | REFUGE 1.00 |
| slow slide to the floor, e-fold 60-200 | AMBIGUOUS >= 0.985 |
| P1-shaped floor | FLOOR 1.00 |
| north refuge, south floor | SPLIT 1.00 |

The rules and their consequences:

| Rule | Metric | Outcome -> consequence |
|---|---|---|
| DR1 | region classes above | **REFUGE** (both regions): Round 6 builds the regime-restricted H3 refuge prey layer, fitted on this extension and checked on E103L t=877-983 (a `level_provisional` region's A is used as an upper bound only). **SPLIT**: H3 per region (refuge submodel in one region, floor identity in the other). **FLOOR** (both): Round 6 builds a collapse-to-floor identity. **NO_CRASH** (north m > 60): keep the incumbent and flag identity 1; the review first checks for a refuge above 60. **AMBIGUOUS**: no build. The wave-2 candidate (within the 70 credits left) continues (8,1,0) for up to 70 steps from t=1281 if continuation still works; otherwise no follow-up |
| DR2 | mS | < 7.0: the floor is not a bound at q=8. >= 7.0: the l1v0/l2v1 south collapse is falsified, and every H3 or per-control prey channel gets floored at 7.0 |
| DR3 | d3 = min(dmax, dbar): dmax on the s=62 row (t=1273), dbar on the mean over t=1269-1273, each the max over regions of \|prey/K - 1\| | <= 0.03: keep H=62 (confirmed after a ~60-step crash; the 95-115-step regime stays open). 0.03-0.06: flag rtail + restart and re-gate H in {62, 70, 100} in Shadow. > 0.06: flag both and build a crash-length condition (H=100 after blocks longer than 60 steps). No credits needed |
| DR4 | eN, eS = probe MAE vs twin | <= 3.0 / 2.5: restart confirmed after a ~60-step crash. >= 8: flag `wildlife_restart` (Shadow H=100 candidate). Otherwise inconclusive: keep it, with no funded follow-up (a clean repeat needs >= 107 credits) |
| DR5 | n30, peak per region | Consistent: a Round 6 lane may build the threshold-food-bank rest law. Inconsistent: no r-rest overshoot layer |
| DR6 | **information only.** dH = Hq8 - Hq7_ref, both with the same regrowth curve g from the extension rest; Hq8 on crash rows t=1158-1190 with X_N >= 50; Hq7_ref on the sealed q=7 reference E101B t=32-55. Reported with n_rows_q8 (about 8), the X range of those rows and the per-g spread (dH under each of the 10 sealed real regrowth curves) | No threshold and no consequence on either side: no build, no flag, no mechanism claim. The q=8 identity stays unverified; H2 keeps harvest = q only for q <= 7. Reading guide (X-matched): a true 8 reads -0.73 to +0.69 (E101B-like state) or -2.32 to -0.60 (oat-like state), overlapping a true 7 |
| DR7 | rP = predators minus the memo rule, t=1192-1211 | Within 0.10: keep predators corridor-only. rP_S <= -0.10 with prey_S < 20: starvation-coupling candidate. Otherwise flag the rule (low cost: local residuals reach +-0.16 elsewhere) |

## Holdout value (sealed in forecast.json)

These are the only real rows ever obtainable beyond t=1150, and every model's forecast of them is open-loop from t=1.

| Window | st4 (best) | st2 (prev) | l2v0 | l2v1 | l1v0 | r5A rrest |
|---|---|---|---|---|---|---|
| prey t=1151-1160 | 114.6/93.4 | 114.6/93.4 | 114.6/93.4 | 80.2/57.5 | 80.9/55.6 | 114.6/93.4 |
| prey t=1202-1211 | 106.9/86.1 | 106.9/86.1 | 106.9/86.1 | 18.6/0.0 | 19.3/3.2 | 106.9/86.1 |
| rest peak prey/K - 1 | +0.17/+0.17 | +0.17/+0.17 | +0.17/+0.17 | +0.11/+0.33 | +0.02/+0.03 | +0.01/+0.00 |
| prey at s=62 (t=1273) | 121.2/96.8 | 121.2/96.8 | 134.7/104.0 | 134.6/128.4 | 123.6/99.3 | 121.2/96.8 |
| probe MAE vs twin (N/S) | 4.8/4.3 | 40.5/26.6 | 40.5/26.6 | 9.5/29.7 | 9.4/8.8 | 40.5/26.6 |

Folder hashes are computed exactly as Production `make.folder_sha` (via `shadow/common.py`) and were checked against the ledger:
- best_public = st4 `013c5f6e...`, which matches best_known.json;
- st2 `43abac3d...`, l2v0 `658424f0...` and l2v1 `50570902...` match their public ZIPs;
- l1v0 `a1343043...` was never uploaded for wildlife.

The r5A rrest entry is lane A's rejected food-stock law. Its deploy params were applied unchanged on st2, the base it was built
on.

**Holdout triage** (`design.json` holdout_triage):
- Metric: the mean of `1/(1+|e|/sigma)` over all 130 rows on prey_north and prey_south, with sigma 43.357/37.591 (the Production
  pooled SD).
- Comparison: st4 against st2.
- Flag `wildlife_restart` if st2 is better by at least 0.02.

st4 and st2 differ by at most 0.04 units before t=1274, so the probe decides it:
- if the truth is the twin, st4 wins by about +0.018;
- if the truth is st2's slower fall, st2 wins by about 0.022, which flags.

Supplementary checks: the same comparison on the probe window alone (flags at 0.02), and rtail (st2 against l2v0). The rtail
comparison is information only: the two differ on one row of 130, so the difference is at most 1/260 (about 0.004) and can
never reach 0.02.

## Fallback (only if the extension is refused)

The fallback is a fresh reset running the same 130-step block sequence: t=1-61 crash, t=62-123 r (s=62 at t=123), and
t=124-130 p.
- **Reroll target (optional):** the census median, using the `src/schedules.reroll_target` rule.
- **Forecast:** computed at execution time from the reset's initial observation, with the same six models (hashes are in
  `design.json`):
  `bash shadow/run.sh reserve/wave1/wildlife/forecast.py fallback '<initial JSON>' reserve/wave1/wildlife/forecast_fallback.json`
- **Evaluation:** `bash shadow/run.sh reserve/wave1/wildlife/evaluate.py <fallback_run.jsonl> fallback reserve/wave1/wildlife/forecast_fallback.json`.
  This applies DR1, DR2, DR3, DR4 and the triage with windows shifted by -1150. It accepts 130 rows, or 129 in the charged-probe
  variant (a 6-step probe scored against twin k=1..6). DR5-DR7 are dropped: at a reset the reference food is unconsumed, and
  predators start at 8-15 (tau about 28).
- **Elevated predators:** if the mean predator over t=52-61 exceeds 3.0 in EITHER region, a REFUGE, SPLIT or FLOOR outcome becomes
  a wave-2 confirmation candidate rather than a direct build. This is expected in most resets: 4 of 6 real resets exceeded 3.0.
  The fallback's decisive value is therefore DR3/DR4 (restart). A wave-2 continuation would start at t=131.
- **Credits:** the total stays at 130 or less even if the continuation probe was charged.
- **Smoke test:** at the census median, the fallback probe separates st4 from st2 by N 9-14 and S 7-9 units.
- **Known deviation:** memo sec. 7 advises starting a post-reset hold at t >= 35, which the cap cannot afford.

## Deliberately NOT asked

- **(7.5, 0.7, 0.0) hunting-dominated composition** (memo sec. 7, R4 scout). Partial protection mixes in the habitat term. Both
  R5 records chose (8,1,0) to isolate harvest from protection.
- **The ~100-step crash regime** (R4, diag H3, lane B). It does not fit in 130 credits alongside the rest and probe. It stays
  open, and the rules say so.
- **Short crash after a food-depleting high-prey period** (R5 lane A's 95-credit question). It needs a different sequence. Here
  the overshoot is only read against time below 30 (DR5).
- **Rest lengths 63-99.** Only the s=62 decision row is observed. A marginal DR3 result goes to Shadow re-gating, not to more
  steps now.
- **Corridor-open recovery / settlement competition** (memo sec. 7.3). No recorded build path depends on it.
- **An exact q=8 harvest rate, or whether harvest above X=50 is exposure-limited.** DR6 reports a number only. At the
  extension's X, the estimator's X bias and the state gap between the two real q=7 blocks are as large as the 1-unit quota
  step. Resolving 8 from 7 would need a q=7 vs q=8 pair at matched X and state, which is not worth reserve credits.
- **r-hold equilibrium, noise level, predator y0 transient.** These are already pinned: +-0.3, 0.5%, and a public ceiling of about
  0.0025.
- **q=8 without protection.**

## Revision after review

The independent reviewer (`review/REVIEW.md`) returned one blocking issue and eight minor ones. The fix changes rules and text
only:
- actions, credits, `actions_sha256` and `forecast.json` (`forecast_sha256` `cbb793b3...`) are unchanged;
- forecast.py reruns byte-identically;
- evaluate.py, `work/w01_dr_calib.py` (new) and design.json were re-sealed.

| # | Reviewer issue | Fix |
|---|---|---|
| B1 (blocking) | **DR6 could not discriminate.** Absolute Hq with a regrowth curve g taken after a deep crash reads 8.6-10.1 on real q=7 blocks (truth 7.0). A true q=8 harvest would therefore trigger "excess_loss / flag identity 1" by construction. | DR6 is now **differential** (the reviewer's option a): dH = Hq8 - Hq7_ref, with the same extension-rest g applied to the sealed q=7 reference E101B t=32-55 (its prey rows are stored in `work/w01_dr_calib.json`), tested against the +1.0 that harvest = q predicts. The dead band comes from real data, fixed before any extension row exists. w = the largest \|Hq7(E103L oat) - Hq7(E101B)\| over all 10 real exact-r regrowth curves in the 6 runs, with the oat block both whole (null -1.39 to +1.16) and restricted to the oat rows at the extension's crash steps, t=794-801 (X 77-93: matched by step, not by X; null -1.32 to +0.02). That gives w = 1.4, plus a 0.5 transit allowance, so the band is [-0.9, 2.4]. **Corrected in review 2:** the claim here that a true harvest of 8 lands at about -0.9 to +2.2 was wrong. Neither null is matched in X: the "window" rows t=794-801 are matched by crash step, at X 77-93, while the extension's qualifying rows sit at X about 51-74. The band and both of its consequences were withdrawn, and DR6 is now information only (see the next section). |
| m1 | DR1's REFUGE slope bound \|bN\| <= 0.3 sat at the analog's -0.279 (a coin flip), could not exclude a slow slide, and ignored the south. | DR1 now classifies each region on its level m plus a pre-registered exponential-approach asymptote A (fit on t=1172-1211, the w01_refs fit), and REFUGE needs both regions. On the analog: A 27.5/14.0, REFUGE. Monte Carlo power at 0.5% noise: refuge 1.00; slides with e-fold 60-200 -> AMBIGUOUS >= 0.985; P1 floor -> FLOOR 1.00. The l2v1 stand-in (south 0) is no longer REFUGE. A SPLIT class was added. |
| m2 | DR1 AMBIGUOUS and DR4 inconclusive called for follow-ups of 100+ credits; wave 2 has 70. | AMBIGUOUS: continue (8,1,0) for up to 70 steps from t=1281 (t=131 in the fallback) if continuation works, otherwise no follow-up. DR4 inconclusive: keep restart, no funded follow-up, logged as open. |
| m3 | "Confirmed in the long-crash risk regime" overclaimed at 61 steps. | DR3, DR4, HA1 and HA3 now say "after a ~60-step crash". The 95-115-step regime is stated as open. |
| m4 | DR3 was decided by single-row noise. | d3 = min(dmax, dbar): the s=62 row AND the s=58-62 mean must both exceed a band edge. A flat truth at +0.025 now flags 0.02 of the time (was 0.30). With P1's trend (+0.033 at s=62, outside the band) it flags 0.79, which is correct behaviour at the band edge; the consequence is Shadow-only. |
| m5 | The fallback's predator branch named no region and would usually fire; evaluate.py had no fallback mode. | The branch now reads "above 3.0 in EITHER region", and the frequency (4 of 6 resets) is disclosed. evaluate.py gained a fallback mode (shifted windows, 130 or 129 rows, a 6-step probe in the charged variant), smoke-tested on the census-median fallback forecasts. |
| m6 | DR6 crash rows carry in-transit arrivals; only about 8 rows qualify. | Disclosed in the DR6 metric: 0.28-0.30 per step on t=1158-1165 by the memo rule, about 0.5 by the review estimate; the band's 0.5 allowance covered both (the band was withdrawn in review 2; the reading guide uses 0.28-0.5). The evaluable minimum is 3 crash rows and 5 g rows; the stand-in smoke tests give 8. |
| m7 | The probe is 99% saturated by k=5. | Kept at 7. Trimming saves 2 credits (1.5%) but would change the actions and both seals. |
| m8 | HB2 called E103L t=1017-1026 a "p floor". | Relabelled "near-p (6.92, 0.12, 0.73)". |

DR7 is unchanged (the reviewer found it adequate). This README notes that its flag_rule outcome can fire without a real
mechanism, and that it is low cost (no build).

## Revision after review 2

The second reviewer (`review/REVIEW2.md`, scripts in `review/r2/`) returned one blocking issue and five minor ones. The fix
changes rules and text only:
- actions, credits, `actions_sha256`, `forecast.json` and `forecast_sha256` are unchanged;
- forecast.py reruns byte-identically;
- evaluate.py, `work/w01_dr_calib.py` + `.json`, make_design.py and design.json were re-sealed (hashes in the table at the top).

| # | Reviewer issue | Fix |
|---|---|---|
| B1 (blocking) | **DR6's low side fired under the null.** The band [-0.9, 2.4] assumed a true q=8 reads +1 +/- 1.4, but its nulls were not matched in X. The extension's about 8 qualifying rows sit at X about 51-74, the "window" oat rows at X 77-93, and the estimator bias rises steeply with X. The two real q=7 blocks also differ by state at matched X (oat minus E101B -1.27 to -1.63), and the extension is late-run like the oat block. A true 8 would therefore read below -0.9 for most g, and "below_q7_reference" would record a false "already exposure-limited" claim. | Took the reviewer's option (i). **DR6 is information only on both sides.** The band, the `excess_loss` / "flag identity 1" consequence and the "already exposure-limited" consequence are all removed. The evaluator reports Hq8, Hq7_ref, dH, n_rows_q8, n_rows_q7_ref, g_rows, the X range of the qualifying rows and the per-g spread (dH recomputed with each of the 10 sealed real regrowth curves, now stored in `w01_dr_calib.json` dr6.g_library). The outcome is `information_only` or `not_evaluable`, with the consequence "none". The calibration now carries an X-matched reading guide (dr6.reading_guide), computed per g on the E101B rows at X 50-75 and the X 77-106 overlap: q=7 null -1.23 to -0.03, state gap -1.63 to -1.27, a true 8 reading -0.73 to +0.69 (E101B-like state) or -2.32 to -0.60 (oat-like), and a true 7 reading -3.32 to -1.60 (oat-like). These agree with the reviewer's figures (-1.23 to +0.02; -1.27 to -1.63; -0.73 to +0.72; -2.33 to -0.38). The small differences come from the stand-in holding its rest at the last value, and from the reviewer applying a fixed -1.1 to -1.6 gap where the guide uses each g's own gap. The old whole-block and step-matched nulls are kept as descriptive numbers, labelled "not X-matched". HB3's predicted range, the B1 row above and the "not asked" entry were corrected. The design's DR6 text no longer uses the step-matched oat rows. The calibration labels them "matched by crash step, not by X" (X 77-93). |
| m1 | A fast crash then a slow slide (l1v0-shaped north) classifies REFUGE, though 61 steps cannot tell "settles" from "keeps sliding". | A REFUGE region with slope b < -0.15 per step is marked `level_provisional` in the evaluator output. The REFUGE and SPLIT consequences then use A as an upper bound on the settled level, and the E103L t=877-983 out-of-run check decides. The class logic is unchanged, so the DR1 power table stands. |
| m2 | NO_CRASH absorbs a north refuge above 60 and would then flag identity 1. | The NO_CRASH consequence now says the identity-1 review first checks for a refuge above 60 (A defined and b < -0.05). The class logic is unchanged. |
| m3 | evaluate.py asserts ok rows t=1151..1280; a continuation logged as t=1..130 would assert-fail. | Pre-stated data adapter: `evaluate.py <log> extension_reindexed` re-indexes ok rows t=1..130 by +1150. It first applies the design's continuation test to the first row against E103L t=1150: both predators in [1.5, 3.0] and \|prey - prey(t=1150)\| <= 20 in both regions. A reset row fails the test and is refused, so the fallback mode applies. Smoke-tested: the re-indexed l1v0 stand-in gives output identical to the direct run, and a reset log is refused. Rows logged as t=1151..1280, in the same or a new file, need no adapter. |
| m4 | The rtail supplementary flag can never fire (at most 0.004 against 0.02). | It is now information only: the difference is reported, with no flag rule. |
| m5 | DR6 should report n_rows_q8 and the per-g spread next to dH. | Done as part of B1. |

## Reproduce

```
cd <shadow-lab>
bash shadow/run.sh reserve/wave1/wildlife/work/w01_refs.py      # reference numbers (sigma, K, twin, analog, predator rule)
bash shadow/run.sh reserve/wave1/wildlife/forecast.py           # forecast.json, sha cbb793b3... (deterministic)
bash shadow/run.sh reserve/wave1/wildlife/work/w01_dr_calib.py  # DR1/DR3 calibration + DR6 reading guide, sha 74f8e334... (fixed seeds)
bash shadow/run.sh reserve/wave1/wildlife/make_design.py        # design.json, sha 7889c1a0... (hashes checked, byte-identical on rerun)
bash shadow/run.sh reserve/wave1/wildlife/work/scratch/seal_check.py   # independent seal check (keys, both shas, evidence)
bash shadow/run.sh reserve/wave1/wildlife/evaluate.py <log>     # Saturday: verdicts from the observed rows (t=1151..1280)
bash shadow/run.sh reserve/wave1/wildlife/evaluate.py <log> extension_reindexed   # if the continuation is logged as t=1..130
```
