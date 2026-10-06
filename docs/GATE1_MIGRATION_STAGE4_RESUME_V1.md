# Gate 1 migration — Stage 4 resumed runtime integration V1

Date: 2026-10-06. Classification: **development simulation architecture; NOT RESEARCH DATA**.

**STAGE 4 PASS — CHECKPOINT READY.** Gate 1 PROVISIONAL; Gate 2 RE-FROZEN; Stages 5/6 and Gate 3 NOT STARTED.

This resumes the previously blocked Stage 4 only. The historical blocked report and its evidence remain unchanged. The superseding Gate 2 reset repair manifest is authoritative; its repaired guard and lifecycle test, the other ten frozen source/test hashes, accepted Stage 0–3 checkpoints and prior artifact inventories were verified before runtime edits. The initial status, HEAD and relevant file hashes are in `results/gate1_stage4_resume_v1/before.json`. The worktree was already dirty.

## Implemented interception and ownership

The previous Stage 4 ownership map is implemented at the pending Stage 3 proposal, before task resolution. There is no post-commit recovery interception.

| Phase | Owner and implemented behavior |
| --- | --- |
| Task observation | Existing private Stage 1 synthesis / Stage 2 acquisition sample, once per Scout per tick |
| Pending proposal | Unchanged `TaskTransactions.propose`; journal, prepared accounting, local memory deltas and RNG remain unapplied |
| Recovery observation | Private `RecoveryObservationComposer`; only immutable frozen local contracts leave it |
| Decision | `RecoveryBoundary` calls the unchanged re-frozen `DevelopmentRecoveryGuard` |
| Application | Frozen `authorize_application`, with the same packet, result and current logical simulator clock; all application checks precede task commits |
| Task resolution | Original proposal resolves once; allow only when independent task authorization, final guard task permission and exact proposal-command equality all hold; otherwise discard |
| Physical batch | Same Scout ordering and one `env.step`; only final authorized commands |
| Physical accounting | Stage 2 actual-body charge, minimum, depletion, Nest maintenance and mission priority continue |
| Next interval | Frozen signed local body-flow/gyro packet; separate post-decision validation sink |

The synchronous simulator cannot advance its clock or scene between application authorization and the single physical batch. Task journal commits do not advance physics. Preparing proposals before application does not resample or replan; source acquisition identity, harvest dt, random draws and prepared accounting are retained. All accepted no-intervention traces verify that ordinary task/event timing remains identical. This is a simulation clock guarantee, not a hardware timing guarantee.

Opt-in constructor arguments are `development_recovery_guard=True`, requiring the existing Stage 3, Stage 2 and Stage 1 opt-ins. Default is false. No main CLI, research condition or YAML flag was added. `development_recovery_static_fixture=True` additionally declares a controlled stationary-peer fixture for Scout 0; it requires Stage 4 and aborts before any commit/physics if another Scout's final command is nonzero. This fixture flag is not a general static-world claim.

`recovery_runtime_boundary.py` is the pure local controller adapter: it imports only the frozen guard and exposes decide, application and matching-reset calls. The private simulation composer holds the environment, raw sensors, transaction owner and validators. None of those objects or callbacks is passed into the adapter or guard. Gate 2 types are not extended with task/resource metadata.

## Recovery authority and ordinary navigation

The default/off path retains historical recovery. The enabled path skips old recovery-stage and departure commands in EXPLORE and RETURN_HOME; `_contact_recovery_command` raises if invoked there. Post-physics historical distance/yaw recovery completion, collision/stop success tests, retries, stall counters and no-progress entry cannot steer enabled motion. Existing stale recovery fields are inert, rather than silently rewritten.

`_obstacle_escape_command` historically mixed ordinary side selection / 45-degree turning with a capped-attempt transition into legacy BACK_OFF. Stage 4 retains side selection, the same ordinary turn increment, threshold and command generation, but disables the capped transition into legacy recovery. No ordinary obstacle avoidance rule or parameter is tuned. Beyond that old recovery trigger, the new guard owns recovery; historical guarded trajectories are intentionally not a parity target. Tests poison the historical helpers, supply contradictory old recovery truth, and preserve the ordinary turn behavior even with stale legacy fields/counters.

