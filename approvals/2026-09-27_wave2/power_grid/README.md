# W2-power_grid: renewable share and frequency below interconnector 0.2

**Status:** planning and sealing only. Zero credits spent, nothing sent. The main session seals these files and decides.

**Recommendation:** RUN at 95 credits, **ranked last**. The expected value is small (central about +0.004 if a candidate is built). The question is new and sharp, the data already hints at the answer, and the resulting layer is cheap to build. SKIP costs nothing elsewhere, because power_grid credits cannot be transferred. The main session should drop this experiment first if Sunday lane bandwidth is short.

## Sealed hashes

| File | sha256 |
|---|---|
| `design.json` | `d33f9cf688d80bae69346fe96449a607e1fda3ffb3f2cb9b0e8daa21b5d63174` |
| `actions_sha256` (95 steps) | `fb0fa5585a6eee7e5d7f550026d56f7730a18bf2609bd33d087a5e13ed9aebbd` |
| fallback `actions_sha256` (94 steps) | `13e9c856c22fd4db6a03e31b34a90e99381af36c2a601db2a153c1536cfccb51` |
| `forecast.json` (a rerun is byte-identical) | `247600efef3210d552ec27ba632c4c8c9b1f797d4f2336757beea4619b98fdfc` |
| `evaluate_w2.py` | `04cfa652954ec505e3a820c1983ddb8e0e344f8f2adbe0779647b4dde56796c7` |
| `w2_common.py` (metrics, classify, generators) | `244ee6ba3259a050841eb0c7fb754c808876f3e8b0bf2851adfe44b9498723df` |
| `selftest.json` | `e9ad34bdd18d37c552fba77b01b6579bdedaf63dc3d4ddf6ae00d3b7ea45b566` |

**Scripts.** `make_design.py`, `forecast.py` (with `--fallback-initial` for the fallback), `evaluate_w2.py`, `selftest_w2.py`. The zero-credit scoping scripts are `a01_coverage.py` … `a05_stakes.py`, each with a matching `.json`.

## Why this question and not another

* **Rejected TCL mechanism: not re-asked.**
  * The Round-6 refit moved all parameters by ≤ 2.3%. M1 failed on 5 of 5 holds and M2 scored −0.024.
  * W1 D3c settled the late ringing.
  * W1 D12 was null, and it ruled out further depletion spend at this action.
  * This design keeps price at 1.5 and touches neither mechanism.
* **Control regions never observed** (`a01_coverage.json`, data/runs + W1, 1,850 rows):
  * interconnector < 0.2: **0 rows**;
  * price > 1.5: **0 rows**;
  * satclamp onset region {105 ≤ dispatch < 148, ic > 0.44}: 20 rows.
