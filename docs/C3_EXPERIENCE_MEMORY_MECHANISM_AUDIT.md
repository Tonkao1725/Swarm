# C3 EXPERIENCE MEMORY — MECHANISM CORRECTNESS AUDIT

Correction/companion report to
[C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md](C3_EXPERIENCE_MEMORY_IMPLEMENTATION_DEV_REPORT.md).
That report's Sections H, I and Q described mechanism results that are now
known to have been measured against **corrupted candidate-route data**
(Blocker 1 below). This document supersedes those specific claims; the rest
of the Phase 1 report (A–G, J–P scaffolding description, R–T) is unaffected
and still accurate. Raw per-event evidence backing every claim below is in
[`results/c3_dev_audit/C3_ROUTE_IMPROVEMENT_AUDIT.csv`](../results/c3_dev_audit/C3_ROUTE_IMPROVEMENT_AUDIT.csv).

All work in this document stayed on `c3-experience-memory-dev-20260831`. No
commit, freeze, tag, or push occurred. No final C3 R01–R20 run occurred. No
C1/C2 behavior was changed. No performance tuning occurred — every change
below is a correctness fix, applied only behind `experience_memory_enabled`.

## A. Blocker 1 — route-capture timing: CONFIRMED BUG, FIXED

**Finding: the implementation violated the required architecture.** The
Phase 1 `DELIVER` handler read `scout.working_memory.entries` — the *live*
WM object — at `DELIVER` time. By `DELIVER`, that object had already been
mutated by every `RETURN_HOME` tick's `memory.pop_if_reached()` /
`memory.skip_unreachable()` calls (`swarm_baseline.py`, `_return_command`),
which `.pop()` breadcrumbs from the end of the list as the Scout retraces.
`_environment_nest_reached()` — the trigger for `NEST_REACHED`→`DELIVER` — is
a **physical** Home-region+RSSI check, not "WM fully popped", so the Scout
routinely reaches `DELIVER` with an arbitrary, unpredictable *partial
remnant* of the outbound path still in WM, not the genuine outbound route.

**Concrete evidence, traced from real DEV01 (pre-fix) logs:**

| Case | scout/cycle | WM size at HARVEST_COMPLETE (peak) | WM size read at DELIVER (buggy) | Pops during RETURN_HOME | old_route_length_m reported (buggy) |
|---|---|---|---|---|---|
| Scout 2, cycle 1 | HARVEST_COMPLETE t=281.7, DELIVER t=476.7 | 106 | 57 (54% of true route) | 49 | 14.744625 m |
| Scout 0, cycle 2 | HARVEST_COMPLETE t=1651.1, DELIVER t=1701.3 | 300 | 270 (90% of true route) | 30 | 74.651647 m |

Both numbers were derived from `working_memory_events.csv` `WM_POP` rows
(`wm_size` column) between each cycle's `HARVEST_COMPLETE` and `DELIVER`
timestamps — direct proof the candidate route fed to `prune_loops()` /
`validate_and_store()` was never the true outbound path.

**Fix (`src/swarm_simulate/swarm_baseline.py`):** added
`ScoutState.em_frozen_outbound_route`, populated as a plain-tuple **copy**
of `scout.working_memory.entries` at the `HARVEST_COMPLETE` event — the same
tick `_command_for` sets `scout.phase = "RETURN_HOME"`, strictly before any
`RETURN_HOME` tick can run and mutate WM. The `DELIVER` handler now consumes
`scout.em_frozen_outbound_route` instead of re-reading the live WM object;
the field is cleared to `None` once consumed. Gated entirely behind
`experience_memory_enabled`; `_return_command`, `pop_if_reached`,
`skip_unreachable` and the C1/C2 codepaths are untouched.

## B. Blocker 1 downstream impact on Blocker 2's flagged cases

