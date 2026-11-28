# Research log

These are the working documents from the week, kept as they were written. They show the plan,
the run order and a mid-week checkpoint. They are not a description of the final system; the
top-level README is.

| File | Written | What it is |
|---|---|---|
| [`PLAN.md`](PLAN.md) | Sep 23 | The strategy before any credits were spent: budget split per system, the model ladder, the validation framework and the day-by-day plan. Section 7 was revised on Sep 24 after the first public scores. |
| [`RUNBOOK.md`](RUNBOOK.md) | Sep 23 | Day-1 commands: credentials, the persistence upload, census, pilots and checks. It refers to the organizers' `kit/`, which is not included here (see [`../DATA.md`](../DATA.md)). |
| [`CURRENT_STATE_2026-09-24.md`](CURRENT_STATE_2026-09-24.md) | Sep 24 | End-of-day checkpoint: best-known model per system, the corrected promotion rule, and the next day's upload. |

The rest of the record lives next to the code:

- [`../../public_top5/EXPERIMENTS.md`](../../public_top5/EXPERIMENTS.md): every public A/B experiment from Sep 27 to 29, with base score, new score, delta and verdict.
- [`../../approvals/`](../../approvals): designs and sealed forecasts for the extension runs.
- [`../../subs/ledger.jsonl`](../../subs/ledger.jsonl): every build, upload and score.

Some notes refer to a "Shadow" sandbox. That was a separate read-only fork used to prototype
and independently re-check layers before they were copied into this project. It is not included.