Physics-owner latch release writes collision/stop latches false immediately before the authorized batch so the simulator recomputes contact for that batch, as in the frozen development physics abstraction. It does not read those flags to select recovery motion. Exact collision truth remains in physics and independent validation only.

## Local observation and provenance

| Field / capability | Provenance and boundary |
| --- | --- |
| Requested task command | Immutable pending Stage 3 proposal; separate from executed motion |
| Signed `BodyMotion.forward_m`, `lateral_m`, `yaw_rad`, `valid` | Unchanged `PrototypeLocalSensorsV1`: Category C ideal local body-flow/gyro abstraction, privately synthesized in simulation |
| Local contact and attribution | Unchanged prototype planar-contact synthesis; local planes and extent, never a collision truth flag |
| Local clearance assessment | Frozen area-occupancy synthesis and `LocalGridClearanceProvider`; command-bound local swept-body proof |
| Sequence, capture time, horizon, expiry | Frozen temporal authorization using synchronous simulator time and unchanged tick dt |
| Scene-motion bound | Private environment admission and explicit prototype assumption; controlled circular Scouts, radius .25 m, command envelope .22 m/s and .90 rad/s; bound .445 m/s = .22 + .25 × .90 |
| Physical actuator eligibility | Narrow Stage 2 boolean: historical positive-energy and non-absorbed phase eligibility; no environment object returned |
| Actual displacement/yaw/collision | Separate frozen `GroundTruthValidator`, read after decisions/physics only; logging and independent validation |

The composer admits only the controlled circular Scouts and otherwise static objects. Births, teleports, unowned movers or external geometry changes within the certified interval are outside this prototype model. The general moving-obstacle bound is conservative. The frozen contact departure proof does not support moving contact under that bound, so it stops. Static-fixture proofs apply only to the explicitly stationary-peer fixture. Unsupported attribution, insufficient plane extent, unknown coverage, stale evidence or invalid body measurements stop without falling back to truth or legacy recovery.

These are simulation-only prototype sensor abstractions, not existing physical hardware. Encoder displacement is not used as actual body progress. No Euclidean validation displacement, true heading delta, absolute movement, wheel intent or historical recovery accumulator is injected into the guard. Independent truth is available for comparison, not as a decision input.

The Stage 2 environment can inhibit a nonzero command when physical energy/absorbed phase makes motion ineligible. It submits explicit actuator zero to the frozen command-binding refusal; the frozen guard returns zero with task permission false and clears its previous-command attribution. No authorized nonzero is replaced after authorization, no alternate nonzero is substituted, and no guard internals or fabricated sensing/clock are used. Zero-command payload-at-Home and DELIVERY conventions retain their historical handling.

## Application, zero ownership and lifecycle

Frozen authorization verifies current packet identity/sequence, timing/horizon/expiry, result ID, command binding, receipt and single use. Tests cover delayed application, expiry, result/packet/sequence/command/ID replacement and replay. A refused application cannot commit a task proposal.

| Final zero | Task permission and meaning |
| --- | --- |
| Ordinary task zero | May commit the original zero proposal once, including valid harvest/delivery transitions |
| Evidence unavailable / authorization hold | No task commit; conservative sensing/application hold |
| VERIFY stationary | No task commit; frozen stationary verification only |
| COMPLETE / FAILED terminal latch | No task commit; latched until matching reset |
| RESET_HANDOFF | No task commit; first usable fresh interval after matching reset is zero, incoming BodyMotion is discarded, contact evaluated for departure only on the following fresh interval |

