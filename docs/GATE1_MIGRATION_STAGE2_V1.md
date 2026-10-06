# Gate 1 migration Stage 2 V1 — environment accounting

Date: 2026-10-06. **STAGE 2 PASS — checkpoint ready.** Gate 1 remains PROVISIONAL; Gate 2 remains FROZEN for simulation architecture; Gate 3 and Gate 1 Stage 3 remain NOT STARTED. This is an opted-in engineering checkpoint, not a commit/tag or research-performance result.

Authority: [accepted Stage 0–1 checkpoint](GATE1_MIGRATION_STAGE0_STAGE1_V1.md), [migration audit](GATE1_HISTORICAL_GT_MIGRATION_AUDIT_V1.md), [frozen recovery contract](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md) and [gate ledger](SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md). [Machine-readable Stage 2 evidence](gate1_migration_stage2_v1_evidence.json) records exact commands, hashes, results, file inventory and status.

## Inspection and preserved checkpoint

Before editing, verified the current Stage 0/1 implementation hashes and frozen Gate 2 hashes, then captured the existing worktree/status/content hashes at results/gate1_stage2_v1/before.json. The worktree was already modified: runtime YAML differed, swarm_baseline.py contained Stage 1 changes, and many audit/development files were untracked. Those were treated as existing work, not new Stage 2 files. No reset/stash/delete/commit/merge was performed. Runtime YAML, previous Stage 0/1 evidence, frozen Gate 2 code/evidence, source/config/seed files and unrelated work remain preserved.

## Architecture and opt-in

Enable BaselineSwarmRunner(..., development_task_observation=True, development_environment_accounting=True). Stage 2 defaults OFF and requires Stage 1 ON; incompatible configuration raises ValueError. main.py/research configurations are unchanged.

```mermaid
flowchart TD
  E[Environment supervisor and physical simulator] --> A[EnvironmentAccounting owner]
  R[Raw range and source synthesis] --> A
  A --> O[Existing immutable Stage 1 task observation]
  O --> T[Task/navigation dispatch]
  T --> Q[Scalar AccountingRequest]
  Q --> A
  A --> K[Immutable AccountingAck]
  K --> T
  E --> P[Same physics, maintenance and mission call sites]
  P --> A
  P --> V[Independent validation and logging]
```

EnvironmentAccounting owns source lookup/current rate, privately cached authoritative acquisition eligibility, harvest ledger mutations, physical energy debit/minimum/depletion, payload release, Nest credit, withdrawal/restoration and target/all-depleted/trip/time-budget authority. The legacy runner remains storage/event supervisor; there is no second ledger or duplicate Scout state. Ownership means these operations execute in the environment service in the Stage 2 path. Existing state fields and event formatting remain at their old locations for parity and memory compatibility.

The service alone retains simulator/source handles and raw eligibility. It samples existing range/light adapters once per historical tick and returns the same Stage 1 projection. No source model, source selection/tie logic, Home region, sensor threshold or frozen Gate 2 contract was changed. The task supplies Scout ID, a whitelisted transaction operation and acquisition identity. Service checks actual bound identity, registry existence, privately observed eligibility and current synchronous frame before applying the authoritative rate.

AccountingRequest and acknowledgments contain only scalars; all are frozen, with slots. Task request operations are HARVEST and RELEASE_PAYLOAD. Unsupported/non-scalar/out-of-range requests are rejected. Results carry applied/amount/completion/time/trip-complete scalars. Physical supervisor acknowledgments carry energy before/consumed/depletion or Nest before/amount/after. They do not expose pose, geometry, collision, registry, backend, source coordinates/rate objects or arbitrary callbacks.

The task-side accounting path requires no raw source/environment handle to choose or apply accounting. The poisoning test exercises the real HARVEST branch with task registry/backend access forbidden and only local clock available. This does not claim complete portable-controller extraction: historical navigation/recovery/WM/EM still retain the later-stage truth dependencies, and the containing runner is still a mixed legacy supervisor. No new unrestricted capability is passed in a task packet or transaction result.

## Exact timing retained

