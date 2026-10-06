# Gate 1 migration Stage 3 V1 — task proposal / commit

Date: 2026-10-06. **STAGE 3 PASS — checkpoint ready.** Gate 1 remains PROVISIONAL. Gate 2 remains FROZEN for simulation architecture. Gate 3 and Gate 1 Stages 4/5/6 are NOT STARTED. This is a default-off engineering checkpoint, not a research result or Git commit/tag.

Authority: the accepted [Stage 2 report](GATE1_MIGRATION_STAGE2_V1.md) and evidence, [migration audit](GATE1_HISTORICAL_GT_MIGRATION_AUDIT_V1.md), [observation boundary](SWARM_OBSERVATION_BOUNDARY_V1.md), and frozen [temporal/contact contract](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md). Exact commands, hashes, results, file inventory and final status are in [machine-readable evidence](gate1_migration_stage3_v1_evidence.json).

## Inspection before runtime edits

The worktree was already dirty, including the runtime YAML difference, the Stage 1/2 runner and untracked implementation/audit files. `results/gate1_stage3_v1/before.json` records HEAD, status and 22,045 existing file hashes. Its mutation inventory was written before runtime edits. All 24 recorded Stage 2 implementation/frozen-source/trace hashes matched the snapshot. No reset, stash, checkout, delete, merge or commit occurred. Existing Stage 0/1/2 evidence and all 515 inventoried Stage 2 artifacts remain unchanged; frozen source and prior frozen evidence remain unchanged.

## Mutation inventory and ownership

The complete line-level pre-edit inventory is `results/gate1_stage3_v1/mutation_inventory.json`. It covers `_command_for`, Explore, Return, EM guidance, start/continue turn, clear escape, obstacle escape, side turn, contact recovery and body-clearance helpers. The additional characterization records immediate harvest and recovery latch writes and demonstrates why calling historical dispatch and then vetoing its result is invalid. Local temporary assignments in the inventory are distinguished from live mutation by the following ownership table.

| Owner | Effects and call sites | Stage 3 treatment |
| --- | --- | --- |
| A: task transaction | Phase; turn remaining/reason and counters; escape direction/count; recovery maneuver steps/stage/departure bookkeeping; blocked/solar-progress fields | Evaluate on a lazy field journal; apply only after authorization and all commit checks |
| A: acquisition/harvest task | Resource identity/start time/elapsed reset; acquisition/episode/collection/return counters; collected timestamp; Return/Home transition | Journal task effects; authoritative harvest ledger preview stays in Stage 2 owner |
| A: delivery/cycle | Delivery/completed-cycle counters; trip row/distance reset; collected timestamp/binding clear; trip/started-trip/cycle transition | Journal; accepted action schedules the historical post-physics delivery event |
| A: WM task | `pop_if_reached`, `return_target` read count, `skip_unreachable`; target lock/stuck/reacquisition/committed-escape fields | Execute original WM methods on field overlays, preserving LIFO/tolerance/origin guards; never clone a WM instance |
| A: EM task | Current target/lookahead; commit reach/route exhaustion/abandonment; replay/shortcut counters and blocked-pair set; target lock/stuck/attempt fields; pending log events | Execute original methods on field overlays; journal counters/collections/events; never clone an EM instance or Experience records |
| A: RNG | Explore/Return first draw and conditional direction draw | Isolated temporary RNG initialized from the live checkpoint; resulting state applied exactly once on acceptance |
| B: environment sensing | Historical per-tick raw observation/source sample, sensor sequence, authoritative acquisition cache | Same sampling phase even on veto; cache is sensing evidence, not Scout acquisition rebinding |
| B gated by A | HARVEST rate/dt/capacity/elapsed ledger, payload release | Stage 2 privately evaluates on eight explicit ledger fields; immutable ack informs planning; exact prepared ledger delta commits only with task acceptance |
| B: independent physical/mission | Actual-body energy/minimum/depletion; time; pre-tick maintenance/restoration; Nest/target/all-depleted/time/trip authority | Remains at historical call sites; task veto does not disable physics or independent accounting |
| B gated by accepted event | Nest delivery credit and task-event recharge/withdrawal | Historical post-physics DELIVER handling runs only for an accepted DELIVER action; veto cannot trigger it |
| C: validation/logging | Physical pose/coverage/distance, CSV formatting and independent physics trace | Sink/supervisor only; no validation result enters proposal or authorization |
| D: later-stage recovery | Existing simulator latch clearing and post-physics contact/no-progress/recovery completion | Existing latch write is a named private environment commit operation at the same pre-physics phase; no frozen guard wiring or new recovery policy. Task-side recovery progress is suspended on veto |
| D: later-stage memory motion | Actual-body WM integration, persistent EM odometry, shortcut travelled-distance accumulation | Accepted path unchanged. Veto suspends task-side integration. Signed motion/frame compatibility remains deferred to Stages 5/6 |

