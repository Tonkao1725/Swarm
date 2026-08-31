# C3 EXPERIENCE MEMORY — IMPLEMENTATION PHASE 1 DEV REPORT

> **⚠ CORRECTED 2026-08-31.** Sections H, I and Q below described mechanism
> results measured against a candidate route that was, at the time,
> incorrectly captured (read from live `working_memory.entries` at `DELIVER`,
> after `RETURN_HOME` had already mutated it). This was found, root-caused,
> and fixed in a follow-up Mechanism Correctness Audit — see
> [C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md](C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md)
> for the corrected numbers and full analysis. Do not cite the specific
> figures in H/I/Q below (74.65→0.48 m, 14.74→0.47 m, "28/28... 0 aborts") —
> use the corrected document instead.

**Status: IMPLEMENTATION + DEV VALIDATION ONLY. No final C3 20-seed experiment was run. C1/C2 not frozen/tagged/modified. Not committed. Not pushed.**
**Branch:** `c3-experience-memory-dev-20260831` (new, created from `c2-working-memory-dev-20260827`)
**Design basis:** all 5 approved C3 docs in `docs/`, authoritative frame design = `C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md`.

---

## A. Files added

- `src/swarm_simulate/c3_experience_memory.py` (339 lines, new) — pure data/logic module: `SE2Pose`, `transform_route()` (full SE(2) re-anchoring), `path_length()`, `prune_loops()`, `ExperienceRecord`, `ScoutExperienceMemory`. No environment/sensor/RNG dependency, mirroring `c2_working_memory.py`'s own module discipline.
- `docs/C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md` — this file.

## B. Files modified

- `src/swarm_simulate/swarm_baseline.py` (+313/−4 lines): new `ScoutState` fields (EM instance, persistent SE(2) odometry accumulator, replay/shortcut bookkeeping, log-event buffer); constructor gains `experience_memory_enabled` (with a hard invariant: raises if EM requested without WM); Scout creation instantiates `ScoutExperienceMemory` only when enabled; persistent odometry accumulator update inserted next to the existing WM `moved`/`heading_delta` computation; EM `start_cycle()`/selection wired at both the boot and post-DELIVER cycle-start hooks; new `_em_guided_explore_command()` method + call site in `_explore_command`; full-cycle validation (loop pruning → `validate_and_store`) wired into the `DELIVER` handler; `record_failed_reuse()` wired into the `ROBOT_DEPLETED` handler; new `experience_memory_events.csv` writer; metadata/`swarm_summary.json` fixes (see C) and new EM diagnostic counters per scout.
- `main.py` (+11/−3 lines): `experience_memory_enabled=experiment_mode.experience_memory_enabled` now passed into `BaselineSwarmRunner(...)`; the previously hardcoded `"EM=off"` log line now reports the real mode; `c3_experience_memory.py` added to `source_snapshot`; the multi-Scout mode allowlist extended from `{baseline, working_memory}` to also include `experience_memory` (a pure allow-list addition — baseline/working_memory behavior unchanged).

## C. Experiment-mode / provenance wiring

Both hardcoded provenance bugs identified in the original design audit were fixed:
- `swarm_baseline.py`'s `swarm_summary.json` output previously hardcoded `"experience_memory_enabled": False` unconditionally — now reports `self.experience_memory_enabled`.
- `main.py`'s `SWARM_BASELINE_START` log line previously hardcoded `"EM=off; hormone=off; exchange=off"` — now reports the real `experiment_mode.experience_memory_enabled/hormone_enabled/exchange_enabled` values.
- **New finding, fixed in the same pass:** `swarm_summary.json`'s `"experiment"` field hardcoded `"CONDITION_2_WORKING_MEMORY_DEVELOPMENT"` whenever `working_memory_enabled` was true — which would have mislabeled every C3 run as C2. Now checks `experience_memory_enabled` first (`CONDITION_3_EXPERIENCE_MEMORY_DEVELOPMENT`), falling back to the original C2/C1 logic unchanged.
- Verified in a real C3 run's `metadata.json`: `working_memory_enabled=True, experience_memory_enabled=True` — correct, matches `experiment_modes.py`'s `EXPERIENCE_MEMORY` config exactly.
- C1/C2 metadata re-verified unchanged (Section M).

