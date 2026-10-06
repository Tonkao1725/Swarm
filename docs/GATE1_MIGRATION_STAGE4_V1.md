# Gate 1 migration Stage 4 V1: frozen recovery integration blocker

Date: 2026-10-06. **STAGE 4 BLOCKED.** Runtime integration stopped before any runtime edit. Gate 1 remains PROVISIONAL; Stages 0-3 retain their accepted PASS checkpoints. Gate 2 remains FROZEN, with a contract/implementation discrepancy reported for review. Gate 3 and Stages 5/6 remain NOT STARTED.

This is engineering falsification evidence, not research data or a new recovery implementation. The counterexample is not a collision-safety failure: departure is locally proven AWAY and task permission remains false. It falsifies the documented unconditional zero reset handoff.

## Pre-edit checkpoint verification

The accepted Stage 3 implementation hashes, all 12 frozen Gate 2 source/test hashes and all 1,708 Stage 3 artifact hashes match. HEAD is `c6f80ba6578722d0a673161acd93d142cd987805`. The initial dirty status and relevant hashes are saved in `results/gate1_stage4_v1/before.json`. The existing runtime YAML and runner changes were preserved. No reset, stash, checkout, deletion, merge or commit was performed. Accepted evidence is never overwritten by verification output.

## Current execution sequence and intended interception

The inspected Stage 3 runner currently executes the following sequence:

| Phase | Current owner/site | Required Stage 4 boundary; NOT implemented |
| --- | --- | --- |
| Observation | `_synthesize_task_observation`, Stage 2 `observe`: original raw sensor/source sampling | Retain task sample timing; independently synthesize frozen local recovery packet |
| Proposal | `_transaction_command_for` calls `TaskTransactions.propose` | Keep task/RNG/memory/accounting deltas private and unapplied |
| Authorization | Immutable `TaskAuthorizationRequest` and boolean development seam | Call frozen guard with local packet and requested command, before resolution |
| Task commit | `TaskTransactions.resolve`: identity, sequence, generation, clock, fingerprint and prepared-ledger checks; journal application | Resolve ALLOW only on explicit final task permission; otherwise discard |
| Accounting commit | Stage 2 `validate_prepared` / `apply_prepared` inside resolution | Remain environment-owned and gated by task acceptance |
| Batch | `run` collects commands/rows in Scout order | Application authorization must precede commit and the single batched step |
| Physics | One `env.step(commands, action_id=action_ids)` | Apply only the final authorized command within its certified horizon |
| Physical energy | Actual pose interval feeds Stage 2 `charge` | Continue actual-body debit, minimum, depletion and mission authority even during task suspension |
| Old recovery feedback | Actual distance/yaw accumulation, `_recovery_physically_succeeded`, simulator contact/stop and stall entry | Disable in the opted-in path; preserve default historical path |
| WM/EM motion | Trip/shortcut distance, `update_executed_motion`, persistent EM odometry | Quarantine recovery intervals, completion and reset handoff; accepted ordinary motion retains Stage 3 semantics |
| Events/reporting | Accepted HARVEST_COMPLETE and DELIVER handlers; physical validation and CSV logs | Suppressed task action cannot dispatch resource/memory events; independent physical reporting continues |

```mermaid
flowchart TD
    S[Environment raw sensing] --> O[Immutable local contracts]
    T[Stage 3 pending task proposal] --> G[Frozen recovery guard]
    O --> G
    G --> A[Application authorization]
    A --> C[Task commit or discard]
    C --> P[Single physical command batch]
    P --> E[Environment physics and physical accounting]
    E --> S
    E --> V[Independent validation sink]
```

This is an ownership map, not an implemented Stage 4 path. A post-`_command_for` guard would be too late because Stage 3 resolution has already committed. Historical recovery also exists inside proposal planning (`_obstacle_escape_command` and `_contact_recovery_command`), so disabling only post-physics feedback would not suffice. That deactivation remains unimplemented, not certified by this report.

## Precise frozen lifecycle contradiction

Required capability: after a matching terminal reset, consume the first fresh sensing interval as an explicit **zero-command PASS_THROUGH handoff with task permission false**, before ordinary/recovery motion resumes. `RECOVERY_EPISODE_LIFECYCLE_V1.md`, lines 49-55, explicitly states this. The current temporal/contact contract retains reset sensing handoff and forbidden task progress and does not explicitly revoke the zero-command guarantee.

Current frozen interface: `DevelopmentRecoveryGuard.reset(episode_id)`, `decide(LocalObservation, Command, now_s=...)`, and `authorize_application(result, observation, applied_at_s)`. This class is the frozen common recovery authority. No execution cancellation, unconditional handoff acknowledgment or caller-controlled recovery-entry interface is exposed.

Actual behavior: reset creates a fresh core and sets `_handoff`. On the first valid contact packet, `decide` chooses a locally authorized departure, replaces BodyMotion with zero for handoff, and then calls the core. The core enters BACK_OFF and emits departure. The zero `RESET_HANDOFF` return occurs only when that core call stays NORMAL. Application authorization accepts the resulting nonzero command.

