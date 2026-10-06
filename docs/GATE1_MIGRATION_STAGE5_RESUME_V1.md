# Gate 1 Stage 5 resume ? local Working Memory V1

2026-10-06. Development simulation certification, not research results or hardware certification.

Gate 1 PROVISIONAL; Gate 2 RE-FROZEN; Stages 0?4 PASS; Stage 5 PASS / CHECKPOINT READY; Stage 6 and Gate 3 NOT STARTED. No commit/push performed. The accepted historical blocker and Stage 5A design remain preserved as prior evidence.

## Preservation and authority

Reference checkpoint `a4d92150b4eb712dc9909b9abadf6ebfd795af93` exists locally; HEAD and branch remain unchanged. Authority: Stage 5 blocked report/evidence and Stage 5A uncertainty contract/evidence. Before edits, recorded full Git status/diff, HEAD/branch, all relevant pre-existing source/test/config/document hashes, intended edit hashes, twelve frozen Gate 2 hashes and golden SHA in `results/gate1_stage5_resume_v1/pre_edit.json`. Reproduced the accepted ten-check blocker before editing (SHA `8ffe1d45f39396c38260e224d74a5e66072aede49934f05d1d77f4c9ff9dea8b`).

Only two pre-existing files changed: active `c2_working_memory.py` and common `swarm_baseline.py`. All other pre-edit file hashes match, including inherited dirty runtime YAML, base geometry, source/energy settings, frozen contracts and old certified evidence. Unrelated `working_memory.WorkingMemory` is not migrated. The active runner still constructs `CycleWorkingMemory`.

## Explicit opt-in and architecture

Set `development_wm_local_motion=True` on `BaselineSwarmRunner`, with the existing Stage 1 observation, Stage 2 accounting, Stage 3 task transaction and Stage 4 recovery opt-ins all enabled. `working_memory_enabled` retains its existing meaning. Default Stage 5 OFF follows the original scalar WM source and original Home-cycle calls. Historical reverse suppression and post-yaw scalar projection remain known issues on that protected historical path; they are not silently patched.

New `wm_motion_sim.WorkingMemoryMotionComposer` is a private simulation composer. It owns independent instances of frozen `PrototypeLocalSensorsV1`, explicitly an ideal Category C **prototype body-flow/gyro abstraction**, not existing physical hardware. It samples completed physical intervals immediately after the single existing physics batch. Recovery and WM use the same frozen `BodyMotion` representation/model, with independent sampling instances appropriate to their different phases. No frozen recovery type is extended; `MotionSample` only wraps the existing `BodyMotion` with immutable interval identity. This avoids treating the pre-physics recovery packet as current task execution.

Before physics, bind the original resolved application receipt. TASK requires actual task acceptance, task-progress permission, matching applied/proposed command and eligible phase. COMPLETE/DEPLETED/CONTACT_STALLED, veto/refusal, recovery/VERIFY/terminal/handoff remain quarantined. Accepted TASK zero still requires matching executed-motion evidence. Binding/closure never changes proposal/commit, accounting or physical batching timing. Consume at the previous post-physics WM update site, before HARVEST publication and the next proposal.

| Field | Provenance |
| --- | --- |
| Scout/cycle | Trusted Scout identity and current initialized WM cycle, bound before physics |
| Generation | Original Stage 3 proposal generation from the accepted/refused receipt |
| Physical interval ID | Private monotonic batch counter, not a WM-update counter |
| Expected/observed sequence | Frozen sensor's private sequence before/after the completed step |
| Start/end | Physical owner's simulator clock and step duration; synchronous prototype closure |
| Ownership | Original application/task receipt and existing eligible phase; not collision truth |
| Signed forward/lateral/yaw | Frozen ideal local body-flow/gyro synthesis; simulator pose exists only inside that prototype sensor |
| Validity | Sensor model finite/motion bounds plus exact interval/duration/sequence binding |
| Controller estimate | WM local pose; no world pose, energy displacement or validator input |
| Ground truth | Separate frozen validator and existing physics/accounting/metrics sinks, read offline only |