The two routes the audit specifically named (`74.65 m → 0.48 m`,
`14.74 m → 0.47 m`) are exactly the two cases in the table above. Both were
computed from the corrupted remnant, not the true route — their reported
"genuine large detours correctly collapsed" characterization in the Phase 1
report (Section H) was **not established**; the true routes (106 and 300
breadcrumbs) were never actually evaluated pre-fix.

## C. Blocker 2 — extreme loop pruning: root cause identified as C (mutation), not B (algorithm), verified two ways

**Root cause classification: C — RETURN_HOME-mutation-caused malformation**
(Blocker 1), not B — cascading proximity-match collapse inherent to
`prune_loops()`'s "pick the globally largest matching span per pass" rule.

*Verification 1 — synthetic adversarial probe* (pure `c3_experience_memory.py`,
no simulation): `prune_loops()` was run against several genuine,
spatially-continuous synthetic routes — a real local loop mid-route, a dense
wander cluster near the departure point, a dense wander cluster near the
resource end. All three pruned **proportionally** (e.g. 23.9 m → 20.8 m,
16.6 m → 15.0 m) with both endpoints preserved. A fourth, deliberately
*discontinuous* route (mimicking what a WM-mutation-corrupted remnant looks
like — two unrelated spatial regions concatenated) collapsed catastrophically
(42.2 m → 0.0 m), reproducing the pre-fix symptom exactly. This isolates the
catastrophic-collapse behavior to malformed input, not the algorithm itself.

*Verification 2 — real post-fix DEV01–03 re-run*: with Blocker 1 fixed, every
`EXPERIENCE_LOOP_PRUNED` event now operates on the true, complete,
structurally-continuous outbound route (by construction — it is the WM
breadcrumb list read at `HARVEST_COMPLETE`, before any mutation is possible).
Pruning is now **proportional**, never catastrophic:

| run | scout/cycle | before_m | after_m | breadcrumbs_removed | % length removed |
|---|---|---|---|---|---|
| DEV01 | 2/1 | 27.62 | 5.22 | 85 | 81% |
| DEV01 | 1/1 | 81.12 | 10.96 | 266 | 86% |
| DEV02 | 0/1 | 47.64 | 7.77 | 151 | 84% |
| DEV03 | 0/1 | 9.21 | 7.73 | 5 | 16% |
| DEV03 | 0/2 | 5.79 | 4.21 | 6 | 27% |
| DEV03 | 1/1 | 56.60 | 26.97 | 112 | 52% |

These are all first-cycle (`cycle_id=1`/no prior Experience) or early-cycle
events, i.e. the outbound path is plain C2-style stateless 45°-reactive
exploration — a policy known to backtrack heavily at dead ends before a
resource is found. Large-but-proportional reduction is consistent with real
redundant backtracking in that exploration policy, not an EM-side defect.
No event in the post-fix data resembles the pre-fix 97–99%-collapse pattern.

**Conclusion: `prune_loops()` requires no algorithm change.** Its "largest
matching span per pass" rule is safe on genuine, continuous input; the
extreme results were fully explained by Blocker 1. Per the task's explicit
instruction not to assume, this was verified rather than presumed, on both
synthetic and real data.

## D. Blocker 3 — shortcut navigation-success vs. distance-improvement: FIXED, distinguished, and empirically both occur

**Fix (`swarm_baseline.py` `_em_guided_explore_command`,
`c3_experience_memory.py`):** `EXPERIENCE_SHORTCUT_SUCCESS`'s existing
meaning (reached the shortcut target) is unchanged. Two new fields —
`em_shortcut_start_x_m/y_m/pointer` (frozen at attempt start) and
`em_shortcut_travelled_m` (accumulated tick-by-tick from the real per-tick
`moved` scalar, gated by whether `em_shortcut_target_index` was set for that
tick's commanded motion — covers the attempt-start tick; the
arrival/abort-detection tick itself always commands zero motion, so nothing
is double-counted or missed) — allow computing, at the moment of arrival:

```
original_segment_distance_m = path_length([attempt_start_pos] + stored_route[start_pointer : target_index+1])
actual_shortcut_distance_m  = accumulated real travel during the attempt
shortcut_distance_saved_m   = original_segment_distance_m - actual_shortcut_distance_m
```

A new derived event fires alongside every `EXPERIENCE_SHORTCUT_SUCCESS`:
`EXPERIENCE_SHORTCUT_IMPROVED_ROUTE` (`shortcut_distance_saved_m > 0`) or
`EXPERIENCE_SHORTCUT_NO_IMPROVEMENT` (`<= 0`). A new counter
`shortcut_distance_improved_count` (on `ScoutExperienceMemory`, surfaced as
`experience_memory_shortcut_distance_improved` in `swarm_summary.json`)
tracks the subset that measurably improved distance, distinct from
`shortcut_success_count`.

**Post-fix real data, all 81 shortcut successes across DEV01–03:**

| | count | % of successes |
|---|---|---|
| EXPERIENCE_SHORTCUT_IMPROVED_ROUTE | 75 | 92.6% |
| EXPERIENCE_SHORTCUT_NO_IMPROVEMENT | 6 | 7.4% |

Mean distance saved (improved cases only): 0.451 m; range 0.034–2.372 m;
total 33.84 m saved across 75 events. The 6 `NO_IMPROVEMENT` cases have
`shortcut_distance_saved_m` ranging from −0.031 m to −1.836 m — i.e. real
cases where the Scout reached the shortcut target but travelled *more*
distance getting there (obstacle-avoidance detours during the attempt) than
the stored route would have cost. **This confirms the audit's premise**:
navigation success alone was not sufficient proof of route-shortening, and
now both are logged and distinguishable without redefining prior semantics.

## E. Focused deterministic abort-path test

A pure-logic test (`_em_guided_explore_command` called unbound against a
minimal fake `self` exposing only `return_stationary_turn_limit` and the
class waypoint-tolerance constant; movement primitives
`_forward_body_clearance_safe`/`_begin_clear_side_turn` stubbed to force
"physically blocked, zero progress" deterministically) — no config or
environment file touched. Two cases:

- **Shortcut blocked, target unreachable**: after `return_stationary_turn_limit`
  stuck ticks, `EXPERIENCE_SHORTCUT_ABORT` fires correctly (`reason:
  stuck_bounded_ticks`).
- **Plain replay blocked, no shortcut room** (pointer at the last route
  index): after the same bound, `EXPERIENCE_REPLAY_ABORT` fires and the
  function correctly returns `None` (full fallback to plain C2 EXPLORE).

**Observation beyond the three named Blockers, reported not silently
fixed**: in the shortcut-blocked case, after `EXPERIENCE_SHORTCUT_ABORT`,
the very next call re-attempts a shortcut immediately (the code does not
mark the just-aborted target index as temporarily ineligible), so a
*permanently* blocked shortcut target retries attempt→abort repeatedly
rather than falling through to plain waypoint-by-waypoint EM replay as the
Section I comment describes. Real post-fix DEV data shows 27
`EXPERIENCE_SHORTCUT_ABORT` events (DEV01: 9, DEV02: 3, DEV03: 15) and zero
`EXPERIENCE_REPLAY_ABORT` events — consistent with aborts always being
transient (the physical situation changes enough between attempts that a
later retry succeeds) in the maze geometry actually exercised, not with the
retry loop being exercised destructively. Flagged as a candidate follow-up
item, not fixed here (out of scope of the three named Blockers; not a
route-validity defect).

## F. Best-route-replacement audit (re-verified against corrected data)

All `EXPERIENCE_BEST_ROUTE_REPLACED` events in the pre-fix DEV01–03 data
were downstream of Blocker-1-corrupted candidates (verified by matching
`old_route_length_m` values back to the corresponding, now-known-corrupted
`EXPERIENCE_LOOP_PRUNED` `new_route_length_m` at the same timestamp — e.g.
DEV01 t=2087.0 appears identically in both). Re-run post-fix, all 7 replacement
events now chain from correctly-captured, correctly-pruned candidates:

| run | scout/tag | old_m | new_m | saved_m |
|---|---|---|---|---|
| DEV01 | S2/A | 5.217 | 4.200 | 1.017 |
| DEV01 | S1/B | 10.963 | 8.711 | 2.252 |
| DEV01 | S1/B | 8.711 | 8.174 | 0.537 |
| DEV02 | S2/A | 5.291 | 4.219 | 1.072 |
| DEV02 | S0/A | 7.768 | 5.538 | 2.230 |
| DEV02 | S0/A | 5.538 | 4.223 | 1.316 |
| DEV03 | S0/A | 7.729 | 4.211 | 3.518 |

The decision rule itself (`candidate_distance < best_path_distance_m − 0.05`,
no composite score) is unchanged and was already correct by code review; only
the *input* it was fed was previously wrong. All replacements above are now
traceable to a validated, complete candidate route.

## G. `energy_cost` behavioral-use classification

**Category D — used in selection** (not logging-only, not replacement).
Confirmed by code inspection: `resource_score = harvest_rate /
max(candidate_distance + energy_cost, eps)` feeds `start_cycle()`'s
selection key `(confidence, resource_score)` (tie-break after confidence).
It does **not** affect `validate_and_store()`'s best-route-replacement
decision (`candidate_distance < best_path_distance_m − 0.05` only) or
confidence updates. This matches the approved design exactly — Design Audit
doc line 99 ("select highest `(confidence, resource_score)`") and Amendment
doc line 94 ("`route_energy_cost`: ... not used in \[replacement\]'s
decision"). No correctness issue. (Minor, non-functional note: the design
doc's general formula includes a free scale factor `k * energy_cost`; the
implementation uses `k=1`, which the design doc leaves as an acceptable
default, not a mandated value.)

## H. Privileged-information re-confirmation

Re-confirmed unchanged from the Persistent SE(2) Odometry design: EM's own
odometry accumulator (`em_odom_x_m/y_m/heading_rad`) is updated only from
`moved`/`heading_delta` — the same scalars already computed once per tick for
WM's own dead-reckoning and for encoder-based energy accounting — never a
direct read of simulator ground-truth pose for EM's own decision logic. No
code change in this audit touched that accumulator or its inputs.

## I. C1/C2 EM-OFF regression — re-run after the Blocker 1/3 fixes

Same dev seed (`2118334751`), same 600 s duration, compared against the
original pre-C3 baseline (`regression_before/`, captured before Phase 1
began):

