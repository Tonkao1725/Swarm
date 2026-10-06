# Gate 2 unconditional zero reset handoff defect repair V1

Date: 2026-10-06. **DEFECT REPAIRED — GATE 2 RE-FROZEN** for the existing simulation architecture, with this superseding repair manifest. Gate 1 remains PROVISIONAL; Stages 0-3 retain PASS. Stage 4 remains **BLOCKED/PENDING RESUMPTION**. Gate 3 and Stages 5/6 remain NOT STARTED. No Stage 4 integration was resumed.

Authority: the narrowly authorized reset defect repair and the unchanged documented zero handoff. [Stage 4 blocker report](GATE1_MIGRATION_STAGE4_V1.md) remains the historical pre-repair record. [Repair evidence](gate2_reset_handoff_defect_repair_v1_evidence.json) records exact commands, old/new hashes, repeated outputs and status. Old manifests and results are preserved, not overwritten.

## Reproduction and root cause

Before editing, all recorded Stage 4 sources and 12 frozen source/test hashes matched. `results/gate2_reset_handoff_repair_v1/before.json` snapshots HEAD, dirty status and 60 relevant file hashes. The old guard and blocker-test source are also preserved as exact byte copies. The original blocker ran against the unmodified guard: **2 PASS / 4 FAIL**. Both terminal origins permitted an immediately authorized -0.22 m/s frontal or +0.22 m/s rear departure on the first fresh reset frame.

The old guard handled contact and called the maneuver core before deciding whether to return a handoff. Contact could therefore enter BACK_OFF. Only a core result that remained NORMAL reached the zero handoff return. Replacing BodyMotion with zero did not prevent command generation.

## Exact implementation change

Only `sensor_recovery_guard.py` changes production behavior. The pending-handoff branch now runs after existing packet/freshness/coverage validation but **before contact departure selection and any maneuver-core decision**. A usable interval consumes the handoff, advances the core's sensing sequence and clears its invalid-frame count, then returns:

`Command(0, 0), PASS_THROUGH, RESET_HANDOFF, task_progress_allowed=False`.

The core remains NORMAL with zero previous command. No BodyMotion is accumulated, no BACK_OFF begins, and no departure/application authority for a nonzero command is issued. The next valid frame executes the original contact/core path. No core, provider, temporal helper, types, sensor model or recovery parameter was changed.

The existing lifecycle regression's replay case now explicitly requires a zero PASS_THROUGH handoff before its original COMPLETED sensing-hold assertion. The Stage 4 blocker test now asserts the documented handoff in every case; its expected command/status/permission predicate is unchanged. Assertions that verified the old defect's immediate departure were removed and replaced with the stronger unconditional contract assertion, not relaxed to accept both behaviors.

Before: `terminal → reset → valid contact → BACK_OFF departure`.

After: `terminal → matching reset → usable fresh interval → zero handoff → next fresh interval → existing normal/contact evaluation`.

## Usable sensing and rejection semantics

The existing packet checks, consecutive sequence/capture/clock high-water marks, body validity and assessment structure still run first. A handoff additionally requires at least one current SAFE command-bound local proof, using the unchanged `temporal_authorized` helper and matching capture time. This is evidence of usable sensing, **not permission to execute that proof's command**. At contact, a current SAFE pure-linear ±0.22 m/s AWAY proof is required, matching the existing contact eligibility rule; no direction is selected until the next frame.

| First post-reset input, for both terminal origins | Result | Handoff pending? |
| --- | --- | --- |
| Clear valid frame | Zero PASS_THROUGH, task permission false | No |
| Valid frontal or rear contact with current AWAY proof | Zero PASS_THROUGH, task permission false | No |
| Known frontal blockage with another current SAFE local continuation | Zero handoff; the next frame may enter BACK_OFF | No |
| All continuations occupied or local coverage fully unknown | ACTIVE zero evidence-unavailable hold | Yes |
| Unknown contact attribution | ACTIVE zero evidence-unavailable hold | Yes |
| Expired/missing usable temporal authorization | ACTIVE zero evidence-unavailable hold | Yes |
| Invalid BodyMotion, stale capture, replay, malformed or missing coverage | Original invalid-observation stop/budget behavior | Yes |
| Fresh usable packet after rejection | Exactly one zero PASS_THROUGH handoff | No |
| Third invalid frame | Original FAILED zero terminal latch | Cannot consume until another matching reset |
| Repeated unusable coverage through five seconds | Original FAILED RECOVERY_TIMEOUT | Cannot consume until another matching reset |

A spatially occupied result is not necessarily an invalid sensing frame: known obstruction with a separately current SAFE proof can consume a stationary handoff. Fully unknown/occupied continuations and unsupported contact cannot. The fix does not infer free space from unknown evidence or move during handoff.

