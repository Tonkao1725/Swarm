# Gate 1 historical ground-truth migration audit V1

Date: 2026-10-06. Audit only, historical HEAD c6f80ba. **Gate 1 PROVISIONAL; Gate 2 FROZEN for simulation architecture; Gate 3 NOT STARTED.** No runtime, configuration, frozen behavior, memory, policy, condition or seed modifications. This document is a future migration plan, not authorization to implement it.

Authoritative current boundaries: [temporal/contact contract](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md), [architecture gates](SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md), [lifecycle](RECOVERY_EPISODE_LIFECYCLE_V1.md), [observation boundary](SWARM_OBSERVATION_BOUNDARY_V1.md). Older provisional statements are historical where explicitly superseded. Encoder-equivalence claims cannot justify actual body displacement under slip.

## Scope and method

Read the entire BaselineSwarmRunner decision loop and helper dependency paths, range adapter, energy sensor, Home observation/policy and WM motion consumer. Inventory covers active simulator reads and their transitive consumers in this runner, including initialization, pre-command maintenance, post-physics feedback and events. Classification is per use, not per producer: a single pose sample can have A/B/C consumers. Line references are to current files; future edits can shift them.

A = PHYSICS, including environment-owned sensor synthesis and physical resource/energy services. B = VALIDATION/LOGGING, never navigation feedback. C = CONTROLLER LEAK, including truth-rich capability exposure even where some fields are currently unused. Environment-synthesized local measurements are allowed only through an explicit local abstraction: hiding unrestricted geometry in a boolean does not establish physical sensing. No whole-repository absence claim is made about other runners.

## Decision path

```mermaid
flowchart TD
  S[Simulator pose, geometry, collision and environment ledger] --> O[Range and light synthesis plus Home predicate]
  O --> P[Pre-command depletion and recharge]
  P --> T[_command_for: task and navigation mutations]
  T --> R[Historical recovery and turn primitives]
  R --> C[Command batch]
  C --> F[env.step: physics]
  F --> D[True moved and heading delta]
  D --> E[Energy ledger: environment physics]
  D --> L[Recovery verification and no-progress trigger: leaks]
  D --> M[WM and EM odometry: leaks]
  E --> N[Later depletion, recharge and mission predicates]
  M --> T
  L --> R
  D --> V[Trajectory, coverage and validity reporting]
  T --> X[Post-step harvest/delivery event effects and EM snapshots]
  X --> T
```

Future boundary: environment synthesis → pose-free local observations → side-effect-free proposal → frozen guard → application recheck → physics/accounting → authorized task commit → fresh local observation. Independent truth validation is a parallel sink. Guard terminal completion is not resource/Home/task success.

## Complete read/use inventory

`SB` means src/swarm_simulate/swarm_baseline.py; other paths below are in the same directory. These rows enumerate active read sites and shared consumers rather than duplicating every scalar reference in CSV formatting.

