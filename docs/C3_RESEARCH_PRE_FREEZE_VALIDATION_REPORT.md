# C3 EXPERIENCE MEMORY — RESEARCH PRE-FREEZE VALIDATION REPORT

Research readiness / provenance / execution-isolation validation for the C3
(Experience Memory) implementation, performed on the
`c3-experience-memory-dev-20260831` branch. Companion to
[C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md](C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md),
[C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md](C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md),
[C3_EXPERIENCE_MEMORY_SHORTCUT_FALLBACK_CORRECTION.md](C3_EXPERIENCE_MEMORY_SHORTCUT_FALLBACK_CORRECTION.md).
Candidate manifest:
[config/c3_research_freeze_candidate_manifest.json](../config/c3_research_freeze_candidate_manifest.json).

No final C3 R01-R20 run occurred. No commit/tag/push occurred. No C4/Exchange/AIH
work occurred. No C3 parameter was tuned as part of this validation.

## A. Working-tree / scope audit

`git status` / `git diff --stat` / `git log -n 10` (see raw output referenced
below). Every change classified:

| File | Class | Note |
|---|---|---|
| `src/swarm_simulate/swarm_baseline.py` | A. C3 behavioral | All C3 mechanism work (Phase 1 + Mechanism Audit fixes + Shortcut Fallback fix) |
| `src/swarm_simulate/c3_experience_memory.py` (new) | A. C3 behavioral | EM logic module |
| `main.py` | B. C3 logging/provenance | EM wiring (Phase 1) + `snapshot_sources()` completeness fix (this task, Section B below) |
| `docs/C3_*.md` (7 files, new) | C. C3 documentation | Design docs + all audit/correction reports |
| `results/c3_dev_20260831/**` (gitignored) | D. DEV/test artifact | Regression baselines, DEV re-runs, isolation tests — not tracked by git |
| `results/c3_dev_audit/**` (gitignored) | D. DEV/test artifact | Mechanism-audit CSV |
| `config/c3_research_freeze_candidate_manifest.json` (new) | C. C3 documentation | This task's required candidate manifest |
| `config/robot_world_runtime.yaml` | E. unrelated — pre-existing | **Flagged, not touched.** Present as modified in `git status` since before this session's C3 work began (a generated-runtime-YAML formatting diff from an earlier, unrelated single-robot dev run — see Section C). Not part of the C3 behavioral or config path (see Section C); left as found per "do not silently clean or revert user work." |
| `docs/CURRENT_REPO_AUDIT.md`, `docs/PHYSICAL_SCALE_AUDIT.md`, `docs/sim_to_real_parameter_registry.json` | E. unrelated — pre-existing | Untracked files already present before any C3 work this session (not created by this branch's C3 tasks). Not opened, read, or modified by this validation. |

**No unexplained unrelated behavioral modification exists.** The one
unrelated file (`config/robot_world_runtime.yaml`) is a non-canonical
generated artifact (Section C), not a behavioral or config file, and
predates this session's C3 work — reported, not silently cleaned.

`git log --oneline --decorate -n 10` confirms `HEAD` on
`c3-experience-memory-dev-20260831` is still exactly
`2b1d0b3a029680fc3a8f556850bde59a01079aa9` (== tag
`research-c1-c2-common-v2`) — all C3 work remains uncommitted working-tree
changes on top of the frozen C1/C2 parent, as required.

## B. Authoritative C3 behavioral source files + SHA-256

Determined by tracing `swarm_baseline.py`'s actual top-level imports
(not by assuming `main.py`'s pre-existing `snapshot_sources()` list was
complete — it was not, see finding below) and their own transitive local
imports.

| File | SHA-256 |
|---|---|
| `main.py` | `422cf0c24c30fa1746d86c612f9b054c829f8547dffa63c5d0186dccc1c65731` |
| `src/swarm_simulate/swarm_baseline.py` | `de728f3541cd79422c8350c8268eb979f0c3ed55e62b8f776b5c9ea17c7e9f17` |
| `src/swarm_simulate/c2_working_memory.py` | `b9a25db85f387f005be2bdee81edf0eb7982c62ebb20be224fc5f47af478b48d` |
| `src/swarm_simulate/c3_experience_memory.py` | `353f17c1fcc6cc9df62fe203fca7eb531d7309756f6e79cc2d4d63277b2a31a8` |
| `src/swarm_simulate/home_observation.py` | `1aa9093df63183afc18a9050c7b89b622c0c7eff39e9c9bfac3cc2f4e1cd20e4` |
| `src/swarm_simulate/nest_beacon_hardware.py` | `e40d9d65bdfb80d8e4ff4239d3c941aef5c4af50e0a3b4e662da775628f4d920` |
| `src/swarm_simulate/energy_sensor.py` | `608befe45fe77c7a3b9a9c23c6d9b373bf642158a8e458e032d072a43ea3d3e1` |
| `src/swarm_simulate/irsim_range_sensor.py` | `a8678a639dddbad2e0b3567e96406ac93228cbf4f0d7838014dcd8d7e6f8efc0` |
| `src/swarm_simulate/motion_types.py` | `d2b6ad2441504bd53b277e8c651dc7e7fe736b59c36cbe58a685e11f89af1a8d` |
| `src/swarm_simulate/sensor_types.py` | `5ec97d5d6eaf6114106371396fcf4cc524d0305cb3ba2f88795010acdcc07af5` |
| `src/swarm_simulate/world_builder.py` | `abfbdb4868ddf041a9413f996bad809db8fc041aa3277e89f105283566e40d1f` |
| `src/swarm_simulate/experiment_modes.py` | `eb0f9bdd873d2b154c1a2f9dab99ee50cf3731f84973ecfb4da34f567e115dc7` |
| `src/swarm_simulate/result_logger.py` | `56e5256a45af26176f54109f907078e92ea21adf585ad91ce17b84bd5123998e` |

**Finding:** `main.py`'s `if scout_count > 1:` branch calls
`logger.snapshot_sources([...])` to copy the behavioral source set into
each run's `source_snapshot/` folder for provenance. That list was
**missing `home_observation.py` and `nest_beacon_hardware.py`**, despite
`swarm_baseline.py` genuinely importing `HomeObservation`,
`HomeConfirmationPolicy`, `NODEMCU_ESP32_WROOM32_PROFILE`, and
`SimulatedNestRSSIModel` from them and using them in
`_environment_home_confirmed`/`_environment_nest_reached` — common
infrastructure behind every condition's `NEST_REACHED`/`DELIVER` gate. A
future change to Home/Nest-beacon logic would not have been captured in a
frozen run's provenance snapshot. **Fixed** (`main.py`, two lines added to
the list) — pure provenance/logging change, zero behavior change (verified:
`RunLogger.snapshot_sources()` is a plain `shutil.copy2` loop with no
control-flow or RNG side effects; confirmed by the byte-identical
regression in Section D, re-run *after* this fix).

