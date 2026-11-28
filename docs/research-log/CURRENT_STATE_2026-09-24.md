# State checkpoint, Thu 2026-09-24 (Toronto), end of day

Authoritative sources: `models/best_known.json` (best-known registry), `subs/ledger.jsonl` (every upload and score), `PLAN.md` (the approved plan; only the §7 promotion rule changed today). **Best-known means best public model under the +0.005 replacement rule, not the latest upload.**

## Systems

| System | Best-known public (model, score) | Latest public, if different | Credits left | Tomorrow |
|---|---|---|---|---|
| epidemic | L2 v1 corridor, **0.4000** | | 200 | L1 A/B, needs **≥ 0.4050** |
| market | L2 v0, **0.5218** | 0.5150 (v1) | 268 | none |
| traffic | L2 v0, **0.6149** | | 270 | none |
| power_grid | L2 v0, **0.5612** | 0.5393 (v1) | 270 | L1 A/B, needs **≥ 0.5662** |
| supply_chain | L2 v0, **0.7224** | 0.6801 (v1) | 270 | none |
| wildlife | L2 v0, **0.5834** | 0.5815 (v1) | 200 | none |
| reservoir | L2 v0, **0.7223** | 0.7117 (v1) | 200 | none |
| ad_auction | L2 v0, **0.6865** | 0.6539 (v1) | 270 | L1 A/B, needs **≥ 0.6915** |
| social_contagion | L2 v1 per-control, **0.4509** | | 200 | none |
| hospital_queue | L2 v1 per-control, **0.6418** | | 270 | none |

- **Best-known folders:** `models/release/best_public/<system>/`. They are byte-identical to the scored ZIPs and hash-locked to `best_folder_sha`.
- **Locked:** the files are read-only, `ledger.guard_release_dir` refuses to delete them, and `build/make.py --phase final` accepts only best-known hashes.
- **Credits:** 2,290 remaining in total, confirmed by a free budget read. Every system reconciles with the logs, and no long run is open.

## Research completed today (0 credits since the long runs)

- **Contrasts and long runs:** executed for all 10 systems, with predict-before-observe comparisons (`static/compare_P2P3.json`).
- **L2 v1 public result:** recorded (receipts #504–#512). The only real wins were epidemic, hospital_queue and social_contagion.
- **Calibration:** the in-run folds that promoted v1 predicted 2 of 8 public directions, and no local fold beat the constant guess (`src/recalibrate.py`, `static/recalibration_v1.json`). An adversarial review corrected my first recalibration.
- **Corrected rule (PLAN §7, `src/gate.py`):** local checks only screen; the paired public test decides.
- **L1 (modal, contraction-basis output-error model):**
  - Built for all 10 systems: `src/l1.py`, `runtime/l1_predict.py`, `models/release/l1v0/`.
  - The exact adjoint gradient is checked against finite differences.
  - Stable for any schedule.
  - The screen passes epidemic, power_grid and ad_auction only.

## Tomorrow, Fri 2026-09-25: the only live action

**ZIP:** `subs/zips/PUBLIC_0924_1202_8d626785.zip`
- zip sha256: `8d6267858f3c425be39bf51459887eae6402ed38ee3d6ed89171f05960048d26`
- 3 systems:

| Folder | Folder hash |
|---|---|
| epidemic | `4928589e8675dbbc9ce37f146bedff58db86a8957087d13a6ee87ea56da397f1` |
| power_grid | `782ada1fd46f6e0d5c66e08a78a5dc3ff8bdb7546756347ed018c1d483b27f05` |
| ad_auction | `03d0b5612dc75614c258614f09684aafe16a5e71d3a335933e8b7010329fd2ed` |

**Checks passed:**
- `build/verify_zip.py`: layout, ledger hashes, byte-identity to the source folders, no credentials, no forbidden code.
- `build/harness.py --expect-primary` (pinned Python 3.12 / numpy 2.3.5 / scipy 1.16.3): all 59 cases per system came from the primary L1 tier, about 97 MB peak and 0.5 s per 40 episodes. A broken-model negative control is correctly flagged as a fallback.
- Pinned 4,000-step stress on the extracted folders: no invalid rows, no fallback, no late drift.

**Steps:**
1. Check it is 2026-09-25 in Toronto. `.venv/bin/python src/ledger.py status` should show no slots used today.
2. Upload the ZIP to **public** (you do this).
3. `.venv/bin/python src/ledger.py uploaded PUBLIC_0924_1202_8d626785.zip` (right after uploading).
4. For each system: `.venv/bin/python src/ledger.py scored PUBLIC_0924_1202_8d626785.zip --system <s> --score <x> --ok --receipt <n>`
   - Mark `--ok` only if the score is clearly unlike persistence (0.2720 / 0.4867 / 0.4711).
5. `.venv/bin/python src/best_known.py`, then the same with `--verify`.
   - This applies the fixed rule: L1 replaces the best-known model only at ≥ best + 0.005, i.e. **0.4050 / 0.5662 / 0.6915**. Otherwise the best-known folder stays.

## Remaining research reserve (not to be spent tonight)

- 200 credits: epidemic, wildlife, reservoir, social_contagion.
- 268 credits: market.
- 270 credits: traffic, power_grid, supply_chain, ad_auction, hospital_queue.
- Per the plan these are spent Sunday on the weakest cell, then RC1 is frozen.

## Model ladder

| Rung | Status |
|---|---|
| T3 persistence | done (floor) |
| L2 v0 (pilot-only corridor) | done; best-known on 7 systems |
| L2 v1 (per-control / corridor refit on all data) | done; best-known on 3 systems (epidemic, social, hospital) |
| L1 (modal output-error model, 3 modes, τ ≤ 300) | built for 10 systems; 3 passed the screen and await tomorrow's public A/B; 7 blocked |
| Structure add-ons (≤ 3 systems) | not started (plan: after L1) |
| Stretch (L3, skeletons, routing) | not started; only after all 10 are public-verified on the core |

## Do not

- Spend simulator credits tonight, or touch the reserves before the plan's Sunday slot.
- Upload anything today; the L1 ZIP is for tomorrow's public slots only.
- Add systems to the L1 test, or promote any blocked L1 system (market, traffic, supply_chain, wildlife, reservoir, social_contagion, hospital_queue).
- Change the 0.005 public replacement threshold, or tune L1 against public results.
- Treat the latest public score as best-known, or build a final ZIP from anything other than `models/release/best_public/`.
- Re-run `src/l2.py` / `src/l2v1.py` / `src/l1.py` expecting to overwrite zipped release folders; they refuse by design.
- Redesign the plan, start new mechanism experiments or new model families, or use Gemma for strategy.