| ID | Site / truth or capability | Class and downstream use |
| --- | --- | --- |
| A1 | SB __init__ 396–433, _home_center 546, _SCOUT_START_STATES and _ROBOT_RADIUS_M | A environment setup: Home center/region and RSSI threshold. Shared deployment parameters, no per-tick bearing navigation. Must not migrate to an inferred home vector. |
| A2 | SB _add_scouts 463–479, env.robot_list[0]._state, create_robot/add_objects | A spawn/physics; preserve placement/order/body shape. |
| A3 | SB _pose 542–544 reads robot _state | Mixed producer; consumers classified individually below. Never expose this function or returned global RobotPose to portable control. |
| A4 | irsim_range_sensor.py _pose 73–78, _scan/cache 141–147 and read 352–353 | A local ray synthesis and timestamp, C global pose in returned snapshot. Live env/sensor capability remains available to controller; narrow it. |
| A5 | energy_sensor.py _read_one 224–353: source coordinates, exact distance/bearing, ray LOS, thresholds; read 370–402: all-source aggregation and nearest eligible source tie selection | A source/light/acquisition synthesis under existing model. Do not change aggregation, LOS, threshold, eligibility or nearest-source tie rule. Rich returned exact metadata is C boundary exposure; no direct runner steering from exact distance/bearing found. |
| A6 | SB ESP32NestBeaconModel.sample 262–264 | A RSSI synthesis from source/body distance. Scalar RSSI cannot be reinterpreted as bearing. |
| C1 | SB _environment_home_confirmed 598–604; caller _environment_nest_reached 1241 | C dispatcher accepts global pose and performs region query before task decisions. Smallest boundary change is environment-owned synthesis → existing HomeObservation → unchanged policy. Physical presence is still a declared simulation abstraction. |
| C2 | SB run 1421–1455: initial _pose, Home test | C boot authorization depends on raw pose through C1; initial previous_pose also seeds later true feedback. Boot check must use existing HomeObservation; validation can retain initial truth. |
| C3 | SB _command_for 1247–1248 snapshot.pose and live sensor | C pose/global capability crosses controller boundary to resource synthesis; local ranges/light themselves are permitted. Split synthesis before dispatch; project only consumed local fields. |
| C4 | SB _command_for 1254–1259 endpoint lookup, source rate/existence/identity | A physical harvest service entangled with C task dispatcher. Rate/existence and endpoint identity equality affect HARVEST_PAUSED/progress. Move exact source lookup/accounting to environment owner; controller must not inspect the source registry. |
| C5 | SB _command_for 1274 Home pose predicate | C RETURN_HOME → DELIVER; replace by locally represented Home confirmation, not guard completion. |
| C6 | SB _depleted_scout_can_be_restored 1330–1333; run 1510 and 1517–1546 | Mixed: C raw pose used to select depletion exception/restart; A fixed recharge service and nest ledger; mission termination consumer 1340–1349 is environment authority. Separate local Home predicate from physical eligibility; preserve zero-energy payload-at-Home exception and recharge exactly. |
| A7 | SB run 1558–1559 env.objects index, robot list and env.step | A routing command to physical body and integration. No robot gets global scheduling/other-body list. |
| C7 | SB run 1562–1564,1676,1696 previous_pose/current pose → hypot moved, turned and signed yaw | Mixed producer: C recovery/no-progress/WM/EM below; A energy accounting; B trajectory/coverage/trip metrics. True moved is unsigned and cannot represent reverse execution. |
| C8 | SB run 1591–1627 recovery_translation_m, absolute rotation, departure/episode reset | C true progress influences completion, retry, departure and episode-count reset. Replace whole recovery owner with frozen guard; do not merely rename these scalars. |
| C9 | SB _recovery_physically_succeeded 741–746 reads robot.collision/stop_flag | C exact simulator obstruction gates success and retry/failure. Replace local contact/clearance, signed BodyMotion and guard verification. |
| A8 | SB _contact_recovery_command 714–716 clears stop_flag/collision_flag | A actuator/physics mutation currently performed inside controller. Not a sensing read. Move to backend admissibility only, never fabricate local clear or success from cleared flags. Collision must still be enforced. |
| B1 | SB run 1630–1637 reads collision/stop into recovery_failure_detail | B diagnostic values, branch already decided by C9. Keep truth in independent validation detail, not an input to retry/task policy. |
| C10 | SB run 1646–1672 true moved/turned → contact_stall_steps → recovery/CONTACT_STALLED | C stuck trigger, retry budget, phase and eventual failure outcome. Replace with observed execution/contact plus guard; no wheel counts as body progress. |
| C11 | SB run 1683–1686 → c2_working_memory.py update_executed_motion 66–80 | C truth-derived heading/path → waypoint reach/pop, skip/escape and return heading in SB _return_command 1063–1216; also EM exploration consumes WM coordinates. Local module imports do not remove input leak. |
| C12 | SB run 1693–1695 EM persistent SE2 accumulator; delivery/reset 1850–1879 route storage/transforms | C truth increments indirectly affect future replay origin, transformed route, selection/reach/loop pruning. Must preserve persistent versus cycle-local frames explicitly. |
| B2 | SB run 1575 → em_shortcut_travelled_m; _em_guided_explore_command 811–839 | B current true travel affects improved-route diagnostic count/events only. Actual commit_reach happens regardless of distance_saved sign. No route ranking/acceptance branch from this counter was found. Keep metric separate from controller, unlike C11/C12 route coordinates. |
| A9 | SB run 1579–1588 true travel + 0.07 × absolute yaw, coefficient and internal energy | A physical energy formula, with downstream depletion/EM energy score. This is intentionally an environment ledger, not an encoder sensor. Replacing input with wheel slip distance would change scientific energy model and is prohibited. Publish only own internal energy/accounting result to task owner. |
| B3 | SB _record_physical_stationary_rotation 624–642; run 1642; summary 1964–1984 | B engineering validity diagnostic. Flag affects final experimental_validity, not movement or loop termination. Keep independent; do not feed back as stuck detection. |
| B4 | SB graphics 492–497 and 524; run coverage 1699, trajectory 1701–1708, distances 1674–1675 and trip records 1284 | B rendering/source markers/global trajectory/coverage/physical trip distance. Keep separate, including trip distance copied into log rows. |
| B5 | SB event source active_endpoint 1731, post-step truth flags, _termination_state_snapshot and final summary | B reporting; event location does not imply whole event handler is logging-only. Delivery ledger and EM snapshot mutations below are A/C task consumers, not passive logs. |
| A10 | SB env.step_time 351/356/615/622/761/1259/1264/1484 and env.time event/phase times | A configured control interval and local-clock representation; not spatial truth. Replace environment capability with identical local clock/config values. Preserve rounding and step budgets. |
| A11 | SB nest_energy predicates 1336–1350/1494/1929/1939, withdrawal and delivery 1791–1838 | A environment/mission authority; global colony ledger is not a portable robot navigation input. Preserve target priority, all-depleted with recharge possibility, time horizon and energy conservation. |