Post-physics accepted HARVEST_COMPLETE route snapshot and accepted DELIVER WM reset/EM storage/selection remain at their historical event sites. They do not move into pre-physics proposal evaluation. Their eligibility comes from the committed action; a veto returns TASK_VETO and cannot dispatch these task events. Scout ordering and the single batched physics step remain unchanged.

## Development implementation and information boundary

Enable all three explicit constructor options: `development_task_observation=True`, `development_environment_accounting=True`, `development_task_transactions=True`. Stage 3 defaults OFF and rejects configuration without Stages 1/2. Main/research configuration and condition files are unchanged.

`task_transaction.py` provides frozen, slotted `TaskProposal`, `PendingDelta` and `TaskAuthorizationRequest`. The proposal contains token, Scout identity, generation, observation sequence, command/action, scalar/tuple task deltas, event intents, named mechanism-operation receipts, accounting-operation name and RNG-advancement flag. No source registry, pose, geometry, collision truth, backend, callback or mutable mechanism reference is included. Existing own-memory coordinate changes are represented by named pending local-memory operations; their values remain private prepared data and are absent from the public packet. Source identity remains an allowed scalar task binding.

Authorization receives only token, Scout ID, generation, observation sequence and command. It receives no phase, action, condition flags, memory/Experience data, source identity/registry or environment handle. The development seam `_development_task_authorization` returns exactly bool True (ALLOW) or False (VETO); default is ALLOW. It cannot supply a replacement command. No Recovery Guard is called. The private pre-commit fault-injection hook receives a frozen proposal, with no callback in the proposal itself.

The private composer evaluates the original canonical `_command_for` and its whitelisted helpers using `FieldJournal` overlays. Fields are read lazily; only touched containers are shallow copied, with representable entries checked. No duplicate Scout, runner, environment, WM, EM or record object is built. Original mechanism arithmetic executes against an overlay rather than a live mechanism. Commit applies the prepared values; it does not invoke those methods again or recompute navigation. The planner has a clock-only environment facade with an inert latch-write collector, immutable local ranges/light/Home evidence, scalar configuration and a narrow accounting request method. It cannot obtain a raw source/backend object through the facade.

The Stage 2 owner shares the same accounting arithmetic between historical immediate requests and private previews. Preview uses only eight explicit scalar ledger fields, not a second Scout. Source existence, first matching identity/rate, current acquisition eligibility, payload capacity, dt and trip completion remain owner decisions. The prepared binding includes ledger, time/dt, scalar source identities/rates, acquisition evidence and relevant accounting configuration. These bindings and prepared ledger deltas stay private. Acks are not applied by the controller.

## Lifecycle, RNG and atomicity

PROPOSED becomes either COMMITTED once, or VETOED/DISCARDED. Each proposal is privately bound by identity to its Scout, generation, task-state fingerprint with owned mechanism identities and prepared journal/accounting delta. It also binds the observation sequence, latest proposed sequence and synchronous time. Resolution consumes the token before checking it. Wrong Scout, altered/forged/malformed packet, observation/version mismatch, stale sibling, intervening state/eligibility/time mutation, invalid authorization, duplicate commit and commit-after-veto fail closed. No commit recomputation occurs.