The unchanged lifecycle executes NORMAL → BACK_OFF → TURN → VERIFY → COMPLETE. Signed BACK_OFF target is .10 m and TURN target is pi/4; stationary verification and current clearance remain required. Wrong sign, lateral contamination, unexpected yaw, opposite turn or translation contamination fail according to the frozen contract. Invalid frames, sensing hold, timeout, terminal replay, wrong reset ID and matching reset are exercised without changing thresholds. Front and rear contact select only locally proven strict AWAY departure, respectively −.22 and +.22 m/s.

## Task isolation, physical accounting and memory quarantine

Guard-owned intervals use `TASK_VETO` after discarding the pending proposal. Serialized state checks cover task phase/counters, RNG, WM, EM, acquisition binding, harvest/payload, task trips/cycles and ledger events. Random-turn proposals do not consume live RNG. HARVEST completion, RETURN_HOME waypoint progression and DELIVER proposals remain unapplied. Ordinary permitted proposals still commit exactly once; they are not recomputed after authorization.

The physical loop retains actual travel and wrapped yaw for Stage 2 energy:

`energy debit = unchanged coefficient × (actual body travel + .07 × abs(actual wrapped yaw))`.

Physical time, total physical distance, minimum energy and environment depletion/maintenance/termination continue during guard ownership. Existing target-complete priority, mandatory depletion and depleted-at-Home restoration occur in their original environment phases. These are environment maintenance, not an accepted task accounting journal. The guard does not freeze the physical environment. A new read-only eligibility acknowledgment prevents guard motion from overriding depleted/absorbed actuation conventions.

Recovery displacement cannot update task trip/shortcut travelled distance, WM executed-motion integration, waypoint/task route progression, persistent EM odometry or task memory/resource events. Depletion-time EM failed-reuse updates are also quarantined on guard-owned intervals. Physical reporting is kept separate. COMPLETE, FAILED, VERIFY and RESET_HANDOFF zeros are quarantined too. Accepted ordinary motion retains existing Stage 3 WM/EM semantics.

**Remaining Stage 5/6 dependencies:** accepted task WM still receives nonnegative Euclidean simulator displacement and true heading delta; WM ignoring negative motion is unchanged. Persistent EM still integrates that historical displacement/heading into its existing frame, and accepted-task shortcut travelled distance uses simulator displacement. Stage 1 source/Home raw synthesis and Stage 2 physical/resource/mission accounting retain their authorized private truth dependencies. No signed WM repair, EM frame migration, Exchange, AIH, common navigation, policy or new condition work is included.

## Deterministic validation and test matrix

The integrated matrix uses actual runner command dispatch, Stage 3 proposal/resolve and the frozen guard/application APIs with prescribed immutable local packets. It covers normal forward/turn/task-zero; frontal/rear/blocked/unknown/invalid/stale entry; signed progress, zero progress, contamination and invalid frames in BACK_OFF/TURN; stationary verification, clearance loss and stale/expired proof; both terminal/reset paths; suspended EXPLORE/random-turn/HARVEST/completion/RETURN_HOME/DELIVER; application replacement/replay; and physical eligibility/depletion exceptions.

Each guard-owned matrix frame compares serialized task/RNG/WM/EM state and task ledgers. Packet/result closure checks allow frozen scalar/tuple/dataclass data only. Identical local packets are tested against poisoned x/y/heading, collision, stop, displacement, yaw, validator record, geometry and backend access; recovery receipts remain identical. Pure controller code has no environment capability. Historical recovery helpers are poisoned in actual physical runs.

Six actual BaselineSwarmRunner episodes exercise frontal recovery, rear recovery, frontal reset at contact, rear reset at contact, unsupported moving-contact stop and insufficient nearby-peer plane-extent stop. Supported planar episodes use the unchanged .25 m robot radius, .1 s dt, .22/.90 command limits and frozen thresholds. Test-only stationary peers at (2.25, 1) and (2.6, 1.55) isolate supported planar contact; the original nearby-peer layout is retained as a separate conservative-stop test. Source and Home configurations are not altered to recover mission performance. HARVEST starts at .98 payload to expose the pending completion boundary while recovery owns motion.