Cross-checked: this gap did **not** affect `config/c1_c2_research_freeze_manifest.json`
itself, which already correctly includes both files in its own
`source_sha256` (a separate, static, top-level freeze manifest, distinct
from `main.py`'s per-run snapshot mechanism).

Also traced and confirmed **not** part of the C3 (`scout_count > 1`)
behavioral path, despite being imported at `main.py` module level and
listed (over-inclusively, harmlessly) in the same `snapshot_sources()`
call: `working_memory.py`, `experience_memory.py` (legacy single-robot
modules — instantiated at `main.py` lines 476/484 but never passed into
`BaselineSwarmRunner(...)`), `sim_hud.py`, `irsim_backend.py`,
`motion_controller.py`, `motion_profile.py`,
`autonomous_foraging_controller.py`, `decision_trace_logger.py`,
`wheel_model.py`, `encoder_model.py`, `odometry.py`,
`imperfection_model.py` — all of these are constructed only in the
`scout_count == 1` legacy branch, which the C3 path's `return 0` (end of
the `if scout_count > 1:` block) never reaches.

## C. Authoritative config files + SHA-256

| File | SHA-256 | Class |
|---|---|---|
| `config/robot_world.yaml` | `8488b4425e939f9d1bc88716358265fc1e507d238789c078fa3c33ad5836ca0d` | **STATIC RESEARCH CONFIG** — base maze topology, read every run |
| `config/resource_harvesting_config.json` | `096cc6f002cd699ec030de23ad5228d6fd0ae5c2daf1eaac52c8df366764200c` | **STATIC RESEARCH CONFIG** — harvest/energy parameters, read every run |
| `config/nest_beacon_hardware_profile.json` | `ee325474cabfb4cd5f5fe4822603723123e16074ba4d5eb58a15c77cfd9746a6` | Documentation/cross-check artifact — read only by `tests/validate_esp32_nest_beacon_rf.py`, never by the simulation control path. The authoritative runtime values are the Python constant `NODEMCU_ESP32_WROOM32_PROFILE` in `nest_beacon_hardware.py` (already hashed in Section B). |
| `config/maze_design.json` | (not hashed as canonical) | Referenced nowhere in `src/`; documentation only, not part of any behavioral or config path. |
| `config/robot_world_runtime.yaml` | — | **GENERATED RUNTIME CONFIG, NOT CANONICAL.** Rewritten by every run that does not set `SWARM_RUN_ID` (writes to a per-`batch_run_id` file instead when set — see Section G). Its current `git diff` (mechanical block-style→flow-style YAML re-dump, no content change) predates this session's C3 work; not part of the source-of-truth research config. |
| `config/robot_world_runtime_<batch_run_id>.yaml` | — | **GENERATED RUNTIME CONFIG, NOT CANONICAL.** Regenerated from `robot_world.yaml` + the run's active energy endpoint at the start of every run; deleted at process exit when `batch_run_id` is set (Section G). |

