# W1-social_contagion: Wave-1 extension of the E103L long run (sealed, not spent)

| Item | Value |
|---|---|
| Parent run | `yPghUeZYuJgS2Aaipp-tXKj5aTh0tHiS` (exp E103L, 1,150 ok rows, the last reset on this system) |
| Start | t = 1151, continuing from the long run's end state (no reset) |
| Credits | **120** (cap 130; 10 credits deliberately left unused) |
| actions_sha256 | `4df29e12748d18599382b190c283b4bf98ad6b9d748e09fbe2755b6262b67949` |
| forecast.json sha256 | `f05176686113963ecf3170ba0999539d9a317408934e8d7239354ebfa49ef272` (rerun gives the identical hash) |
| forecast.py sha256 | `892d5c3303421847c3b8115f1b46af16d2b4f7ff0af72e08e34e721f18cef8cb` |
| Fallback | fresh reset, 85 credits, actions_sha256 `e40bdbdb0db2be683952fc8cafa04e4b730b7901bf31b12d11ec3e7864059b50` |

## Question

When E103L is continued with 40 recovery steps, then a 35-step campaign at the bridge bound that has never been observed
(seeding 9, incentive 0, bridge_outreach 1.0), then 45 recovery steps, two things are tested:

1. Does seeding at bridge 1.0 still recruit community a? The promoted st3 effort split (local effort =
   seeding x (1 - bridge)) says it does not.
2. Does the tie stock lift b during and after the bridge campaign as much, and for as long, as st3 predicts?

This is the Round 5 scout's reserve question (`structure/r5/r5_records.json`) and the Round 4 diagnostician's design
(`structure/r4/judge_input/social_contagion_B.json`). Both are adapted here to an extension that fits the Wave-1 cap. The
reason it matters: bridge above 0.6 with seeding makes up 21.3% of sustained, 27.0% of order and 36.3% of composition
test-like steps (R5 scout s05), and there is no real data there at all. The highest bridge ever paid for is 0.6. The
measured st3 failures cover at most 6% of steps.

## Starting state and the transient

- E103L ends with an 81-step hold of the last APRBS action (8.161, 1.020, 0.325) over t = 1070-1150. Before that came an
  incentive-only block at 1.6-2.0 (t = 1006-1069).
- At t = 1150 the reading is a 154.2 / b 86.6, and both are still rising (+0.5 and +0.45 per step). The pipeline is
  loaded and the promise cohort holds incentive 1.02.
- Going to r removes incentive and seeding together. Memo D4 records 9 such stops, none with carry-over, followed by
  first-order churn with tau 9.6-13.6 steps.
- The models' open-loop states at t = 1150 are:
  - st3: 178.7 / 104.3 (+24.5 / +17.7, which is 0.49 / 0.61 sigma)
  - l2v1: 169.4 / 89.9
  - l1v0: 153.4 / 87.3
  
  Every extension step is therefore a genuine late-horizon open-loop holdout.

## Schedule (e = t - 1150)

| Block | Steps | Action | Why this length |
|---|---|---|---|
| Prefix: recovery | t = 1151-1190 (e 1-40), 40 | r (0, 0, 0) | This block is the baseline for the a read. Its first step is also the 1-step continuity probe. Churn after incentive withdrawal has tau of about 11.7 (memo D4), so 40 steps is 3.4 tau. In real post-campaign r stretches a reaches its trough at +41 to +51 (E103L idx 591-691, P1 idx 260-350), with slopes of -0.28 to -0.62 per step at +31..40. Starting the bridge block there makes the H0 a-change across the bridge window small. Real values over the same window were +2.8 and +3.8 (`work/e03_out.txt`). Starting at t = 1151 instead would mix the bridge effect with the step-down churn. The R5 scout documents st3's forecast-chaining failure on the "campaign after step-down" pattern. |
| Bridge campaign | t = 1191-1225 (e 41-75), 35 | (9, 0, 1.0) | This uses the same seeding and length as E102A/B and the R5 read window [5, 40). Dead time is 3-5 steps and the mean pipeline delay W is 6.5-10.1 (memo D3), so 35 steps covers 3.5-5 delays. Under the clipped-bridge signature, st3 separates H0 and H1 by 43 units of a (0.86 sigma), and a is still rising at +1.6 per step at the end. |
| Tail: recovery | t = 1226-1270 (e 76-120), 45 | r | a carry-over after a no-incentive stop peaks 12-19 steps later (memo D3), which is the C_a window, stop+1..20. b carry-over after a bridge campaign runs for at least 35 steps (memo D6, E102B), which is the S_b_tail window, stop+21..45. The window also includes the R5 read of b at stop+44 (t = 1269). |

