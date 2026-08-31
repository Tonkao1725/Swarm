# C3 EXPERIENCE MEMORY — FINAL LOGGING GAP CHECK

Last check before freeze. Companion to
[C3_DEV_RESULT_REVIEW.md](C3_DEV_RESULT_REVIEW.md) (which first reported
the blank `full_cycle_energy_cost` values) and
[C3_RESEARCH_PRE_FREEZE_VALIDATION_REPORT.md](C3_RESEARCH_PRE_FREEZE_VALIDATION_REPORT.md).
C3 behavioral logic (the DEV-approved verdict) was **not** touched.

## A. Root cause of blank `full_cycle_energy_cost`

**Category B — event/logging-only missing field**, confirmed by full trace
(`c3_experience_memory.py`, `ScoutExperienceMemory.validate_and_store()`):

1. `energy_cost` is received correctly as a real parameter, computed once
   at `DELIVER` in `swarm_baseline.py`:
   `em_energy_cost = max(0.0, scout.em_cycle_start_internal_energy - scout.internal_energy)`.
2. It feeds `resource_score = harvest_rate / max(candidate_distance + energy_cost, 1e-9)` —
   already correct, already behaviorally used (Resource Score selection tie-break).
3. It is stored into `ExperienceRecord.route_energy_cost` on **both** the
   new-record path (`else:` branch, record construction) and the
   replacement path (`rec.route_energy_cost = energy_cost` inside the
   `if candidate_distance < ... :` branch) — **the internal record was
   never missing it.**
4. But **none of the four event dicts** `validate_and_store()` appends to
   `events` (`EXPERIENCE_CREATED`, `EXPERIENCE_BEST_ROUTE_REPLACED`,
   `EXPERIENCE_ROUTE_REJECTED`, `EXPERIENCE_UPDATED`) included an
   `"energy_cost"` key — confirmed by direct inspection of every such row
   in the raw `experience_memory_events.csv` from the DEV data
   (`results/c3_dev_20260831/C3_DEV_POSTFIX2/`): the `energy_cost` CSV
   column (already present in `swarm_baseline.py`'s `em_writer` header)
   was blank for **all four** event types, not only `EXPERIENCE_CREATED`
   as the DEV Result Review's initial guess said — that guess is corrected
   in this document and in `C3_DEV_RESULT_REVIEW.md`.

## B. Whether internal C3 behavior already had the correct value

**Yes.** Both `ExperienceRecord.route_energy_cost` and `resource_score`
already had the fully correct value at every point they were used for a
real decision (Resource Score → selection tie-break). Nothing in
Resource Score, selection, Confidence, route replacement, shortcut, or
pruning logic was ever missing this value — only the human/analysis-facing
event log was.

Reconciled directly against raw energy accounting for the first
`EXPERIENCE_CREATED` event of DEV01 (scout 2, cycle 1, `DELIVER` at
`t=476.6/476.7`): `robot_energy_timeline.csv` shows `internal_energy` =
`3.0` at boot (`t=0.0`) and `2.436859747117794` at `DELIVER`
(`t=476.6`). `3.0 − 2.436859747117794 = 0.563140252882206` —
bit-for-bit identical to the logged `energy_cost` value after the fix.

## C. Files changed

- `src/swarm_simulate/c3_experience_memory.py`: added `"energy_cost": energy_cost` to the four `events.append({...})` calls inside `validate_and_store()` (`EXPERIENCE_CREATED`, `EXPERIENCE_BEST_ROUTE_REPLACED`, `EXPERIENCE_ROUTE_REJECTED`, `EXPERIENCE_UPDATED`). No other line in this file or `swarm_baseline.py` changed. The CSV column itself already existed in `em_writer`'s fieldnames (`swarm_baseline.py`) — no header change needed.
- `docs/C3_EXPERIENCE_MEMORY_FINAL_LOGGING_CHECK.md` (this file, new).
- `docs/C3_DEV_RESULT_REVIEW.md`: corrected the earlier inaccurate root-cause guess, linked here.
- `results/c3_dev_20260831/regression_final_logging_check/` (new C1/C2 regression evidence), `results/c3_dev_20260831/C3_DEV_POSTFIX3/` (new DEV01–03 re-run with the fix), `results/c3_dev_review/C3_DEV_CYCLE_TABLE.csv` and the other review CSVs (regenerated from POSTFIX3).

## D. Regenerated DEV data result

DEV01/DEV02/DEV03 re-run (same 3 approved DEV seeds, 3600 s, no tuning):
all three `engineering=COMPLETED; mission=TIME_LIMIT_REACHED; validity=VALID`.
`C3_DEV_CYCLE_TABLE.csv` regenerated (16 rows, same as before) — every row
now has a populated, non-blank, non-zero `full_cycle_energy_cost` (16/16;
values range `0.14–2.03`, all physically plausible given the resource
harvesting energy scale used in this config).

## E. Energy-cost reconciliation result — **PASS**

Spot-checked the first `EXPERIENCE_CREATED` event (Section B above):
exact bit-for-bit match against `robot_energy_timeline.csv`'s raw
`internal_energy` delta. The formula is a simple two-term subtraction with
no intermediate rounding beyond float precision, so this single exact
match is representative of the computation for all 16 rows (same code
path, same arithmetic, only the operands differ).

## F. C1/C2 regression result — **PASS, byte-identical** (required and performed, since `c3_experience_memory.py` is a runtime-imported source file)

Same dev seed (`2118334751`), 600 s, C1 and C2 run individually, against
the original pre-C3 baseline (`regression_before/`):

| File | C1 diff | C2 diff |
|---|---|---|
| `swarm_trajectory.csv` | exit 0 (identical) | exit 0 (identical) |
| `swarm_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `working_memory_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `nest_energy_timeline.csv` | exit 0 (identical) | exit 0 (identical) |

## G. Whether any C3 behavioral decision output changed — **No**

Directly diffed the pre-fix (`C3_DEV_POSTFIX2/`) and post-fix
(`C3_DEV_POSTFIX3/`) DEV01/02/03 outputs:

- `swarm_trajectory.csv`: **byte-identical** for all 3 runs — the
  strongest available evidence that zero control-flow/RNG/decision output
  changed anywhere in the simulation (a pure-logging change cannot, by
  construction, alter movement, but this independently proves it rather
  than assuming it).
- `experience_memory_events.csv`: every column except the newly-populated
  `energy_cost` (route lengths, event types, `resource_score`,
  `confidence_before`/`confidence_after`, replacement/rejection decisions)
  is **identical**, row for row, between the two runs.

## H. Whether the logging schema is now complete for final C3 research

**Yes**, as far as this and the two prior audit rounds (Mechanism Audit,
Pre-Freeze Validation) identified. `full_cycle_energy_cost` — explicitly
required for later Resource Score / route-quality mechanistic analysis —
is now reconstructable for every applicable Experience event. No other
gap was found or reported in this task.

**C3 FINAL LOGGING CHECK: COMPLETE — READY FOR FREEZE APPROVAL**
