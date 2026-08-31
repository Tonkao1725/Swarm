# C3 EXPERIENCE MEMORY — DESIGN AMENDMENT: EXPERIENCE-BASED ROUTE IMPROVEMENT

**Status: DESIGN ONLY. No behavioral code was written or modified for this task. No C1/C2 file touched. No simulation run.**
**Amends:** [`docs/C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md`](C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md) (base design — sections A-W there remain in force except where explicitly extended below). Read the base document first; this amendment only adds the loop-pruning / bounded-shortcut / best-route-replacement mechanism on top of it.
**See also:** [`C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md`](C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md) for why a cross-cycle coordinate-frame re-anchoring transform is required, [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md) for why the heading source needed correction, and [`C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md`](C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md) Section M for the **final, authoritative** J-bis wording (full SE(2) position+heading correction, not rotation-only).

---

## A. Loop-pruning design

Operates **only** on a *candidate route array* — a plain copy of the just-completed cycle's WM breadcrumbs (`[(x_m, y_m), ...]` in outbound order, index 0 = cycle origin, last index = the point where `HARVEST_COMPLETE` fired) — built at the existing `DELIVER` hook (base doc, Section E/K). **It never touches the live `CycleWorkingMemory` object.** This directly satisfies "does pruning modify current WM or only the candidate EM route?" — only the candidate, always.

**Detection rule:** scan candidate index pairs `(i, j)` with `i < j`. A pair is a *prunable loop* when:
- `hypot(candidate[j].x - candidate[i].x, candidate[j].y - candidate[i].y) <= tolerance_m` — **reusing WM's own existing `0.28 m` `pop_if_reached` tolerance constant** (`c2_working_memory.py`), rather than inventing a new threshold. This keeps "returned near an earlier point" defined identically to what WM already treats as "reached the same place."
- `j - i >= minimum_segment_count` where **`minimum_segment_count = 6`** (fixed, not tuned) — at the WM's own `spacing_m = 0.25 m` breadcrumb granularity, 6 entries represent ≥1.5 m of actually-walked path between `i` and `j`, comfortably larger than one Scout body diameter/turn radius. This is the safeguard against pruning a legitimate tight turn, where two *sequential* breadcrumbs can end up spatially close purely from turning geometry without representing any wasted detour.

**Pruning action:** when a prunable pair is found, splice `candidate[i+1 .. j-1]` out (keep `candidate[i]` immediately followed by `candidate[j]`). Take the pair that removes the **most breadcrumbs** (maximizes `j - i`) if multiple valid pairs exist in one pass ("biggest loop first"). Re-scan the shortened candidate for further loops, bounded to **at most 3 pruning passes** per candidate (prevents any pathological runaway on a heavily self-crossing path; three passes is generous for the single-loop-detour scenario the task describes and is a fixed cap, not a tuned one).

**Hard safeguards:**
- Index `0` (cycle origin) and the last index (harvest point) are **never** eligible to be pruned away — mirrors WM's own F4 guarantee (`c2_working_memory.py`'s `pop_if_reached` never removes the final origin entry) applied consistently to the candidate builder.
- Pruning happens **once**, at candidate-construction time only (post-cycle), never live/mid-cycle, and never on any array RETURN_HOME might read.

## B. Shortcut-candidate design

Applies **only** inside the existing EM-guided EXPLORE branch (base doc Section H), while the Scout is actively replaying a stored route pointer `k` (oldest-first traversal, per base doc). Instead of always targeting `route[k+1]`, the Scout may target a **farther** stored waypoint `route[k+m]` (`m > 1`) within the bounded lookahead window (C).