The value-only `WorkingMemoryMotionBoundary` receives no simulator, Scout, registry, geometry or callback capability. Exact value types reject capability-bearing subclasses; the composer sanitizes malformed/capability-bearing bodies before this boundary. Replay tracking is bounded per Scout. Sensor-read failure/absence produces unavailable data; a subsequent cumulative gap is not falsely certified as a single step. Clock/duration and prior sensor baseline must match. Fixed 1e-9 time/model-rounding tolerances address floating tick arithmetic, not hardware latency or performance tuning; spacing is unchanged.

## Signed integration and breadcrumbs

For a certified completed TASK interval, with preceding local heading h:

`x += cos(h)*forward - sin(h)*lateral`

`y += sin(h)*forward + cos(h)*lateral`

`heading = wrap(h + yaw)`.

Reverse remains negative forward, lateral is retained, pure yaw updates only heading, valid zero is distinct from absent/invalid evidence. Translation is never projected with heading_after or reduced to an absolute scalar. The local-mode scalar updater refuses calls, preventing GT/accounting/encoder fallback. Existing .25 m spacing, 300-entry bound, pruning/origin/LIFO and Return tolerances/turn policy are preserved. Return movement updates pose without outbound breadcrumbs.

## Two-state validity and resumption

WM_VALID ? WM_UNCERTAIN on missing, invalid, nonfinite, stale, mismatched Scout/cycle/generation/physical interval/sequence/time/ownership evidence for a required TASK interval. A consumed duplicate is ignored; a duplicate substituted for the next required interval fails certification. Known unowned/guard intervals neither integrate nor trigger uncertainty, even if their sample is unavailable.

WM_UNCERTAIN remains sticky: valid later deltas, zero, command/encoder intent, physical energy, recovery reset and RESET_HANDOFF cannot heal it. Old entries stay diagnostic-only until normal lifecycle reset. Canonical Boot/Home initialization or actual Home-qualified **new** delivery cycle establishes a fresh origin and current body orientation as local heading zero. Same/older cycle IDs cannot heal; ordinary reset alone cannot heal. Old route is discarded, not repaired or globally relocalized. Home presence without the new-cycle event, including same-cycle recharge, is insufficient. Absorbing termination does not invent a cycle.

## Inhibition and publication

Uncertain WM cannot read/pop/skip waypoints, compute Return heading, accumulate target/progress/stuck evidence, complete an escape using stale WM displacement, add crumbs or publish an outbound snapshot. Scout WM locks/escape-progress anchors are invalidated. Existing guarded memory-free Return/Explore and generic already-issued local turn/ToF safety remain available. Resource acquisition/harvest dt/completion, Home confirmation, delivery, recharge, physical energy and mission ordering remain in their existing owners.

EM-guided live-WM reads are gated by the same common validity rule and fall through to existing plain Explore when unavailable; no Experience privilege or quality/replay redesign. HARVEST_COMPLETE copies a valid route as before, or leaves `em_frozen_outbound_route=None` when uncertified. Existing delivery storage already declines a missing candidate. Previously certified immutable snapshots and persistent EM data are not retroactively rewritten.

No directed Home search or liveness guarantee is added. A robot away from Home with uncertain WM may react/wander, hold, deplete or time out. It cannot reuse a known-invalid route to force mission completion.

## Certification results