Every block serves a read with a pre-registered consequence. The unused 10 credits would only lengthen the tail toward
a tie e-fold of tauT 58-101, which 55 steps could not resolve either, so they were not spent.

## Sealed forecasts (forecast.json)

All forecasts are open-loop from the E103L header initial with the header actions plus the extension actions. Each
folder's `predict(initial, interventions, context)` is imported by path and the last 120 rows are kept. Folder hashes
use Production `make.folder_sha` (the byte-identical copy in `shadow/common.py`).

| Label | Folder | folder_sha256 | Role |
|---|---|---|---|
| st3_best_public | models/release/best_public/social_contagion | 8313fb8f...0ea1d | (a) deployed st3, public 0.6771, embodies H0 |
| l2v1_prev_public | models/release/l2v1/social_contagion | 707b2657...c443 | (b) previous public-verified version, 0.4509; clips bridge > 0.6 to 0.6 |
| l1v0_alt_collapse | models/release/l1v0/social_contagion | 88bed776...a48c | (c) existing L1 folder that embodies H2 (a collapses at high bridge, memo section 6) |

Signatures are sealed in the same file but are not model forecasts:
- `st3_bridge_clipped_0.6` is the unchanged st3 folder run on the schedule with bridge clipped to 0.6. It is the H1 signature.
- `st3_all_r` is st3 with the bridge block replaced by r.
- `st3_fold_band` is the 8 E103L-including refits of the compartments layer (Round 5 scout `s03_folds.json`), simulated
  unchanged. It gives the H0 identification band.

Path summary (a / b at step e):

| e | 1 | 20 | 40 | 60 | 75 | 85 | 95 | 120 |
|---|---|---|---|---|---|---|---|---|
| st3 | 173/101 | 107/69 | 78/62 | 70/62 | 69/68 | 70/73 | 72/78 | 78/85 |
| st3 on bridge-clipped 0.6 | 173/101 | 107/69 | 78/62 | 90/66 | 115/76 | 127/83 | 125/87 | 115/91 |
| st3 all-r | 173/101 | 107/69 | 78/62 | 70/61 | 69/63 | 70/64 | 71/65 | 75/67 |
| l2v1 | 153/80 | 134/73 | 109/67 | 77/64 | 98/80 | 131/80 | 116/87 | 107/102 |
| l1v0 | 166/94 | 120/76 | 87/63 | 65/44 | 34/31 | 11/34 | 2/29 | 26/34 |

## Hypotheses and predicted signatures

Read metrics are computed on the observed extension rows:
- G_a = mean a over t 1221-1225 minus mean a over t 1186-1190
- S_a_end = OLS slope of a over t 1216-1225
- C_a = max a over t 1226-1245 minus mean a over t 1221-1225
- dB = mean b over t 1266-1270 minus mean b over t 1186-1190
- S_b_tail = OLS slope of b over t 1246-1270
- a_prefix_end = mean a over t 1186-1190