The state fingerprint is a private supervisor stale-state check, including RNG/WM/EM owner identity. Independent physical pose and reporting sinks are excluded and never read by this check; the physical-pose poisoning test proves this. Raw task/memory state and private identity digests never enter authorization or a public packet. Identity digests do not enter behavioral traces or steer a command. Independent validation traces remain sinks. This does not claim the entire legacy runner is portable or that later-stage truth dependencies are removed.

All fallible validation, optional failure injection and environment latch-object acquisition precede writes. Accounting bindings are checked again after the hook. The subsequent valid historical commit consists of ordinary owned-field assignments, RNG `setstate`, prepared ledger assignments and the existing latch assignments. It is synchronous, with no callback or reevaluation inside the write phase. Arbitrarily monkeypatched assignment descriptors or concurrent mutation of private owners are outside the valid historical runtime model; this is not a general database transaction/security sandbox.

A temporary RNG receives `getstate()` from the live RNG. Planning advances that temporary state with the original draws; acceptance copies its final state once. Veto, authorization exception and pre-commit failure leave the live state untouched. Per-Scout seeds and source RNG are unchanged. Three repeated vetoes followed by acceptance reproduce fresh historical task/RNG/WM/EM state in all 17 branch fixtures.

## Tests and deterministic evidence

Final transaction falsification: **45 PASS, 0 FAIL**. Fixtures cover forward/random/escape/acquisition/recovery Explore, active/completion/loss/retarget harvest, ordinary/Home Return, WM pop/skip, EM waypoint reach/shortcut, delivery cycle/trip-complete, repeated veto/retry, duplicate/veto/stale/wrong-Scout/sequence/version/state/eligibility/clock rejection, malformed/forbidden capability packets, authorization exception, missing observation, frozen scalar packet closure and failures before task/accounting/memory commit. Complete serialized Scout/RNG/WM/EM state is compared on rejection and against historical acceptance. Mandatory nonzero actual-body/yaw energy debit is independently verified after veto.

Real-loop veto: **5 PASS, 0 FAIL**. Four phase fixtures run the actual batched simulator loop with unchanged task state, zero applied commands, advancing time and no unauthorized harvest/delivery/withdrawal events. A fifth independent test-side imposed body displacement/yaw proves physical distance/energy still advance while WM/EM task motion and trip bookkeeping remain suspended. This imposed displacement is an accounting/suspension witness, not a claim about collision/push mechanics or physical sensor hardware.

Pre-commit characterization: **4 PASS**. Stage 1 observation poison checks: **10 PASS**. Stage 2 accounting golden checks: **21 PASS**. All six required runtime/condition/Home/energy/all-depleted/termination suites PASS; Home has 15 passing checks. The unchanged architecture suite has **16 PASS and 1 expected FAIL**: its historical no-edit assertion detects the explicitly authorized `swarm_baseline.py` migration. It is neither weakened nor treated as an unexplained behavioral failure.

One initial Home suite execution failed its source-inspection check because the canonical dispatch function had been renamed. Implementation was corrected to retain `_command_for` as the canonical historical dispatch with an early development branch. The original assertion and tests were preserved, and the final suite passes. No accepted-path behavioral parity failure occurred.

Seven accepted characterization scenarios were replayed through default OFF, Stage 1 only, Stage 2 only and two final independent Stage 3 ALWAYS-ALLOW runs. Original Stage 0/1 entrypoints were also rerun. All seven final aggregate traces are byte-identical to the accepted reference SHA-256:

`4907f84209546ced49fc2b01889efd8e199e50f4e9a09071f195623900383919`

These traces include every per-command complete Scout/RNG/memory before/after state, applied batch, independent simulator validation, final summary and CSV artifacts. No parameter tuning or trace normalization change was introduced. Earlier Stage 3 development repetitions also match that hash; final evidence identifies the final repetitions explicitly.

