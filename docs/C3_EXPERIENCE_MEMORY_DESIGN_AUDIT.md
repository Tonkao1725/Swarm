# C3 EXPERIENCE MEMORY — DESIGN / ARCHITECTURE AUDIT

**Status: DESIGN ONLY. No behavioral code was written or modified for this task.**
**Audit basis:** live inspection of `src/swarm_simulate/swarm_baseline.py`, `c2_working_memory.py`, `home_observation.py`, `energy_sensor.py`, `experiment_modes.py`, `main.py`, and the orphaned legacy `experience_memory.py`/`working_memory.py`/`autonomous_foraging_controller.py`.
**C1/C2 freeze:** `research-c1-c2-common-v2` / `2b1d0b3a029680fc3a8f556850bde59a01079aa9` — not touched, not rerun, not read for writing.

> **Amendment:** [`C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md`](C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md) adds experience-based route improvement (loop pruning, bounded local shortcuts, best-route replacement) on top of this base design.
> **Final clarification:** [`C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md`](C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md) locks the cross-cycle coordinate-frame transform and confirms shortcut-safety semantics.
> **Heading-source correction:** [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md) — the final clarification's proposed heading-reference source was traced to simulator ground truth and corrected.
> **FINAL, authoritative frame design:** [`C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md`](C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md) — extends the heading-only correction to a full persistent SE(2) (x, y, heading) odometry frame, since departure *position* also varies cycle-to-cycle. **This is the document to implement against for the cross-cycle route-reference mechanism.** Read all five before approving implementation.

---

## A. Current C2 WM architecture found in code

`c2_working_memory.py` — `CycleWorkingMemory`:
- Pure odometric breadcrumb store in a **Scout-local, cycle-local frame** reset to `(0,0,0)` at the start of every cycle (`start_cycle`). No environment, Nest, Resource, or RNG dependency (module docstring is explicit about this).
- `update_executed_motion(moved_m, heading_delta_rad, ...)` integrates dead-reckoned displacement every tick and appends a breadcrumb (`WMEntry(cycle_id, x_m, y_m)`) only when it has moved ≥ `spacing_m` (0.25 m) from the last one — sparse, bounded (`maximum_entries=300`, oldest-non-origin pruned first).
- `return_target()` always returns the **newest** breadcrumb (LIFO) — a stack, not a queue: RETURN_HOME retraces the outbound path in reverse.
- `pop_if_reached()` removes the current target once within `tolerance_m=0.28` — except the single origin entry (index 0), which is never removable (this is the "F4" guarantee referenced throughout the code: the origin is always a valid final retrace target).
- `skip_unreachable()` is the exact same LIFO pop, invoked instead when the caller (not the WM object itself) has locally judged the current target unreachable (bounded stationary-progress timeout) — this is the F3 "route reacquisition" correction.
- `reset()` clears everything at the end of a completed cycle (`DELIVER` → next `EXPLORE`).