| Suite | Result |
| --- | --- |
| Signed motion, identity, missing/stale/replay/ownership, latching, inhibition, capability poison | 60 PASS / 0 FAIL, two byte-identical runs |
| Information-flow/dependency audit | 11 PASS / 0 FAIL; line-level AST inventory recorded |
| Stage 5 real-loop integration | 4 episodes, 33 PASS: valid publication, invalid/missing withholding, canonical Home restart, local WM Return |
| Six fresh seeds 31?36 | 36 PASS, no crash/scalar GT fallback; no natural uncertainty |
| Stage 5 enabled Stage 4 recovery physical fixtures | 6 episodes, 46 PASS; guard/reset handoff excluded from WM, no false uncertainty |
| Existing Stage 4 integration | 245 PASS / 0 FAIL |
| Existing Stage 4 physical fixtures | 6 episodes, 34 PASS |
| Repaired Gate 2 handoff | 98 PASS / 0 FAIL |
| Stage 4 handoff / lifecycle / temporal / clearance | 6 / 25 / 12 / 14 checks PASS |
| Frozen physical recovery | 12 scenarios + 10 boundary checks, PASS |
| Stage 0/1, Stage 2, Stage 3 historical modes and Stage 4 enabled parity | Five seven-case traces byte-identical to accepted golden |
| Existing real-loop Stage 3 veto | 5 PASS |
| Required existing interfaces, conditions, Boot/Home, energy, depletion, termination, task/accounting regressions | PASS |
| Recovery architecture historical no-edit hash assertion | 16 PASS, 1 expected migration assertion, 0 unexpected unresolved failures |

The last assertion checks historical source hashes, not runtime parity. Its exact failed key remains `historical_main_source_config_unchanged`; changed paths are exactly the two authorized migration files (previous Stage 4 already changed the runner; Stage 5 now necessarily changes active C2 WM). Twelve actual frozen files remain exact. This is an explicitly explained required migration difference, not a rewritten test or a claim that the static assertion passed.

The accepted golden remains SHA `4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919`. Signed/pre-yaw/lateral Stage 5 semantics may differ from historical positive/post-yaw integration; no historical Stage 5 trajectory parity claim is made. No parameters were tuned.

The original indistinguishable +/- .022 m lost-motion histories remain impossible to reconstruct from later zero. New tests latch uncertainty and forbid both false waypoint pops, without reading validation target distances. Controlled invalid/missing HARVEST intervals withhold route publication; Home confirmation alone remains uncertain, then canonical delivery/new cycle restores a fresh frame. The controlled Return fixture transitions after one real certified movement and supplies locally unavailable Home presence so existing WM steering is actually exercised. It changes only test setup, not navigation, spawns or geometry.

Fresh episodes are short development fixtures (two unchanged canonical spawns, Scout 1 explicitly stationary/COMPLETE under the existing static-scene fixture). They are not mission-performance research or natural uncertainty/liveness coverage. Controlled poison provides uncertainty coverage. Initial fixture setup errors (one Scout below the runner minimum, function wrapper lacking class methods, Return setup still in safety escape) were corrected in new tests without weakening assertions. The original Boot/Home source-string regression caught a call-spelling change; the historical OFF call was restored and its unchanged suite passed. Old tests/evidence were not patched.

## Independent validation and remaining truth

`estimate_vs_validation_certified.json` compares controller-visible signed BodyMotion/WM estimates with separate physical validator output offline. Valid prototype body values match exactly; unavailable/poisoned values are separately classified. This is ideal prototype consistency, not hardware accuracy. No comparison result is fed back to WM.

`physical_pose_comparison.json` independently compares full physical outcome with task WM under recovery quarantine: up to .1100000000000001 m translation and .8099999999999987 rad yaw separation in these fixtures. That follows the accepted rule excluding recovery motion from task WM. WM_VALID denotes unbroken task-owned provenance, not perfect absolute physical pose or recovered registration. No truth correction or silent recovery integration is introduced. This known model boundary and lack of guaranteed Home reacquisition remain explicit.

Remaining Stage 6 dependencies: persistent `em_odom_x/y/heading` still consume historical actual travel/heading; persistent route selection/SE(2) registration/replay retain that provenance; shortcut travelled distance and trip quality/energy scoring remain historical. EM-guided persistent targets can therefore retain Stage 6 GT provenance even though live WM input is migrated/validity-gated. Entire navigation is not claimed globally GT-free.