All 12 frozen Gate 2 source/test hashes match. Four fresh behavioral suites exactly match the accepted frozen output hashes: temporal/contact `b55781519a684938aa189e19761a299e660a70e605c785071ad9ece126fa587a`, lifecycle `655f883c28b16c9d0155b0969a7746dcac63c37ae2824d0b1f5db4a019fb463a`, spatial `c63c21cc036f6b2968a05f79c97da4aa6da980dd997362b606c17e936a8932f0`, physical `ef08e67925eeaf0d55012840d9131bd2639c298bf9f2d2c80bd59ed42ab79dac`. Prior frozen evidence remains unchanged. `git diff --check` passes.

## Scientific invariance and remaining Gate 1 work

Source placement/activity/rates/selection/ties, detection/LOS/thresholds, Home semantics, capacities, harvest dt/pause/completion, payload-at-Home exception, energy coefficient/formula/minimum, Nest conservation, absorbing target and termination priorities, RNG draws/order, Scout order, physics batching, accepted WM/EM/Experience semantics, Exchange, AIH, conditions and seed/config files remain unchanged. Default and accepted-path parity support that conclusion for the established valid fixtures. They do not guarantee future guarded mission performance.

Historical physical recovery success still reads actual simulator displacement/yaw/contact/stop. Historical WM/EM motion still uses actual-body quantities. WM's negative-motion behavior is a known unresolved design issue. Stage 3 only suspends task-side progression on veto; it does not select a replacement motion source, repair signs/frames or integrate frozen recovery. Hardware sensing/actuation and the frozen prototype abstraction's calibration/coverage assumptions remain unresolved. Stages 4/5/6 and later Gate 1 closure require separate work. Gate 3 is unopened.

## Files and worktree

Stage 3 modifies existing `src/swarm_simulate/swarm_baseline.py`, the previously untracked `src/swarm_simulate/environment_accounting.py`, and the gate ledger `docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md`. It adds `src/swarm_simulate/task_transaction.py`; `tests/audit_gate1_stage3_precommit.py`, `tests/run_gate1_stage3_regression.py`, `tests/validate_gate1_stage3_parity.py`, `tests/validate_task_transactions.py`, `tests/validate_task_veto_runtime.py`; this report and its evidence JSON. Generated evidence is confined to `results/gate1_stage3_v1/` and inventoried separately.

Diff summary: a default-off proposal/authorization/commit branch and veto suspension in the runner; shared authoritative accounting preview/validated assignment commit; a lazy field journal and frozen narrow packet types; deterministic characterization, veto/adversarial/runtime/parity tests and isolated regression artifact routing; checkpoint documentation. No frozen Gate 2 or mechanism source is changed.

Exact final `git status --short`, cumulative tracked `git diff --stat` (including pre-existing Stage 1/2 and runtime YAML changes), and per-file hashes/line counts are in the evidence JSON and `results/gate1_stage3_v1/final_worktree.json`. Untracked historical/audit files remain pre-existing work; they are not Stage 3 additions. The runtime YAML hash is identical to the initial snapshot.

## Final worktree snapshot

Cumulative tracked diff against HEAD (includes pre-existing changes):

```text
 config/robot_world_runtime.yaml      | 168 +++-----------
 src/swarm_simulate/swarm_baseline.py | 419 +++++++++++++++++++++++------------
 2 files changed, 311 insertions(+), 276 deletions(-)
```

Exact `git status --short`:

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
?? tests/validate_environment_accounting.py
?? tests/validate_gate1_stage0_stage1.py
?? tests/validate_gate1_stage2_parity.py
?? tests/validate_gate1_stage3_parity.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_recovery_temporal_contact.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
?? tests/validate_task_observation_boundary.py
?? tests/validate_task_transactions.py
?? tests/validate_task_veto_runtime.py
```