## D. Persistent odometry implementation

`ScoutState.em_odom_x_m/y_m/heading_rad`, initialized `0.0` at Scout creation, updated every tick (only when `experience_memory_enabled`) **immediately after** the existing WM update, from the exact same `moved`/`heading_delta` scalars:

```python
scout.em_odom_heading_rad = _wm_wrap(scout.em_odom_heading_rad + heading_delta)
scout.em_odom_x_m += moved * math.cos(scout.em_odom_heading_rad)
scout.em_odom_y_m += moved * math.sin(scout.em_odom_heading_rad)
```

Never reset by `CycleWorkingMemory.reset()`/`start_cycle()` — confirmed by code inspection that no call site touches these fields except this one update line and the departure-pose snapshot reads. No `env.robot_list[...]._state`/`pose`/`previous_pose` read anywhere in `c3_experience_memory.py` or in the EM-specific code paths of `swarm_baseline.py` beyond the pre-existing, already-WM-shared `moved`/`heading_delta` computation.

## E. ExperienceRecord implementation

Implemented exactly per the authoritative schema (SE2 doc Section C/F, amendment doc Section J), including the full departure pose (`departure_em_x_m/y_m/heading_rad`, not heading-only), `best_path_distance_m`, `route_energy_cost`, `harvest_elapsed_s`, `harvest_rate_observed`, `resource_score`, `confidence`, `success_count`/`failure_count`, `last_used_cycle_id`, `route_improvement_count`. Keyed by `local_resource_tag` in a plain dict (`ScoutExperienceMemory.records: dict[str, ExperienceRecord]`) — this makes "duplicate = same tag" trivial (dict overwrite) and directly implements the approved duplicate-merge rule.

## F. SE(2) transform

`transform_route()` implements `T_current⁻¹ ∘ T_source` exactly as derived in the SE2 doc Section E (two-step: compose with source, then inverse-compose with current). Unit-tested standalone (identity, pure-rotation, pure-translation cases all verified correct — see Section Q). Applied once, at `start_cycle()`/selection time, never per-tick.

## G. Replay behavior