Other legitimate remaining truth: prototype synthesis, physics/collision/accounting, Home-presence synthesis, passive metrics/coverage/trajectory and offline validation. Historical Stage 5 OFF WM also intentionally retains its old source. WM's enabled integration and Return pose decisions receive no truth/energy/encoder fallback. Hardware flow/gyro drift/noise/availability, timestamp/sequence authentication/latency, and a physical Home-presence mechanism (`RealHomeAdapterStub` still unimplemented) remain unresolved assumptions; no physical hardware is claimed.

## Exact file inventory

Edited:

- src/swarm_simulate/c2_working_memory.py
- src/swarm_simulate/swarm_baseline.py

New:

- src/swarm_simulate/wm_motion_boundary.py
- src/swarm_simulate/wm_motion_sim.py
- tests/validate_gate1_stage5_local_wm.py
- tests/validate_gate1_stage5_integration.py
- tests/validate_gate1_stage5_information_flow.py
- tests/validate_gate1_stage5_physical.py
- docs/GATE1_MIGRATION_STAGE5_RESUME_V1.md
- docs/gate1_migration_stage5_resume_v1_evidence.json

Generated tests, isolated runners, traces, comparisons and inventories are under `results/gate1_stage5_resume_v1/` (ignored artifacts, hashes in the companion evidence). All pre-existing unrelated dirty/untracked material is preserved. Existing gate ledger/contracts are not rewritten; this report records the current gate status.

## Frozen hashes

| File | SHA-256 |
| --- | --- |
| src/swarm_simulate/local_clearance_provider.py | 67d107a397a6b3143d395d1d1c69096e54f36b81d0b314b7a24451ebba91e4f6 |
| src/swarm_simulate/local_clearance_sim.py | df85181c0f67284db3e24b7a89eb3bc8dde0aefa5486e373a92ba90877ca1b62 |
| src/swarm_simulate/sensor_recovery_core.py | db76ec4728493dedc4b9f8fa314642137d8ef5367150aa416009b064cbe51d22 |
| src/swarm_simulate/sensor_recovery_guard.py | db3d8e03d5ad45e5d573a1998d3a2a48529df8b67b99907c6aa91ddeda30a6ec |
| src/swarm_simulate/sensor_recovery_sim.py | 3d8f375366e4ac92f270f10bf2d648cae804944fe215c15945a7c8f1973b91a8 |
| src/swarm_simulate/sensor_recovery_temporal.py | 7e849649250cdfb2a27958c8ba7b83bd1d68bd8621df8f6a4a63fd59285c1e35 |
| src/swarm_simulate/sensor_recovery_types.py | d735a6a859de8cab91f511c8ee7e3afc4faa977da2c8460aec847242c721c85f |
| tests/validate_local_clearance_provider.py | 6e689eca18672f44727821507f39447eb1058d696d96df04d7477c5c881931f4 |
| tests/validate_recovery_episode_lifecycle.py | e6e61b56cecee31c8db3121c96814d87e0cac154b61e83efd4df6f9daecbf3b4 |
| tests/validate_recovery_temporal_contact.py | 98a8e2775b2c6ddaa8d9a7c3f99eb98a0707f55fb92ee233e8b7236fc020b3f6 |
| tests/validate_sensor_recovery_architecture.py | 63f23c823bf941a9596473c418a97b5a0316206cf2dfc79459070049d40a991e |
| tests/validate_sensor_recovery_dev.py | 98060e3c804366299a4d217c5d7f3c39ef0b307e52e700afc047759ac9ddd2db |

## Exact certification commands

