# W2-social_contagion: fresh-reset replicate of the W1 high-bridge campaign (sealed design, not spent)

| Item | Value |
|---|---|
| Recommendation | **RUN, 80 credits** (all remaining; social_contagion credits cannot be moved to another system) |
| Review status | Reviewer verdict "fix": all blocking fixes applied here as README/PREREG text. Sealed design, forecast, evaluator and selftest bytes are unchanged (hashes below re-verified). See "Review response". |
| Mode | FRESH RESET: `gw.py release-long-run`, then `gw.py run-design design.json` |
| Supersedes | E103L long run `yPghUeZYuJgS2Aaipp-tXKj5aTh0tHiS` (last t = 1270). It could not be extended after this wave anyway. |
| actions_sha256 | `4ec91f71912c8011d85f0b7d7ce3d3030e50b2071966af38dcb243a7caaa9a3c` |
| design.json sha256 | `b6156decb23fce102f1a6c36ad850c0af1eb39643bd5224e90e33fb83cadb664` |
| forecast.json sha256 | `99d9ebeb1e56401046e6bdbeb601fe9120136a7e17504a50556d7577c1a12aa5` (a rerun gives the identical bytes) |
| evaluate_w2.py sha256 | `8f5828c08a790bc02fa8a1f8611e2fb94ac4ce29f2a5bd7fe6a9d54b7a514bb5` |
| selftest_out.json sha256 | `fd9cd645d144faf25ca141f7bdb21d7d39e9f3df05926a44dd2e97f35de158cc` |
| Credits after | **0** |

Reproduce from the Shadow root, in this order:
`forecast.py` → `selftest.py` → `make_design.py`, each run as `bash shadow/run.sh reserve/wave2/social_contagion/<script>`.
Supporting scripts are in `work/x01..x12`. The evaluator is run as
`python evaluate_w2.py --log <W2 log> --out RESULT_W2.json`. It uses numpy only and has no other dependencies.

## What W1 left open, and why the other variants of the tie refit were dropped

W1 ran t = 1151..1270: 40 r, then 35 steps of (9, 0, 1.0), then 45 r. Its results:
- **During the bridge block, a moved only slightly.** The sealed W1 read was G_a -1.4, inside the H0 band. A
  recompute relative to st3 (reviewer `review/r3_w1_inblock.py`, block steps 31-35 minus 16-20) gives an observed
  in-block excess of +4.65 (observed +3.35, st3 -1.30). That sits closer to ACC (+6 to +8 excess) than to REL (0 excess).
  So W1 leans mildly toward ACC, and it is not fully uninformative on ACC vs REL.
- **After the stop, a and b rose together.** Over t 1226-1270, a rose +38.8 (st3 predicted +8.6) and b rose +39.2
  (st3 predicted +16.7). Both were still climbing at t = 1270, at +0.70 and +0.63 per step.
- **The Round-6 b-tie refit failed.** S2 was -0.0022, and the W1 tail out of sample was -0.0085. The reason: a rose in
  parallel with b, and a tie stock that only drives b cannot explain that.

I checked this at zero credits:
- **History does not produce this rise.** I looked at all 7 real post-campaign r stretches (`work/x02`). At ages
  50-100 after the stop, a regrows by +0.10 to +0.28 per step. In W1, a rose at +0.80 to +1.01 per step at ages
  81-110.
- **The history-type fits that stay consistent with data/runs cannot reproduce the hump either.** I tried longer
  refractory, expectation and conversion terms (`work/x04`, REk|runs+W1): W1 tail score 0.73 vs st3 0.70. Fitting the
  same terms to W1 alone does reproduce the hump, but E103L's score then drops from 0.89 to 0.58.
- **A high-bridge tie stock does reproduce it.** This is a stock T2 built only by bridge effort above 0.6, acting on
  both communities (`work/x08`, `x09`). It is inert on every data/runs row, because the highest bridge in data/runs is
  0.6. Fitted on W1 alone, it scores 0.90-0.95 on the W1 tail.
- **W1 cannot tell apart the two forms of that stock, nor its persistence tau2.** In the ACCUMULATE form, T2 recruits
  during the hold. In the RELEASE form, it recruits only after the hold ends. For tau2, 30, 60, 150 and 1000 all fit W1.