* **Where st2 is already wrong at the edge.** The two real unsaturated low-interconnector cells (`a04_ic_renewable.json`) are:

  | Cell | Real renewable share | st2 in-sample |
  |---|---|---|
  | ic 0.2, dispatch 0 (E103L t 847-861) | 0.207 | 0.290 (+0.58σ) |
  | ic 0.2875, dispatch 0 (t 941-971; S1's exact action) | 0.277 | 0.314 |
  | ic 0.2875, dispatch 18.8 (t 1139-1150) | 0.210 | 0.273 |

  * Real share ≈ 1.0 × ic in both dispatch-0 cells.
  * st2 is a linear modal state space. From the end-of-W1 state it predicts renewable share 0.30-0.31, nearly flat from ic 0.29 down to 0. That is, it extrapolates below 0.2 with almost no ic dependence.
  * The brief supports a capacity cap: "Interconnector setting opens remote delivery capacity … Renewables can be curtailed at that connection."
* **Exposure on the synthetic banks** (`a02`, all steps / t > 1000):
  * ic < 0.2: 8.6-12.5% of steps;
  * price > 1.5: 9-16% of steps.
* **Stakes of the alternative truths** (`a05`). These are per-step public-scale gains of a correctly specified layer. They assume st2 keeps a 0.3σ residual error elsewhere; that 0.3σ is judgment. Values are bank v1 / robust A / robust B, then the mean.

  | Scenario | v1 | A | B | Mean |
  |---|---|---|---|---|
  | Proportional cap (H1) | +0.0106 | +0.0010 | +0.0012 | **+0.0043** |
  | Cap with offset 0.10 (H2) | +0.0075 | +0.0007 | +0.0008 | +0.0030 |
  | Floor at the ic-0.2 level | +0.0039 | +0.0003 | +0.0004 | +0.0016 |
  | Frequency extra drop 1.0 Hz at ic 0 | +0.0088 | +0.0020 | +0.0051 | +0.0053 |
  | Frequency extra drop 0.5 Hz at ic 0 | | | | +0.0021 |
  | Price > 1.5: load stops falling | | | | +0.0072 |
  | Price > 1.5: load falls steeper | | | | +0.0035 |

  The bank spread is large (v1 puts 13% of steps at low ic with dispatch < 105; A and B put 3-4% there). This spread is the main source of upside uncertainty.

---

## The proposed experiment (PRIMARY, in `design.json`)

### (1) Exact credits

95 = cap. The fallback, only if the continuation is refused at the probe, is 94 steps from a fresh reset, so probe + fallback ≤ 95.

### (2) Exact intervention schedule

**Mode:** EXTENSION of E103L+W1, run `DA8rDoCANIcav3JhTFMGanMrXxyE7HNr`, start_t 1326.

Price 1.5 and charging 0.19207871491304374 stay at the W1 values. Row k is observed at t = 1326 + k.

| Seg | Steps | k | t | price | dispatch | charging | interconnector | Settled rows (k) | Purpose |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 15 | 0-14 | 1326-1340 | 1.5 | 0.0 | 0.19207871491304374 | 0.2875418694032028 | 8-14 | Release; in-run anchor (the exact action of real cell E103L t 941-971, renewable 0.277) |
| S2 | 20 | 15-34 | 1341-1360 | 1.5 | 0.0 | 0.19207871491304374 | 0.1 | 23-34 | Shape (proportional vs offset vs floor) |
| S3 | 35 | 35-69 | 1361-1395 | 1.5 | 0.0 | 0.19207871491304374 | 0.0 | 43-69 | Intercept (largest stakes); drift check |
| S4 | 25 | 70-94 | 1396-1420 | 1.5 | 0.0 | 0.19207871491304374 | 0.2 | 78-94 | Return/hysteresis; in-run ic-0.2 reference; frequency reference |

**Why these lengths.**
* Real renewable responds to an ic step within one row (1.0→0.2: 0.375 → 0.216 at the next row), with a ~0.009 slow tail over ~10 rows. The release transient at S1's action decays with τ ≈ 4-5 rows. So 8 skipped rows leave ≤ 0.007 of transient.
* S3 has 27 settled rows, enough for the 10-vs-10 drift test.
* S4 has 17 settled rows, needed for the hysteresis check and as the frequency reference.
* All actions are inside the kit bounds (asserted in `w2_common.check_bounds`). The full per-step list is in `design.json`.

### (3) Unresolved mechanism

**Renewable share.** How the interconnector ("remote delivery capacity … renewables can be curtailed at that connection") limits renewable share below ic 0.2 in the unsaturated regime. The candidate forms are:
* a proportional capacity cap;
* a cap plus a local component;
* no further curtailment below 0.2.

**Frequency.** Whether frequency at fixed load, c = f + 0.022525·load(t−1), drops below ic 0.2 by more than st2's linear ic response. The brief's "governor output limits" would produce such a drop.

### (4) Competing hypotheses

* **H1 proportional cap:** share = min(avail, k·ic), k ≈ 0.85-1.1.
* **H2 cap with offset:** R(0) is 30-70% of R(0.2).
* **H3 floor:** no curtailment below 0.2; R(0) ≈ R(0.2) ≈ 0.17-0.23.
* **FL:** frequency follows st2's ic response within ±15%.
* **FN:** an extra 0.5-1.5 Hz drop at ic 0.

**st2 itself** is not a physical hypothesis. It predicts renewable 0.30 flat and fails the real ic-0.2 cell. As truth it reads NO_BUILD_REVIEW (A2 fails, R2 = 0.305).

### (5) Sealed predictions

The windows are the settled rows above. Bands are the 2.5 / 50 / 97.5% points over 400 noisy draws (`forecast.json`).

| Truth | R_anchor (S1) | R1 (ic 0.1) | R0 (ic 0) | R2 (ic 0.2) | rho0 = R0/R2 | E_F (Hz) |
|---|---|---|---|---|---|---|
| H1 + FL | 0.258 / 0.276 / 0.297 | 0.087 / 0.099 / 0.110 | 0.001 / 0.014 / 0.029 | 0.171 / 0.196 / 0.219 | 0.006 / 0.073 / 0.154 | −0.033 / 0.005 / 0.042 |
| H2 + FL | 0.259 / 0.276 / 0.296 | 0.120 / 0.146 / 0.178 | 0.059 / 0.101 / 0.141 | 0.172 / 0.195 / 0.219 | 0.314 / 0.515 / 0.690 | −0.033 / 0.005 / 0.043 |
| H3 + FL | 0.259 / 0.276 / 0.297 | 0.171 / 0.202 / 0.229 | 0.171 / 0.201 / 0.229 | 0.180 / 0.210 / 0.228 | 0.827 / 0.997 / 1.005 | −0.034 / 0.003 / 0.044 |
| Any + FN | as above | | | | | −1.47 / −0.98 / −0.52 |
| st2 forecast | 0.300 | 0.294 | 0.305 | 0.305 | 1.00 | 0 (dF_st2 = −0.267) |

**Other sealed values.**
* drift_S3 is within ±0.002 under every static hypothesis.
* D0: load(1326) in [90, 104]. W1 t 1316-1325 ran 95.5-96.8, and dispatch switches do not move load.

**Decision rules** (`w2_common.classify`, mechanical, applied in order):

1. **V0 (INVALID):** any malformed, foreign or incomplete log. Nothing is applied.
2. **D0 (STOP_AFTER_PROBE):** the probe row is not t 1326 on run DA8r, or load is out of band. Send nothing more. If the gateway refused the continuation, run the fallback.
3. **A-flags (NO_BUILD_REVIEW):**
   * A1: R_anchor ∉ [0.22, 0.33];
   * A2: R2 ∉ [0.14, 0.26];
   * A3: non-monotone (R0 > R1 + 0.03, R1 > R2 + 0.03, or R2 > R_anchor + 0.03).
4. **rho0 ≤ 0.75 (H1 if ≤ 0.25, else H2): BUILD_ICCAP.**
   * Add a first-order ic lag if |drift_S3| > 0.03.
   * Add the frequency term if |E_F| ≥ 0.30 Hz.
5. **rho0 > 0.75 and |E_F| ≥ 0.30: BUILD_ICFREQ.**
6. **rho0 > 0.75 and |E_F| < 0.30: NO_CANDIDATE.** st2 stays, and power_grid gets no further spend.

### (6) Candidate built under each outcome

At most ONE candidate comes from this wave.

**BUILD_ICCAP → layer `power_grid_iccap` on st2.**
* **Renewable:** on steps outside the satclamp domain, renewable_share = min(st2, a + k·ic_eff).
* **Gate folds:** (a, k) are least squares on the settled unsaturated rows with ic ≤ 0.44 in data/runs.
  * These rows exist (ic 0.2 and 0.288 cells), so the S1/S2/S3 gate is **not** vacuous for the ic 0.2-0.44 part.
  * The gate is blind below 0.2; the sealed W2 check is the evidence there.
* **Deployment fit:** data/runs + W2 rows, per the G0/G1 fold protocol.
* **ic_eff** is ic itself, or a first-order lag of ic (τ fitted on W2) if the drift flag fired.
* **Optional frequency term:** frequency += g·max(0, 0.2 − ic_eff)/0.2, with g fitted on W2 S3 and checked on S2 (predicted −g/2).
* **Replaces:** renewable_share in the unsaturated regime, and frequency on ic < 0.2 steps only if FN.
* **Load** is unchanged.

**BUILD_ICFREQ → layer `power_grid_icfreq`.** Only the frequency term above. The gate is vacuous; W2 is the evidence.

**NO_CANDIDATE / NO_BUILD_REVIEW.** No Round-7 power_grid candidate. The law is recorded in the notes.

### (7) Expected public upside

The central for BUILD_ICCAP is **+0.004** (H1 +0.0043, H2 +0.0030; `a05` three-bank means, with 0.7/0.3 H1/H2 weights as judgment).
* **Range:** −0.003 to +0.012. The low end is judgment: the cap binds on steps where the real share is state-dependent. The high end is bank v1.
* **Frequency term:** add +0.002 to +0.005 if FN (a05).
* **Exposure arithmetic, bank v1 H1:**
  * 9.2% of steps are changed;
  * the mean score gain on the changed renewable channel is about 0.34/step (0.0106 × 3 / 0.092);
  * divided by 3 observables → +0.0106.
  * Robust A/B change only 2-5% of steps at a smaller mean deviation → +0.001.
* **P(paired public gain ≥ +0.005 | BUILD_ICCAP candidate uploaded) ≈ 0.30.** This is judgment: one of three banks is clearly above the bar, and bank v1 is the core bank.
* **Unconditional:** P(build verdict) ≈ 0.65 (judgment: both real low-ic cells show share ≈ ic) × P(gated by the freeze) 0.75 × 0.30 ≈ **0.15**.
* **Calibration check:**
  * Round-5 layers averaged +0.010, and a second or third layer has a median of +0.022. This is below both: a narrow-regime layer.
  * Market st6 (a sealed settled-level law) beat its verifier central by 3×. On that precedent the bank-average central is likely conservative if the real test schedules resemble bank v1. That last point is judgment.

### (8) Probability the experiment resolves the ambiguity

**Self-test** (`selftest.json`, 200 noisy draws per class; noise taken from real W1 rows and floored at renewable 0.002 (real 0.0003), frequency 0.01 (real 0.016) and load 0.1 (real 0.15)): **1200 of 1200 correct**. The renewable class, frequency class and verdict were each 100% correct for H1/H2/H3 × FL/FN.
* The separation is large by construction. Class gaps in renewable are ≥ 0.03 absolute, against a noise SE < 0.001.
* Bad logs were handled correctly:
  * truncated, gap, malformed JSON, wrong run_id, sent-action mismatch and header-only → INVALID;
  * probe with load 110 → STOP_AFTER_PROBE;
  * the fallback-format log is evaluated correctly.

**Misspecification** (200 draws each; share of correct build decisions):

| Variant | H1 | H2 | H3 |
|---|---|---|---|
| 3× noise | 1.00 | 1.00 | 1.00 |
| 2× release transient | 1.00 | 1.00 | 1.00 |
| Load-scaled share ×U[0.8, 1.2] | 0.90 | 0.93 | 0.91 |
| Slow ic response (τ = 15) | 0.35 | 0.23 | 0.77 |

Under the slow response the evaluator falls safely to NO_BUILD_REVIEW, not to a wrong build.

**Discounted P(resolve) ≈ 0.85.** The weights are judgment:
* 0.6 on well-specified;
* 0.2 on load-scaled (0.91);
* 0.1 on slow (0.45). Slow is unlikely because real ic steps respond within one row.
* 0.1 on an unforeseen shape (0.5). An unforeseen shape resolves only as "not buildable".

### (9) Can the candidate be built, gated and uploaded Sunday?

**Yes, realistically, if W2 lands by about 09:00.**

**Tonight, at zero credits:**
* Write `power_grid_iccap` as layer code with (a, k, τ, g) as parameters, plus its fit function and port-preview plumbing, following the satclamp layer pattern in structure/r3/power_grid/layer.py.
* Seal the PREREG with the fold protocol (G0 for the renewable cap; the W2 check for below 0.2).

**Sunday work (judgment):**

| Step | Time |
|---|---|
| Fit + gate (S1/S2/S3 on data/runs; small low-ic row count) | ~1.5 h |
| Stress/audit, including 4,000-step holds at ic 0 / 0.1 at several dispatch levels to check no runaway | ~1 h |
| Verifier + Production port | ~1.5 h |
| **Total** | **~4-5 h** |

**Risky:**
* The S1 gain on data/runs may be tiny (few affected rows). It only needs to be ≥ −0.01, and S2 ≥ 0.
* The bank-dependent upside.
* A frequency term fitted on one run.

**Simple:** the layer is a static min() of the st2 output, so there is no long-hold oscillation risk of the kind that sank power_grid_tcl. A cap cannot grow.

### (10) Credits remaining afterwards

**0 of 95.** If D0 stops at the probe: 94 are left, and the fallback would use all of them.

---

## Interaction with the end-of-W1 state

At t 1325 the W1 hold is quiet:
* load 96.7 (the last 40 rows have SD 0.72, so the ringing has dispersed);
* frequency on the droop line (51.13);
* renewable on the saturation plateau (0.055);
* no depletion (D12 null).

**Transients this design creates or inherits:**
* **Step 1 releases dispatch 150 → 0.**
  * Renewable jumps to the unsaturated level with an overshoot that decays over ~8 rows. The real release at this exact action went 0.319 → 0.277.
  * Frequency at fixed load has its own governor transient. For that reason the frequency metric uses S4 (ic 0.2) as its reference, not S1.
  * Both transients are replayed from the real rows (E103L t 941-955) in the self-test generators.
* **Price stays 1.5.** The load continues the price-1.5 hold (h 385-479), and dispatch switches do not move load (E102A/B), so frequency at fixed load is not confounded.
* **Charging 0.19 is unchanged**, so any refill draw is identical to [940, 971).
* **Carry-over into Round 7:**
  * the W2 rows are a late-horizon continuation, used only in the deployment fit and the late-horizon checks;
  * the load rows (h 385-479 of the price hold) come free as information, with no TCL decision attached.
* **Release clause:** the design never releases the guard. The fallback uses a fresh reset only if the continuation is refused.

## Reconciliation with the sealed W1 wave-2 orders

`RESULT_W1.json` + `precedence.json` fired D12 null and D3c.
* **D12:** "wave-2 spends nothing further on depletion at this action." This design does not probe depletion: dispatch goes to 0 and charging is unchanged.
* **D1's conditional wave-2 order** ("release to r, charging 1, to measure refill") did not fire.
* **D3c:** "Round 6 refits TCL and re-gates." That was done (no_candidate).
* **D3d's "continue the price-1.5 hold":** D3d did not fire.

So no sealed W1 wave-2 order binds power_grid, and none is contradicted. The price-1.5 hold continues incidentally.

## Alternative considered (not sealed): price 2.0 level probe

**Design:** extension, 95 steps of the W1 action with price 2.0 (dispatch 150).

**Question:** the load level above price 1.5.
* st2 extrapolates linearly: settled −15.6 load units at 2.0 (`a03`: 96.5 → 80.9), with a transient dip to about 67.
* Real settled levels: 0.75 → 111.9, 1.5 → 96-103, 0 → 114 (60-step hold). The price response is concave and confounded by the other controls.

**Stakes** (a05 three-bank mean):
* +0.0072 if load stops falling above 1.5;
* +0.0035 if it falls 20/unit steeper.

**Why it is not primary:**
* **Resolution is harder.** The 0.5 price step re-synchronises the TCL population, and real ringing has e-fold 235-309 steps and period 66-99. So 95 rows give about one period, and the level estimate carries ±2-3 units of ringing bias. P(resolve) ≈ 0.6 (judgment).
* **The gate is vacuous.** There are no price > 1.5 rows in data/runs.
* **The same failure mode as power_grid_tcl:** behaviour in holds over 300 steps at the new price would remain unobserved.
* **The prior on a large deviation is weak.**

Expected value × P(resolve) × P(exploit) is comparable (about 0.005 × 0.6 × 0.6), but its downside risk is the known public-loss mechanism. That rules it out as primary.

## The honest SKIP case

If Sunday bandwidth is the binding constraint, SKIP power_grid. The central +0.004 falls short of the +0.005 promotion bar, and the unconditional P(≥ +0.005) ≈ 0.15. Nothing else loses credits by skipping, and st2 stays at 0.7553.