| Historical phase | Stage 2 operation at the same point |
| --- | --- |
| Before command selection | Absorbing target check; mandatory depletion with payload-at-Home exception; depleted-at-Home restoration in original Scout order. |
| Per-Scout observation | Same sensor/source sampling once; current raw acquisition stays private while task receives the existing projection. |
| HARVEST dispatch, before physics | Registry/identity/eligibility check, rate × dt, payload clamp, full historical total increment and elapsed dt; scalar completion acknowledgment drives unchanged task counters/RETURN transition. |
| DELIVER dispatch, before physics | Same zero-command delivery convention; physical payload release occurs where the old payload assignments occurred. Task trip/cycle/event bookkeeping retains ordering. |
| Command batch | Same zip/update order, action IDs and one env.step command batch. |
| Post-physics | Same actual-body movement + 0.07 × abs(wrapped yaw) energy charge, minimum tracking and depletion. |
| Post-step DELIVER event | Nest credit, event logging, then withdrawal only if target remains unreached. WM/EM event ordering remains unchanged. |
| End-of-step/loop | Same target, all-depleted, trip-limit and time-budget ordering. Runner supervisor retains the old event/termination timestamps. |

No pending intent, transactional task rollback, new commit phase, retry policy, resource retargeting or accounting-event rescheduling was introduced. The task transitions remain historical; Stage 3 proposal/commit is explicitly deferred. Requests are synchronous at the existing dispatcher call sites, not an asynchronous or exactly-once protocol.

## Scientific invariance

The valid historical paths preserve source placement/activity/aggregation/LOS/thresholds, nearest eligible source and first-source ties, binding/equality, rates, payload capacity and elapsed-time semantics. Loss/ineligibility/different-source observation pauses without silently rebinding. HARVEST completion retains the old cap and full increment accounting, even where the final increment exceeds remaining payload headroom; this task does not fix that policy detail.

Energy capacity/coefficient/minimum and actual-body travel + 0.07 × abs(yaw) formula are unchanged. No encoder substitution or wheel-slip charging change. Nest withdrawals/credit and depleted Home restart conserve the same ledger with the same target precedence. Time/trip/all-depleted/target priorities, RNG seeds/draw order, source RNG, Scout order and physical batching remain unchanged.

WM/EM inputs, routes, frames, reset/snapshot semantics and energy-score reads remain intact. Recovery behavior and frozen contracts are unchanged. No Hungry Threshold, Target Energy strategy, Baseline Fixed Policy, consume-versus-carry decision, Exchange, AIH, new condition or navigation behavior was added. Config/source/research seed files were not edited.

## Focused golden tests

21 checks PASS in tests/validate_environment_accounting.py. Seven HARVEST cases compare the actual historical dispatcher with Stage 2 for complete Scout state and action: active, completion, loss of acquisition, different observed source, missing source, binding mismatch and changed authoritative rate. Additional checks cover:

- exact physical energy debit and minimum tracking, including in-place yaw;
- payload-at-Home depleted exception versus away-from-Home depletion;
- Home restoration, Nest withdrawal and restart conservation;
- payload release, Nest credit and trip-limit authority;
- target absorbing withdrawal prohibition and all-depleted with no restoration;
- exact timestep budget;
- real HARVEST poisoning of task registry/backend capabilities;
- immutable scalar request/ack closure and invalid capability-bearing request rejection;
- forged acquisition identity rejection, and controller detection flag unable to override private ineligibility;
- actual co-located source fixture choosing FIRST and actual Home arrival/zero-command delivery timing.

The fixture cases retain authoritative evidence in the environment and inspect results only. No test assertion was relaxed. These are bounded deterministic engineering checks, not mission tuning or a hardware-sensing certification.

## Parity, regressions and hashes

All six new aggregate traces are byte-identical to accepted Stage 0 reference03 (and reference04): default01, stage101, stage201, stage202, original_default and original_stage1 under results/gate1_stage2_v1. Stage 2 repeats are independent artifact directories. The original Stage 0/1 harness was also rerun unchanged.

```text
SHA256 4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919
```

Seven scenarios per trace capture applied commands, task/RNG/WM/EM state, source acquisition/payload, energy/Nest ledger, Home/delivery/termination and CSV artifacts. Exact configuration/seeds/world hashes are inherited from the authoritative Stage 0/1 evidence; Stage 2 opt-in flags are separately recorded. Nonbehavioral run-label normalization is the same accepted harness behavior. No valid-input divergence or unexplained difference remains; parameters were not tuned. Invalid/forged requests fail at the boundary and are not historical-valid parity claims.

Required existing suites: **6 PASS, 0 FAIL** — runtime interfaces, condition isolation, Home confirmation (15 checks), C1 energy accounting, all-depleted termination and Baseline target termination. Existing Stage 1 poison suite: **10 PASS**. Existing test source/assertions are unchanged.