| Id | Hypothesis | G_a | S_a_end | C_a | dB | S_b_tail |
|---|---|---|---|---|---|---|
| H0 | Effort split holds (st3) | st3 -11.1, fold [-12.0, -7.1]; real-anchored [-12.0, 7.8] | st3 -0.01, <= 0.5 | st3 2.6, <= 8 | (see T0) | |
| H1 | Bridge > 0.6 acts like 0.6 (l2v1 clip) | st3 clipped 32.2, fold [29.4, 38.3] | 1.64 [1.40, 1.70] | 14.7 [11.3, 14.7] | 28.7 | 0.16 |
| H1b | Linear dilution, about +24 fresh (R4 diag / R5) | [3.7, 23.5] (history factor 0.66) | about 0.74 | | | |
| H2 | a depleted at high bridge (l1v0 direction) | l1v0 -51.4; expect <= -15 | -2.17 | 1.6 | -30.5 | |
| T0 | st3 tie stock right at bridge 1.0 | | | | st3 22.3 [15.6, 25.2]; real-anchored [22.8, 38.8] | st3 0.27 [0.18, 0.35]; at most 0.52 |
| T1 | Ties under-carry (E102B in-sample: b 98.3 real vs 80.5 st3) | | | | > 40 (l2v1 33.6) | >= 0.8 (E102B post-stop +1.02..+1.26) |
| P0 | Post-exposure recovery as st3 | | | | | |

P0 is read through a_prefix_end. st3 gives 80.1, fold [78.7, 87.5]. Real post-campaign stretches reached 0.49-0.62 of
the stop level by +36..40, which is 76-96 here.

The "real-anchored" ranges add st3's measured in-sample bias on post-campaign r stretches (`work/e04_out.txt`) to the
fold band:

| Observable | Real slope per step, +40..75 | st3 in-sample slope per step |
|---|---|---|
| a | +0.12 / +0.16 | -0.02 / -0.04 |
| b | 0.29 / 0.39 | 0.20 / 0.22 |

The exact wording and file citations are in `design.json` under hypotheses.

## Decision rules (pre-registered; full text in design.json)

| Read | Threshold | Consequence |
|---|---|---|
| Continuity probe: first row t = 1151 | a within 15 of 154.205 and b within 10 of 86.643 (3x the largest E103L one-step change) | Pass: continue. Fail or refused: stop after at most 1 credit and run the fallback. |
| G_a | >= 20 | Build a bridge-regime layer in Round 6, fitted on E102A/B plus the W1 rows, and gate it with the unchanged section 7 gate. |
| G_a, S_a_end, C_a | -15 < G_a <= 10, S_a_end <= 0.5 and C_a <= 8 | Keep the st3 effort split. No bridge layer. The R5 bridge question for a is closed. |
| G_a, S_a_end, C_a | 10 < G_a < 20, or a slope or carry-over signal without the gain | Ambiguous. No build. Run wave-2 W2-dose: continue from t = 1271 with 40 r + 30 x (9, 0, 0.8), 70 credits. |
| G_a | <= -15 | Flag the st3 a-channel at bridge > 0.6 for triage. No build. W2-dose replicates. |
| dB, S_b_tail | dB > 40 or S_b_tail >= 0.8 | Refit tie terms (tb, tauT) in Round 6 with the W1 rows and re-gate. |
| dB, S_b_tail | 12 < dB <= 40 and S_b_tail < 0.8 | Keep st3 ties. |
| dB | <= 12 | Flag the tie stock at bridge > 0.6. If a bridge layer is built, it must also replace b. |
| a_prefix_end | outside [68.7, 97.5] | Add the prefix rows to the Round 6 compartments refit set and re-gate. No new layer. |
| Holdout triage | score(st3) < score(l2v1) - 0.02 | Flag social_contagion_compartments for triage. |

## Holdout value and triage

These 120 steps are the only data that can ever exist beyond t = 1150. The tests are 4,000 steps long and half of the
score falls at t > 2000.