```text
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test audit_gate1_stage3_precommit.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_task_observation_boundary.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_environment_accounting.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_task_transactions.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_runtime_interfaces.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_condition_isolation.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_c2_boot_home_confirmation.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_c1_energy_accounting.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_c1_all_depleted_termination.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_baseline_termination_architecture.py
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_checkpoint.py --test validate_sensor_recovery_architecture.py
.venv/Scripts/python.exe -B tests/validate_gate1_stage4_integration.py --enable-prototype --output results\gate1_stage5_resume_v1\validate_gate1_stage4_integration.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage4_handoff_contract.py --enable-prototype --output results\gate1_stage5_resume_v1\validate_gate1_stage4_handoff_contract.json
.venv/Scripts/python.exe -B tests/validate_gate2_reset_handoff_repair.py --enable-prototype --output results\gate1_stage5_resume_v1\validate_gate2_reset_handoff_repair.json
.venv/Scripts/python.exe -B tests/validate_recovery_episode_lifecycle.py --enable-prototype --output results\gate1_stage5_resume_v1\validate_recovery_episode_lifecycle.json
.venv/Scripts/python.exe -B tests/validate_recovery_temporal_contact.py --enable-prototype --output results\gate1_stage5_resume_v1\validate_recovery_temporal_contact.json
.venv/Scripts/python.exe -B tests/validate_local_clearance_provider.py --enable-prototype --output results\gate1_stage5_resume_v1\validate_local_clearance_provider.json
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_dev.py --enable-prototype --output-root results\gate1_stage5_resume_v1\frozen_physical
.venv/Scripts/python.exe -B tests/validate_gate1_stage4_physical.py --enable-prototype --output-root results\gate1_stage5_resume_v1\stage4_physical
.venv/Scripts/python.exe -B tests/validate_gate1_stage3_parity.py --enable-prototype --mode default --output results\gate1_stage5_resume_v1\parity_default.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage3_parity.py --enable-prototype --mode stage1 --output results\gate1_stage5_resume_v1\parity_stage1.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage3_parity.py --enable-prototype --mode stage2 --output results\gate1_stage5_resume_v1\parity_stage2.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage3_parity.py --enable-prototype --mode stage3 --output results\gate1_stage5_resume_v1\parity_stage3.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage4_enabled_parity.py --enable-prototype --output results\gate1_stage5_resume_v1\stage4_enabled_parity.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_wm_design_gap.py --enable-prototype --output results\gate1_stage5_resume_v1\pre_edit_blocker.json
.venv/Scripts/python.exe -B results/gate1_stage5_resume_v1/run_veto_checkpoint.py
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_local_wm.py --output results\gate1_stage5_resume_v1\unit_final_a.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_local_wm.py --output results\gate1_stage5_resume_v1\unit_final_b.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_information_flow.py --output results\gate1_stage5_resume_v1\information_flow_final.json
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_integration.py --output-root results\gate1_stage5_resume_v1\integration_return_final
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_integration.py --fresh --output-root results\gate1_stage5_resume_v1\fresh_certified
.venv/Scripts/python.exe -B tests/validate_gate1_stage5_physical.py --output-root results\gate1_stage5_resume_v1\stage5_physical
```

## Git diff summary (Stage 5 tracked edits only)

```text
 src/swarm_simulate/c2_working_memory.py | 64 ++++++++++++++++++++++++++++++---
 src/swarm_simulate/swarm_baseline.py    | 34 ++++++++++++++----
 2 files changed, 86 insertions(+), 12 deletions(-)
```

`git diff --check`: PASS. HEAD/branch unchanged; no staging, commit, push, reset, checkout, stash or cleanup.

## Final git status --short

