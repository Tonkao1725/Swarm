# C3 EXPERIENCE MEMORY — SHORTCUT FALLBACK CORRECTION

Final correctness fix before pre-freeze validation. Companion to
[C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md](C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md)
(Section E, which first surfaced this as a non-blocking observation) and
[C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md](C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md).

All work stayed on `c3-experience-memory-dev-20260831`. No commit, freeze,
tag, or push occurred. No final C3 R01–R20 run occurred. No C1/C2 behavior
changed (verified). No performance tuning occurred (`N=4`, ToF thresholds,
route tolerance, pruning thresholds, Experience scoring, confidence values,
resource score, best-route replacement, and obstacle behavior are all
untouched). Every change is gated behind `experience_memory_enabled`.

## A. Root cause of repeated shortcut retry

`_em_guided_explore_command`'s shortcut-abort branch reset
`scout.em_shortcut_target_index = None` and `scout.em_stuck_ticks = 0` but
kept no memory of *which* `(source_pointer, target_index)` candidate had
just failed. The shortcut-selection block runs its lookahead
(`em.lookahead_window()`) from `em.active_route_pointer`, which is
unchanged after an abort (the ordinary pointer only advances on a genuine
`commit_reach`), so the very next call recomputed the identical window and
picked the identical `window[-1]` target again — re-attempting the same
blocked candidate indefinitely, exactly as the focused test demonstrated.

## B. Exact correction implemented

`src/swarm_simulate/c3_experience_memory.py`:
- `ScoutExperienceMemory.__init__`: new `self.blocked_shortcut_pairs: set[tuple[int, int]] = set()`.
- `start_cycle()`: resets `blocked_shortcut_pairs = set()` — a new replay episode starts with a clean slate.
- `abandon_replay()`: resets `blocked_shortcut_pairs = set()` — the episode this blacklist belonged to is over.

`src/swarm_simulate/swarm_baseline.py` (`_em_guided_explore_command`):
- On `EXPERIENCE_SHORTCUT_ABORT`: `em.blocked_shortcut_pairs.add((scout.em_shortcut_start_pointer, target_index))` before clearing `em_shortcut_target_index`. The function still returns a zero-motion resolution tick (`EM_SHORTCUT_ABORT_FALLBACK`), same shape as every other resolution branch.
- Shortcut-selection block: the candidate is now only taken when
  `window[-1] != em.active_route_pointer AND (em.active_route_pointer, window[-1]) not in em.blocked_shortcut_pairs`.
  When declined, `target_index`/`target` (computed at the top of the function from `em.active_route_pointer`, since `em_shortcut_target_index` is `None`) are left pointing at the plain, ordinary route waypoint — normal waypoint-by-waypoint replay resumes on the very next call.

No change to `_forward_body_clearance_safe`, `_begin_clear_side_turn`, the movement-arbitration shape, `SHORTCUT_LOOKAHEAD_N`, tolerances, or any Experience Memory scoring/confidence/replacement logic.

## C. Failed-shortcut memory lifetime/key

**Key:** `(source_waypoint_index, target_waypoint_index)` = `(em_shortcut_start_pointer, target_index)`, exactly as specified.

**Lifetime:** current Experience replay episode only. Reset at:
- `start_cycle()` — a new replay episode begins (also covers "cycle ends", since the next cycle's `start_cycle()` call always runs before that cycle's own replay can evaluate any shortcut).
- `abandon_replay()` — the replay ends (route exhausted, target invalid, or an ordinary `EXPERIENCE_REPLAY_ABORT`).

Never persisted to `ExperienceRecord`, never written to `experience_memory_events.csv` as its own event, never affects `confidence`, `resource_score`, route selection, or best-route replacement. Purely local, in-memory, per-episode control-flow state — the same category as `em_target_lock`/`wm_target_lock` elsewhere in the codebase.

## D. Blocked-shortcut focused test result