Per-step evidence records local sequence, full BodyMotion/clearance/contact packet, pending command, guard state/decision, final application/ownership/task permission, task phase/state, RNG hash, energy/minimum, WM/EM and independent post-decision displacement/yaw/collision. BodyMotion measures the preceding interval; the validation row measures the newly executed interval. Comparisons must align a row's validation with the next local packet. The validator is a separate instance and is never supplied to the controller.

Supported physical episodes assert signed departure, .10 m progress, at least pi/4 actual yaw, full stationary completion, terminal reset and zero handoff. Reset-at-contact episodes first induce invalid local flow, observe FAILED, request matching reset using only published terminal ID/status, and verify contact handoff zero before next-frame departure. Every guard-owned physical interval checks complete task suspension and actual-body energy debit to 1e−12 tolerance.

| Certification | Result |
| --- | --- |
| Integrated runtime matrix, two runs | 245 checks PASS / 0 FAIL each; 230 recorded local frames; byte-identical |
| Actual Stage 4 physical episodes, two runs | 6 episodes / 34 checks PASS / 0 FAIL each; byte-identical |
| Gate 2 reset repair, two runs | 98 PASS / 0 FAIL each; byte-identical |
| Former Stage 4 blocker, two runs | 6 PASS / 0 FAIL each; byte-identical |
| Frozen lifecycle | 25 PASS; repaired output hash unchanged |
| Frozen temporal/contact | 39 cases + 2 physical episodes; 12 checks PASS; 0 false-safe, 13 conservative false-blocks |
| Frozen spatial | 18 cases / 14 checks PASS; 0 false-safe, 4 conservative false-blocks |
| Frozen physical | 12 scenarios / 10 boundary checks / 2 historical regressions PASS |
| Default / Stage 1 / Stage 2 / Stage 3 parity | Each 7 accepted cases, byte-identical to Stage 0 reference |
| Stage 4 enabled without intervention, two runs | Each 7 accepted cases; every permission true; byte-identical reference |
| Pre-commit / observation poison / accounting golden / transactions / real-loop veto | 4 / 10 / 21 / 45 / 5 PASS, respectively |
| Runtime / condition / C2 Home / C1 energy / all-depleted / termination | All six suites PASS; C2 Home 15 checks |
| Architecture/dependencies | 16 PASS / 1 expected historical no-edit FAIL; only `swarm_baseline.py` |
| Pinned source and `git diff --check` | No source/config/test mutation during certification; whitespace PASS |

33 certification subprocess outcomes accepted (32 exit 0; one expected architecture exit 1), plus the independently launched physical A run, exit 0. No unexpected certification failure. Exact commands, logs and per-suite evidence are in the manifest. Counts describe each suite's native checks, not a fabricated single total of heterogeneous scenarios.

All six parity aggregates have SHA-256 `4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919`. Aligned valid local body-travel and yaw observations match independent physical intervals with maximum errors 0 m and 0 rad in all six episodes, as expected of the ideal prototype. This is not evidence of physical sensor accuracy.


Two independent runs are required to match exactly for the integration matrix, all six physical episodes, enabled no-intervention parity and every frozen suite. Default/off historical characterization must match the accepted reference. Guard-intervention runs are certified for lifecycle/isolation/accounting and reproducibility, not historical trajectory or mission performance.

Development attempts are retained separately: a test helper initially referenced a nonexistent Home observation timestamp; the physical fixture initially omitted the required historical lidar; early nearby-peer physical fixtures could not supply sufficient frozen planar proof. The fixtures/helpers were corrected, and the nearby-peer conservative outcome became an explicit final test. No frozen source/test, threshold or assertion was patched to turn those unsupported cases into successful recovery. Earlier probe artifacts remain in the new result directory; their failures are not certification passes.

## Checkpoint preservation, invariance and changed files

Repaired guard SHA-256:
`db3d8e03d5ad45e5d573a1998d3a2a48529df8b67b99907c6aa91ddeda30a6ec`.

