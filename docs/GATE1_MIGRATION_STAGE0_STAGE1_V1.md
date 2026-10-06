# Gate 1 migration — Stage 0 and Stage 1 V1

Date: 2026-10-06. Historical HEAD: c6f80ba6578722d0a673161acd93d142cd987805. Engineering fixtures only, NOT RESEARCH DATA.

**Gate 1 remains PROVISIONAL. Gate 2 remains FROZEN for simulation architecture. Gate 3 remains NOT STARTED.** Stage 0 characterization and the Stage 1 private synthesis/immutable projection are implemented. Full portable task-controller extraction is not claimed. Stages 2–6, proposal/commit, accounting extraction, recovery integration, WM/EM migration, traffic and condition implementation are not performed.

Authoritative references: [migration audit](GATE1_HISTORICAL_GT_MIGRATION_AUDIT_V1.md), [temporal/contact contract](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md), [architecture gates](SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md), [observation boundary](SWARM_OBSERVATION_BOUNDARY_V1.md). [Machine-readable evidence](gate1_migration_stage0_stage1_v1_evidence.json) contains configuration, source checkpoints, tests, hashes and repository status.

## Stage 0 reference characterization

The historical runner was characterized before its source was edited. Two clean runs, reference03/reference04, use distinct artifact directories and are byte-identical. Earlier reference01/reference02 also matched, but their artifact directory was shared; they are not used as the clean reproducibility pair. A first incomplete characterization exposed a set-serialization omission in the new harness; it was fixed before the accepted reference. No runtime or parameter tuning was involved.

The harness records every command and action before physics, task state before/after dispatch, complete per-Scout RNG state, source binding, harvesting, payload, energy, Home/task/cycle counters and all WM/EM object state. It records physical commands and independent post-step pose/collision/stop validation separately, then final state/termination and all CSV artifacts. The next frame captures previous post-physics accounting and memory effects; final snapshots cover the final interval. Trace validation never feeds back into command selection.

| Scenario | Seed | Duration | Purpose / observed actions |
| --- | --- | --- | --- |
| local_explore | 7 | 4.0s | Forward, random turn, obstacle escape; RNG advancement and real movement. |
| harvest_delivery | 2 | 3.0s | Detection, harvest, completion, Home arrival, delivery and withdrawal. |
| target_priority | 2 | 3.0s maximum | Delivery reaches target 1; absorbing target termination at 1.3s. |
| all_depleted | 7 | 2.0s maximum | Zero initial energy; ALL_DEPLETED after 0.1s. |
| wm_cycle | 2 | 3.0s | Existing WM-enabled behavior, nonzero other-Scout movement and cycle reset. |
| em_cycle | 2 | 3.0s | Existing WM+EM-enabled behavior, persistent memory state and delivery-route snapshot. |
| source_tie | 2 | 1.0s | Two co-located eligible sources; first-source tie and acquisition identity preserved. |

These are existing runtime feature combinations, not new condition definitions. No Exchange/AIH mechanism is created.

All scenarios use the current config/robot_world.yaml via world_builder, three configured Scouts, dt=0.1s, research mission mode, three trip limit, payload target 1, capacity 3, physical energy coefficient 0.01. Non-depleted initial energy is 3 except harvest/WM/EM fixtures at 2. Ordinary nest target is 6. FAR source is (11.875,11.875), rate 0.1; HOME is (1,1), rate 0.5, or rate 1 for target_priority. Tie sources are FIRST/SECOND at (1,1), rates 0.5/0.7. Exact source lists and all sensor kwargs are recorded in evidence and traces. Exact generated world YAMLs and their SHA-256 hashes are under results/gate1_stage0_stage1_v1/reference03_artifacts/<case>/world.yaml. These deliberate engineering sources do not alter research source files.

The Stage 0 checkpoint records pre-edit main/source/config hashes, historical HEAD and Git status. Per-Scout RNG seeding remains seed +104729×ID. Reference traces contain full state, not merely a success metric; no memory path compatibility beyond these bounded scenarios is inferred.