- **These are exactly the quantities that set the public stake** (`work/x10`). If ACC is true, the gain on test-like
  schedules is +0.0042 (tau 30), +0.0068 (tau 60), +0.0144 (tau 150) or +0.058 (tau 1000). If REL is true, it is
  +0.0004. The ACC form changes forecasts during the long high-bridge holds that make up 21-36% of order, composition
  and sustained steps. This is also the regime behind the TCL loss.

## Primary experiment: answers 1-10

**(1) Credits.** 80. That equals len(actions), with cap 80. The 60 rerolls are free.

**(2) Intervention schedule.** Fresh reset with a reroll target in the E102A/B box: adopters_a [44.0, 4.0] and
adopters_b [38.5, 5.5], tol 1.0, max_tries 60. In the census, 8.0% of 174 resets land in the box, so a hit within 60
tries has P ≈ 0.99.

| Rows (t) | Steps | seeding | incentive | bridge_outreach |
|---|---|---|---|---|
| 1-5 | 5 | 0 | 0 | 0 |
| 6-50 | 45 | 9 | 0 | 1.0 |
| 51-80 | 30 | 0 | 0 | 0 |

- The first 40 rows are the E102A/B protocol (and the W1 fallback) at bridge 1.0.
- The campaign runs 10 steps longer than W1's 35. That is what lets M1 read accumulation: the separation between ACC
  and REL grows from about 8 at 35 steps to about 17 at 45 (`work/x09`).
- The full action list is in design.json. All values are inside the bounds [0,10], [0,2] and [0,1] (asserted).

**(3) Unresolved mechanism.** Two questions:
- Was the W1 post-bridge rise of both communities caused by the bridge-1.0 campaign?
- If it was, does the high-bridge effect accumulate during a hold, or is it released only after the hold ends?

**(4) Competing hypotheses.**
- **H_N:** the effect depends on history. From a fresh state st3 is right.
- **H_W:** a weak, linear a-tie effect, constrained by data/runs.
- **H_ACC:** an accumulating high-bridge stock acting on a and b.
- **H_REL:** a released high-bridge stock.

**(5) Sealed predictions.** Every read is observed minus st3, where st3 is forecast from the same reset reading.
- M3 = a(76..80) - a(1..5)
- M1 = a(46..50) - a(21..25)
- OOS = score of the W1-only ACC_tau60 predictor minus score of st3, over all 80 rows

| Hypothesis | M3 | M1 | OOS | Selftest M3 p05/med/p95 |
|---|---|---|---|---|
| H_N | refits [-4.8, 18.3]; real fresh-start drift -2.2..+6.4 | [-0.6, 5.9] | -0.21..-0.07 | -8.4 / -1.2 / 15.5 |
| H_W | [4.4, 27.0] | [1.5, 9.4] | -0.18..0.06 | 2.1 / 17.0 / 29.2 |
| H_ACC | [48.7, 53.4] | [16.9, 22.2] | 0.09..0.22 | 42.4 / 51.3 / 59.6 |
| H_REL | [38.8, 40.6] | 0 + drift | -0.13..0.02 | 31.4 / 39.8 / 48.4 |

Decision rules, applied mechanically after R0 (validity; failure gives INVALID):
- R1: M3 <= 20 gives **NULL**.
- R2: 20 < M3 < 28 gives **WEAK**.
- R3: M3 >= 28, M1 >= 10 and OOS >= 0.02 gives **HB_ACC**, which means BUILD.
- R4: M3 >= 28, M1 >= 10 and OOS < 0.02 gives **HB_ACC_UNCONFIRMED**.
- R5: M3 >= 28 and M1 < 10 gives **HB_REL**.

The rules are mutually exclusive and cover every outcome.

**(6) The candidate under each outcome.**