**Selection rule (deterministic, no RNG):** among `route[k+1 .. k+N]`, pick the **farthest** one whose *immediate next-tick heading* passes the exact same safety pre-check every other movement in this codebase already uses — `_forward_body_clearance_safe` / side-clearance thresholds (base doc's existing gates) evaluated toward the heading required to face that candidate. This is a **greedy farthest-safe-candidate-in-window** rule: it never asks "is the whole path to `k+m` clear" (that would be a global raycast, forbidden); it only asks "is stepping toward `k+m`'s direction safe *this tick*," identically to how every other movement decision in the controller already works.

## C. Bounded lookahead rule

**Recommendation: count-based, `N = 4` stored waypoints ahead of the current route pointer, fixed before any final C3 testing.**

Why count-based rather than a raw-meters cap: breadcrumb spacing is already fixed at `spacing_m = 0.25 m` by WM itself, so a count-based window is a small, interpretable local horizon (~1.0 m of *route*, not straight-line, ahead) that scales consistently regardless of how curvy that section of the stored route was — a fixed-meters cap could span very different numbers of waypoints on a straight vs. winding section, making its effective "how far ahead can I see" behavior inconsistent. `N = 4` is proposed as a small, conservative default (not tuned against outcomes); it may be revisited only through the DEV test plan (Q), never by trying values until a final C3 run "looks better."

## D. Sensor/local-information restrictions

The shortcut mechanism may read **only**:
- the stored EM route itself (Scout-local coordinates, already copied out of a past cycle's WM),
- the *live* current-cycle WM object's own `x_m, y_m, heading_rad` (already read by the base EM-guided EXPLORE branch — not a new coupling),
- the current tick's sensor snapshot (`front_m`, `left_m`, `right_m`, and whatever `_forward_body_clearance_safe` already consumes).

**Explicitly forbidden**, restated for this mechanism specifically: global raycast/visibility queries, `EnergyEndpoint`/Nest world coordinates, any simulator "is the straight line clear" oracle, and any form of teleporting/skipping physical travel — the Scout must execute every tick of movement toward the chosen candidate exactly like any other movement command.

## E. Shortcut success/abort criteria

- **`EXPERIENCE_SHORTCUT_ATTEMPT`** — logged the tick a farther-than-`k+1` waypoint is selected (B).
- **`EXPERIENCE_SHORTCUT_SUCCESS`** — logged only when the Scout's position comes within the same `tolerance_m = 0.28 m` used everywhere else to that *specific targeted* waypoint `route[k+m]` (not merely "moved closer," which the task explicitly disallows as a success criterion). On success, the route pointer jumps to `k+m` (the skipped `k+1..k+m-1` are considered consumed).
- **`EXPERIENCE_SHORTCUT_ABORT`** — logged when the Scout fails to make bounded net local progress toward the shortcut target within the same stuck-tick bound already used for WM's F3 route reacquisition (base doc), or the per-tick safety pre-check (D) repeatedly fails beyond a bounded retry budget (reusing the existing `escape_turn_limit`-style bound, same constant already governing the S4 committed-escape retry budget). On abort, **fall back to `route[k+1]`** — i.e., degrade to plain, non-shortcut EM waypoint-by-waypoint replay for this leg, **not** all the way to plain C2 exploration (that broader fallback, from the base doc's Section I, is reserved for when even ordinary EM replay — not just the shortcut attempt — cannot continue). This nested fallback (shortcut → plain EM replay → plain C2 EXPLORE) is the safest structure: each layer only gives up as much as it has actually proven doesn't work.

## F. Full-cycle validation rule

**A candidate route (whether shortcut-derived, loop-pruned, or simply the fresh unmodified breadcrumbs) becomes eligible to replace the stored best route only after the complete sequence: resource reached → `HARVEST_COMPLETE` → `RETURN_HOME` → `NEST_REACHED` → `DELIVER`.**

Audited whether `DELIVER` specifically (vs. stopping at `NEST_REACHED`) is required: yes, keep `DELIVER` as the bar. In the current code (`swarm_baseline.py`), once `phase` becomes `DELIVER` at `NEST_REACHED`, the very next command dispatch unconditionally completes the delivery (`scout.delivery_count += 1; ...`) with no further physical travel or failure mode in between — so requiring `DELIVER` costs nothing extra in practice, while staying consistent with the *identical* "successful cycle" bar the base document already set in Section E for creating the very first Experience record. Using a weaker bar here (just `NEST_REACHED`) would create two different validation standards for the same underlying concept, which is unnecessary inconsistency.

## G. Best-route replacement rule

**Recommendation: pure shorter-validated-route replacement — `candidate.path_distance_m < stored.best_path_distance_m − 0.05 m` (a small fixed epsilon guarding against floating-point/odometry noise, not a tuned threshold) triggers replacement. No composite multi-objective score.**

This directly reproduces the task's own worked example (18.2 m stored; 16.7 m validated → replaces; 19.4 m validated → does not replace; 14.9 m validated → replaces). Energy cost and confidence are tracked (J) but are **not** blended into the replacement decision — per the task's own explicit instruction to keep the first implementation simple/interpretable and to keep route quality and resource quality as separate concerns (see next section). If a future iteration wants a composite metric, that is a separate, later design decision requiring its own audit — not part of C3's initial implementation.

**Route quality vs. Resource Score — kept strictly separate**, per the task's explicit requirement:
- **Resource Score** (base doc Section L) continues to answer *"how good is this resource experience"* and continues to drive which Experience record is *selected first* among multiple different resource tags (base doc Section G) — unaffected by this amendment.
- **`best_path_distance_m`** (this amendment) answers *"how good is my best validated route to that already-selected resource"* and drives only the *route replacement* decision inside a single record.
- A high Resource Score can never promote an unvalidated/shortcut-in-progress route to trusted status — only full-cycle validation (F) can do that, regardless of Resource Score.

## H. Route comparison metric

Primary and only metric for replacement: **actual odometric outbound path length** (`best_path_distance_m` — the sum of consecutive-breadcrumb segment lengths in the validated, pruned candidate array). This is explicitly the task's own "preferred primary candidate." Energy cost and harvest outcome remain recorded fields (J) for analysis/diagnostics (M) but are not part of the replacement decision itself, avoiding an opaque multi-objective optimizer, per the task's explicit caution.

## I. Confidence behavior across route-improvement events

| Event | Confidence effect |
|---|---|
| Original (unmodified) route succeeds full cycle | `+0.10` (unchanged base-doc rule, Section M) |
| Replay of the *stored* best route succeeds full cycle | `+0.10` (same rule — a plain successful reuse) |
| Shortcut attempt succeeds (reaches `route[k+m]`) | **No change.** Confidence only moves at full-cycle validation (F), never at an intermediate shortcut milestone — avoids double-counting a cycle that hasn't yet proven itself operationally complete. |
| Shortcut attempt aborts (E) | **No change.** An aborted *shortcut* falls back to the ordinary stored route (E); the cycle can still complete successfully via that fallback. A shortcut not panning out is not evidence the *stored* route is bad, so it must not penalize it. |
| A new, shorter route completes full-cycle validation | Route replaced (G) **and** the normal `+0.10` success credit applied — but the record's **accumulated `confidence`/`success_count` carry over, they are not reset to the 0.50 initial value.** Improving the route is a form of success, not a fresh, unproven record. |
| Route reaches the resource but fails `RETURN_HOME` (cycle never reaches `DELIVER`) | The **existing** `−0.20` failure penalty (base doc Section F/M) applies to whichever record was actively being reused (if any). Any not-yet-validated candidate (shortcut/pruned) is simply discarded — it was never promoted, so it has no confidence to lose. |

**Explicit safeguard (required by the task):** a single failed exploratory shortcut can never destroy a previously validated best route, because (a) shortcut aborts carry zero confidence penalty by design, and (b) even a full cycle failure only ever applies the existing bounded `−0.20`/floor-`0.10` penalty (base doc — "never blacklist," a floor not a removal) to the *currently stored* record, never a deletion. The old validated route therefore always remains available unless and until a strictly better one is *actually validated* (F/G) — exactly as required.

## J. Revised Experience record schema

Extends the base document's `ExperienceRecord` (Section C there) with:

```python
@dataclass
class ExperienceRecord:
    # ... all fields from the base design (Section C) unchanged ...
    route: list[tuple[float, float]]     # now explicitly: the BEST VALIDATED route (Scout-local x_m,y_m pairs; post-pruning)
    best_path_distance_m: float          # the metric route-replacement (G) compares on
    route_energy_cost: float             # energy cost recorded alongside best_path_distance_m (diagnostic; not used in G's decision)
    resource_score: float                # UNCHANGED meaning -- resource quality, kept separate from route quality (G/H)
    confidence: float                    # UNCHANGED mechanism, extended per (I)
    pending_candidate: CandidateRoute | None = None
        # a route (possibly shortcut/pruned) currently being TRIALED this cycle,
        # not yet validated. Promoted into `route`/`best_path_distance_m` only on
        # full-cycle validation (F); discarded otherwise. NEVER read by
        # selection (base doc Section G) or by RETURN_HOME.
    route_improvement_count: int = 0     # diagnostic: how many times this record's route has been replaced by a shorter validated one
```

Still **Scout-local relative odometry only** — every coordinate pair is in the same per-cycle-reset local frame `c2_working_memory.py` already defines. No global coordinate, world pose, or simulator-truth field was added.

## K. Revised WM ↔ EM interaction

The base document's boundary rule (Section B/J) is extended, not changed:
- Loop pruning (A) and candidate construction happen strictly **after** a cycle completes, at the `DELIVER` hook, operating on a **copy** of that cycle's WM breadcrumbs. By the time this runs, WM has already been reset for the next cycle (base doc's documented hook ordering), so there is structurally no possibility of pruning ever touching an in-progress Return.
- The shortcut mechanism (B) reads the **live** current-cycle WM object's pose (`x_m, y_m, heading_rad`) — this is the *same* live object the base EM-guided EXPLORE branch already reads (base doc Section H); no new WM coupling is introduced, only a new use of the same already-permitted read.
- **RETURN_HOME remains categorically excluded** from every mechanism in this amendment (pruning, shortcut lookahead, candidate/pending routes) — restated explicitly here because this amendment adds new state (`pending_candidate`, shortcut route-pointer) that must inherit the exact same exclusion the base design already established, not a weaker one.

