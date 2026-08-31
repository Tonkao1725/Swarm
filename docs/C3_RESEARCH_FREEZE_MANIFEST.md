# C3 EXPERIENCE MEMORY — RESEARCH FREEZE MANIFEST v1

**AUTHORITATIVE.** This is the human-readable companion to the authoritative
machine manifest
[config/c3_research_freeze_manifest.json](../config/c3_research_freeze_manifest.json),
freeze tag **`research-c3-experience-memory-v1`**.

**FINAL C3 R01-R20 HAVE NOT BEEN EXECUTED AT FREEZE TIME.** This freeze
locks the *source and configuration*, not any research dataset.

## C3 definition

Condition 3 — Experience Memory: `WM=ON, EM=ON, Exchange=OFF, AIH=OFF`.

## Research contrast: C2 → C3

The **only** experimental difference between C2 (Working Memory) and C3 is
Experience Memory turned on. Everything else — the world, the resources,
the energy model, WM itself, RETURN_HOME, termination rules — is identical
common infrastructure. C3 adds no Experience Exchange, no AIH, no SLAM, no
global map, no global Resource/Nest world coordinates, no A*/Dijkstra/
shortest-path oracle, and no simulator absolute pose enters EM's own
behavioral logic.

## Feature matrix

| Condition | WM | EM | Exchange | AIH | `experiment_mode` |
|---|---|---|---|---|---|
| C1 baseline | OFF | OFF | OFF | OFF | `baseline` |
| C2 working memory | ON | OFF | OFF | OFF | `working_memory` |
| **C3 experience memory** | **ON** | **ON** | OFF | OFF | `experience_memory` |

## Freeze identity

- **Tag**: `research-c3-experience-memory-v1`
- **Parent freeze**: `research-c1-c2-common-v2` (commit `2b1d0b3a029680fc3a8f556850bde59a01079aa9`)
- **Development branch**: `c3-experience-memory-dev-20260831`
- **Commit resolution**: non-self-referential — resolve via `git rev-parse research-c3-experience-memory-v1^{commit}` at any later point; not embedded as a hash in this document or the manifest (same scheme as the C1/C2 v2 freeze).

## Authoritative behavioral source (13 files) — SHA-256

| File | SHA-256 |
|---|---|
| `main.py` | `422cf0c24c30fa1746d86c612f9b054c829f8547dffa63c5d0186dccc1c65731` |
| `src/swarm_simulate/swarm_baseline.py` | `ca1a8cc255f5a263ae45671bec8c1219a7cd0f2d8cf2b9ae4b092a89ec3ff155` |
| `src/swarm_simulate/c2_working_memory.py` | `b9a25db85f387f005be2bdee81edf0eb7982c62ebb20be224fc5f47af478b48d` |
| `src/swarm_simulate/c3_experience_memory.py` | `cf7c9d69a308cc1ea4565fc9a95bdaa16f2a0a698377b991af88d7a8325391c5` |
| `src/swarm_simulate/home_observation.py` | `1aa9093df63183afc18a9050c7b89b622c0c7eff39e9c9bfac3cc2f4e1cd20e4` |
| `src/swarm_simulate/nest_beacon_hardware.py` | `e40d9d65bdfb80d8e4ff4239d3c941aef5c4af50e0a3b4e662da775628f4d920` |
| `src/swarm_simulate/energy_sensor.py` | `608befe45fe77c7a3b9a9c23c6d9b373bf642158a8e458e032d072a43ea3d3e1` |
| `src/swarm_simulate/irsim_range_sensor.py` | `a8678a639dddbad2e0b3567e96406ac93228cbf4f0d7838014dcd8d7e6f8efc0` |
| `src/swarm_simulate/motion_types.py` | `d2b6ad2441504bd53b277e8c651dc7e7fe736b59c36cbe58a685e11f89af1a8d` |
| `src/swarm_simulate/sensor_types.py` | `5ec97d5d6eaf6114106371396fcf4cc524d0305cb3ba2f88795010acdcc07af5` |
| `src/swarm_simulate/world_builder.py` | `abfbdb4868ddf041a9413f996bad809db8fc041aa3277e89f105283566e40d1f` |
| `src/swarm_simulate/experiment_modes.py` | `eb0f9bdd873d2b154c1a2f9dab99ee50cf3731f84973ecfb4da34f567e115dc7` |
| `src/swarm_simulate/result_logger.py` | `56e5256a45af26176f54109f907078e92ea21adf585ad91ce17b84bd5123998e` |