Pure-logic test (`_em_guided_explore_command` called unbound against a
minimal fake `self`; movement primitives stubbed; no environment/config
file touched — same technique as the Mechanism Audit's abort-path test).
Three cases, all passing:

1. **Permanently blocked shortcut** (memory position frozen): `EXPERIENCE_SHORTCUT_ATTEMPT` (target_index=5) → `EXPERIENCE_SHORTCUT_ABORT` (target_index=5) → **no second identical attempt at target_index=5** — the plain pointer target is retried instead, and (since the whole scenario is frozen, including the plain target) eventually `EXPERIENCE_REPLAY_ABORT` fires. `blocked_shortcut_pairs` correctly held `{(1, 5)}` mid-episode.
2. **Blocked shortcut, then ordinary path freed**: `SHORTCUT_ATTEMPT`(5) → `SHORTCUT_ABORT`(5) → ordinary `EM_RETRACE_FORWARD` resumes and physically reaches the plain pointer target → `active_route_pointer` genuinely advances (1→2) → a **new, different** `SHORTCUT_ATTEMPT`(6) is evaluated fresh from the new pointer (not suppressed by the `(1,5)` blacklist entry, since its key is `(2,6)`).
3. **Episode-local scope**: after case 1's run, `blocked_shortcut_pairs = {(1, 5)}`; calling `start_cycle()` on the same `ScoutExperienceMemory` instance resets it to `set()`.

## E. Confirmation normal replay resumes after abort

Confirmed in Case 2 (D above): after `EXPERIENCE_SHORTCUT_ABORT`, the very
next call's `target_index`/`target` resolve to the ordinary pointer's
waypoint (not the aborted shortcut), and — once physically reachable — the
Scout's `active_route_pointer` genuinely advances via the normal
`commit_reach()` path, i.e. ordinary Experience-route replay is not blocked
by one shortcut's failure.

## F. Confirmation a later different shortcut can still occur

Confirmed in Case 2: once the pointer advances past the blocked
`(1, 5)` pair, a new lookahead window from pointer 2 produces
`target_index=6`, a genuinely different `(source, target)` key not present
in `blocked_shortcut_pairs`, and it is attempted normally (not suppressed).

## G. C1/C2 regression verdict

Re-run (same dev seed `2118334751`, 600 s) against the original pre-C3
baseline (`regression_before/`), C1 and C2 run individually (not
concurrently with each other or with any other run, to avoid a shared
`config/robot_world_runtime_<run_id>.yaml` file-contention artifact
unrelated to this fix — see note below):

| File | C1 diff | C2 diff |
|---|---|---|
| `swarm_trajectory.csv` | exit 0 (identical) | exit 0 (identical) |
| `swarm_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `working_memory_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `nest_energy_timeline.csv` | exit 0 (identical) | exit 0 (identical) |

**PASS — byte-identical.**

*Note:* an earlier attempt ran C1, C2, and all 3 DEV re-runs concurrently
(5 processes) using the historical `SWARM_RUN_ID=DEV01` for both C1 and C2;
both crashed (`YAML Configuration load failed`,
`IndexError: No robots in the environment`) because C1 and C2 write to the
same `config/robot_world_runtime_DEV01.yaml` path when run at the same
time — a pre-existing test-harness naming collision, unrelated to any
Experience Memory code and not present when C1/C2 are run individually (as
they always were in every previous regression check in this project). No
code was changed in response to this; it was purely a re-run-ordering issue.

## H. C3 DEV01-03 verdict

Re-run, same 3 canonical DEV seeds only (`2118334751`, `920265301`,
`652974033`), 3600 s each, in `results/c3_dev_20260831/C3_DEV_POSTFIX2/`.
All three: `engineering=COMPLETED; mission=TIME_LIMIT_REACHED; validity=VALID`.
No outcome-based tuning performed.

## I. Post-fix shortcut counts

| run | ATTEMPT | SUCCESS | IMPROVED_ROUTE | NO_IMPROVEMENT | SHORTCUT_ABORT | REPLAY_ABORT |
|---|---|---|---|---|---|---|
| DEV01 | 40 | 34 | 31 | 3 | 5 | 0 |
| DEV02 | 37 | 34 | 32 | 2 | 3 | 1 |
| DEV03 | 23 | 15 | 14 | 1 | 7 | 1 |

Real `EXPERIENCE_SHORTCUT_ABORT` events now occur naturally (15 total,
vs. 0 before this fix), confirming the abort path is genuinely exercised —
and `SHORTCUT_ATTEMPT` counts stay bounded (roughly `SUCCESS + ABORT +` at
most one in-flight attempt at run end), with no runaway retry inflation.
`EXPERIENCE_REPLAY_ABORT` (full fallback to plain C2 EXPLORE) remains rare
(2 total), confirming ordinary replay usually recovers after a shortcut
abort rather than needing full abandonment.

## J. Maximum valid loop-pruning reduction observed

DEV01, Scout 1, cycle 1 (sim_time 1410.9): **81.123 m → 10.963 m (266
breadcrumbs removed, 86.5% length reduction)**.

- **Route origin preserved**: `prune_loops()` always retains index 0 as a splice anchor (verified by contract and by the Mechanism Audit's synthetic tests); never removed here.
- **Resource endpoint preserved**: the final index (harvest point) is likewise always retained as an anchor.
- **Breadcrumb sequence remains continuous**: the route was captured via the Blocker-1 fix (frozen at `HARVEST_COMPLETE`, before any WM mutation), so it is by construction the genuine, unbroken outbound path — not a discontinuous remnant.
- **Full-cycle validation completed**: an `EXPERIENCE_CREATED` event (`route_length_m=10.9628`, matching the pruned length exactly) fires at the same timestamp (1410.9), proving this cycle reached `DELIVER` and was validated, not merely logged.

Per the task's explicit instruction, this large-but-valid reduction is
reported as audit evidence only; pruning was **not** altered because the
percentage is large — see Mechanism Audit Section C for why this is
consistent with genuine first-cycle reactive-exploration backtracking, not
an algorithm defect.

## K. `energy_cost` wording confirmation

No behavior changed in this task. For the record, explicit and unambiguous:
`energy_cost`, as used in `resource_score = harvest_rate / max(candidate_distance + energy_cost, eps)`,
represents the Scout's **full-cycle observed internal-energy expenditure**
(outbound + harvest, `em_cycle_start_internal_energy − internal_energy` at
`DELIVER`) and feeds only Resource Score (a *selection* tie-breaker).
**Route quality / best-route replacement** is a separate concept, based
purely on **outbound path length** (`candidate_distance` vs.
`best_path_distance_m`) — `energy_cost` never enters that comparison. These
two concepts are intentionally kept independent so later analysis of
"why was this Experience selected" (resource_score, includes energy) is
never conflated with "why was this route kept/replaced" (path length only).

## L. Files modified

- `src/swarm_simulate/c3_experience_memory.py`: `blocked_shortcut_pairs` field + resets in `start_cycle()`/`abandon_replay()`.
- `src/swarm_simulate/swarm_baseline.py`: blacklist population on `EXPERIENCE_SHORTCUT_ABORT`; blacklist check in shortcut-candidate selection.
- `docs/C3_EXPERIENCE_MEMORY_SHORTCUT_FALLBACK_CORRECTION.md` (this file, new).
- `docs/C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md` (addendum linking here).
- `results/c3_dev_20260831/regression_after_shortcut_fix/` (new C1/C2 regression evidence), `results/c3_dev_20260831/C3_DEV_POSTFIX2/` (new DEV01–03 re-runs), `results/c3_dev_audit/C3_ROUTE_IMPROVEMENT_AUDIT.csv` (rebuilt from the final post-fix data).

## M. Whether ALL known behavioral correctness blockers are now closed

Yes, as far as this audit chain has identified: Blocker 1 (route-capture
timing), Blocker 2 (extreme pruning — explained, no fix needed), Blocker 3
(shortcut navigation-success vs. distance-improvement), and the Shortcut
Fallback observation raised in the Mechanism Audit are all now fixed or
resolved-as-not-a-defect, each verified against real DEV data and a clean
C1/C2 regression. No further behavioral correctness issue has been
identified in this chain of audits.

## N. Whether C3 is ready for PRE-FREEZE VALIDATION

Yes, from a mechanism-correctness standpoint — all four issues raised
across the Mechanism Audit and this correction are closed, with
byte-identical C1/C2 regressions maintained throughout and real DEV
evidence (not just unit tests) for every fix. Pre-freeze validation itself
(the broader statistical/experimental readiness step, distinct from this
mechanism-correctness work) has not been performed and is not implied by
this report.

**C3 SHORTCUT FALLBACK CORRECTION: COMPLETE — WAITING FOR PRE-FREEZE APPROVAL**