No active true-home-vector navigation: _retired_return_policy 1048 returns None. No peer-pose/global map steering read was found in explore/return/EM helpers beyond the enumerated provenance paths. Local sensor ray_distance calls at 764 are observed relative bearings, not world-map planning; their sparse coverage cannot certify a full swept body. Reading.detected, guidance_active and strongest_direction are current local-light inputs; endpoint_id is environment acquisition identity, not a remote route destination. Exact EnergyReading distance/bearing/LOS fields are not directly consumed by historical navigation but must not cross its future whitelist.

## Controller-leak migration map and owners

| Leak IDs | Smallest future replacement / owner | Dependencies and blocker |
| --- | --- | --- |
| C1,C2,C5,C6 | Existing HomeObservation/HomeConfirmationPolicy; simulator HomeAdapter owns pose/region/RSSI synthesis; environment owns recharge/mission predicates | Boot/arrival/depletion/delivery share one canonical Home result. Existing interface available; hardware presence TBD, not a new Gate 2 defect. Missing-presence validity/fail-closed composition must be specified for Gate 1 without pretending bool is hardware evidence. |
| C3 and exposed A4/A5 metadata | Observation composer invokes raw adapters privately; task gets scalar ranges/validity, light values/category/acquisition and clock | Existing Gate 1 field definitions and Gate 2 LocalObservation available, but no implemented immutable task-light/acquisition/internal-energy packet with freshness/validity binding. **BLOCKER:** specify a narrow projection/composition contract before portable task extraction; do not extend frozen recovery types with task/source metadata. No sensor invention is necessary. |
| C4 | Environment harvest/accounting service owns source lookup/rate/eligibility, returns observed acquisition and applied transaction result | Source identity equality cannot simply be deleted; preserve pause/retarget semantics and timing. **BLOCKER:** environment transaction acknowledgment/commit boundary is not currently implemented/fully specified. It is an accounting interface, not new sensing. |
| C7,C8,C9,C10 | Existing signed BodyMotion, local contact/coverage assessments, CommonNavigationRecoveryGuard and application recheck | Frozen interfaces represent required recovery data. Replace historical retry/completion owner as a whole; old 3mm/10° and retry/departure rules differ from frozen 0.10m/π/4 semantics. Historical compatibility cannot be assumed; development opt-in and explicit behavioral differences required. |
| A8 controller coupling | Backend command application owns latch admissibility | Test collision enforcement and stopping; never convert latch clearing to clearance observation. |
| C11 | BodyMotion inputs through a separately reviewed WM compatibility adapter | **BLOCKER:** WM ignores moved_m ≤ 1e-9; unsigned hypot maps reverse as forward; lateral motion and integration ordering differ. No silent abs/sign patch, no migration until targeted frame/sign compatibility proven. |
| C12 | Same locally estimated motion through separately reviewed persistent EM frame adapter | **BLOCKER:** persistent SE2 frame, route transform/prune and cycle-local WM origin compatibility; preserving reverse/lateral/yaw requires explicit semantics review. Do not change Experience behavior during recovery wiring. |
| A9/A11 cross-owner access | Environment keeps physical energy and colony mission ledger; portable task sees own energy/status only | Global nest energy remains mission/maintenance authority, not a strategy input. Preserve current formula and ordering; do not charge wheel spin instead of body motion. |