| Terminal before matching reset | First fresh packet | Expected documented handoff | Observed final authorized result |
| --- | --- | --- | --- |
| FAILED | Clear | Zero PASS_THROUGH, permission false | PASS |
| FAILED | Frontal static planar contact | Zero PASS_THROUGH, permission false | ACTIVE, -0.22 m/s: FAIL |
| FAILED | Rear static planar contact | Zero PASS_THROUGH, permission false | ACTIVE, +0.22 m/s: FAIL |
| COMPLETED | Clear | Zero PASS_THROUGH, permission false | PASS |
| COMPLETED | Frontal static planar contact | Zero PASS_THROUGH, permission false | ACTIVE, -0.22 m/s: FAIL |
| COMPLETED | Rear static planar contact | Zero PASS_THROUGH, permission false | ACTIVE, +0.22 m/s: FAIL |

All six cases use current sequence/capture/assessment timestamps, static local planar coverage, zero registration uncertainty, 0.1 s horizon, valid signed BodyMotion and correct command-bound proofs. The four departure proofs are SAFE/AWAY. No source, pose, environment handle, collision flag or validator result reaches the guard. The COMPLETED setup follows the frozen signed back-off, turn and stationary verification sequence using prescribed local flow/gyro measurements. It is not an actual simulator episode.

### Why the integration adapter cannot preserve both behaviors

Forwarding the unchanged frozen result actuates during the documented zero handoff. Independently zeroing that result changes the frozen authority's actual-command semantics and leaves its previous-command attribution describing a command that did not execute. Fabricating clear/contact-free sensing, a different requested command, stale timing or an authorization replay to force a stop would alter inputs or misuse failure semantics. Writing guard/core internals would bypass the public boundary. An adapter cannot both preserve the frozen result semantics and supply the unconditional handoff specified by the contract.

The smallest resolution requires reopening the frozen contract decision, not Stage 3 transaction weakening. Either confirm unconditional zero handoff and adjust the frozen guard to consume a valid handoff before contact/recovery command generation, or explicitly revise the contract to permit immediate recovery departure on handoff while dropping the incoming BodyMotion interval and forbidding task progress. Neither change was made here. No suggestion is treated as authorization.

Reopening would require reset-at-front-contact and reset-at-rear-contact after both COMPLETE and FAILED, blocked/unknown/stale first packets, signed previous-command attribution, terminal replay, application authorization, timeout and task suspension tests. Re-certify `validate_recovery_episode_lifecycle.py`, `validate_recovery_temporal_contact.py`, `validate_local_clearance_provider.py`, `validate_sensor_recovery_dev.py` and `validate_sensor_recovery_architecture.py`, their lifecycle/temporal/contact/provider contracts and accepted JSON evidence manifests. Re-certify physical frontal/rear episodes and all four frozen behavior hashes. Existing clear-reset tests do not cover this contact-reset combination.

## Provenance, accounting and quarantine limits

The intended runtime BodyMotion source remains the frozen Category C prototype local body-flow/gyro abstraction: signed forward/lateral/yaw and validity. Encoder motion cannot replace executed body motion. Raw sensing may privately synthesize its local fields from the simulator; independent post-decision displacement/yaw validation must remain a separate sink. The falsification test provides prescribed local measurements directly and has no physical ground-truth result.

Area occupancy and planar contact fixtures are explicitly prototype abstractions, not physical hardware. Guard application authorization is exercised with its unchanged immutable packet/result and current clock. No alternative recovery policy, lifecycle wrapper or authorization bypass is implemented.

Stage 2 actual-body energy (`travel + 0.07 * abs(yaw)` times the historical coefficient), source/Nest ledger authority, depletion and mission priority are unchanged. Stage 4 energy-during-recovery and WM/EM quarantine have **NOT RUN / NOT IMPLEMENTED** status. Existing Stage 3 veto regression evidence can establish the accepted suspension/accounting boundary only; it cannot certify Stage 4 recovery integration.

Historical WM ignores negative motion; accepted WM/EM movement remains simulator-truth dependent, with persistent frame/sign compatibility deferred to Stages 5/6. Historical recovery truth remains active in the unchanged runtime. No claim of eliminating these leaks is made.

## Stage 4 matrix and physical episodes

The six pre-integration reset cases above are the only new Stage 4 behavioral cases. Full integrated NORMAL/BACK_OFF/TURN/VERIFY, phase suspension, poisoning, application replacement/replay/expiry, energy/quarantine and BaselineSwarmRunner frontal/rear episodes are **NOT RUN: stopped at the frozen contradiction before integration**. Enabled no-intervention parity and guarded runtime reproducibility are likewise NOT RUN. Fresh inherited frozen simulator episodes are regression checks, not Stage 4 end-to-end evidence.