Only `c3_experience_memory.py`'s hash differs from
`config/c3_research_freeze_candidate_manifest.json` (now marked
superseded/non-authoritative) — the final `energy_cost` logging
correction. All 12 other files are byte-identical to that candidate.

**Verification note**: these hashes are computed from the **Git index**
(`git show <ref>:<path> | sha256sum`), not a plain filesystem `sha256sum`.
On this Windows working tree, `src/swarm_simulate/swarm_baseline.py`
currently has CRLF line endings on disk while Git normalizes to LF on
commit (`core.autocrlf`) — a plain filesystem hash of that one file will
**not** match the table above; `git show`-based hashing will. `main.py`
and `c3_experience_memory.py` were already LF on disk, so their disk and
index hashes agree.

## Authoritative static research config — SHA-256

| File | SHA-256 |
|---|---|
| `config/robot_world.yaml` | `8488b4425e939f9d1bc88716358265fc1e507d238789c078fa3c33ad5836ca0d` |
| `config/resource_harvesting_config.json` | `096cc6f002cd699ec030de23ad5228d6fd0ae5c2daf1eaac52c8df366764200c` |

**Reference-only** (not read by the simulation control path):
`config/nest_beacon_hardware_profile.json` (`ee325474cabfb4cd5f5fe4822603723123e16074ba4d5eb58a15c77cfd9746a6`)
— the authoritative runtime values are the Python constant
`NODEMCU_ESP32_WROOM32_PROFILE` in `nest_beacon_hardware.py`, above.

**Generated runtime config, never canonical, never hashed**:
`config/robot_world_runtime.yaml`, `config/robot_world_runtime_<batch_run_id>.yaml`.

## Fixed mechanisms and parameters (frozen — no further tuning)

**WM ↔ EM boundary**: WM is current-cycle-only, resets every cycle,
records actual executed motion every tick, and is the sole RETURN_HOME
authority. EM is private per Scout, persists across cycles, and is used
only for outbound route selection/replay/improvement — never for
RETURN_HOME.

**Experience lifecycle**: `HARVEST_COMPLETE` freezes the outbound WM
snapshot → `RETURN_HOME` mutates WM normally (unrelated to the frozen
snapshot) → `NEST_REACHED` (physical Home+RSSI only) → `DELIVER` validates
the frozen snapshot (never a live re-read of WM).

**Persistent EM odometry**: private local SE(2) `(x, y, heading)` per
Scout, integrated only from `moved`/`heading_delta` — the same scalars WM
already computes each tick. No absolute simulator pose, no global map, no
global coordinates, no shortest-path computation anywhere in EM.

| Parameter | Value |
|---|---|
| EM capacity | 4 records per Scout |
| Loop-prune tolerance | 0.28 m |
| Loop-prune minimum breadcrumb span | 6 |
| Loop-prune max passes | 3 |
| Route-replacement epsilon | 0.05 m |
| Shortcut lookahead N | 4 (fixed) |
| Confidence: initial / success / failure / floor / ceiling | 0.50 / +0.10 / −0.20 / 0.10 / 1.00 |
| Selection rule | `max(confidence, resource_score)`, confidence first |
| Best-route replacement | full-cycle-validated candidate strictly shorter (outbound path length only, no composite score) |
| Shortcut fallback blacklist | `(source_waypoint_index, target_waypoint_index)`, current replay episode only, reset at `start_cycle()`/`abandon_replay()` |