BodyMotion gives local signed increments; it is not an absolute world heading or initialized global pose. No new recovery sensor/interface is required. Task/accounting composition gaps are Gate 1 blockers, not defects in frozen Gate 2. The audit found no genuine Gate 2 contract defect and makes no frozen-code change.

## Exact safe interception and transaction order

The decisive current boundary is run line 1550, **before** _command_for at 1551. A guard after that call is too late. Pre-command depletion/Home/recharge at 1504–1546 must also be split into environment maintenance versus authorized task transition, rather than treated as a harmless prefix.

_command_for and helpers mutate more than phase: HARVEST quantities/elapsed/collection/return counters, resource binding, DELIVER payload/trip/cycle counters, turn_remaining, escape/recovery state, WM pop/skip and EM replay pointers/events; Explore consumes RNG and records resource detection. Post-step handlers freeze outbound WM routes at HARVEST_COMPLETE, transfer nest energy at DELIVER, withdraw/restart and store/select EM routes. Discarding only the returned movement does not undo any of this.

Proposed future sequence, not implemented:

1. Environment supervisor applies absorbing mission checks and mandatory physics/energy maintenance using existing policy. Synthesize one immutable, sequence-bound local sensing frame; truth remains private.
2. If guard episode/terminal/handoff already owns motion, bypass task planner completely. Otherwise evaluate intent against isolated task/RNG/memory proposal state, producing a command plus pending task changes/events. Do not mutate live mechanism objects or consume live RNG yet.
3. Guard decides and executor performs final application authorization. Only the final result can permit a pending task transaction; non-pass-through or false permission discards proposal and leaves live task/resource/WM/EM/RNG state unchanged. Recovery owns its own per-robot state.
4. Execute authorized physical command; always apply existing physical energy consumption/mandatory depletion and environment time, even while task is suspended. Body sensing includes recovery motion for guard; this does not authorize feeding it into suspended task memory.
5. When explicitly permitted, commit the sequence-bound proposal exactly once and the corresponding resource/accounting event, with no intervening task/source mutation. Preserve historical per-tick source sampling, harvest dt and zero-command delivery conventions. Do not revalidate against a later source frame and accidentally change harvest physics. Ordered event handling must freeze the full outbound WM route before RETURN pops and before DELIVER clears acquisition identity.
6. Observe execution, retain encoder and body estimates independently, and route progress to only the authorized owner. Process guard status/reset separately. Log independently validated physical metrics; do not treat a changed action label as proof of a task event.

Transaction timing is a Gate 1 design/check blocker: moving previously pre-step mutations after physics can shift depletion, memory integration phase and source events unless interval/phase ownership is explicit. A detached full runner deepcopy is not a valid design: it can clone simulator capabilities and mechanism references. Specify owned proposal fields or pure routines plus explicit deltas and RNG checkpoint; stage this independently of sensor migration.

## Scientific-variable protection

No migration has been performed, so scientific-variable invariance is verified here by source hashes and read-only inspection, not a claim that an unbuilt migration passes. Future implementation must preserve:

- Source placement/activity/aggregation/LOS/acquisition/tie rules and harvest rates/payload caps, elapsed accounting and identity equality. Sources remain persistent; no relocation or tuning.
- Energy formula, coefficient, capacity, minimum tracking, depletion precedence, payload-at-Home exception, withdrawal conservation and no recharging after absorbing target completion.
- Mission target/time/trip/all-depleted priority and termination certification, including physically restorable depleted robots.
- WM cycle origin/reset/breadcrumb/pop semantics and EM persistent frame, frozen outbound route, resource binding, shortcut navigation-success versus improvement diagnostics, energy score and route ordering. Signed incompatibility requires separate approval/tests, not an incidental fix.
- Existing condition flags/definitions and disabled-mechanism behavior; no Exchange/AIH instantiation or design added. Same Common version for future conditions, not per-condition recovery patches.
- Seed files, per-scout seed +104729×ID, random draw order, source RNG, scout update order and physical command batching.