```text
 M config/robot_world_runtime.yaml
 M src/swarm_simulate/c2_working_memory.py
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
?? docs/GATE1_MIGRATION_STAGE5_RESUME_V1.md
?? docs/GATE1_MIGRATION_STAGE5_WM_V1.md
?? docs/GATE1_STAGE5A_WM_UNCERTAINTY_CONTRACT_V1.md
?? docs/GIT_CHECKPOINT_REMOTE_AUDIT_V1.md
?? docs/GIT_GATE1_STAGE0_4_STAGE5A_CHECKPOINT_V1.md
?? docs/GIT_GATE1_STAGE0_4_STAGE5A_CHECKPOINT_V2.md
?? docs/HOME_CONFIRMATION_ONLY_CONTRACT.md
?? docs/LOCAL_ENCOUNTER_NAVIGATION_PROTOTYPE.md
?? docs/PERMANENT_REGRESSION_REGISTRY.md
?? docs/PHYSICAL_SCALE_AUDIT.md
?? docs/PHYSICS_CONTROLLER_BOUNDARY.md
?? docs/PRE_FREEZE_ARCHITECTURE_CHECKLIST.md
?? docs/R07_SE_CORNER_FIX_DECISION.md
?? docs/R07_SE_CORNER_MACRO_LIVELOCK_ROOT_CAUSE.md
?? docs/R11_RECURRENT_WALL_ESCAPE_ROOT_CAUSE.md
?? docs/REGRESSION_INHERITANCE_PLAN_C1_C6.md
?? docs/RESEARCH_CONDITION_MATRIX.md
?? docs/RESEARCH_LOGGING_SCHEMA_C1_C6.md
?? docs/RESEARCH_VALIDITY_VERDICT_PROTOCOL.md
?? docs/RESOURCE_AND_HOME_SEMANTICS_AUDIT.md
?? docs/RNG_AND_REPRODUCIBILITY_CONTRACT.md
?? docs/ROBOT_CORRIDOR_GEOMETRY_AUDIT_V1.md
?? docs/RSSI_ROLE_PERMANENT_CONTRACT.md
?? docs/S03_CLASSIFICATION_AND_ROOT_CAUSE.md
?? docs/S03_MACRO_LIVELOCK_FIX_DECISION.md
?? docs/SCOUT_UPDATE_ORDER_AUDIT.md
?? docs/SENSOR_MODEL_CONTRACT.md
?? docs/SIMULATION_PHYSICS_AND_COLLISION_ARCHITECTURE.md
?? docs/STATE_OWNERSHIP_AND_LIFETIME.md
?? docs/STRESS_VALIDITY_SEED_SUITE.md
?? docs/TERMINATION_CERTIFICATION.md
?? docs/UNMERGED_HISTORICAL_COMMIT_CLASSIFICATION.md
?? docs/UPDATE_ORDER_FUTURE_ROBUSTNESS_CLASSIFICATION.md
?? docs/WORKTREE_HYGIENE_POLICY.md
?? docs/WORST_CASE_VIDEO_SELECTION_METHODOLOGY.md
?? docs/cleanup_audit_20261005/CLEANUP_PLAN.md
?? docs/cleanup_audit_20261005/audit_evidence.json
?? docs/cleanup_audit_20261005/final_state.json
?? docs/cleanup_audit_20261005/inventory_before.csv
?? docs/cleanup_audit_20261005/validation_after.json
?? docs/cleanup_audit_20261005/validation_before.json
?? docs/cleanup_audit_20261005/validation_comparison.json
?? docs/gate1_migration_stage5_resume_v1_evidence.json
?? docs/gate1_migration_stage5_wm_v1_evidence.json
?? docs/gate1_stage5a_v1_evidence.json
?? docs/sim_to_real_parameter_registry.json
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
?? src/swarm_simulate/wm_motion_boundary.py
?? src/swarm_simulate/wm_motion_sim.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_gate1_stage5_information_flow.py
?? tests/validate_gate1_stage5_integration.py
?? tests/validate_gate1_stage5_local_wm.py
?? tests/validate_gate1_stage5_physical.py
?? tests/validate_gate1_stage5_wm_design_gap.py
```

STAGE 5 PASS ? CHECKPOINT READY