Shortcut navigation success (`EXPERIENCE_SHORTCUT_SUCCESS`) is kept
strictly separate from actual distance improvement
(`EXPERIENCE_SHORTCUT_IMPROVED_ROUTE`/`EXPERIENCE_SHORTCUT_NO_IMPROVEMENT`).
An aborted shortcut never changes Confidence and never touches any
`ExperienceRecord`.

## Energy semantics (frozen, intentionally separate)

- **Resource Score `energy_cost`** = FULL-CYCLE observed Robot Energy expenditure.
- **Best-route quality** = OUTBOUND odometric path length only.

These are not to be conflated in later analysis.

## Logging schema — COMPLETE

`experience_memory_events.csv`'s `energy_cost` column is populated for all
four `validate_and_store` event types (`EXPERIENCE_CREATED`,
`EXPERIENCE_BEST_ROUTE_REPLACED`, `EXPERIENCE_ROUTE_REJECTED`,
`EXPERIENCE_UPDATED`), reconciled bit-for-bit against raw Robot Energy
accounting. This was a logging-only change — confirmed by byte-identical
`swarm_trajectory.csv` before/after across all 3 DEV seeds.

## RNG

Experience Memory adds zero `random`/RNG calls anywhere in its code. C3
mechanics are fully deterministic given the same inputs. C1/C2's RNG call
order is unchanged with EM OFF (independently proven repeatedly by
byte-identical regression across this freeze's entire development
history).

## Canonical final seeds R01-R20 (not run at freeze time)

Identical to C1/C2's canonical set:

```
R01 82784102    R06 517647040    R11 1173346196   R16 1710654405
R02 98386804    R07 565425870    R12 1191607443   R17 1729431144
R03 358777504   R08 711213266    R13 1308983833   R18 1759674302
R04 385197017   R09 1055674384   R14 1399633088   R19 1763236383
R05 413997162   R10 1116278677   R15 1672527435   R20 1985724812
```

## Execution policy — SERIAL_ONLY

Pre-freeze testing found that concurrent processes sharing a colliding
`SWARM_RUN_ID` race on the shared runtime world-config path — sometimes
crashing, sometimes completing with no error (which gives no assurance
against silent corruption). Concurrent execution with genuinely unique run
IDs was proven clean, but the code has no protection against a collision.
**Final C3 R01-R20 must execute one run at a time**, each with its own
unique output directory and run ID.

## Known limitations

- Simulation odometry is idealized/noiseless; real encoder odometry will drift (not modeled here).
- Experience Memory is private per Scout — no colony-shared EM.
- No Experience Exchange (C4/C5), no AIH (C6) — not implemented.
- No global map, no global shortest path.
- Shortcuts are local/bounded (N=4) and may abort.
- Only actually-learned, full-cycle-validated experiences can improve a route.
- The shortcut fallback blacklist is episode-local by design — a permanently blocked shortcut target is re-attempted fresh on the next replay episode; not a defect.
- Execution must be serial for final data collection.
- Not every RETURN_HOME succeeds — a pre-existing C1/C2 behavior, unaffected by EM.

## Provenance — audit chain

1. `docs/C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md`
2. `docs/C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md`
3. `docs/C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md`
4. `docs/C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`
5. `docs/C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md`
6. `docs/C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md`
7. `docs/C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md`
8. `docs/C3_EXPERIENCE_MEMORY_SHORTCUT_FALLBACK_CORRECTION.md`
9. `docs/C3_RESEARCH_PRE_FREEZE_VALIDATION_REPORT.md`
10. `docs/C3_DEV_RESULT_REVIEW.md`
11. `docs/C3_EXPERIENCE_MEMORY_FINAL_LOGGING_CHECK.md`
12. `config/c3_research_freeze_candidate_manifest.json` — **superseded, non-authoritative**, kept as historical evidence only.

---

**FINAL C3 R01-R20 HAVE NOT BEEN EXECUTED AT FREEZE TIME.**