Changing truth feedback to a realistic estimate and adopting the frozen guard can alter trajectories and mission outcomes. Preserving policies is not proving identical performance. Keep historical default intact and report these differences as observation/recovery changes, without tuning scientific variables to recover results.

## Minimal future stages and rollback checkpoints

All stages require explicit future migration authorization; none executed here. Suggested additions are owners, not mandated new sensor APIs.

| Stage / one responsibility | Expected files | Invariants, required checks and rollback |
| --- | --- | --- |
| 0: characterize historical execution | New audit/regression fixtures only | Capture commands/task/RNG/source/energy/termination and memory frames on deterministic short runs. Pin hashes/config/seeds; rollback is untouched runtime. |
| 1: private synthesis and pose-free projection | swarm_baseline.py, new observation composer/task projection; reuse Home/energy/range modules without model changes | Default parity; no pose/env/rich source registry crosses control. Missing observation handling, packet sequence/freshness and validator poisoning. Opt-in off reproduces stage 0. |
| 2: isolate environment accounting | swarm_baseline.py, small environment service/composer | Rates, energy formula, Home recharge and mission priority unchanged. Golden ledger/harvest/pause/delivery/tie cases. Checkpoint before extracting task proposal. |
| 3: proposal versus commit | swarm_baseline.py and task proposal adapter only | Same unguarded commands, mutations, event timing, RNG and memory pointer sequence. Forced veto at every phase leaves task unchanged; mandatory physics remains active. Rollback to stage 2. |
| 4: wire frozen recovery opt-in | swarm_baseline.py, composition/backend only; Gate 2 frozen modules unchanged | Guard/application proof, latest packet, signed local sensing, fail-closed and terminal handoff. Different historical retry criteria explicitly documented. Re-run frozen pairs plus integration slip/contact/veto cases. Opt-in off remains parity; rollback composition alone. |
| 5: WM compatibility, separately approved | c2_working_memory adapter and runner wiring; module changes only if approved | Forward/reverse/lateral/rotation ordering, cycle boundaries, no recovery-progress contamination, breadcrumb/retrace/pop/reset. Do not proceed if semantics unresolved; checkpoint stage 4 with WM path still flagged. |
| 6: EM compatibility, separately approved | EM motion adapter/runner; c3_experience_memory only if approved | Persistent frame/cycle-local transform, reverse/slip, stored route/resource/score and shortcut diagnostics. Rollback separately from WM/recovery. |
| 7: certify complete Gate 1 closure | Boundary tests and docs; remove opt-in truth feedback only after approval | No direct/transitive truth decisions, accounting/validator separated, conditions neutral, signed compatibility and independent reproducibility. Gate 3 stays unopened pending explicit authorization. |

Stages 4–6 form a partial development migration, not a truth-free research runtime: unresolved WM/EM inputs must remain marked and cannot justify Gate 1 freeze.

## Required regression tests

Existing regression entrypoints to retain: tests/validate_runtime_interfaces.py, validate_condition_isolation.py, validate_c2_boot_home_confirmation.py, validate_c1_energy_accounting.py, validate_c1_all_depleted_termination.py, validate_baseline_termination_architecture.py, validate_experience_memory_adaptation.py and validate_resource_relocation_adaptation.py. Source/seed checks also cover main.py, experiment modes, runtime configs and research seed manifests. These tests are future requirements; the audit does not claim they were newly run.

Frozen development suites: validate_recovery_temporal_contact.py, validate_recovery_episode_lifecycle.py, validate_local_clearance_provider.py, validate_sensor_recovery_architecture.py and validate_sensor_recovery_dev.py. Preserve their version/source checkpoint and false-safe certification. Run appropriate suites after each future code stage, not just end-to-end mission scores.

New targeted integration requirements:

- Same local packets with contradictory/inaccessible simulator pose, collision and validator records produce identical proposals/guard/commits. Poison direct/transitive capabilities including sensor objects and resource registry.
- Blocked encoder motion with no body progress; signed reverse/rotation/lateral sensing; invalid/stale/time-delayed evidence; late application/replay; terminal/reset handoff; timeout and unknown contact. Every trace separates command/encoder/observation/decision/truth.
- Veto in EXPLORE/HARVEST/RETURN_HOME/DELIVER, including resource arrival, waypoint pop, shortcut attempt and cycle transition: zero task delta/RNG advance/event commit. Zero command can still be a permitted ordinary task action; do not equate zero velocity with blocked progress.
- Applied-command energy continues during suspended recovery, without unauthorized harvest/delivery/EM progression. Source identity change, simultaneous nearby eligible sources and harvest completion timing preserve environment rules.
- Home boot/arrival/payload/depletion/recharge and absent presence/RSSI; all-depleted and target-complete precedence.
- Signed WM/EM compatibility matrix, frame resets, route transforms, storage/replay and improvement-only metrics versus controller choices. Prove no double integration of post-step or completion motion.
- Deterministic paired traces and default opt-in-off historical parity, including RNG/update order and source/seed hash verification.

## Gate 1 freeze requirements

Gate 1 remains PROVISIONAL. To freeze: implement and test the private pose-free observation composer; specify task/energy/acquisition validity and accounting acknowledgment composition; isolate physical ledger/mission authority; separate proposal/commit and prove veto suspension before all task mutations; integrate frozen guard/application using local sensing; resolve separately approved WM/EM signed/frame compatibility; remove every C dependency (direct and transitive); retain truth only in declared synthesis/physics and independent validation; pass staged historical/default parity, science-policy invariance, boundary poisoning, deterministic integration and reproducibility checks. Simulation-only sensing and hardware gaps must remain explicit.

No genuine frozen Gate 2 defect was found. Gate 2 remains FROZEN within its declared simulation assumptions. Gate 3 remains NOT STARTED. The blockers are Gate 1 composition and memory migration issues; this audit stops at the document.

## Files changed, verification and repository status

Only this audit document is created in this task. No runtime tests or simulations are needed for this read-only design audit; source/hash and repository checks below verify preservation. The workspace already contains untracked development/audit files and a pre-existing tracked runtime YAML diff; none is adopted as an audit code change. Full status follows as an exact snapshot after document creation.

Verified frozen development source hashes against recovery_temporal_contact_v1_evidence.json; all unchanged. Verified 206 protected historical source/config hashes; all unchanged. No source implementation changed. git diff --check passes. Tracked diff remains the pre-existing runtime YAML change:

```text
 config/robot_world_runtime.yaml | 168 ++++++++--------------------------------
 1 file changed, 34 insertions(+), 134 deletions(-)
```