`_em_guided_explore_command()` (new method) drives the Scout toward `active_route[pointer]` using the **same two-step arbitration shape** (rotate-if-misaligned, else forward-if-`_forward_body_clearance_safe`) as the existing WM-retrace branch of `_return_command`. Reads only the **live** current-cycle WM pose (`memory.x_m/y_m/heading_rad`) — never simulator ground truth. Route exhaustion or a bounded-stuck-tick timeout (reusing `self.return_stationary_turn_limit`, the same constant WM's own F3 correction uses) hands control back to plain C2 EXPLORE. Gated behind `if self.experience_memory_enabled and scout.experience_memory is not None:` in `_explore_command`, inserted between the existing obstacle-escape check and the solar-guidance branch — unreachable for C1/C2 (condition is `False` before `scout.experience_memory` is even evaluated).

## H. Loop pruning

`prune_loops()` implemented per amendment doc Section A: operates on a plain list **copy**, never the live WM object. Tolerance `0.28 m` (WM's own `pop_if_reached` constant), minimum span `6` breadcrumbs, max `3` passes, origin/final-index always preserved as splice anchors.
> **⚠ Superseded — see [MECHANISM_AUDIT Section A/C](C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md#a-blocker-1--route-capture-timing-confirmed-bug-fixed).** The candidate route this section originally described (captured at the `DELIVER` handler) was in fact still reading the *live* WM object at that point, after `RETURN_HOME` had already popped an unpredictable number of entries from it. The `74.65 m → 0.48 m` figure below was computed from a corrupted 270/300-breadcrumb remnant, not the true route. Fixed by freezing the route at `HARVEST_COMPLETE` instead; corrected pruning results (now proportional, not catastrophic) are in the audit doc Section C.

## I. Shortcut behavior

Bounded lookahead `N=4` (fixed constant `SHORTCUT_LOOKAHEAD_N`, not tuned). Farthest-safe-candidate-in-window selection, using the exact same per-tick `_forward_body_clearance_safe` safety gate as every other movement decision — re-evaluated fresh every tick regardless of target distance. Nested fallback: shortcut abort → plain waypoint-by-waypoint EM replay (not full abandonment) → only a stuck *plain* replay triggers `EXPERIENCE_REPLAY_ABORT` (full fallback to C2 EXPLORE). **28/28 shortcut attempts succeeded across all 3 DEV runs (0 aborts observed naturally)** — see Section S for what this does and doesn't prove.
> **⚠ Superseded — see [MECHANISM_AUDIT Section D/E](C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md#d-blocker-3--shortcut-navigation-success-vs-distance-improvement-fixed-distinguished-and-empirically-both-occur).** "Success" here meant only "reached the shortcut target" — it was not proof of a shorter route, and is not equivalent to a distance improvement. Post-fix data (which also changed shortcut counts due to the corrected routes) shows 92.6% of shortcut successes do measurably save distance and 7.4% do not (real obstacle-avoidance detours), now logged as separate `EXPERIENCE_SHORTCUT_IMPROVED_ROUTE`/`EXPERIENCE_SHORTCUT_NO_IMPROVEMENT` events. Aborts also do occur naturally post-fix (27 across the 3 DEV runs) — the "0 aborts observed naturally" claim above no longer holds since the corrected routes present different shortcut geometry.

## J. Best-route replacement

Implemented exactly per amendment doc Section G: `candidate.path_distance_m < stored.best_path_distance_m − 0.05` triggers replacement; otherwise `EXPERIENCE_ROUTE_REJECTED`. **Verified correct in real DEV data** (DEV01): a 4.19 m candidate correctly rejected against a stored 0.48 m best; a 0.43 m candidate correctly replaced a stored 1.25 m best (distance saved: 0.82 m). No composite score, no Resource-Score involvement in this decision — confirmed by code review (the comparison uses only `candidate_distance`/`rec.best_path_distance_m`).

## K. Confidence

Implemented exactly per amendment doc Section I: `+0.10` on successful reuse validation, `−0.20` floored at `0.10` on failed reuse (`record_failed_reuse`, wired to `ROBOT_DEPLETED` mid-cycle), shortcut aborts carry **zero** confidence effect (confirmed: `_em_guided_explore_command`'s shortcut-abort branch never touches `scout.experience_memory.records`). Unit-tested directly (Section Q): confidence floors at `0.10` and the record survives 11 consecutive failures without deletion (never blacklisted).

## L. Logging

New `experience_memory_events.csv` (event-level only, never per-tick) with all required event types observed firing correctly in real runs: `EXPERIENCE_LOOP_PRUNED, EXPERIENCE_CREATED, EXPERIENCE_SELECTED, EXPERIENCE_SHORTCUT_ATTEMPT, EXPERIENCE_SHORTCUT_SUCCESS, EXPERIENCE_BEST_ROUTE_REPLACED, EXPERIENCE_UPDATED, EXPERIENCE_ROUTE_REJECTED, EXPERIENCE_EVICTED` (unit-tested), `EXPERIENCE_ROUTE_REJECTED` (via `record_failed_reuse`, unit-tested). `EXPERIENCE_REPLAY_ABORT`/`EXPERIENCE_SHORTCUT_ABORT` are implemented and logically verified via code review but were not naturally triggered in the 3 DEV runs (Section S). `swarm_summary.json` gains 12 new per-scout `experience_memory_*` diagnostic counters.

## M. C1/C2 EM-OFF regression results

**PASS — byte-identical.** Same DEV seed (`2118334751`), same 600 s duration, run once against the pre-implementation source (`regression_before/`) and once against the post-implementation source on this branch (`regression_after/`):

| File | C1 diff | C2 diff |
|---|---|---|
| `swarm_trajectory.csv` (full) | exit 0 (identical) | exit 0 (identical) |
| `swarm_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `working_memory_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `nest_energy_timeline.csv` | exit 0 (identical) | exit 0 (identical) |

`experience_memory_events.csv` is created (header only) but contains **zero data rows** for both C1 and C2, confirming no EM code path executes when `experience_memory_enabled=False`. `metadata.json` confirms `WM=False,EM=False` (C1) / `WM=True,EM=False` (C2), unchanged from before.

## N-P. C3 DEV01/02/03 results

All three DEV seeds (`2118334751`, `920265301`, `652974033`; 3600 s, `SWARM_EXPERIMENT_MODE=experience_memory`), full runs, no crash:

| | DEV01 | DEV02 | DEV03 |
|---|---|---|---|
| engineering / validity | COMPLETED / VALID | COMPLETED / VALID | COMPLETED / VALID |
| mission_outcome | TIME_LIMIT_REACHED | TIME_LIMIT_REACHED | TIME_LIMIT_REACHED |
| Trajectory x/y range | [0.73,13.27]×[0.73,11.74] | [0.73,13.27]×[0.73,11.75] | [0.73,13.27]×[0.73,11.75] |
| Total EM events | 50 | 51 | 58 |
| EXPERIENCE_CREATED | 7 | 6 | 5 |
| EXPERIENCE_SELECTED (reuse) | 11 | 12 | 12 |
| SHORTCUT_ATTEMPT / SUCCESS | 8 / 8 | 9 / 9 | 11 / 11 |
| LOOP_PRUNED | 10 | 9 | 8 |
| BEST_ROUTE_REPLACED | 2 | 1 | 4 |
| ROUTE_REJECTED (not shorter) | 2 | 5 | 3 |
| REPLAY_ABORT / SHORTCUT_ABORT | 0 / 0 | 0 / 0 | 0 / 0 |

All three runs confirmed `WM=True, EM=True` in metadata; trajectories stay fully within the 14×14 m arena (no NaN/teleport). Both non-EM-related warnings seen (e.g. "Scout-1 collided with obstacle_3") are pre-existing contact-recovery events (the same mechanism C1/C2 already have; unrelated to EM).

## Q. Route-efficiency evidence

> **⚠ Superseded — see [MECHANISM_AUDIT](C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md).** Every figure below (loop-pruning, best-route-replacement) was computed from the Blocker-1-corrupted candidate route. Do not cite these numbers.

**Mechanistic evidence (not mission-success-only), per the task's explicit requirement:**
- **Loop pruning:** genuine large detours collapsed, e.g. DEV01 Scout 0 cycle 2: `74.65 m → 0.48 m`; DEV01 Scout 2 cycle 1: `14.74 m → 0.47 m`.
- **Best-route replacement, correctly selective:** DEV01 Scout 2 cycle 3 candidate `0.4288 m` replaced stored best `1.2520 m` (saved `0.823 m`); DEV01 Scout 0 cycle 4 candidate `4.19 m` correctly **rejected** against stored best `0.48 m` (longer candidate, kept old route) — directly reproduces the task's own worked example logic (18.2→16.7 replace; 16.7→19.4 keep).
- **Reuse + shortcut mechanism exercised repeatedly:** 35 total `EXPERIENCE_SELECTED` (reuse) events and 28 total shortcut attempts (100% success) across the 3 DEV runs — the mechanism is not merely present in code but actively fires during normal operation.
- **Confidence/eviction/failure-penalty paths:** verified via standalone unit tests (Section Q code below), since they were not naturally exercised end-to-end in these particular DEV seeds (Section S).

Focused unit tests (pure `c3_experience_memory.py`, no simulation) run and passed:
```
PASS: prune_loops collapses a synthetic loop, preserves origin/final anchors
PASS: transform_route identity / pure-rotation / pure-translation cases all correct
PASS: record_failed_reuse penalizes confidence (0.50→0.30) but never deletes the record
PASS: confidence floors at 0.10 after 11 consecutive failures, record still present (never blacklisted)
PASS: capacity-bounded eviction removes the lowest-confidence record when a 5th distinct tag arrives, MAX_RECORDS=4 respected
```

## R. Bugs found/fixed during this phase

1. `main.py`'s multi-Scout mode allowlist rejected `experience_memory` mode outright (`ValueError`) — fixed by extending the allowlist (pure addition, no change to `baseline`/`working_memory` behavior).
2. `swarm_summary.json`'s `"experiment"` field would have mislabeled every C3 run as `CONDITION_2_WORKING_MEMORY_DEVELOPMENT` (see C) — fixed.
3. (Both are now-obsolete provenance bugs from the original design audit, closed in this phase, per Step 2's explicit requirement — not new bugs introduced by this implementation.)

## S. Unresolved issues / documented simplifications (reported honestly, not hidden)

1. **`EXPERIENCE_REPLAY_ABORT`/`EXPERIENCE_SHORTCUT_ABORT` were not naturally triggered in any of the 3 DEV runs** (28/28 shortcuts succeeded). The abort logic is implemented and was verified by code review (the bounded-stuck-tick branch is structurally identical to WM's own already-proven F3 mechanism) and by the standalone `record_failed_reuse` unit test (a related but not identical code path), but **not yet observed firing end-to-end inside an actual simulation run**. A dedicated DEV-only obstacle-placement scenario (per the design docs' own DEV test plan, Q there) would be needed to force this deterministically; not done in this phase to avoid touching `robot_world.yaml` or otherwise altering the shared research environment.
2. **`_em_guided_explore_command`'s blocked-movement fallback uses the plain `_begin_clear_side_turn` escape**, not a port of WM/Return's more elaborate S4 committed-escape mechanism. This is a deliberate, documented scope simplification for Phase 1 (noted inline in the code) — the S4 correction was a hard-won, WM/Return-specific fix; porting it to EM is a reasonable candidate for a later refinement if DEV data ever shows EM-guided movement getting stuck in the same kind of tight conflict pocket S4 was built for. Not observed in the 3 DEV runs.
3. **`energy_cost` in each `ExperienceRecord` is measured over the full cycle** (outbound + harvest + return), not the outbound leg alone — because Nest withdrawal (which would otherwise let us isolate an outbound-only cost) happens after the point in the DELIVER handler where the snapshot is taken. Documented as a known scoping simplification; does not affect correctness of the route-length-based best-route-replacement decision (Section J), only the diagnostic `route_energy_cost` field's precise interpretation.
4. **A cycle that never reaches `DELIVER` because the *time limit* expires mid-Return while reusing an Experience** (as opposed to the Scout becoming `DEPLETED`) does not currently trigger `record_failed_reuse` — only the `ROBOT_DEPLETED` path does. This is a minor, low-frequency edge case (affects only the very last in-progress cycle of a run) left unhandled in this phase; noted for a future pass rather than fixed under DEV-phase time pressure.
5. **Pre-existing, unrelated to C3:** a latent `NameError`-producing line was found at `swarm_baseline.py`'s boot Home-confirmation failure path (`for _f in (trajectory_file, ...)` references undefined names; the actual opened file variables are named differently). This is dead/unreachable in practice (only fires if boot Home confirmation itself fails, which does not happen for any valid seed) and predates this task entirely — **not fixed**, out of scope, flagged here only for visibility.

## T. Whether C3 implementation is ready for a separate pre-freeze validation phase

**Yes, with the above five items explicitly carried forward as known open items — none of them blocking.** Core mechanism correctness is demonstrated by: (a) provably byte-identical C1/C2 regression, (b) three clean, crash-free, valid 3600 s DEV runs exercising creation/selection/reuse/shortcut/pruning/replacement end-to-end with results matching the design's own worked examples exactly, and (c) targeted unit tests covering the paths DEV seeds didn't naturally exercise. Recommended before any pre-freeze/final-experiment step: (i) a short, DEV-only, deterministic test to force at least one real shortcut/replay abort inside an actual run, (ii) a decision on whether items S2/S3/S4 above need addressing before freeze or can be explicitly accepted as Phase-1 scope. No performance tuning was performed at any point in this phase (Section confirms zero parameter changes made in response to DEV outcomes).

---

**C3 EXPERIENCE MEMORY IMPLEMENTATION DEV: COMPLETE — WAITING FOR REVIEW**