No runtime flag, constructor change, adapter or opt-in path was introduced. Default/off behavior therefore remains the accepted Stage 3 implementation; fresh verification and exact command/hash results are recorded in the machine-readable evidence. Scientific source/rate/tie/threshold, Home/harvest/payload, energy/Nest/termination, seed/RNG/Scout order/batching, Experience/Exchange/AIH and condition files receive no Stage 4 runtime change.

## Verification, file inventory and status

| Fresh verification | Result |
| --- | --- |
| Reset contract falsification, two independent runs | Each 2 PASS / 4 FAIL; byte-identical JSON |
| Stage 3 transactions | 45 PASS / 0 FAIL |
| Stage 3 real-loop task veto | 5 PASS / 0 FAIL |
| Pre-commit characterization | 4 PASS / 0 FAIL |
| Stage 1 observation poison | 10 PASS / 0 FAIL |
| Stage 2 accounting golden | 21 PASS / 0 FAIL |
| Default, Stage 1, Stage 2, Stage 3 accepted characterization | Four aggregates, each 7 cases, byte-identical to Stage 0 reference |
| Six required runtime/condition/Home/energy/all-depleted/termination suites | All PASS; Home 15 checks |
| Frozen temporal/contact | 39 matrix cases and 2 physical episodes PASS; 0 false-safe, 13 conservative false-blocks |
| Frozen lifecycle | 25 PASS |
| Frozen spatial | 18 cases, 14 checks PASS; 0 false-safe, 4 conservative false-blocks |
| Frozen physical | 12 scenarios, 10 boundary checks, 2 historical regressions PASS |
| Architecture/dependencies | 16 PASS / 1 known historical no-edit FAIL, only `swarm_baseline.py` from prior accepted migration |
| `git diff --check` | PASS |

Default-off and each other accepted migration trace SHA-256:
`4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919`.
All four freshly generated frozen behavior hashes match the accepted Stage 3/frozen outputs exactly. These existing suites still pass despite the newly discovered contact-reset coverage gap.

One verification-launcher attempt failed to import the original veto test helper because the relocated launcher lacked the test directory on `sys.path`. The launcher was corrected, without changing assertions or runtime, and the veto suite passed. The initial failure/log remains in the command manifest; the first verification batch exits 1 for this launcher error. An earlier exploratory invocation used system Python without Shapely; all recorded certification tests use the existing project `.venv`. Neither is a runtime regression or part of the four contract failures.

Stage 4 changes: this report; `docs/gate1_migration_stage4_v1_evidence.json`; a status entry prepended to `docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md`; `tests/validate_gate1_stage4_handoff_contract.py`; and `tests/run_gate1_stage4_checkpoint_regression.py`. The regression launcher copies the accepted Stage 3 launcher with only its isolated output prefix and run-name changed. New ignored verification artifacts, launchers and logs under `results/gate1_stage4_v1/` are enumerated and hashed individually in the manifest. No pre-existing untracked implementation/audit file was adopted as a new Stage 4 modification.

Concise Stage 4 diff: **no runtime changes; one gate-ledger status addition; two new documentation/evidence files; two new test/verification files; isolated generated evidence**. The tracked diff against HEAD still consists solely of the inherited runtime YAML and runner changes and must not be attributed to Stage 4.

Exact commands, hashes, artifact inventory and full final `git status --short` follow in [machine-readable evidence](gate1_migration_stage4_v1_evidence.json). The new falsification test deliberately exits 1 on the four contract failures; those failures are not relabeled as passing implementation tests. This blocked checkpoint requires a frozen lifecycle decision before Stage 4 can resume. Stages 5/6 and Gate 3 must not start.

## Final repository status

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
?? docs/GATE1_MIGRATION_STAGE3_V1.md
?? docs/GATE1_MIGRATION_STAGE4_V1.md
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
?? docs/gate1_migration_stage3_v1_evidence.json
?? docs/gate1_migration_stage4_v1_evidence.json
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
?? src/swarm_simulate/task_transaction.py
?? tests/audit_gate1_stage3_precommit.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/run_gate1_stage2_regression.py
?? tests/run_gate1_stage3_regression.py
?? tests/run_gate1_stage4_checkpoint_regression.py
?? tests/validate_environment_accounting.py
?? tests/validate_gate1_stage0_stage1.py
?? tests/validate_gate1_stage2_parity.py
?? tests/validate_gate1_stage3_parity.py
?? tests/validate_gate1_stage4_handoff_contract.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_recovery_temporal_contact.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
?? tests/validate_task_observation_boundary.py
?? tests/validate_task_transactions.py
?? tests/validate_task_veto_runtime.py
```

Tracked diff against HEAD (inherited changes, not Stage 4 edits):

```text
 config/robot_world_runtime.yaml      | 168 +++-----------
 src/swarm_simulate/swarm_baseline.py | 419 +++++++++++++++++++++++------------
 2 files changed, 311 insertions(+), 276 deletions(-)
```