```text
 M config/robot_world_runtime.yaml
?? CLEANUP_REPORT.md
?? archive/
?? docs/C1_BASELINE_RECOVERY_MANIFEST.md
?? docs/C1_HIDDEN_HOMING_AUDIT.md
?? docs/C1_TO_C6_MODULE_BOUNDARY_AUDIT.md
?? docs/C2_WM_FINAL_BREADCRUMB_FIX_FREEZE_MANIFEST.md
?? docs/C3_FINAL_EXECUTION_PROTOCOL_V2.md
?? docs/C3_V2_FAMILIAR_ROUTE_EFFICIENCY_DESIGN_REVIEW.md
?? docs/C3_V2_FINAL_FAMILIAR_ROUTE_ARCHITECTURE_SPEC.md
?? docs/COLLISION_OBSERVABILITY_AUDIT.md
?? docs/COMMON_FREEZE_BOUNDARY_C1_C6.md
?? docs/COMMON_LOCAL_HOME_REACQUISITION_DESIGN.md
?? docs/COMMON_STATE_MACHINE_INVARIANTS.md
?? docs/CONTROLLER_OBSERVABILITY_CONTRACT.md
?? docs/CURRENT_REPO_AUDIT.md
?? docs/ENERGY_ACCOUNTING_INVARIANTS.md
?? docs/FEATURE_ISOLATION_CONTRACT.md
?? docs/FRESH_C2_ARCHITECTURE_PLAN.md
?? docs/GATE1_HISTORICAL_GT_MIGRATION_AUDIT_V1.md
?? docs/HOME_CONFIRMATION_ONLY_CONTRACT.md
?? docs/LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md
?? docs/LOCAL_ENCOUNTER_NAVIGATION_PROTOTYPE.md
?? docs/PERMANENT_REGRESSION_REGISTRY.md
?? docs/PHYSICAL_SCALE_AUDIT.md
?? docs/PHYSICS_CONTROLLER_BOUNDARY.md
?? docs/PRE_FREEZE_ARCHITECTURE_CHECKLIST.md
?? docs/R07_SE_CORNER_FIX_DECISION.md
?? docs/R07_SE_CORNER_MACRO_LIVELOCK_ROOT_CAUSE.md
?? docs/R11_RECURRENT_WALL_ESCAPE_ROOT_CAUSE.md
?? docs/RECOVERY_EPISODE_LIFECYCLE_V1.md
?? docs/RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md
?? docs/REGRESSION_INHERITANCE_PLAN_C1_C6.md
?? docs/RESEARCH_CONDITION_MATRIX.md
?? docs/RESEARCH_LOGGING_SCHEMA_C1_C6.md
?? docs/RESEARCH_VALIDITY_VERDICT_PROTOCOL.md
?? docs/RESOURCE_AND_HOME_SEMANTICS_AUDIT.md
?? docs/RNG_AND_REPRODUCIBILITY_CONTRACT.md
?? docs/RSSI_ROLE_PERMANENT_CONTRACT.md
?? docs/S03_CLASSIFICATION_AND_ROOT_CAUSE.md
?? docs/S03_MACRO_LIVELOCK_FIX_DECISION.md
?? docs/SCOUT_UPDATE_ORDER_AUDIT.md
?? docs/SENSOR_MODEL_CONTRACT.md
?? docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md
?? docs/SIMULATION_PHYSICS_AND_COLLISION_ARCHITECTURE.md
?? docs/SIMULATION_SENSOR_RECOVERY_CONTRACT_V1.md
?? docs/STATE_OWNERSHIP_AND_LIFETIME.md
?? docs/STRESS_VALIDITY_SEED_SUITE.md
?? docs/SWARM_OBSERVATION_BOUNDARY_V1.md
?? docs/TERMINATION_CERTIFICATION.md
?? docs/UNMERGED_HISTORICAL_COMMIT_CLASSIFICATION.md
?? docs/UPDATE_ORDER_FUTURE_ROBUSTNESS_CLASSIFICATION.md
?? docs/WORKTREE_HYGIENE_POLICY.md
?? docs/WORST_CASE_VIDEO_SELECTION_METHODOLOGY.md
?? docs/cleanup_audit_20261005/
?? docs/local_clearance_provider_v1_evidence.json
?? docs/recovery_episode_lifecycle_v1_evidence.json
?? docs/recovery_temporal_contact_v1_evidence.json
?? docs/sensor_recovery_architecture_v1_evidence.json
?? docs/sensor_recovery_reproducibility_v1_evidence.json
?? docs/sim_to_real_parameter_registry.json
?? docs/swarm_observation_boundary_v1_evidence.json
?? scripts/audit_controller_observability.py
?? scripts/build_final_c1_v6_advisor_package.py
?? scripts/generate_stress_seed_suite.py
?? scripts/mc_tests.py
?? scripts/oa_tests.py
?? scripts/render_canonical_c2_research_visualization.py
?? scripts/render_final_c1_representative_video.py
?? scripts/render_oa_diagnostic_video.py
?? scripts/rr_synthetic_headon.py
?? scripts/synthetic_update_order_contention_test.py
?? scripts/validate_energy_invariants.py
?? scripts/validate_false_home_deliver.py
?? scripts/validate_macro_livelock.py
?? scripts/validate_physical_bounds.py
?? scripts/validate_state_transitions.py
?? scripts/validate_termination.py
?? src/swarm_simulate/local_clearance_provider.py
?? src/swarm_simulate/local_clearance_sim.py
?? src/swarm_simulate/sensor_recovery_core.py
?? src/swarm_simulate/sensor_recovery_guard.py
?? src/swarm_simulate/sensor_recovery_sim.py
?? src/swarm_simulate/sensor_recovery_temporal.py
?? src/swarm_simulate/sensor_recovery_types.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_recovery_temporal_contact.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
```