## Stage 1 architecture and opt-in

Opt in explicitly with BaselineSwarmRunner(..., development_task_observation=True). Default is False. No main.py configuration or automatic research-mode activation was added. The engineering runner also requires --enable-prototype.

```mermaid
flowchart TD
  E[Environment: pose, source geometry, LiDAR and Home region] --> S[Private task_observation_sim synthesis]
  S --> O[Immutable Gate 1 TaskObservation]
  O --> A[Pure task_observation_boundary acceptance and Home policy]
  A --> N[Historical navigation with projected range/light arguments]
  N --> D[Existing mixed task dispatcher and accounting]
  D --> P[Historical command batch and physics]
  P --> V[Independent validation sink]
  P --> H[Known historical recovery and WM/EM feedback: later stages]
```

New pure modules import only dataclasses/math and the existing Home contract/policy; they do not import simulator, sensor backend, source registry, Experience, Exchange, AIH or condition selection. The simulation module alone imports RobotPose for private Home synthesis. Frozen Gate 2 types/modules are not extended.

Private synthesis invokes the existing raw range and energy adapters unchanged, then copies scalar values into a frozen packet. The raw snapshot, global pose, source exact distance/bearing/LOS metadata, geometry, source list and live backend are not retained in that packet or projected range facade. The navigation sensor argument is replaced with the immutable measured range values; its ray_distance method answers only the existing ±45° queries, and gives invalid/unknown for unsupported bearings. This is not a new physical channel or swept-clearance certificate.

The pure acceptance function sees only the packet, local current time and configured RSSI threshold. It owns no mutable simulator or mechanism. The historical runner still owns its environment, and its existing recovery/accounting/memory methods remain truth-capable. Therefore import closure is certified for the new boundary component, not for the entire BaselineSwarmRunner. Eliminating that remaining mixed-owner capability would require forbidden Stages 2/3/4; this task stops at projection, without claiming a fully portable controller.

## Controller-visible fields and semantics

| Contract | Fields and provenance |
| --- | --- |
| TaskObservation | Nonnegative sequence, capture time, frozen ranges/light/Home and validity. Gate 1 task boundary only. |
| LocalTaskRanges | front/left/right distances and validity, plus two immutable (distance, beam error, inside-FOV, valid) corner observations at ±45°. Values are copied from the historical local range model. |
| LocalTaskLight | detected, local acquisition endpoint_id, guidance_active, strongest_direction and solar_max. Acquisition identity remains required for current harvest binding/equality; it carries no source coordinates or registry capability. solar_max is retained for existing local sensor logging. |
| HomeObservation | Existing nest_presence and scalar RSSI. Simulator presence is explicitly a prototype abstraction, not established hardware. |
| TaskObservationAcceptance | usable, home_confirmed, reason; output of pure validation and unchanged HomeConfirmationPolicy. |

All nested values are immutable scalars/tuples/frozen dataclasses. There is no pose/x/y/theta, global map, collision flag, backend, callback or source registry. No internal energy or rate field is invented: energy/accounting extraction belongs to Stage 2.

A usable frame requires finite values, valid cardinal/corner observations, nonnegative distances/errors, bounded solar value, valid acquisition identity when detected, exact current synchronous capture time and correctly typed Home/RSSI data. Missing raw range/light produces no packet. Missing/invalid/stale/malformed packet returns zero motion with TASK_OBSERVATION_UNAVAILABLE before task/RNG mutation; no raw-pose fallback is attempted. RSSI None is an existing valid missing-radio observation: Home confirmation is false, not inferred from pose. Unsupported corner queries return invalid, not clear. This synchronous-frame check does not promise asynchronous temporal movement authorization or replace Gate 2.

## Home and scientific invariants