Frozen Gate 2 behavior suites: **4 PASS**, with byte-identical evidence hashes matching the frozen manifest: 39 temporal/contact cases plus two guarded physical episodes; 25 lifecycle checks; 18 spatial cases/14 checks; 12 physical scenarios/10 checks plus historical regressions. All frozen development source/test hashes remain unchanged.

Architecture suite: **16 PASS, 1 FAIL**, exit 1. The sole expected failure is historical_main_source_config_unchanged for the authorized swarm_baseline.py edit, already present at Stage 1. This suite is not described as fully passing. No frozen behavior/contract defect was found. Exact output/evidence is retained in the Stage 2 regression directory, without changing the assertion or old frozen report.

Regression execution uses tests/run_gate1_stage2_regression.py to redirect only generated output and the termination fixture's generated controlled world. Input config/source/assertions remain original. One initial combined-path report bypassed redirection; the original architecture report was restored byte-for-byte against the start snapshot, and the wrapper was corrected and rerun. Configuration redirection is limited to the actual termination writer so architecture hashes read the original files. Final preservation checks verify the prior report and unrelated files are unchanged.

Every exact test command, result and SHA-256 is in the machine-readable evidence. Reproduction examples:

```text
.venv/Scripts/python.exe -B tests/validate_gate1_stage2_parity.py --enable-prototype --mode stage2 --output results/gate1_stage2_v1/stage202.json
.venv/Scripts/python.exe -B tests/validate_environment_accounting.py
.venv/Scripts/python.exe -B tests/run_gate1_stage2_regression.py --test validate_c1_energy_accounting.py
```

Run the parity fixture before focused golden tests, which also inspect its real source-tie/Home/delivery trace.

## Remaining boundaries and verdict

STAGE 2 PASS — checkpoint ready, default OFF. Gate 1 remains PROVISIONAL; Stage 2 PASS/CHECKPOINTED; Stage 3 NOT STARTED. Gate 2 remains FROZEN for simulation architecture; Gate 3 NOT STARTED.

Task proposal/commit and full controller capability separation remain Stage 3. Historical recovery true progress/collision/latch and no-progress feedback remain Stage 4. WM signed/reverse/frame incompatibilities and EM persistent odometry remain Stages 5/6. No incidental fixes were made. Environment accounting may legitimately use physical truth; independent validation remains a sink. This checkpoint does not certify complete controller GT removal.

## Exact files and worktree

Existing file edits: src/swarm_simulate/swarm_baseline.py (default-off service routing at historical call sites), docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md (Stage 2 checkpoint status only).

Added: src/swarm_simulate/accounting_types.py, environment_accounting.py; tests/validate_environment_accounting.py, validate_gate1_stage2_parity.py, run_gate1_stage2_regression.py; this report and docs/gate1_migration_stage2_v1_evidence.json. Generated fixtures/traces and snapshots live only under results/gate1_stage2_v1; their inventory is in evidence.

All other pre-existing files match the start snapshot, including runtime YAML, prior Stage 0/1 contracts/evidence and frozen Gate 2 evidence. The aggregate git diff against HEAD includes prior Stage 1 and runtime YAML differences; it is not attributed wholesale to Stage 2. No commit, merge, reset, stash, deletion or unrelated rewrite remains. git diff --check passes. Full final status and diff summary follow.

Verified existing-file changes since the start snapshot: swarm_baseline.py and the explicit Stage 2 gate-status update only. Previous architecture report SHA restored exactly; all other existing hashes match.

```text
 config/robot_world_runtime.yaml      | 168 ++++++--------------------
 src/swarm_simulate/swarm_baseline.py | 226 ++++++++++++++++++++++++++---------
 2 files changed, 201 insertions(+), 193 deletions(-)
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
?? docs/GATE1_MIGRATION_STAGE2_V1.md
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
?? docs/gate1_migration_stage2_v1_evidence.json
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
?? src/swarm_simulate/accounting_types.py
?? src/swarm_simulate/environment_accounting.py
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
?? tests/run_gate1_stage2_regression.py
?? tests/validate_environment_accounting.py
?? tests/validate_gate1_stage0_stage1.py
?? tests/validate_gate1_stage2_parity.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_recovery_temporal_contact.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
?? tests/validate_task_observation_boundary.py
```