Invalid-frame budget stays three. The existing guard's nominal five-second hold clock continues during unusable evidence and is not restarted by handoff. A valid handoff clears the invalid count, as a valid core observation previously did. If rejection already opened a sensing-hold episode, that episode is preserved: a subsequent clear frame resolves it with the existing COMPLETED zero result, after the mandatory handoff. Episode IDs/high-water marks, active-reset rejection and terminal latch behavior remain unchanged.

## Deterministic matrix and attribution

The new local-contract matrix passes **98 checks / 0 failures** in each independent run. FAILED and COMPLETED each cover clear/front/rear/known-blocked handoff and next-frame normal evaluation; nine unusable-input variants and recovery after each; forged nonzero result rejection; two rejected frames followed by exactly one handoff; terminal replay; three-invalid failure/retry; and five-second pending timeout.

Handoff packets include signed nonzero BodyMotion `(0.02, 0.01, 0.09)` to prove that the incoming interval is discarded. Back-off/turn totals, aggregate signed estimates, stall/verification counts and core elapsed time stay zero; previous command remains zero. On the next valid contact frame, authorized signed departure begins with zero attributed recovery travel. These are prescribed local sensor fixtures, not physical ground-truth measurements.

Application tests show that a zero handoff receipt, even replayed, never authorizes nonzero motion. Zero receipts retain the existing idempotent-zero behavior. Forged replacement with a nonzero command is rejected. Ordinary nonzero application remains single-use; terminal replay remains zero. The existing temporal/contact suite separately re-certifies replacement, sequence, reuse, delay/expiry and signed recovery semantics.

## Re-certification and historical isolation

| Final suite | Result |
| --- | --- |
| New reset repair matrix | 98 PASS, 0 FAIL; two byte-identical runs |
| Stage 4 blocker test | 6 PASS, 0 FAIL; two byte-identical runs |
| Frozen lifecycle | 25 PASS; two byte-identical runs with new hash |
| Frozen temporal/contact | 39 cases, 2 physical frontal/rear episodes PASS; 0 false-safe, 13 conservative false-blocks; paired outputs identical |
| Frozen spatial | 18 cases, 14 checks PASS; 0 false-safe, 4 conservative false-blocks; paired outputs identical |
| Frozen physical | 12 scenarios, 10 boundary checks, 2 historical regressions PASS; paired outputs identical |
| Architecture/dependencies | 16 PASS, 1 existing historical no-edit FAIL; affected file remains only the previously migrated `swarm_baseline.py` |
| Stage 1 poison / Stage 2 accounting / Stage 3 transaction / pre-commit / actual-loop veto | 10 / 21 / 45 / 4 / 5 PASS respectively |
| Required runtime, conditions, Home, energy, all-depleted, mission-termination suites | All 6 PASS; Home has 15 passing checks |
| Default, Stage 1, Stage 2 and Stage 3 characterization | Each 7 cases, byte-identical to accepted Stage 0 reference |
| `git diff --check` | PASS |

All four historical aggregate traces retain SHA-256 `4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919`. The historical Baseline runtime, task transactions, accounting, WM/EM, seeds/configuration, footprint/margins, signed thresholds, temporal model, contact classification and scientific parameters were not edited.

During development, the new blocked-wall fixture initially lay on a conservative occupied-cell boundary and correctly yielded no SAFE continuation. Its fixture was corrected to distinguish known frontal blockage with a safe reverse from a fully blocked scene; runtime parameters were unchanged. A relocated regression launcher initially missed the test-helper import path; three imports failed, were recorded, and passed after correcting the launcher. The first batch exit code reflects these launcher errors, not a final runtime failure. One old lifecycle assertion initially failed because it omitted the mandatory handoff; the explicit replacement and retained terminal assertion are described above. No failure is omitted from the repair evidence.

## Superseding freeze hashes and worktree

The old hashes are historical and must not be used to assert the repaired guard is unchanged. Of the 12 previously frozen source/test files, only **the guard and the affected lifecycle test** change. The other ten files retain their exact hashes. The non-frozen Stage 4 blocker test also changes as described above. The new manifest records every old/new hash and verifies unchanged source/configuration and prior evidence/artifacts.

The lifecycle behavior output changes from `655f883c28b16c9d0155b0969a7746dcac63c37ae2824d0b1f5db4a019fb463a` to `5d9b9eb4df79f7fca4f8c61625a310749765b1c25af49b9f0f6751153d04b2d0`. Temporal/contact, spatial and physical behavior outputs retain their respective old hashes. These unchanged outputs are not substituted for a new source certification: the repair matrix and all four paired suites certify the new guard source.