- **HB_ACC:** the single Round-7 candidate `st4-hb`.
  - Form: st3 plus the high-bridge tie stock (acc), with Ja += fa·ta2·T2, Jb += fb·tb2·T2, and
    T2 += s·max(0, br-0.6)/0.4 - T2/tau2.
  - Scope: it replaces adopters_a and adopters_b on steps after any bridge > 0.6. It is bit-identical to st3 whenever
    bridge <= 0.6.
  - Fit: ta2, tb2 and tau2 are fitted on the W1 rows (E103L+W1 open loop from reset) plus the W2 rows. The other 19
    terms and the l2v1 root stay frozen.
  - Gate: G0. S1 = S2 = 0 is a declared vacuous pass. The evidence is this sealed out-of-run W2 read, the same pattern
    as the market st6 settled-level prediction.
  - Recommended PREREG items:
    - tau2 = the smallest value on {30, 45, 60, 90, 120, 150} whose W1+W2 cost is within 2% of the grid minimum.
    - Hold audit: in 500-step holds at (9,0,1), (5,0,0.8) and (9,0,0.7), the candidate's a stays <= 1.1 x 199 and its
      b <= 1.1 x 128, and |candidate - st3| does not grow over steps 300-500. ACC_tau60 reaches a 171 in a (9,0,1) hold.
      This bound rejects tau2 = 1000 (a 224.6 in a (9,0,1) hold). That is intended and pre-registered.
    - **Threshold rule (pre-registered, fixed):** thr = 0.6, not fitted. The ramp is s·max(0, br-0.6)/0.4. No W1 or W2
      row can identify thr: at bridge 1.0 the drive equals s for every thr, so ta2/tb2/tau2 fit identically, and a
      thr-0.8 truth gives the same W2 read at bridge 1.0 as thr 0.6 (M3/M1 51.2/19.6, `review/r6_dose_design.py`).
      Behaviour at bridge in (0.6, 0.95) carries 83.6% of the test-like T2 drive (`review/r4_bridge_dist.py`). It is
      therefore an **untested extrapolation, and the public A/B alone arbitrates it.** thr is never re-chosen after
      the A/B (that would be public retuning). Why 0.6 and not a safer 0.8: a failed A/B costs no score (st3 is kept),
      so what matters is P(clearing +0.005). Only thr 0.6 or 0.7 can clear +0.005 at tau 60 (see (7)). thr 0.8 is the
      minimax choice (worst case +0.0007), but its best case is +0.0049, so it cannot promote at tau 60.
    - **Cross-state agreement check (pre-registered):** fit ta2 (tau2 fixed at the rule's value) on W1 rows only and on
      W2 rows only. If the two differ by more than a factor of 2, the lane stops with no build. This guards the
      strength-0.5 case, where W1 and W2 states disagree (22% of such draws read HB_ACC).
    - **Verifier briefing (in advance):** the gate is vacuous on data/runs (S1 = S2 = 0). The evidence is one sealed
      out-of-run replicate (this W2 read) plus the W1 fit, and mid-bridge behaviour is untested.
- **NULL, WEAK, HB_ACC_UNCONFIRMED and HB_REL:** no candidate, and st3 is kept. Under NULL, a triage note records that
  the W1 hump is history-specific.

**(7) Expected public upside.**
- Exposure: bridge > 0.6 with seeding is 21.3%, 27.0%, 0% and 36.3% of sustained, order, recovery and composition
  test-like steps (mean 21%).
- ACC_tau60 moves the forecast by a mean of 0.027σ, 0.107σ and 0.133σ in sustained, order and composition. Scored on
  the Laplace-calibrated baseline (score 0.68), that is a paired gain of +0.0068 if it is the truth.
- **Threshold sensitivity** (`work/x13_threshold_matrix.py`, reproduces `review/r5_threshold_risk.py`). Truth is ACC_tau60
  with the same strength at bridge 1.0 but ramp threshold t. Mean paired gain vs st3 on the same test-like schedules:

| Candidate thr \ truth thr | 0.6 | 0.7 | 0.8 | 0.9 | 0.95 |
|---|---|---|---|---|---|
| **0.6 (pre-registered)** | **+0.0068** | **+0.0049** | **+0.0016** | **-0.0024** | -0.0050 |
| 0.7 | +0.0063 | +0.0053 | +0.0027 | -0.0010 | -0.0035 |
| 0.8 | +0.0049 | +0.0045 | +0.0035 | +0.0007 | -0.0017 |
| 0.9 | +0.0026 | +0.0026 | +0.0024 | +0.0017 | -0.0000 |

  Averaged uniformly over truth thr 0.6-0.9, the pre-registered 0.6 candidate gains +0.0027.
- If built: central **+0.003** (judgment, anchored on the +0.0027 threshold-averaged tau-60 gain; form error pulls it
  down, larger tau2 pulls it up), range [-0.010, +0.030], **P(paired gain >= +0.005 | built) ≈ 0.30** (judgment).
- Before running, P(HB_ACC verdict) ≈ 0.23. That is priors H_N 0.35 / H_W 0.15 / H_ACC 0.30 / H_REL 0.20 (judgment)
  times the selftest rates. The W1 in-block excess (+4.65) leans mildly toward ACC; I did not raise the prior for it.
- Unconditional expected value ≈ 0.23 × 0.70 (exploit) × 0.003 ≈ **+0.0005** (about +0.0007 before the exploit factor), and P(clearing +0.005)
  ≈ 0.23 × 0.70 × 0.30 ≈ **0.05**.

**(8) P(resolve).**
- Selftest, 250 noisy draws per hypothesis. The noise model uses real st3 residual curves from six fresh-start
  segments (random sign, scale 0.5-1.5), the refit spread for H_N, observation noise of 0.30/0.18, and 10% of reset
  readings outside the box.

| True hypothesis | Correct verdict | Rate |
|---|---|---|
| H_N | NULL | 0.988 |
| H_W | NULL or WEAK | 0.932 |
| H_ACC | HB_ACC | 0.880 (12% read as REL) |
| H_REL | HB_REL | 0.892 |

- The mean is **0.92**. A false BUILD happens 0% of the time under H_N, 2.4% under H_W and 3.6% under H_REL.
- **Discounted: 0.70.** In a fresh state the effect may be weaker than the W1 fit:
  - At strength 0.75, H_ACC is detected 77% of the time. At strength 0.5, only 23% (mostly WEAK).
  - A strength mixture of 0.5/0.3/0.2 at 1.0/0.75/0.5 gives about 0.8.
  - A further factor of 0.9 covers mechanisms outside the model families.
- **Cross-confusion.** The ACC/REL split rests on M1 >= 10, and the M1 null spread is wide (H_N p05/p95 -16.6/+19.0).
  So about 11% of H_REL draws show M1 >= 10, and 12% of H_ACC draws read as REL. The selftest observation noise
  (0.30/0.18) is slightly below the W1 second-difference estimate (0.34/0.22); for 5-step-mean reads against
  thresholds of 20/28 this is immaterial, since misspecification drift dominates.
- **For the public stake, 0.60.** The design resolves the null-vs-ACC-vs-REL question at about 0.70, but it leaves
  the dose threshold unresolved by construction (see (6)). I adopt the reviewer's 0.60 as the headline.

**(9) Sunday feasibility.**
- The run takes minutes, and the evaluator takes seconds.
- An HB_ACC lane needs about 4-5 h:
  - PREREG: 0.5 h
  - layer port of `sim2.simulate3`: 1 h
  - fit: 10 min
  - vacuous gate: 15 min
  - stress and hold audit: 45 min
  - parity: 20 min
  - verifier: 45 min
  - Production port: 30 min
- If data lands by about 09:00, the candidate is ready by about 14:00-15:00, in time for the 16:00-19:00 A/B.
  P(exploit | HB_ACC) ≈ 0.70 (0.75 before the added cross-state agreement check, which can stop the lane).
- Tonight at zero credits we can draft the layer (the acc simulate is already here), the PREREG template with the tau2
  and audit rules, and the audit harness (adapting R6 `s06`).
- Risks: the verifier's view of a vacuous gate that rests on one replicate, and the tau2 choice.

**(10) Credits remaining.** 0.

## Interaction with the end-of-W1 state, and reconciliation with the sealed W1 order

- **End-of-W1 state.** At t = 1270, W1 ended at a 116.4 / b 109.5 and still rising. No data-consistent H_N model reaches
  that state (st3 sits at 77.7), so every extension read would be judged against model-dependent baselines. The fresh
  reset carries nothing over: promises, queues, refractory, ties and T2 all start at 0. The 5-step r head is the
  baseline for M3.
- **Reroll fallback.** If `run-design` is refused outright after `release-long-run` (P about 0.01), 0 credits are spent;
  re-issue the same sealed design.json once, unchanged. If the gateway runs from the closest reading after 60 tries
  (the E101B precedent: 73 tries, distance 1.516), the reads stay valid, because every metric is relative to st3 from the
  actual reading; the evaluator only warns.
- **The sealed W1 order.** Rule 3 (precedence R18) named W2-dose: an extension of 40 r + 30 × (9, 0, 0.8), 70 credits.
  Three problems:
  - Its purpose, the in-block a gain, was already answered at bridge 1.0 (G_a -1.4, inside the H0 band). Rule 3 fired
    only on its delayed carry-over clause (C_a 16.7 > 8).
  - It has no post-stop tail.
  - Its read does not separate the hypotheses (`work/x12`, G_dose): st3 +24.6, H_W +19.8..+23.8, H_ACC +16.5..+19.8,
    H_REL +6.6..+9.9.

  **This design does not preserve the order's purpose.** W2-dose existed to probe bridge 0.8. This design runs at
  bridge 1.0 only, so **the bridge-0.8 dose question is abandoned, not preserved.** What it keeps is the W1 fallback
  protocol (fresh E102-box reset, 5 r head, seeding 9, incentive 0) and the broader aim of resolving the high-bridge
  a-channel. Why abandon dose: a literal bridge-0.8 fresh replicate cannot separate ramp-ACC from null (ACC M3 about
  19.5, inside the H_N band; `review/r6_dose_design.py`), and the literal extension does not separate the hypotheses
  (`work/x12`). The dose uncertainty is instead carried into the candidate as a declared extrapolation with a fixed
  threshold (see (6)) and a revised upside (see (7)). **It is a disclosed deviation from a sealed order. The main
  session must approve it on that basis, or run the literal W2-dose instead.**

## Alternatives (not sealed)

- **(A) Literal W2-dose** (extension, 70 credits): it resolves the question poorly; see the numbers above.
- **(B) W2-dose plus a 10-step r tail** (80 credits): the same problem.
- **(C) Extension r80** (80 credits): reads persistence only. For a at t1350, ACC tau30 gives 109, tau1000 gives 141 and
  REL gives 115-129. It has no H_N baseline.
- **(D) Fresh 5 + 35 + 40** (80 credits): exactly the E102 schedule. It separates H_B from H_N as well as the primary
  does, but ACC from REL less well (M1 about 8 vs 0).

- **(E) Fresh bridge-0.9 replicate** (reviewer suggestion, not sealed): ramp-ACC M3 33.2 vs thr-0.8 truth 23.0 vs REL
  26.3 (`review/r6_dose_design.py`), so it would carry some dose information while still clearing 28 under ramp-ACC.
  It would need a zero-credit re-seal (forecast, selftest, evaluator). Not adopted: it narrows the ACC/REL margin
  (M3 33 vs 26 instead of 51 vs 40) to buy partial threshold information, and the A/B arbitrates thr anyway.

## Review response

Reviewer verdict: fix. One blocking issue (dose shape), applied in full as README/PREREG text:
- (a) Threshold rule: thr = 0.6 fixed and pre-registered, mid-bridge behaviour declared an untested extrapolation that
  the public A/B alone arbitrates (section (6)).
- (b) Threshold-sensitivity table added to (7), recomputed independently in `work/x13_threshold_matrix.py`
  (`work/x13_out.json`); it reproduces the reviewer's +0.0068/+0.0049/+0.0016/-0.0024.
- (c) Conditional central revised to +0.003, P(clear | built) to 0.30, unconditional EV to about +0.0005 (+0.0007 before the exploit factor) and
  P(clear) to about 0.05. P(resolve) headline 0.60, P(exploit | HB_ACC) 0.70.
- (d) Reconciliation rewritten: the bridge-0.8 dose question is abandoned, and approval must be on that basis.

Minor issues, all applied: the W1 in-block characterisation corrected (+4.65 excess, leans ACC); M1 cross-confusion
restated; noise-estimate note; reroll fallback line; W1-only vs W2-only ta2 agreement check (factor 2) added to PREREG;
verifier briefed in advance on the vacuous gate and single replicate; the tau2 = 1000 hold-audit rejection noted.

Sealed bytes: design.json, forecast.json, evaluate_w2.py and selftest_out.json are unchanged; hashes re-verified with
`shasum -a 256` after the review. design.json already describes the candidate as inert at bridge <= 0.6, which matches
the fixed-threshold rule.

## Disclosures

- `work/x03` and `x04` printed per-run in-sample fit scores of the fitted variants on data/runs. These were fitting
  diagnostics only: no gate folds and no gate.judge. A Round-7 lane must treat them as already seen.
- No public score, ledger or leaderboard file was opened.