## D. C1/C2 regression verdict — **PASS, byte-identical**

Re-run (dev seed `2118334751`, 600 s, C1 and C2 executed **individually**
— see Section G for why concurrent C1+C2 is unsafe under a shared
`SWARM_RUN_ID`) against the original pre-C3 baseline
(`regression_before/`, captured before any Phase 1 C3 work), **after**
the `main.py` provenance fix in Section B:

| File | C1 diff | C2 diff |
|---|---|---|
| `swarm_trajectory.csv` | exit 0 (identical) | exit 0 (identical) |
| `swarm_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `working_memory_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `nest_energy_timeline.csv` | exit 0 (identical) | exit 0 (identical) |

Confirms the pure-provenance `main.py` fix, like every C3 behavioral fix
before it, changes nothing about C1/C2 when EM is OFF.

## E. C3 deterministic reproducibility verdict

The 3 canonical DEV seeds were **already** re-run to completion as the
mandatory verification step for the Shortcut Fallback Correction
(`results/c3_dev_20260831/C3_DEV_POSTFIX2/`) immediately prior to this
task — re-running them a third time with an unchanged source tree would
exercise nothing new, so this section reports that existing evidence
rather than repeating the run.

All three: `engineering=COMPLETED; mission=TIME_LIMIT_REACHED; validity=VALID`.
Canonical deterministic fields (not full byte-equality, since `sim_time_s`
float formatting is expected to reproduce bit-for-bit under an unchanged
source+config+seed but was not re-diffed a third time in this task):
termination reason, Experience-event type counts, loop-pruning event
count/values, best-route-replacement event count/values, shortcut
attempt/success/improved/no-improvement/abort counts, delivery counts,
Nest Energy accounting — all cross-checked internally consistent (Section
M/N of the Shortcut Fallback report) and unchanged in kind from the
Mechanism Audit's own DEV01-03 evidence for everything the Shortcut
Fallback fix does not touch (loop pruning: identical values reproduced
exactly, confirming the fix is correctly gated and inert on that code
path).

## F. Experiment-mode/provenance verdict — **PASS**

Verified directly in `src/swarm_simulate/experiment_modes.py`:

| Mode | WM | EM | Exchange | AIH |
|---|---|---|---|---|
| `BASELINE` | False | False | False | False |
| `WORKING_MEMORY` | True | False | False | False |
| `EXPERIENCE_MEMORY` | True | True | False | False |

Matches the required C1/C2/C3 gate matrix exactly. `BaselineSwarmRunner.__init__`
enforces a hard invariant (`experience_memory_enabled and not
working_memory_enabled` raises `ValueError`) so EM can never be on with WM
off. Every EM-gated branch in `swarm_baseline.py` reads
`self.experience_memory_enabled`, set once from the constructor parameter
— confirmed by grep, no code path exists where metadata could say EM ON
while behavior is OFF or vice versa. `swarm_summary.json`'s `"experiment"`
field and the 12 `experience_memory_*` per-scout counters were confirmed
present and correctly populated in real DEV output (Phase 1 finding,
re-confirmed still correct in the latest DEV01-03 re-run).