**Integration in `swarm_baseline.py`:**
- `ScoutState.working_memory: CycleWorkingMemory | None` — `None`/inert unless `working_memory_enabled=True` (gate: `if self.working_memory_enabled and memory is not None:` in `_return_command`; C1's own action/RNG sequence is provably unaffected when this is off).
- Breadcrumbs are recorded from `update_executed_motion` calls fed by the Scout's own encoder/odometry, called every tick regardless of phase (so EXPLORE and HARVEST motion is recorded too, not just literal "outbound").
- `_return_command` is the **only** WM-reading site. It layers three corrections on top of the base LIFO-retrace-with-45°-turns policy: **S4** (committed local obstacle escape, gated on a *physical body-radius* displacement, never on `memory.spacing_m` — this coupling was found and removed pre-freeze), **F3** (bounded stuck-target reacquisition via `skip_unreachable`), **F4** (origin entry never dropped by `pop_if_reached`).
- Cycle lifecycle hook (main loop, ~line 1464-1473): on `DELIVER` completion, if the Scout continues to `EXPLORE` (mission not yet complete), `memory.reset()` then `memory.start_cycle(scout.cycle_id)` are called back-to-back, with `WM_RESET` events logged for both the "cycle_completed" and "next_cycle_local_origin" transitions. **This is the exact hook point where an EM lookup/selection would need to be inserted** (see G/H below).

**Boot/Home confirmation** (`home_observation.py`) is a useful *pattern* reference for C3's own design discipline: a portable `HomeObservation`/`HomeConfirmationPolicy` core with zero sim-specific coupling, plus a documented `RealHomeAdapterStub` for the real-hardware side. EM's route-representation core should follow the same shape (a portable, sim/real-agnostic dataclass + policy, with the *acquisition* of its inputs kept sim-side).

## B. Exact boundary between WM and EM

| | Working Memory (existing, C2) | Experience Memory (proposed, C3) |
|---|---|---|
| Scope | One cycle | Across cycles (persists for the Scout's whole run) |
| Content | Raw, dense-enough breadcrumb waypoints of *this* cycle's actual executed motion | A small number of *summarized* records of *past* cycles' outcomes |
| Written | Continuously, every qualifying tick, this cycle only | Once per cycle, only at/after a defined completion point (see E) |
| Read | Every RETURN_HOME tick this cycle | Once, at the moment a new cycle's EXPLORE begins (selection), not re-read mid-cycle for navigation |
| Reset | Every cycle (`reset()` + `start_cycle()`) | Never reset mid-run; persists (bounded capacity, see N) |
| Used for | Literal path retracing (LIFO) | A soft *bias* on which direction/behavior to try next cycle, not a literal path replay of a stored route (see H/J) |

**The precise rule this design proposes:** EM never overrides or replaces WM. EM only ever influences the **EXPLORE** phase of a *new* cycle. WM is unconditionally the *only* mechanism that ever runs RETURN_HOME. This single rule is what keeps C2's Return-mechanism code path — the one thing the C1↔C2 statistical analysis already validated — completely untouched when EM is layered on top.

## C. Proposed Experience record schema

```python
@dataclass(frozen=True)
class ExperienceRecord:
    experience_id: int            # Scout-local sequential id (never a global id)
    source_cycle_id: int          # which cycle produced/last-updated this record
    local_resource_tag: str       # near-field-observed tag ("A"/"B"/"C" as currently
                                   # logged) -- see O for why this is acceptable
    route: ExperienceRoute        # see D
    path_distance_m: float        # Scout-integrated odometric path length, outbound leg
    energy_cost: float            # Scout's own internal-energy delta over the outbound+harvest leg
    harvest_elapsed_s: float      # observed time spent in HARVEST for this record
    harvest_rate_observed: float  # carried_harvest_energy / harvest_elapsed_s (Scout-observable)
    resource_score: float         # derived, see L
    outcome: ExperienceOutcome    # see F/I
    confidence: float             # see M
    success_count: int
    failure_count: int
    last_used_cycle_id: int | None
```
All fields are either (a) directly read from existing `ScoutState`/`CycleWorkingMemory` values already computed by the current controller for other purposes, or (b) simple derived arithmetic over those values. Nothing here is a new privileged read.

## D. Proposed route representation, and why it is Sim-to-Real compatible

**Recommendation: store the WM breadcrumb *list itself* (a copy of `CycleWorkingMemory.entries` at the moment of storage), not a re-encoded "compressed" format, for the first C3 implementation.**

Reasoning (from auditing the actual WM data, not guessing):
- WM breadcrumbs are already sparse (≥0.25 m apart, ≤300 entries) — they are *already* a compressed representation relative to raw odometry ticks. A second compression pass buys little and adds a translation-layer bug surface.
- They are already in the exact frame (Scout-local, cycle-origin-relative x/y) that `_return_command`'s retrace math consumes. Reusing the identical `(x_m, y_m)` pair type means EM-guided EXPLORE can reuse the *same* heading/turn-arbitration code the Return path already uses (see H), instead of a parallel implementation.
- It is Sim-to-Real transferable exactly *because* it is odometry-derived: a real robot's wheel-encoder/odometry stack produces the identical structure. No SLAM, no global map, no A*/Dijkstra, and nothing here requires simulator ground truth.

Considered and rejected alternatives:
- **Turn/translation primitive sequence** (closer to the legacy `experience_memory.py`'s `decision_sequence` of `"TURN_LEFT"/"MOVE_FORWARD"/"TURN_RIGHT"`): rejected for C3 because it replays *discrete maze-junction decisions*, which is a different (and more SLAM-adjacent, junction-graph-like) abstraction than C2's continuous odometric frame, and because that legacy design's "context matching" (`arrival_heading_quadrant`, `open_actions` via ToF) is itself a form of implicit local place-recognition that would need its own audit before reuse.
- **A single (distance, bearing) summary vector to the resource**: rejected — this is exactly the "perfect bearing to Resource" the task explicitly forbids, and it cannot be derived from Scout-local odometry without secretly encoding a straight-line shortcut the Scout never physically walked.

## E. When an Experience is created

**Recommendation: Option A — store only on a fully completed, successful cycle** (resource found → harvest completed → RETURN_HOME → NEST_REACHED → DELIVER), for the *initial* C3 implementation, with the write happening at the existing `DELIVER` handler (the same place `scout.trip_rows`/`completed_cycle_count` already get updated — see `swarm_baseline.py` ~line 996-1019).

Why not write at `RESOURCE_LIGHT_DETECTED` or `HARVEST_COMPLETE`: at either of those points the Scout has *not yet* proven it can navigate back — storing there risks committing an Experience for a route that turns out to be a dead end for Return, contaminating the very first thing a future cycle would try. A successful `NEST_REACHED`+`DELIVER` is the only point at which "this outbound route reliably leads to a resource *and* a viable return" is actually established by the Scout's own experience — this matches the task's own stated preferred principle and is the more scientifically defensible design.

## F. Whether failed experiences are stored

**Recommendation: yes, but only as a confidence *penalty on an existing record*, never as a new negative-only record (Option B, minimally).**

Concretely: if a cycle that *reused* a stored Experience (see H) fails to complete (falls back to plain exploration, or the Scout is later depleted before `DELIVER`), apply `record_failure`-style confidence decay (see M) to that *specific* Experience record. Do **not** create brand-new records purely from a failed *fresh* (non-EM-guided) cycle — a fresh cycle's failure carries no route information worth keeping (C2 has no notion of "this direction was bad" either, and inventing one for C3 would be a scope creep beyond "Experience Memory across cycles" into a full negative-space map). This keeps the negative-evidence mechanism symmetric with and no more complex than the positive one, and it only ever penalizes information the Scout *itself already chose to trust*.

## G. How Experience is selected at the start of a new cycle

Fixed, deterministic, non-AIH policy (explicitly required — C3 has AIH=OFF):

1. At the WM-reset/next-cycle hook (swarm_baseline.py ~line 1464), after `memory.start_cycle(...)`, look up `scout.experience_memory.records` (private per-Scout, see Q for exchange isolation).
2. If empty → **behave identically to C2** (no branch taken; this is the "no usable Experience" case explicitly required).
3. If non-empty → select the single highest-`(confidence, resource_score)` record (lexicographic: confidence first, score as tiebreaker) among records not already used successfully in the *immediately previous* cycle-count more than some small bound (to avoid one resource monopolizing every cycle — see N for a simpler alternative: just always pick the top-ranked one, and let confidence/score naturally shift over time; recommend starting with the simplest "always pick top-ranked" rule and only adding an anti-monopoly rule if DEV testing shows it's needed).
4. Set a new `ScoutState.em_active_route: list[WMEntry] | None` (a *copy*, not a reference, of the selected record's stored breadcrumb list) and `em_active_experience_id`.
5. Log `EXPERIENCE_SELECTED`.

No RNG call is introduced by this policy (pure deterministic ranking) — see P.

## H. Exact state-machine integration

- **EXPLORE, EM-guided variant:** when `scout.em_active_route` is set, `_explore_command` should attempt to move the Scout toward the *oldest* entry of the copied route first (i.e., outbound order — the reverse of how WM retraces RETURN_HOME, which reads newest-first) using the **same** local heading-error/45°-turn/forward-clearance arbitration already implemented for WM retrace in `_return_command` (refactor that block into a shared helper parameterized by "which waypoint list, which traversal direction" rather than duplicating it — see R). ToF/ `_forward_body_clearance_safe` remain fully active and unchanged, exactly as the task requires.
- Reaching each waypoint (same `tolerance_m` semantics as `pop_if_reached`) advances to the next one; reaching the end of the copied route hands control back to plain C2-identical EXPLORE (light-field/random-turn) for the remainder of the outbound leg, so a resource can still be found even if the old route slightly undershoots.
- `RESOURCE_LIGHT_DETECTED` firing at any point (whether from EM-guided movement or from the plain fallback) transitions to HARVEST exactly as in C2 — no EM-specific harvest logic.
- **This EM-guided EXPLORE sub-mode never touches RETURN_HOME.** RETURN_HOME remains 100% the existing WM code path, unconditionally, per the boundary in B.

## I. What happens when route replay cannot continue

If `_forward_body_clearance_safe`/side-clearance checks make the next EM waypoint locally unsafe for more than a small bounded number of ticks (reuse the exact same `return_stationary_turn_limit`-style bound already used for WM's F3 reacquisition, applied here to the EM-guided leg instead), **abandon EM guidance for the remainder of this cycle** (`scout.em_active_route = None`) and fall through to plain C2-identical EXPLORE for the rest of the outbound leg. Log `EXPERIENCE_REPLAY_ABORT` with the reason. This is a **local, bounded, safety-gated fallback**, never a privileged global re-route — consistent with the task's explicit requirement.

## J. How current-cycle WM behaves while following EM

WM is **always recording**, unconditionally, from tick 1 of the new cycle, exactly as C2 does today — `update_executed_motion` is not phase-gated in the existing code and should not become EM-gated either. This means: even while the Scout is being nudged toward an old EM waypoint, its *actual* executed motion is what gets breadcrumbed. Two consequences, both correct and required by the task:
1. If the EM-guided leg does not exactly retrace the old path (obstacle layout can differ tick-to-tick even though the maze itself is static, because ToF-driven micro-corrections vary), the WM breadcrumbs reflect **reality**, not the stored plan.
2. RETURN_HOME therefore always retraces the *actual* current-cycle path, never a blind reversal of the old EM route — this directly satisfies the task's explicit requirement and requires no special-casing in `_return_command` at all (it already only ever reads `scout.working_memory`, never `scout.em_active_route`).

## K. How completed cycles update EM

At `DELIVER` (same hook as E): build a candidate `ExperienceRecord` from *this* cycle's actual WM breadcrumbs (the outbound portion — from `start_cycle` to the `HARVEST_COMPLETE` transition point) and this cycle's own `path_distance_m`/`energy_cost`/`harvest_elapsed_s`. Then:
- If this cycle reused an existing Experience (`scout.em_active_experience_id is not None`) and it completed successfully: update that record's `success_count`, `confidence` (M), `last_used_cycle_id`; **replace its stored route** only if the new one is measurably better (shorter `path_distance_m`, or lower `energy_cost` — same "keep the best" comparison idea already present in the legacy `experience_memory.py`, adapted to the new schema) — otherwise keep the old route but still credit the confidence/success bump.
- If this cycle did **not** reuse an Experience (plain EXPLORE found a resource fresh) and completed successfully: this is a **new** record (subject to capacity/duplicate rules, N).
- `local_resource_tag` ties a record to a specific near-field-observed identity, so multiple cycles that happen to revisit the same physical resource naturally update the *same* record rather than always creating a new one — this is only possible because of the (audited, justified — see O) near-field tag read; without it, EM would have no principled way to recognize "I have been here before" at all.

## L. Resource Score proposal

```
resource_score = harvest_rate_observed / max(path_distance_m + k * energy_cost, eps)
```
where `harvest_rate_observed = carried_harvest_energy_at_completion / harvest_elapsed_s` (both already Scout-tracked fields), `k` is a fixed unit-reconciliation constant (proposed `k=1.0` as a neutral placeholder — **explicitly not tuned against C1/C2 outcomes**, per the task's own instruction), and `eps` a small floor to avoid division blowup. This is a direct, interpretable "reward per unit of what it cost me" ratio, replacing the legacy `experience_memory.py`'s fixed `resource_reward_units=100.0` constant with the Scout's own *actually observed* harvested amount — a meaningful improvement in scientific honesty over the legacy design, since the legacy formula's "reward" was a hardcoded number unrelated to what was truly harvested.

## M. Confidence proposal

- **Initial confidence on first successful store: 0.50** (matches the legacy design's own starting point — a reasonable, literature-plain "neutral prior" choice, not derived from tuning).
- **Successful reuse:** `confidence = min(1.0, confidence + 0.10)`.
- **Failed reuse (abandoned mid-replay, or completed-but-not-delivered):** `confidence = max(0.10, confidence - 0.20)` — asymmetric (failure penalized more than success rewards), and **never driven to zero/removed by confidence alone** (a floor, not a blacklist) — same asymmetric-but-forgiving philosophy already present in the legacy `experience_memory.py`'s `record_failure`, which is worth carrying forward as-is.
- **Aging/decay:** **not needed yet in C3.** A run is bounded (3600s, single continuous session, no persistence across separate program runs) and the number of cycles per Scout is small (single digits to low tens, per the C1/C2 final data). Time-based decay would be an untestable extra parameter with no clear grounding at this scale — recommend deferring it explicitly until a future condition's data shows it's actually needed, per the task's own "keep the mechanism simple" instruction.

## N. EM capacity / replacement / duplicate policy

- **Proposed maximum: 4 records per Scout** (a small, interpretable number — enough to remember roughly one record per known resource plus one spare, given the current world has exactly 3 concurrent resources A/B/C; not tuned, just sized to the known problem shape).
- **Duplicate definition:** same `local_resource_tag` → same record (update in place per K), never a second record for the same tag.
- **Replacement rule when at capacity and a genuinely new (different tag) record must be stored:** evict the lowest `confidence` record (ties broken by oldest `last_used_cycle_id`). Log `EXPERIENCE_EVICTED`.
- **Aging:** not needed yet (see M).
- This is intentionally the simplest policy that satisfies "bounded, interpretable, no unnecessary complexity" — no LRU-with-decay, no score-weighted probabilistic eviction.

## O. Resource-ID / privileged-information audit

Traced precisely through `energy_sensor.py`:

| Field | Category | Basis |
|---|---|---|
| `EnergyEndpoint.x_m/y_m` (true resource coordinates) | **B — simulator-only** | Exists only on the environment-owned `EnergyEndpoint` object; never placed on `EnergyReading`. **Confirmed not exposed to the controller today, and EM must not change that.** |
| `reading.endpoint_id` ("A"/"B"/"C") | **A — legitimate near-field local observation** | Populated **only** when `detected = collect_reached = (distance <= detection_radius_m=0.20m) and not confirmed_wall_block` (`energy_sensor.py` `sample()`). This is a ~0.20 m near-field read with strict line-of-sight — physically equivalent to a real robot reading a marker/tag/color code only once immediately adjacent to the source, not a remote or global broadcast. |
| `reading.distance_m`, `relative_bearing_rad` | **B for navigation, but already only used for accounting/logging** | Present on `EnergyReading` but the current controller comment at `swarm_baseline.py`~969 explicitly states *"The endpoint identity is environment/logger data only. The controller neither ranks nor navigates by rate or position."* EM must preserve this — never read `distance_m`/`relative_bearing_rad` into EM's route or score logic; use only `path_distance_m` integrated from the Scout's own WM breadcrumbs. |
| `endpoint.relative_harvest_rate` | **B — simulator-owned rate constant** | Used today only to increment `carried_harvest_energy` server-side; the Scout only ever observes the *resulting* `carried_harvest_energy`/`harvest_elapsed_s`, which is what EM's `harvest_rate_observed` must be computed from — never read `relative_harvest_rate` itself into EM. |

**Conclusion: `local_resource_tag = reading.endpoint_id` is acceptable to use as EM's record key**, because it is acquired identically to how the *existing, already-frozen* C1/C2 architecture acquires it (a near-field local sensor read, gated at 0.20 m with LOS) — EM does not gain any *new* privileged access; it only makes a *new use* (as a memory key) of information the controller already legitimately receives today but currently discards after each cycle. This distinction — same acquisition channel, new (but still local, still Scout-private) use — should be stated explicitly in any C3 paper/thesis section, since it is the single most likely point a reviewer would probe.

## P. RNG impact audit

- The proposed selection policy (G) is **fully deterministic** — no new `random.Random` calls, no new draws from `scout.rng`.
- The proposed EM-guided EXPLORE movement (H) reuses the *same* deterministic heading-arbitration arithmetic already used by WM retrace — no new RNG calls there either.
- **Net RNG impact: zero new call sites when EM is enabled, and (because the EM branch is gated exactly like the WM branch — `if self.experience_memory_enabled and ...`) *no change whatsoever* to C1's or C2's existing RNG call sequence**, since neither of those conditions' code paths would ever enter the new EM branches. This satisfies the task's explicit fairness/comparability requirement without needing any special isolation beyond the same boolean-gate pattern already proven for WM.
- If a future design iteration wants stochastic Experience selection (e.g., softmax over scores), it must draw from a **separate, dedicated RNG stream** (e.g., `random.Random(seed + 200003 * i)`, a new large-prime offset distinct from the existing `104729 * i` used for the per-Scout behavioral RNG) so that adding/removing EM stochasticity later never perturbs the existing behavioral RNG draw sequence — but this is **not** recommended for the initial C3 implementation (P recommends deterministic).

## Q. Logging/events required

Event-level (not per-tick) rows in a new `experience_memory_events.csv`, mirroring the existing `working_memory_events.csv` shape:

`EXPERIENCE_CREATED, EXPERIENCE_UPDATED, EXPERIENCE_SELECTED, EXPERIENCE_REPLAY_START, EXPERIENCE_REPLAY_SUCCESS, EXPERIENCE_REPLAY_ABORT, EXPERIENCE_EVICTED`

Fields: `sim_time_s, seed, scout_id, cycle_id, experience_id, source_cycle_id, event, route_length (waypoint count), path_distance_m, energy_cost, resource_score, confidence_before, confidence_after, selection_reason, outcome, detail`. This mirrors exactly the fields the task listed and the existing logging conventions (`decision_trace_logger.py`/`working_memory_events.csv` already establish the CSV-per-event-type pattern to follow).

Also extend `swarm_summary.json`'s per-scout block with `experience_memory_entries/reads/creates/evictions/replay_aborts` counters, mirroring the existing `working_memory_*` counters exactly (same pattern as `C1_FINAL_SUMMARY.csv`'s WM-diagnostic columns, which the earlier statistical-analysis task already established must **not** be used as a direct C2-vs-C3 performance comparator, only as a diagnostic).

## R. Exact files that would need to be modified or added during implementation

- **New:** `src/swarm_simulate/c3_experience_memory.py` (new module — do **not** resurrect/import the orphaned `experience_memory.py`; its `WorkingMemory` dependency and junction-based schema are architecturally incompatible with `c2_working_memory.py`, as established in D).
- **Modified (behavior-additive, gated):** `src/swarm_simulate/swarm_baseline.py` — add `ScoutState.experience_memory`/`em_active_route`/`em_active_experience_id` fields; add the EM-guided EXPLORE branch (gated `if self.experience_memory_enabled`); add the EM selection call at the existing WM-reset cycle hook (~line 1464); add the EM update call at the existing `DELIVER` hook (~line 1008-1019); add EM diagnostic counters to the `swarm_summary.json` per-scout block (~line 1602-1608 pattern); fix the currently-hardcoded `"experience_memory_enabled": False` in the run metadata (~line 1574) to actually reflect the passed-in flag.
- **Modified:** `main.py` — wire `working_memory_enabled=` and a new `experience_memory_enabled=experiment_mode.experience_memory_enabled` kwarg into the `BaselineSwarmRunner(...)` call (~line 538-549); fix the hardcoded `"EM=off"` in the `SWARM_BASELINE_START` log line (~line 536); add `c3_experience_memory.py` to the `source_snapshot` file list (~line 527-531, alongside where `c2_working_memory.py` is presumably already listed — verify at implementation time) so C3 runs' provenance snapshots include it.
- **Refactor (careful, behavior-preserving):** extract the shared heading-arbitration/45°-turn/forward-clearance-check block currently inline in `_return_command`'s WM branch into a small helper usable by both WM retrace and the new EM-guided EXPLORE leg (H) — must be a pure refactor verified byte-identical for the WM/C2 path (same discipline already used for the S4/F3/F4 corrections' own byte-identical-trajectory verification during the pre-freeze review).
- **New:** `docs/C3_EXPERIENCE_MEMORY_IMPLEMENTATION.md` (once approved) documenting the finalized design, superseding/formalizing this audit.
- **New tests:** `tests/validate_c3_experience_memory.py` (analogous structure to `tests/validate_c2_working_memory.py`).

## S. Exact files that must remain untouched

`src/swarm_simulate/c2_working_memory.py`, `home_observation.py`, `nest_beacon_hardware.py`, `energy_sensor.py`, `encoder_model.py`, `odometry.py`, `motion_controller.py`, `irsim_range_sensor.py`, `irsim_backend.py`, `world_builder.py`, `config/robot_world.yaml`, `config/resource_harvesting_config.json`, `config/robot_world_runtime.yaml`, `config/c1_c2_research_freeze_manifest.json`, `config/nest_beacon_hardware_profile.json`, all `results/final_c1_c2_v2/**` raw/summary/statistical/graph outputs, and the `research-c1-c2-common-v2` tag itself. (The orphaned `experience_memory.py`/`working_memory.py`/`autonomous_foraging_controller.py` also should not be edited — they belong to the separate, inactive legacy single-robot path and editing them risks an unrelated behavior change to whatever still exercises that path in `trip_limited` mode.)

## T. Risks of accidentally turning EM into SLAM/global navigation

1. **Storing/reading `EnergyEndpoint.x_m/y_m`** — the single highest-risk mistake; must never appear anywhere in `ExperienceRecord` or the selection/replay logic. Guard: a code-level assertion/test that `c3_experience_memory.py` never imports or receives an `EnergyEndpoint` object, only scalar Scout-observed values.
2. **Reading `reading.distance_m`/`relative_bearing_rad` into scoring** — would smuggle in simulator-true straight-line geometry under the label "observed." Guard: only ever use `path_distance_m` integrated from WM breadcrumbs (Scout's own walked distance, always ≥ true straight-line distance).
3. **Cross-cycle route splicing/shortcutting** — e.g., "if two stored records share a nearby waypoint, connect them" — this is a graph/topological-map behavior and must not be introduced; each `ExperienceRecord` route stays a single, independent, cycle-local breadcrumb list, never merged into a larger structure.
4. **Confidence/score secretly becoming a full utility function over hidden state** — keep the formula in L fixed and simple; if a future iteration wants a richer score, it must still be provably built only from fields already listed in C, never a new privileged read.
5. **EM silently affecting RETURN_HOME** — guarded structurally by the boundary rule in B/J: `_return_command` must never read `em_active_route`.

## U. Proposed minimal implementation sequence

1. Fix the two provenance bugs found in R (hardcoded `EM=off`/`experience_memory_enabled: False`) as a small, isolated, C1/C2-behavior-neutral cleanup commit, gated so it changes only logged metadata, never behavior. Verify byte-identical C1/C2 trajectories after.
2. Add `c3_experience_memory.py` with the schema (C), score (L), and confidence (M) logic, unit-testable in isolation with no simulation dependency.
3. Wire the cycle-completion write path (K) only — no read/selection yet — and verify `EXPERIENCE_CREATED`/`EXPERIENCE_UPDATED` events look correct on a short DEV run with `experience_memory_enabled=True` but selection disabled (a temporary internal flag), confirming C2-identical behavior throughout (since nothing reads EM yet).
4. Add the selection (G) + EM-guided EXPLORE branch (H) + abort fallback (I), still gated behind `experience_memory_enabled`.
5. Add capacity/eviction (N) and the full logging set (Q).
6. Full DEV test plan (V) before any candidate "final" C3 run.

## V. Proposed DEV test plan before any final C3 experiment

Using **development seeds only** (never the canonical R01-R20 set, per project convention):
1. **C2-equivalence regression:** run the same DEV seeds with `experience_memory_enabled=False` before/after each implementation step in U; require byte-identical `swarm_trajectory.csv` to the current C2 baseline at each step until step 4.
2. **EM-off-by-construction check:** with `experience_memory_enabled=True` but EM store empty (first cycle of a run), confirm the Scout's first cycle is byte-identical to C2's first cycle (no behavior difference is possible until at least one successful cycle has completed).
3. **Single-resource single-Scout smoke test:** confirm one `EXPERIENCE_CREATED` after the first successful delivery, with sane `path_distance_m`/`energy_cost`/`resource_score`.
4. **Reuse smoke test:** confirm cycle 2 selects the cycle-1 record (`EXPERIENCE_SELECTED`), attempts EM-guided EXPLORE, and that WM still independently records the *actual* cycle-2 path (J).
5. **Replay-abort smoke test:** artificially block the stored route (DEV-only obstacle tweak in a throwaway config, never `robot_world.yaml` itself) and confirm `EXPERIENCE_REPLAY_ABORT` + safe fallback to plain EXPLORE, with no crash/deadlock.
6. **Eviction test:** force >4 distinct resource tags (DEV-only extra sources) and confirm the lowest-confidence record is evicted, never the origin/active one.
7. **RNG-isolation check:** confirm C2 DEV-seed runs produce identical `swarm_events.csv` action sequences whether `c3_experience_memory.py` is imported/present or not (proves zero RNG/behavior leakage per P).
8. Only after all of the above pass: propose a DEV01-03-style multi-seed diagnosis run (mirroring the C2 post-architecture DEV rerun precedent) before any canonical/final C3 request.

## W. Confirmation

**C2 → C3 difference = Experience Memory ON only.** WM remains ON and behaviorally identical (B, J). Exchange remains OFF (Q notes explicitly: no cross-Scout read, no shared store — `scout.experience_memory` is a per-`ScoutState` instance, never a runner-level/shared object, exactly mirroring how `scout.working_memory` is already instantiated per-Scout at `swarm_baseline.py`~line 372). AIH remains OFF (G: selection policy is fixed/deterministic, no hormone state anywhere in it). No C1/C2 file is modified by this audit; no behavioral code was written; no simulation was rerun.

---

**C3 EXPERIENCE MEMORY DESIGN AUDIT: COMPLETE — WAITING FOR APPROVAL**