Changed existing files: `src/swarm_simulate/sensor_recovery_guard.py`, `tests/validate_recovery_episode_lifecycle.py`, `tests/validate_gate1_stage4_handoff_contract.py`, and a new gate-status entry in `docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md`. Added: this report, its JSON manifest and `tests/validate_gate2_reset_handoff_repair.py`. Generated snapshots, preserved source copies, isolated launchers/logs and individually hashed outputs reside under `results/gate2_reset_handoff_repair_v1/`.

The existing runtime YAML and Baseline runner dirty changes remain intact. No commit, merge, reset, stash, checkout, deletion or unrelated file rewrite occurred. Exact file inventory, commands, source/behavior hashes, final status and inherited HEAD diff are in the superseding manifest. **Gate 2 is re-frozen only after this defect repair certification; Stage 4 is pending separate resumption authorization.**

## Exact old and new frozen hashes

| File | Old SHA-256 | New SHA-256 |
| --- | --- | --- |
| `src/swarm_simulate/local_clearance_provider.py` | `67d107a397a6b3143d395d1d1c69096e54f36b81d0b314b7a24451ebba91e4f6` | `67d107a397a6b3143d395d1d1c69096e54f36b81d0b314b7a24451ebba91e4f6` |
| `src/swarm_simulate/local_clearance_sim.py` | `df85181c0f67284db3e24b7a89eb3bc8dde0aefa5486e373a92ba90877ca1b62` | `df85181c0f67284db3e24b7a89eb3bc8dde0aefa5486e373a92ba90877ca1b62` |
| `src/swarm_simulate/sensor_recovery_core.py` | `db76ec4728493dedc4b9f8fa314642137d8ef5367150aa416009b064cbe51d22` | `db76ec4728493dedc4b9f8fa314642137d8ef5367150aa416009b064cbe51d22` |
| `src/swarm_simulate/sensor_recovery_guard.py` | `bc09bbc36e7061a9211b85c337ee0eeab996157c52a8a81922a68ef9e6e46090` | `db3d8e03d5ad45e5d573a1998d3a2a48529df8b67b99907c6aa91ddeda30a6ec` |
| `src/swarm_simulate/sensor_recovery_sim.py` | `3d8f375366e4ac92f270f10bf2d648cae804944fe215c15945a7c8f1973b91a8` | `3d8f375366e4ac92f270f10bf2d648cae804944fe215c15945a7c8f1973b91a8` |
| `src/swarm_simulate/sensor_recovery_temporal.py` | `7e849649250cdfb2a27958c8ba7b83bd1d68bd8621df8f6a4a63fd59285c1e35` | `7e849649250cdfb2a27958c8ba7b83bd1d68bd8621df8f6a4a63fd59285c1e35` |
| `src/swarm_simulate/sensor_recovery_types.py` | `d735a6a859de8cab91f511c8ee7e3afc4faa977da2c8460aec847242c721c85f` | `d735a6a859de8cab91f511c8ee7e3afc4faa977da2c8460aec847242c721c85f` |
| `tests/validate_local_clearance_provider.py` | `6e689eca18672f44727821507f39447eb1058d696d96df04d7477c5c881931f4` | `6e689eca18672f44727821507f39447eb1058d696d96df04d7477c5c881931f4` |
| `tests/validate_recovery_episode_lifecycle.py` | `cdd1d7e729cc9793e7ff36f0beb5ff3dbf36a652c040f23e2ed37124cb2e2e3f` | `e6e61b56cecee31c8db3121c96814d87e0cac154b61e83efd4df6f9daecbf3b4` |
| `tests/validate_recovery_temporal_contact.py` | `98a8e2775b2c6ddaa8d9a7c3f99eb98a0707f55fb92ee233e8b7236fc020b3f6` | `98a8e2775b2c6ddaa8d9a7c3f99eb98a0707f55fb92ee233e8b7236fc020b3f6` |
| `tests/validate_sensor_recovery_architecture.py` | `63f23c823bf941a9596473c418a97b5a0316206cf2dfc79459070049d40a991e` | `63f23c823bf941a9596473c418a97b5a0316206cf2dfc79459070049d40a991e` |
| `tests/validate_sensor_recovery_dev.py` | `98060e3c804366299a4d217c5d7f3c39ef0b307e52e700afc047759ac9ddd2db` | `98060e3c804366299a4d217c5d7f3c39ef0b307e52e700afc047759ac9ddd2db` |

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

Tracked HEAD diff below is inherited YAML/runner work; the repaired guard/tests are pre-existing untracked files, so their repair diff is separately recorded in `guard_change.diff` and old/new hashes.

```text
 config/robot_world_runtime.yaml      | 168 +++-----------
 src/swarm_simulate/swarm_baseline.py | 419 +++++++++++++++++++++++------------
 2 files changed, 311 insertions(+), 276 deletions(-)
```