Repaired lifecycle-test SHA-256:
`e6e61b56cecee31c8db3121c96814d87e0cac154b61e83efd4df6f9daecbf3b4`.

All twelve current re-frozen source/test hashes and four frozen output hashes are enumerated in the new manifest and must match the reset repair manifest. Earlier Stage 3, blocked Stage 4 and Gate 2 repair artifact inventories and historical evidence are verified without overwriting them. The gate status ledger is append-only in historical meaning: a new current entry supersedes the prior blocked status.

The only existing implementation files changed by this resumed task are `swarm_baseline.py` and `environment_accounting.py`; the latter was already untracked Stage 2 work. New files are `recovery_runtime_boundary.py`, `recovery_runtime_sim.py`, `tests/gate1_stage4_support.py`, `tests/validate_gate1_stage4_integration.py`, `tests/validate_gate1_stage4_enabled_parity.py`, `tests/validate_gate1_stage4_physical.py`, this report and its machine-readable evidence. The existing gate ledger is updated. New ignored certification launchers, logs, probes, worlds and traces are individually hashed under `results/gate1_stage4_resume_v1/`.

No source placement/activity/rate/tie/threshold, Home semantics, harvest dt, capacity, energy formula/coefficient, Nest rule, termination priority, research seed/config, RNG algorithm, Experience/Exchange/AIH or condition file changed. The runtime YAML difference is preserved exactly from the initial snapshot. No unrelated untracked audit or historical file is adopted as Stage 4 work. No commit, merge, reset, stash, checkout or cleanup is performed.

Concise resumed diff: opt-in pre-commit guard/application composition; enabled-path historical recovery isolation with ordinary navigation preserved; guard-owned task/memory quarantine; narrow physical-owner eligibility; separate local/validation tracing; deterministic integration/parity/physical tests and new evidence/status. The tracked diff against HEAD includes substantial accepted Stage 0–3 work and the inherited YAML difference; it is not the Stage 4 diff.

`git diff --check`: PASS (exit 0). Final `git status --short`:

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
?? docs/GATE1_MIGRATION_STAGE4_RESUME_V1.md
?? docs/GATE1_MIGRATION_STAGE4_V1.md
?? docs/GATE2_RESET_HANDOFF_DEFECT_REPAIR_V1.md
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
?? docs/gate1_migration_stage4_resume_v1_evidence.json
?? docs/gate1_migration_stage4_v1_evidence.json
?? docs/gate2_reset_handoff_defect_repair_v1_evidence.json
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
?? src/swarm_simulate/recovery_runtime_boundary.py
?? src/swarm_simulate/recovery_runtime_sim.py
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
?? tests/gate1_stage4_support.py
?? tests/run_gate1_stage2_regression.py
?? tests/run_gate1_stage3_regression.py
?? tests/run_gate1_stage4_checkpoint_regression.py
?? tests/validate_environment_accounting.py
?? tests/validate_gate1_stage0_stage1.py
?? tests/validate_gate1_stage2_parity.py
?? tests/validate_gate1_stage3_parity.py
?? tests/validate_gate1_stage4_enabled_parity.py
?? tests/validate_gate1_stage4_handoff_contract.py
?? tests/validate_gate1_stage4_integration.py
?? tests/validate_gate1_stage4_physical.py
?? tests/validate_gate2_reset_handoff_repair.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_recovery_temporal_contact.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
?? tests/validate_task_observation_boundary.py
?? tests/validate_task_transactions.py
?? tests/validate_task_veto_runtime.py
```

Tracked diff against HEAD (includes prior work):

```text
 config/robot_world_runtime.yaml      | 168 +++----------
 src/swarm_simulate/swarm_baseline.py | 465 ++++++++++++++++++++++++-----------
 2 files changed, 350 insertions(+), 283 deletions(-)
```

No work beyond Stage 4 is authorized or implemented. Gate 1 remains PROVISIONAL; Gate 2 remains RE-FROZEN; Stages 5/6 and Gate 3 remain NOT STARTED.
