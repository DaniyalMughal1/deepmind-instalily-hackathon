# Wave 2 reserve protocol (sealed Sat 2026-09-26, before any Wave-2 credit)

## Authority

On Sat 2026-09-26, after Saturday was declared complete, the user asked for Wave-2 planning and sealing only.

- Keep every incumbent exactly as it is, including hospital_queue st2 and market st6 at 0.6900.
- Spend none of the remaining 958 credits until the user approves the first paid step.
- The unchanged section-7 gate and the +0.005 promotion rule still apply.
- One candidate per system per data wave.
- Do not spend credits just because they remain.
- hospital_queue gets credits only for a genuinely new mechanism, not another variant of the rejected R6[1] remedy.
- epidemic, power_grid and market get credits only for a new high-value unresolved question.

## What is sealed here

`reserve/wave2/<system>/` holds one folder per system. `MANIFEST.json` in this folder records every key file's sha256, together with the main session's ranking and allocation.

- **RUN:** a sealed design, meaning the exact actions and their `actions_sha256`, plus:
  - the incumbent forecast, `forecast.json`;
  - the competing hypotheses, each with a quantitative sealed prediction;
  - mechanical decision rules and an evaluator, `evaluate_w2.py`;
  - a noisy self-test (confusion matrix and INVALID cases);
  - an adversarial review, with a fix and recheck where needed, under `review/`.
- **SKIP:** `SKIP.json` plus a README with the computed reason. Rejected designs are kept under `rejected/` for the record only; they are never run.

How the designs were made (0 credits, Shadow sandbox, no Production writes):
- one designer per system;
- one adversarial reviewer, who re-ran the self-tests, recomputed the hashes and stress-tested with third hypotheses;
- a designer fix pass and a reviewer recheck wherever the review was not a plain approval.

The main session then independently re-validated every RUN design against the Production gateway's rules:
- key set and bounds from `static/kit_meta.json`;
- `actions_sha256` canonicalisation;
- credits equal to len(actions), within the remaining credits;
- for extensions, `start_t` equal to the guarded run's last logged t + 1 on the guarded `parent_run_id`;
- for fresh resets, a well-formed reroll spec.

All seven RUN designs passed.

## Deviations from sealed W1 wave-2 orders (each needs the user's explicit approval)

| System | Sealed W1 order | Wave-2 design instead | Reason (details in README) |
|---|---|---|---|
| traffic | W2_lane075: a p-service hold at lane 0.75, inside st4's guards | Three fresh-reset runs, L, C and P, at balanced signal with demand above C_p | W1 DR3a already confirmed the in-guard premise. The Round-6 diagnosis moved the open question to the cap guard. |
| social_contagion | W2-dose: an extension, 40 r + 30 × (9, 0, 0.8) | A fresh reset, reroll to the E102 box, 5 r + 45 × (9, 0, 1.0) + 30 r | W2-dose cannot separate the hypotheses. **The bridge-0.8 dose question is abandoned.** The candidate fixes thr = 0.6 as a declared extrapolation. |
| hospital_queue | Rule 8: a staffing-2.5 pinned hold of about 80 steps | An extension at staffing 15 with dg 0.10, then 0.25 | From the end-of-W1 state, the rule-8 hold cannot settle within 120 steps and yields no Sunday candidate. |
| ad_auction | PR07: the r-rest reach r-level correction first, then the conversion queue | If DR_BUILD fires, auction_throttle takes the single Round-7 slot; otherwise PR07 stands | It has zero parameters and a non-vacuous gate. |

Fresh-reset designs (traffic, social_contagion) require `gw.py release-long-run`. That permanently supersedes E103L on that system, so the user must approve it explicitly.

## Execution rules (only after the user's approval; the Production RUNBOOK has the commands)

1. **Preflight** (free): a clean tree, `gw.py status` remaining credits as in MANIFEST, no RECONCILE MISMATCH, and an OPEN LONG RUN on every extension system.
2. **Extensions:** send step 1 alone (`--steps 1`). Where the evaluator has `--probe`, run it on the 1-row log: PROCEED continues; anything else STOPs and the user is asked. Then send the rest. An extension REFUSED by the server means STOP and ask. **No fallback runs automatically.** A fallback needs a guard release, which only the user approves.
3. **Fresh resets:** `release-long-run`, then `run-design` for each sealed design file. Never rerun a design_id.
4. **After the data:** commit `data/reserve` in Production, sync one way to Shadow, then run each sealed evaluator on its log(s) and seal `RESULT_W2.json` (tag `wave2-results-<date>`).
   - The verdict maps to the sealed Round-7 consequence mechanically.
   - No threshold, window, hypothesis or mapping may be re-read or re-chosen after the data.
   - INVALID or STOP means no W2-driven build for that system.
5. **Stop rules** (as in W1):
   - RECONCILE FAIL, a WAL gap, an HTTP error other than a logged refusal;
   - a probe other than PROCEED, an evaluator INVALID;
   - a refusal after a successful probe;
   - any spend that differs from MANIFEST.

## Round 7 (Sunday) rules

- The Round-7 lanes follow `structure/r6/sat/PROTOCOL.md` unchanged, with W2 rows treated exactly like W1 rows:
  - they enter only the new layer's deployment fit and late-horizon checks;
  - the section-7 gate sees `data/runs` only;
  - G0/G1 as defined there.
- At most one candidate per system. It is the one the sealed verdict names, and it gets a PREREG before any gate score.
- **Freeze on new data and new mechanisms: Sun 2026-09-27 20:00 Toronto.**
  - A candidate fully gated and verified before the freeze may also be A/B'd in the Mon 09:00–11:30 or Tue 09:00–18:00 promotion-only windows.
  - Sunday keeps one public slot per system for the all-10 RC1 smoke test, so there is at most one Round-7 A/B per system.
- Build priority when lane time binds is MANIFEST `ranking` order. Lanes are dropped from the bottom first.
