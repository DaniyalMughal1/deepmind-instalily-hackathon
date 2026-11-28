# Data and materials availability

This repository holds my own code, fitted models, experiment designs, pre-registered forecasts,
derived summaries and the upload ledger. Organizer-authored materials and the raw simulator logs
are not included. Neither the challenge kit nor the event website published terms for
redistributing them, so they are left out.

## Excluded

| Path in the original project | What it was | Why it is excluded |
|---|---|---|
| `kit/` | The organizers' participant kit: challenge rules (`PROMPT.md`), system briefs, FAQ, handout, starter client, collector, fitter, example submission and `participant-kit.zip` | Organizer-authored; no redistribution terms published |
| `static/<system>/brief.json`, `static/<system>/documents.json` | Per-system briefs and operational documents returned by the research gateway | Organizer-authored |
| `data/runs/`, `data/reserve/`, `data/census/`, `data/api_semantics.json` | Raw simulator logs: every reset reading, action and noisy observation collected with my participant credentials (19,672 paid steps and 3,026 free resets, about 14 MB) | Output of the organizers' undisclosed simulators |
| `subs/zips/` | The 33 submission ZIPs that were built | Redundant: each folder is byte-identical to one under `models/release/`, and its hash is in `subs/ledger.jsonl` |
| Uncommitted local work | A traffic experiment (`st7`) left uncommitted after the last upload, virtual environments and caches | Never part of a submission |
| A separate research sandbox | A read-only fork used to prototype and independently re-check some mechanistic layers before they were copied into this project | The layers that shipped are in `src/layers/` and in each `submission/<system>/predict.py` |

The git history was rewritten with [`git filter-repo`](https://github.com/newren/git-filter-repo)
so that none of the excluded files appear in any commit. The same rewrite also:

- replaced the gateway and portal hostnames with placeholders (`$GROUNDTRUTH_GATEWAY_URL`, `<participant-portal>`);
- replaced absolute local paths with `~/`, `<repo>` or `<shadow-lab>`;
- replaced commit author emails with a GitHub no-reply address.

Commit dates, messages and file contents are otherwise unchanged. The ten final forecaster
folders still hash to exactly the values recorded when they were scored; run
`python scripts/verify_submission.py` to check.

## What remains, and what it is derived from

| Path | Contents |
|---|---|
| `static/kit_meta.json` | Control names, bounds, rest and stress actions, and observable names for each system. This is the interface needed to run the code. |
| `static/census_summary.json`, `static/pilot_summary.json` | Summary statistics of reset readings and pilot runs (quantiles, plateaus, time constants), not raw series |
| `systems/<system>/experiments/` | Experiment designs (action schedules) and the forecasts committed before each experiment ran. Readings are not included. |
| `approvals/*/forecast.json` | Sealed forecasts for the extension runs, committed before those steps ran |
| `assets/figures/` | Charts that compare those forecasts with the real readings |

## Obtaining the excluded materials

The kit and the research gateway were issued to approved participants of the Google DeepMind ×
InstaLILY Toronto Hackathon (September 2026) through the organizers' participant portal. The
gateway required a personal learning key and closed after the event. Anyone with authorized
access should request the kit and simulator access from InstaLILY AI, the event organizer.

With gateway access, the pipeline regenerates the logs in the expected layout:

```bash
export GROUNDTRUTH_GATEWAY_URL=...   # issued by the organizers
export GROUNDTRUTH_KEY=...           # personal learning key; keep it out of the repository
python src/gw.py status              # free budget read
python src/census.py run --n 60      # free resets
python src/run_pilots.py             # paid: P1 pilots
```

`docs/research-log/RUNBOOK.md` gives the original day-by-day order. Each log file is JSON Lines with:

- a `header` record: system, run ID, experiment ID, the noisy initial reading and the full action list;
- one `sent` and one `ok` record per step, where `ok` carries the noisy observation after action `t`.

To regenerate the forecast figures from a private copy of the logs:

```bash
GT_DATA_DIR=/path/to/data python scripts/make_forecast_figures.py
```