| File | C1 diff | C2 diff |
|---|---|---|
| `swarm_trajectory.csv` | exit 0 (identical) | exit 0 (identical) |
| `swarm_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `working_memory_events.csv` | exit 0 (identical) | exit 0 (identical) |
| `nest_energy_timeline.csv` | exit 0 (identical) | exit 0 (identical) |

**PASS — byte-identical.** Confirms the Blocker 1/3 fixes did not alter
C1/C2 behavior in any way (both fixes are strictly gated behind
`experience_memory_enabled`, and neither touches `_return_command`,
`pop_if_reached`, or `skip_unreachable`).

## J. C3 DEV re-run policy compliance

Only the same 3 canonical DEV seeds (`2118334751`, `920265301`,
`652974033`) were re-run post-fix, at the same 3600 s duration, in
`results/c3_dev_20260831/C3_DEV_POSTFIX/`. No canonical R01–R20 seed was
used. All three completed `engineering=COMPLETED; validity=VALID`.
**Mission success is not the acceptance criterion for this audit** — the
comparisons above (Sections A–F) are mechanistic: route-capture timing,
pruning proportionality, shortcut distance semantics, and best-route-
replacement traceability, not delivered-energy or mission-outcome
comparisons.

## K. `results/c3_dev_audit/C3_ROUTE_IMPROVEMENT_AUDIT.csv`

Created: 230 rows, one per loop-prune / shortcut-attempt-resolution /
route-validation (created/updated/rejected) / best-route-replacement /
eviction / selection event across post-fix DEV01–03, each traceable via
`(run_id, seed, scout_id, cycle_id, sim_time_s)` back to the corresponding
`results/c3_dev_20260831/C3_DEV_POSTFIX/<run>/<run>/experience_memory_events.csv`
row.

## L. Ten final acceptance criteria — status

1. Route captured before RETURN_HOME mutation — **FIXED** (Section A).
2. Extreme pruning proven valid or corrected — **explained as Blocker-1
   downstream symptom, verified via synthetic + real data; algorithm itself
   needs no correction** (Section C).
3. Endpoints valid — confirmed preserved in every synthetic and real
   pruning event inspected (`start`/`end` anchors unchanged).
4. Shortcut navigation vs. distance-saving distinguished — **FIXED**
   (Section D); both occur in real data (92.6% / 7.4%).
5. Abort path tested — **DONE**, deterministic, no config touched
   (Section E); one non-blocking follow-up observation noted.
6. Best-route replacement uses valid candidates — **re-verified against
   corrected post-fix data** (Section F).
7. `energy_cost` semantics match approved design — **re-confirmed,
   Category D, matches design docs exactly** (Section G).
8. No privileged simulator pose in EM — **re-confirmed unchanged**
   (Section H).
9. C1/C2 regression identical after the fix — **PASS, byte-identical**
   (Section I).
10. Three DEV runs remain engineering-valid after fixes — **all three
    `COMPLETED`/`VALID`** (Section J).

## M. Files changed in this audit

- `src/swarm_simulate/swarm_baseline.py`: `em_frozen_outbound_route` field +
  HARVEST_COMPLETE capture + DELIVER consumption (Blocker 1); shortcut
  distance-tracking fields, `EXPERIENCE_SHORTCUT_IMPROVED_ROUTE`/
  `EXPERIENCE_SHORTCUT_NO_IMPROVEMENT` events, `experience_memory_events.csv`
  header extension, `swarm_summary.json` counter (Blocker 3).
- `src/swarm_simulate/c3_experience_memory.py`: `shortcut_distance_improved_count`
  counter on `ScoutExperienceMemory`.
- `docs/C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md` (this file, new).
- `results/c3_dev_20260831/regression_after_blocker13/` (new C1/C2 regression
  evidence), `results/c3_dev_20260831/C3_DEV_POSTFIX/` (new DEV01–03
  re-runs), `results/c3_dev_audit/C3_ROUTE_IMPROVEMENT_AUDIT.csv` (new).

No commit, tag, freeze, or push occurred. Branch remains
`c3-experience-memory-dev-20260831`.

**C3 EXPERIENCE MEMORY MECHANISM AUDIT: COMPLETE — WAITING FOR PRE-FREEZE APPROVAL**

---

## Addendum — Shortcut Fallback Correction (post-audit follow-up)

The follow-up observation in Section E above (a permanently-blocked
shortcut retries attempt→abort indefinitely instead of falling back to
ordinary waypoint-by-waypoint replay) was escalated to a required fix and
resolved. See
[C3_EXPERIENCE_MEMORY_SHORTCUT_FALLBACK_CORRECTION.md](C3_EXPERIENCE_MEMORY_SHORTCUT_FALLBACK_CORRECTION.md)
for the full report: root cause, the episode-local `blocked_shortcut_pairs`
correction, the focused deterministic test, and the re-verified C1/C2
regression + DEV01–03 re-run (`results/c3_dev_20260831/C3_DEV_POSTFIX2/`).
`results/c3_dev_audit/C3_ROUTE_IMPROVEMENT_AUDIT.csv` was rebuilt from that
final post-fix data.