## L. Logging/events (extends base doc Section Q)

New event types: `EXPERIENCE_ROUTE_CANDIDATE, EXPERIENCE_LOOP_PRUNED, EXPERIENCE_SHORTCUT_ATTEMPT, EXPERIENCE_SHORTCUT_SUCCESS, EXPERIENCE_SHORTCUT_ABORT, EXPERIENCE_ROUTE_VALIDATED, EXPERIENCE_BEST_ROUTE_REPLACED, EXPERIENCE_ROUTE_REJECTED`.

Additional fields (alongside the base doc's existing field list): `resource_local_id (= endpoint_id)`, `old_route_length_m`, `candidate_route_length_m`, `new_route_length_m`, `distance_saved_m`, `energy_cost`, `shortcut_target_index`, `reason`, `full_cycle_validated (bool)`, `confidence_before`, `confidence_after`. Event-level only (one row per event), never per-tick — same discipline as the base design.

## M. Route-learning analysis metrics

**Do not judge C3 by mission success alone** (explicit task requirement) — collect mechanistic evidence directly:

- **Per-cycle:** outbound path distance (m), outbound travel time (s), Robot Energy cost for the outbound leg.
- **Per-Scout/per-run counters:** EM replay count, replay success count, shortcut attempt count, shortcut success count, loop-pruning event count, best-route-replacement count.
- **Trend series (the key mechanistic plot for a future analysis task):** stored `best_path_distance_m` **as a function of `cycle_id`**, per resource tag, per Scout — this is what would directly show (or fail to show) the "cycle 1 → cycle 4+" learning progression the task describes, independent of whether mission success/Return performance also improved.
- Return/delivery performance metrics continue to be tracked (they already exist from C1/C2) but are explicitly **secondary corroborating evidence**, not the primary proof that Experience Memory itself changed route efficiency — the trend series above is the primary evidence, per the task's own instruction.

## N. Sim-to-Real justification

Every new mechanism in this amendment (loop pruning, bounded shortcut lookahead, best-route replacement) is built from exactly the same information sources already justified in the base design (Section D/T there): Scout-local integrated odometry (real wheel-encoder-equivalent) and per-tick ToF safety checks (real ToF/ultrasonic-equivalent), plus plain arithmetic (Euclidean distance between two locally-stored coordinate pairs, path-length summation, list splicing) that any microcontroller can execute. No mechanism here requires a world map, global localization, or any simulator-only capability (raycasting, visibility queries, exact geometry). The pruning/shortcut logic operates identically whether the coordinate pairs came from a simulated encoder or a real one.

## O. Explicit explanation: why this is NOT global path planning

A global path planner (A*, Dijkstra, etc.) requires a **complete map of the environment** and computes a route **before ever traveling it**, with a guarantee (given accurate map/geometry) that the computed route is collision-free and near-optimal. **C3's route-improvement mechanism has neither property:**

1. **It never plans ahead of physical experience.** Loop pruning only simplifies a route the Scout has *already physically walked and validated* — it is retrospective compression of realized experience, never prediction of an unvisited route.
2. **Shortcuts are attempted, not guaranteed.** The Scout moves toward a farther stored waypoint using only its current-tick local sensor state, with no verification that the intervening space is actually clear before it starts moving there. It can be, and by design sometimes will be, **wrong** — that is precisely why `EXPERIENCE_SHORTCUT_ABORT` exists. A true global planner, given correct map data, is never "wrong" about reachability, because it verifies the whole path against the map *before* committing to move. C3's shortcuts have no such prior guarantee; their correctness is discovered empirically, one tick at a time, exactly as a real robot without a map would have to.
3. **Nothing is ever computed against the true environment geometry.** Every distance/proximity check in this amendment is either (a) a comparison between two *previously recorded, Scout-local* coordinate pairs, or (b) the existing ToF-based *local* safety check already used for ordinary movement — never a query against `robot_world.yaml`'s actual wall geometry or any `EnergyEndpoint` truth coordinate.

This falsifiability — the Scout can attempt a shortcut and fail — is the structural proof this remains experience-based learning rather than planning.

## P. Exact implementation sequence (extends base doc Section U)

Insert after the base document's step 5 ("Add capacity/eviction (N) and the full logging set (Q)"):

5a. Add candidate-route construction (loop pruning, A) at the existing `DELIVER` hook, gated behind `experience_memory_enabled`; verify it has **no effect on the stored record** until full-cycle validation (F) is also wired — i.e., ship pruning and validation together, never pruning alone (a half-wired pruning step with no validation gate would be a latent bug, not a design step).
5b. Add best-route replacement comparison (G).
5c. Add the bounded shortcut-lookahead sub-branch (B/C) inside the existing EM-guided EXPLORE branch, with its own nested abort fallback (E).
5d. Add the new logging events (L) and the analysis-metric collection (M).
6. (unchanged from base doc) Full DEV test plan — now extended per (Q) below — before any candidate "final" C3 experiment request.

## Q. DEV tests specifically for route shortening

1. **Loop-pruning unit test** (no simulation): construct a synthetic breadcrumb array with a known artificial loop; confirm it collapses correctly, origin/final anchors survive, and a tightly-curved-but-legitimate (non-loop) path is **not** pruned (explicit false-positive guard).
2. **Bounded-lookahead unit test** (no simulation): confirm the shortcut window reads exactly `N=4` stored waypoints ahead and never beyond, on a synthetic stored route.
3. **DEV-seed shortcut integration test:** run enough DEV cycles for one Scout on a development seed (never canonical R01-R20) to observe at least one shortcut attempt; confirm `EXPERIENCE_SHORTCUT_ATTEMPT/SUCCESS/ABORT` events match what `swarm_trajectory.csv` actually shows happened.
4. **Best-route-replacement DEV test:** using a throwaway DEV-only seed/config (never editing `robot_world.yaml`), engineer a scenario where a Scout's first validated route to a resource is longer than a route it validates on a later cycle; confirm `EXPERIENCE_BEST_ROUTE_REPLACED` fires, `best_path_distance_m` decreases, and confidence/`success_count` are **not** reset (I).
5. **Shortcut-abort-does-not-damage-stored-route DEV test:** deliberately force a shortcut attempt to abort (e.g., a DEV-only obstacle placement) and confirm the previously stored best route/confidence are byte-for-byte unchanged afterward.
6. **C2-equivalence regression** (restated from base doc V-1, still required here): with `experience_memory_enabled=False`, confirm byte-identical `swarm_trajectory.csv` to current C2 at every implementation step in (P), including after 5a-5d.

## R. Confirmation

**C2 → C3 difference remains EM ON only.** Loop pruning, bounded shortcuts, and best-route replacement are sub-components *of* Experience Memory, not an independent new mechanism — all gated behind the same `experience_memory_enabled` flag as the rest of C3 (base doc). Zero new RNG call sites (deterministic bounded-lookahead + reuse of existing safety-check arithmetic, consistent with base doc Section P). No Exchange, no AIH coupling anywhere in this amendment. C1/C2 remain behaviorally untouched — this is a design document only; no file under `src/swarm_simulate/` was modified, no simulation was run, and the provenance fixes identified in the base audit (`main.py`'s hardcoded `"EM=off"`, `swarm_baseline.py`'s hardcoded `"experience_memory_enabled": False`) are explicitly deferred to implementation time (base doc Section U step 1), not touched here.

---

**C3 ROUTE-IMPROVEMENT DESIGN AMENDMENT: COMPLETE — WAITING FOR APPROVAL**