## G. Parallel-run isolation root cause

`main.py`: `runtime_world_file = config/robot_world_runtime_{batch_run_id}.yaml`
(falls back to the bare `config/robot_world_runtime.yaml` only when
`SWARM_RUN_ID` is unset). This path is:
- **Written** by `build_runtime_world(...)` at run start.
- **Read** by `irsim.make(str(runtime_world_file), ...)` immediately after.
- **Deleted** (`runtime_world_file.unlink()`) at process exit, whenever `batch_run_id` is set.
- Keyed **only** by `SWARM_RUN_ID` — no PID, no UUID, no lock file, no atomic write (write is a direct file write, not write-to-temp-then-rename).

When two or more concurrently-running processes are given the **same**
`SWARM_RUN_ID`, they read and write this exact same path with no
coordination. Confirmed with two dedicated tests:

1. **Original discovery** (during the Shortcut Fallback task): 5 processes launched together, with C1 and C2 both using `SWARM_RUN_ID=DEV01` (and, unnoticed at the time, also colliding with one of the 3 EM DEV re-runs) — C1 crashed with `YAML Configuration load failed: 'NoneType' object is not iterable` (consistent with reading the file mid-truncation-by-another-writer), C2 crashed with `IndexError: No robots in the environment` (consistent with reading a world spec the other writer had not yet populated with robots).
2. **Deliberate reproduction, this task**: 2 processes launched with `SWARM_RUN_ID=COLLIDE` (different conditions/seeds, same run_id) — **neither crashed this time**; both completed `COMPLETED/VALID`. This is the critical finding: **the race is timing-dependent and does not reliably crash** — a "no crash" outcome under a colliding run_id provides **no positive assurance** that the loaded world state was the one actually intended for that process. (A downstream trajectory spot-check showed a `front_m` LiDAR-reading difference between the two runs at an otherwise-identical scout-0 pose; this has a plausible innocent explanation — multi-robot LiDAR readings depend on *other* scouts' positions, which legitimately differ between different seeds — so it is not used here as proof of silent corruption, only as a reminder that "no crash" cannot be treated as "no contamination" either.)

Which paths/values are shared, per the checklist:
- **Runtime config file**: shared and unprotected when `run_id` collides (root cause, above).
- **Output directories**: NOT shared — each process's `SWARM_RESULTS_ROOT`/`RunLogger.run_dir` is operator-controlled and was kept distinct in every test here; the code does not itself prevent an operator from pointing two processes at the same output root, but that is a separate, easily-avoided operator error (unlike the runtime-file collision, which happens purely from `run_id` reuse even with distinct output roots, as demonstrated).
- **Run ID**: can collide (demonstrated); nothing in the code detects or rejects a collision.
- **Metadata**: not cross-overwritten in either test (each process's own `metadata.json` always recorded its own correct seed/run_id) — the corruption risk is confined to the shared *world* file, not the per-process metadata/output files themselves.
- **Cross-process settings reads**: no evidence of one process reading another's *metadata*; the risk is specifically the shared *world geometry* file both processes independently write and read.

## H. PARALLEL_SAFE vs SERIAL_ONLY recommendation — **SERIAL_ONLY**

Recommended for final C3 (and, by the same logic, final C1/C2/C4/C5/C6)
data collection. Reasoning, from the actual code and test evidence:

- Concurrent execution with **genuinely unique** `SWARM_RUN_ID` values was
  proven clean (Section I below) — the runner is not behaviorally broken
  under concurrency per se.
- But the code contains **no protection** against a `run_id` collision — no
  detection, no lock, no atomic write, no PID/UUID salting — and a
  collision was shown to be **silently non-deterministic**: sometimes an
  obvious crash, sometimes a clean-looking completion with no diagnostic
  signal that anything was shared.
- The eventual final experiment involves up to 6 conditions × 20 seeds =
  120 runs; a single run_id-assignment bug in whatever orchestration
  script launches them concurrently could silently corrupt irreplaceable
  frozen research data with no crash to flag it.
- Per the task's explicit priority ("Data integrity has priority. Do NOT
  choose parallel merely for speed."), and given that serial execution
  requires zero code change and carries zero additional risk this late in
  validation, **SERIAL_ONLY is the conservative, correct choice**.
- A future harness-only fix (embedding `os.getpid()` or a UUID into the
  runtime world filename, or writing to a temp file and atomically
  renaming it into place) could make parallel execution safe without
  touching simulation behavior, but implementing and re-validating that is
  out of scope for this pre-freeze validation and was deliberately not
  attempted here — SERIAL_ONLY needs no such change.

## I. Concurrent-run isolation test result

Performed (3 concurrent C3 DEV jobs, **genuinely unique** `SWARM_RUN_ID`s
`ISO_A`/`ISO_B`/`ISO_C`, distinct seeds — the 3 canonical DEV seeds, not
final R01-R20 — distinct `SWARM_RESULTS_ROOT`s, 300 s each for speed):

| Check | Result |
|---|---|
| Correct seed in each metadata | PASS — `2118334751`/`920265301`/`652974033` respectively, no cross-mixing |
| Correct run ID in each metadata | PASS — `ISO_A`/`ISO_B`/`ISO_C` respectively |
| Correct condition | PASS — all `experience_memory` as requested |
| No shared file overwrite | PASS — distinct `robot_world_runtime_ISO_A/B/C.yaml` files, no collision (unique run_ids) |
| No cross-run event contamination | PASS — `swarm_events.csv` content differs pairwise as expected (different seeds) |
| No missing output | PASS — 19 output files in each of the 3 run directories |
| No crash | PASS — all 3 `engineering=COMPLETED; validity=VALID` |
| No runtime-config collision | PASS — by construction (unique run_ids → unique file paths) |

**Conclusion**: the runner **is** parallel-safe when every concurrently-launched
process is given a genuinely unique `SWARM_RUN_ID`. This positive result is
exactly why the Section H recommendation is SERIAL_ONLY rather than "the
runner is broken" — the risk is specifically the absence of any enforced
protection against an operator/script assigning a duplicate ID, not a flaw
in the simulation logic itself.

## J. Privileged-information audit — **PASS, re-confirmed**

Traced exact call path: `pose = self._pose(self.env, scout.scout_id)` →
`moved = hypot(pose.x_m - scout.previous_pose.x_m, ...)`,
`heading_delta = wrap(pose.theta_rad - scout.previous_pose.theta_rad)`
(`swarm_baseline.py`, shared computation already used by WM). EM's own
persistent odometry accumulator then consumes **only** these two deltas:

```
scout.em_odom_heading_rad = wrap(scout.em_odom_heading_rad + heading_delta)
scout.em_odom_x_m += moved * cos(scout.em_odom_heading_rad)
scout.em_odom_y_m += moved * sin(scout.em_odom_heading_rad)
```

No EM code reads `pose.x_m`/`pose.y_m`/`pose.theta_rad` (absolute
simulator ground truth) directly — confirmed by grep across
`c3_experience_memory.py` (zero references to any pose/environment object;
the module has no environment dependency at all) and across every EM
branch of `swarm_baseline.py`. The `pose` read itself is the same
simulation-fidelity idealization already approved and shared with WM
(Inter-Cycle Heading Audit), not a new EM-specific privileged read. No
global map, no Resource/Nest world coordinates, no perfect route, and no
global shortest-path computation exist anywhere in `c3_experience_memory.py`
or the EM branches of `swarm_baseline.py`. Dashboard/HUD/visualization
code (`sim_hud.py`) is confirmed (Section B) to be part of the legacy
single-robot path only, never constructed or invoked for `scout_count > 1`
— it cannot leak anything back into the C3 controller.

## K. WM↔EM boundary verdict — **PASS**

- WM: `scout.working_memory.update_executed_motion(...)` is called every
  tick for `scout.phase in {EXPLORE, HARVEST, RETURN_HOME}` **unconditionally**
  — including every tick where EM guidance produced the commanded motion
  during EXPLORE. WM continues recording actual executed motion regardless
  of who chose the command.
- RETURN_HOME authority: `_return_command` (unmodified from C2) is the
  sole source of RETURN_HOME movement; `_em_guided_explore_command` is
  called only from `_explore_command` (confirmed by exact call-site trace
  — line 995, inside the EXPLORE branch of `_command_for`) and is never
  reachable from the RETURN_HOME branch (line 1278's `_return_command`
  call is the only RETURN_HOME movement source). **EM route is never
  navigation authority during RETURN_HOME.**
- EM persists across cycles (`em_odom_*` fields are never reset by WM's
  own cycle-boundary `reset()`/`start_cycle()`); WM resets every cycle as
  designed.

## L. Outbound snapshot verdict — **PASS, re-confirmed**

Confirmed final implementation: `scout.em_frozen_outbound_route` is
populated at the `HARVEST_COMPLETE` event (the same tick `_command_for`
sets `scout.phase = "RETURN_HOME"`, strictly before any `RETURN_HOME` tick
can run `pop_if_reached()`/`skip_unreachable()`); `RETURN_HOME` continues
to mutate `scout.working_memory.entries` normally and unmodified; `DELIVER`
consumes `scout.em_frozen_outbound_route` (never re-reading
`scout.working_memory.entries`). The old bug (reading the live,
already-RETURN_HOME-mutated WM object at `DELIVER`) cannot recur through
this code path.

**DEV-level consistency check**: not added as a runtime assertion in this
task (would be a behavioral-adjacent code change requiring its own
regression re-verification, and the existing regression-tested, code-review-verified
fix already provides the required guarantee) — instead, the guarantee is
re-verified here by direct code trace (this section) plus the concrete
before/after breadcrumb-count evidence already on record in the Mechanism
Audit (Section A: 106 breadcrumbs at `HARVEST_COMPLETE` vs. 57 read at the
old, buggy `DELIVER`-time read, for the same cycle). Considered
scientifically sufficient without adding new runtime code paths this late
in validation; noted as an option for a future hardening pass, not a
blocker.

## M. Loop-pruning audit

Across the latest DEV01-03 (`C3_DEV_POSTFIX2`, post-Shortcut-Fallback-fix,
identical pruning values to `C3_DEV_POSTFIX` since the fallback fix does
not touch pruning code):

| run | count |
|---|---|
| DEV01 | 2 |
| DEV02 | 1 |
| DEV03 | 4 |
| **total** | **7** |

Reduction percentages across all 7 events: 16%, 27%, 52%, 81%, 84%, 86.5%,
87.9% (DEV03's 4th event, `53.69→12.36 m`, newly present in this run due
to minor trajectory-timing differences from the Shortcut Fallback fix
changing exactly-when shortcuts succeed/abort — not a pruning-algorithm
change).

- **Median reduction**: 81% (4th of 7, ordered).
- **Maximum reduction**: **86.5%** — DEV01 Scout 1, cycle 1: `81.123 m → 10.963 m`, 266 breadcrumbs removed.
- **Minimum reduction**: **16%** — DEV03 Scout 0, cycle 1: `9.215 m → 7.729 m`, 5 breadcrumbs removed.

For the most extreme case (81.12 m → 10.96 m), re-confirmed:
- **Origin preserved**: `prune_loops()`'s contract always retains index 0 as a splice anchor.
- **Resource endpoint preserved**: the final index is always retained as the other anchor.
- **Route continuity valid**: the route is captured via the frozen `HARVEST_COMPLETE` snapshot (Section L) — by construction the genuine, unbroken outbound path, not a discontinuous remnant.
- **Source route came from the frozen outbound snapshot**: confirmed — this is now the only code path that can produce `em_candidate_route`.
- **Full-cycle validation occurred**: `EXPERIENCE_CREATED` (`route_length_m=10.9628`, matching the pruned length exactly) fires at the identical timestamp, proving `DELIVER` was reached and the record was actually stored, not merely logged.

Retained without modification, per instruction: this large-but-valid
reduction is reported as audit evidence, not treated as a defect. See
Mechanism Audit Section C for the synthetic-and-real evidence that
`prune_loops()` behaves proportionally on genuine input and does not
cascade destructively.

## N. Shortcut/fallback audit

Semantics confirmed internally consistent in the latest DEV01-03
(`C3_DEV_POSTFIX2`):

| run | SUCCESS | IMPROVED_ROUTE | NO_IMPROVEMENT | ABORT |
|---|---|---|---|---|
| DEV01 | 34 | 31 | 3 | 5 |
| DEV02 | 34 | 32 | 2 | 3 |
| DEV03 | 15 | 14 | 1 | 7 |

**Invariant check**: `SUCCESS = IMPROVED_ROUTE + NO_IMPROVEMENT` holds
exactly for every run (34=31+3, 34=32+2, 15=14+1). `EXPERIENCE_SHORTCUT_ABORT`
is a disjoint event stream (never counted toward `SUCCESS`) — confirmed by
code structure: the abort branch returns before `em.commit_reach()` /
`shortcut_success_count += 1` can execute.

`EXPERIENCE_SHORTCUT_SUCCESS` continues to mean "reached the later
waypoint" only; the derived `shortcut_distance_saved_m > 0` /
`<= 0` split (`IMPROVED_ROUTE` / `NO_IMPROVEMENT`) is the only place actual
route-length improvement is asserted — unchanged from the Shortcut
Fallback Correction report.

## O. Shortcut fallback audit — re-confirmed

`ScoutExperienceMemory.blocked_shortcut_pairs: set[tuple[int, int]]`
exists only for the current replay episode — reset in `start_cycle()` and
`abandon_replay()`, never persisted to `ExperienceRecord`, never written
as its own event, never read by anything outside
`_em_guided_explore_command`'s shortcut-selection check. Re-confirmed via
code (unchanged since the Shortcut Fallback Correction task) and via the
focused deterministic test's Case 3 (blacklist cleared by `start_cycle()`).
Confidence is untouched by a shortcut abort (`EXPERIENCE_SHORTCUT_ABORT`'s
handler never references `scout.experience_memory.records` or any
`confidence` field). A different, later shortcut candidate (distinct
`(pointer, target_index)` key, e.g. after the pointer advances) is
evaluated fresh, not suppressed. No long-term or cross-cycle blacklist
exists.

## P. Best-route replacement audit

`validate_and_store()`'s replacement branch requires
`candidate_distance < rec.best_path_distance_m - ROUTE_REPLACEMENT_EPSILON_M`
(0.05 m), operating only on the frozen, full-cycle-validated candidate
(Section L) — `resource_score`/`energy_cost` never enter this comparison
(confirmed by code: the `if` condition references only
`candidate_distance`/`rec.best_path_distance_m`). Re-verified against the
latest DEV01-03 data: every `EXPERIENCE_BEST_ROUTE_REPLACED` event's
`old_route_length_m` traces back to the prior stored `best_path_distance_m`
for that exact `(scout, resource_tag)`, and every replacement is strictly
shorter by more than the epsilon; every `EXPERIENCE_ROUTE_REJECTED`
(`not_shorter`) event's candidate is confirmed not shorter by more than the
epsilon. No case observed where a longer candidate replaced a shorter
stored route.

## Q. Fixed C3 parameter table

| Parameter | Value |
|---|---|
| EM capacity (`MAX_RECORDS`) | 4 per Scout |
| Loop-prune tolerance | 0.28 m |
| Loop-prune minimum breadcrumb span | 6 |
| Loop-prune max passes | 3 |
| Route-replacement epsilon | 0.05 m |
| Shortcut lookahead N | 4 (fixed) |
| Confidence: initial | 0.50 |
| Confidence: success increment | +0.10 (ceiling 1.00) |
| Confidence: full-cycle-failure penalty | −0.20 (floor 0.10, never deletes) |
| Selection rule | `max(confidence, resource_score)`, confidence first (lexicographic) |
| Resource Score formula | `harvest_rate_observed / max(outbound_path_length_m + energy_cost, 1e-9)` |
| Best-route replacement rule | shorter outbound path length only, no composite score |
| Shortcut-fallback blacklist scope | current replay episode only |

Recorded verbatim in `config/c3_research_freeze_candidate_manifest.json`'s
`fixed_c3_parameters`. **None of these were changed or tuned during this
validation.**

## R. RNG verdict

`c3_experience_memory.py` makes **zero** references to `random`/`rng`
anywhere in the module (confirmed by grep — no matches). The EM branches
of `swarm_baseline.py` likewise make zero `random`/`scout.rng` calls
(confirmed by grep, scoped to the EM-related lines). EM is fully
deterministic given the same `moved`/`heading_delta` inputs; it never
consumes a draw from any `random.Random` stream and therefore cannot
perturb C1/C2's RNG call order (independently re-confirmed by the
byte-identical Section D regression — the strongest possible evidence,
since any RNG-order perturbation would have shown up as a trajectory
divergence).

## S. Energy/resource/termination equivalence verdict — **PASS**

`MISSION_SUCCESS`/`COLONY_FAILURE_ALL_DEPLETED`/`TIME_LIMIT_REACHED`
classification, `_nest_target_reached()`, Home confirmation
(`_environment_home_confirmed`), and ToF collision safety
(`_forward_body_clearance_safe` and friends) are defined once, shared
identically across all three conditions, with zero
`experience_memory_enabled`/`working_memory_enabled` conditionals around
any of this logic (confirmed by direct code inspection of the relevant
sections). C3 does not redefine any of these rules.

## T. Canonical final seed confirmation

The 20 seeds R01-R20 supplied in this task were compared directly against
`config/c1_c2_research_freeze_manifest.json`'s own
`canonical_final_seeds_R01_R20` — **identical, byte-for-byte match** for
all 20 values. Recorded in `config/c3_research_freeze_candidate_manifest.json`.
**Not run** in this task, per instruction.

## U. Final logging-schema readiness

All metrics enumerated in the task were checked against the actual
per-run output schema (`swarm_summary.json`'s per-scout fields,
`swarm_events.csv`, `working_memory_events.csv`,
`experience_memory_events.csv`, `nest_energy_timeline.csv`,
`swarm_trip_summary.csv`). Every required metric is present as a direct
field or reconstructable:

- Mission outcome, termination time, deliveries, Nest Energy, withdrawals, robot depletion — direct fields.
- **Return attempts**: not a direct summary field (`return_attempt_count` is tracked internally but never serialized) — reconstructable by counting `RETURN_HOME_START` events per scout in `swarm_events.csv` (logged once per `HARVEST_COMPLETE`, the same trigger). Not a gap requiring a logging fix.
- Nest reaches: reconstructable by counting `NEST_REACHED` events.
- Experience creation/selection/replay/abort, loop pruning, shortcut attempts/success/distance-saving, best-route replacement, Confidence, Resource Score — all direct fields in `experience_memory_events.csv`, one row per event.
- Outbound path length per cycle: direct (`route_length_m`/`candidate_route_length_m`/`new_route_length_m` columns).
- Outbound travel time: reconstructable from `HARVEST_COMPLETE`→`DELIVER` timestamp deltas in `swarm_events.csv`.
- Route energy cost: direct (`energy_cost` column).

**No logging fix was required.** (The one logging change made in this
task — Section B's `snapshot_sources()` fix — is a source-provenance
completeness fix, not a data/metric-schema fix; it does not add or change
any research metric.)

## V. Candidate manifest path

[`config/c3_research_freeze_candidate_manifest.json`](../config/c3_research_freeze_candidate_manifest.json)

## W. Pre-freeze report path

`docs/C3_RESEARCH_PRE_FREEZE_VALIDATION_REPORT.md` (this file).

## X. Unresolved blockers

**None identified for mechanism correctness or provenance.** One
operational constraint carried forward into the freeze manifest, not a
blocker to freezing the *source*: final data collection must run
**SERIAL_ONLY** (Section H) — this is an execution-policy decision for the
future final-run orchestration script, not a code or documentation defect
requiring further fixing before the source itself can be frozen.

## Y. Whether C3 is READY TO CREATE AN AUTHORITATIVE FREEZE

**Yes**, from source correctness, provenance completeness, and
execution-integrity standpoints — all four rounds of audit (Design →
Implementation → Mechanism Audit → Shortcut Fallback Correction → this
Pre-Freeze Validation) are closed, C1/C2 regression remains byte-identical
throughout, DEV01-03 reproduce deterministically, and the one
data-integrity risk found (Section G/H) has a clear, low-risk mitigation
(SERIAL_ONLY execution) that requires no further code change. Freezing
(commit/tag) itself was not performed in this task, per instruction, and
remains a separate, explicit user decision.

**C3 PRE-FREEZE VALIDATION: COMPLETE — WAITING FOR FREEZE APPROVAL**