- **Prefix:** tests st3's recovery after long incentive exposure. That is the recovery category's main transient, and
  R5 found st3's largest measured failures near it.
- **Bridge block:** the first data at all for bridge > 0.6.
- **Tail:** the post-bridge r path.

The pre-registered triage metric is the mean per-step score, averaged over adopters_a and adopters_b, of
1/(1+|e|/sigma):
- sigma a = 50.501, sigma b = 28.918 (`recipes.system_data` via `boot.sd_for`).
- The window is t = 1151-1270, also reported per block.
- It compares st3 (the promoted chain, layer social_contagion_compartments) with l2v1 (previous public-verified).
- The flag threshold is 0.02. l1v0 is scored for reference only.

## Fallback (only if the extension is refused or the probe fails)

- **Reset and reroll:** fresh reset, with an optional reroll into the E102A/B initials box a0 [40, 48], b0 [33, 44].
  In the census, 14 of 174 resets land inside it. Stop after 60 rerolls and take the closest reading.
- **Schedule:** step index 0-4 r, 5-39 (9, 0, 1.0), 40-84 r. That is 85 credits, or at most 86 including a failed probe.
- **Comparison:** this is the third arm of E102A and E102B. The pre-registered R5 read is G_a_fb = a[39] - a[4], with the
  same thresholds (<= 10 keep, >= 20 build, in between W2-dose). Reference values:

| Source | G_a_fb |
|---|---|
| Real E102A (bridge 0) | +142.6 |
| Real E102B (bridge 0.6) | +70.8 |
| Real P1 r head | +3.15 |
| st3 nominal at y0 (44, 38) | +4.2, fold [3.0, 8.9] |
| st3 on the clipped schedule | +70.2 |

- **Forecast:** computed at execution time from the reset reading, before the first paid step, with the same three
  folders (hashes above) and the same fold source (sha `2cf24415...49de`):
  `cd <shadow-lab> && bash shadow/run.sh reserve/wave1/social_contagion/forecast.py --fallback <a0> <b0>`.
  This writes `fallback_forecast.json`. The nominal preview is in `work/fallback_nominal_preview.json`.

## Deliberately NOT asked

- **The long r level (age > 200).** It covers 23-30% of sustained and recovery test-like steps, but pinning it needs
  300 or more r steps. st3 gives 95.5 / 71.6 at t >= 1000; the lane-B r-floor holds 77 / 63.
  - The r-floor is not included as model (c) because it cannot bind on this extension. Its floor at ages 15-45 is
    a 35-45 / b 18-28, while st3's minimum on the r steps here is a 69.1 / b 61.6. Its forecast would be identical to
    st3's.
  - Tonight's re-gate also measured its gain as 0.0 (`structure/r6/friday/social_contagion_rfloor/g01_out.txt`).
- **The tie e-fold, and the R5 stop+94 read.** These need a tail of 100 steps or more.
- **A bridge dose between 0.6 and 1.0.** This is conditional wave-2 only.
- **Other untested regimes:**
  - Incentive-only after exposure, or a campaign after an incentive step-down. These are R5's second priority, about
    0-6% of steps, and fixable only by refit.
  - A credibility (mechanism A) discriminator.
  - y0 extremes.
  - Other seeding or incentive levels in the bridge block.

## Files

- `forecast.py`: the deterministic forecast producer; `--fallback A0 B0` gives the execution-time fallback forecast.
- `design.py`: writes `design.json` from forecast.py and forecast.json.
- `work/`: the derivation scripts and outputs:
  - `e01` hashes
  - `e02` block-length exploration
  - `e03` metrics and real post-campaign baselines
  - `e04` st3 in-sample bias on post-campaign r stretches
  - the fallback nominal preview

To reproduce, run from the Shadow root:

```
bash shadow/run.sh reserve/wave1/social_contagion/forecast.py
bash shadow/run.sh reserve/wave1/social_contagion/design.py
```