Boot, Return arrival, depleted restoration and payload-at-Home depletion exception use environment-private Home synthesis in the opted-in path, then the existing HomeConfirmationPolicy. Region radius/center, beacon propagation, threshold and presence AND RSSI rule are unchanged. Depletion/recharge arithmetic and ordering are untouched. Stage 1 preserves Home semantics without accounting extraction, as demonstrated by parity and existing Home/termination tests.

Existing source adapters remain unchanged: activity, aggregation, LOS, thresholds, acquisition eligibility and nearest eligible source/tie selection are identical. The HARVEST branch still directly looks up endpoint existence/rate/identity: a known Stage 2 mixed-owner dependency, deliberately not extracted. Stage 1 does not rank or navigate using exact source metadata.

Energy still uses the historical actual-body travel plus 0.07×absolute yaw formula, not encoders; capacity, coefficient, depletion and Nest withdrawals remain unchanged. Mission target priority/all-depleted/time limits are unchanged. WM/EM inputs remain historical true motion, including unsigned reverse handling and WM ignoring negative movement; no signed-motion fix or frame migration was made. Condition flags, seed sets, RNG draw order, sources and update order are unchanged. All pre-existing main/source/config files except the authorized runner edit match the pre-edit checkpoint.

## Poison/information-boundary results

10 checks PASS in tests/validate_task_observation_boundary.py:

- Current valid frame accepted; unchanged Home presence AND RSSI rule.
- Same visible frame under contradictory independent pose/collision/validator records yields identical acceptance.
- Recursive field inspection finds only immutable scalar values, with no truth-rich capability; nested mutation attempts fail.
- Invalid/missing/stale/NaN/incorrectly typed evidence fails closed.
- Pure boundary import closure contains no simulator/backend/mechanisms.
- Real Stage 1 Explore dispatch and Return Home confirmation accept a fixed packet while supplied backend/source registry objects raise on any access. Clock-only environment exposes time/dt and raises for robot/geometry access. Commands and task-state hashes match across trials.
- Missing packet in the real dispatcher returns zero and preserves serialized Scout/RNG state; missing raw range/light has no synthesis fallback.

Poison evidence applies to the new packet/component and the tested navigation/Home paths. It does not falsely certify HARVEST registry lookup, recovery collision access, or WM/EM transitive truth provenance. Those remain enumerated below.

## Parity and exact hashes

All five accepted aggregate behavioral traces are byte-identical:

```text
reference03.json
reference04.json
default01.json
stage101.json
stage102.json
SHA256 4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919
```

Paths are under results/gate1_stage0_stage1_v1/. Trace includes commands, task/RNG/memory/accounting state, validation and CSV contents. Only nonbehavioral run label/path metadata is normalized; simulator console timestamps are not trace data. Default remains available as the historical reference. No valid-fixture divergence, parameter tuning or unexplained difference exists. Invalid observations intentionally stop instead of using historical placeholders: an expected boundary difference outside valid-frame parity. No claim is made that invalid-input semantics preserve historical behavior.

Reproduce using .venv/Scripts/python.exe -B tests/validate_gate1_stage0_stage1.py --enable-prototype --mode reference|default|stage1 --output results/gate1_stage0_stage1_v1/<unique-name>.json. Use distinct output stems for independent artifact directories. Exact commands/configuration/hashes are in the evidence JSON. The reference runner remains the opt-in-disabled path; source hashes distinguish the pre-edit reference from future runs.

## Regression and frozen Gate 2 verification

Six existing suites PASS: runtime interfaces, condition isolation, Home confirmation (15 checks), C1 energy accounting, C1 all-depleted termination and Baseline target termination. No test logic was patched to obtain parity.

Frozen behavior suites PASS and produce the same SHA-256 evidence as the frozen checkpoint:

| Suite | Result | SHA-256 |
| --- | --- | --- |
| Temporal/contact | 39 cases, two guarded physics episodes, zero false-safe, 13 conservative blocks | b55781519a684938aa189e19761a299e660a70e605c785071ad9ece126fa587a |
| Lifecycle | 25 checks | 655f883c28b16c9d0155b0969a7746dcac63c37ae2824d0b1f5db4a019fb463a |
| Spatial | 18 cases, 14 checks, zero false-safe, four conservative blocks | c63c21cc036f6b2968a05f79c97da4aa6da980dd997362b606c17e936a8932f0 |
| Physical boundary | 12 scenarios, 10 checks and two regressions | ef08e67925eeaf0d55012840d9131bd2639c298bf9f2d2c80bd59ed42ab79dac |

All frozen development source/test hashes match recovery_temporal_contact_v1_evidence.json. No frozen behavior/public contract changed. The architecture suite returns exit 1: 16 checks pass, and historical_main_source_config_unchanged fails solely because swarm_baseline.py was intentionally edited for this authorized stage. This is an **expected boundary difference**, not a Gate 2 defect or a fully passing suite. Exact failure is retained at results/gate1_stage0_stage1_v1/gate2_architecture.json. The old assertion and prior evidence were preserved; they were not relaxed or overwritten as a new freeze claim.

## Remaining C-class leaks and stop boundary

| Audit item | Current Stage 1 state / proper later owner |
| --- | --- |
| C1/C2/C5/C6 raw Home predicate | Opted-in policy receives HomeObservation; environment synthesis owns pose. Historical default intentionally remains. Ledger/task ownership remains Stage 2/3. |
| C3 pose-rich range/light arguments | Removed from opted-in navigation arguments; private adapters still synthesize them. Whole runner environment capability remains, pending ownership extraction. |
| C4 HARVEST source registry/rate | Unchanged mixed accounting dispatcher, Stage 2. |
| C7/C8/C9/C10 true moved/turned, recovery progress/collision/no-progress | Unchanged historical feedback/recovery, Stage 4; no frozen guard wiring. |
| A8 controller clears physics contact/stop latch | Unchanged coupling; future backend responsibility at Stage 4. |
| C11 WM true heading/unsigned movement | Unchanged, Stage 5 compatibility review. |
| C12 EM persistent truth odometry/frame | Unchanged, Stage 6 compatibility review. |
| Proposal/task mutations before command and event side effects | Unchanged; Stage 3 must separate proposal/commit before future guard interception. |

Physical energy and independent validation legitimately retain truth. They have not been moved into new owners or falsely relabeled as local movement sensing. Complete Gate 1 closure remains blocked on those later responsibilities. No genuine Gate 2 defect was found, and no later stage was started.

## Files changed and diff summary

Runtime edit: src/swarm_simulate/swarm_baseline.py adds a default-off constructor opt-in, private composition helpers, projected range/light arguments and Home evidence routing. Source/accounting/navigation policies remain otherwise unchanged.

Added: task_observation_types.py, task_observation_boundary.py and task_observation_sim.py; characterization and poison tests; this report and machine-readable evidence. Existing tests and frozen files are unchanged. The tracked runtime YAML diff predates this task and was preserved. No main/config/seed/policy/memory/condition change, commit/tag/merge or performance tuning.

Full git status --short and tracked diff summary follow as an exact final snapshot; the evidence JSON duplicates them.

Verified 206 protected historical hashes; only the explicitly authorized runner source differs. Frozen hashes all match. git diff --check passes.

```text
 config/robot_world_runtime.yaml      | 168 +++++++----------------------------
 src/swarm_simulate/swarm_baseline.py |  49 ++++++++--
 2 files changed, 77 insertions(+), 140 deletions(-)
```

```text
 M config/robot_world_runtime.yaml
 M src/swarm_simulate/swarm_baseline.py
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
?? docs/GATE1_MIGRATION_STAGE0_STAGE1_V1.md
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
?? docs/gate1_migration_stage0_stage1_v1_evidence.json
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
?? src/swarm_simulate/task_observation_boundary.py
?? src/swarm_simulate/task_observation_sim.py
?? src/swarm_simulate/task_observation_types.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_gate1_stage0_stage1.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_recovery_temporal_contact.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
?? tests/validate_task_observation_boundary.py
```
