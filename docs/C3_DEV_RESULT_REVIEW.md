# C3 EXPERIENCE MEMORY — DEV RESULT REVIEW

Plain-language review of C3's actual DEV behavior, for the user to look at
**before** deciding whether to approve a freeze. Uses only the
already-approved DEV seeds (`2118334751`, `920265301`, `652974033`), reusing
the latest post-fix DEV output
(`results/c3_dev_20260831/C3_DEV_POSTFIX2/`) — no new simulation was run for
this task, and nothing was tuned. This is observation only.

Data package: [`results/c3_dev_review/`](../results/c3_dev_review/)
(cycle table, run summary, evidence CSVs, 6 graphs, 1 route-snapshot image,
1 debug video).

## 1. Did C3 actually create Experience across cycles?

**Yes.** Every Scout's first successful delivery of a resource it hadn't
stored an Experience for yet created a new record
(`EXPERIENCE_CREATED`) — 8 creations total across the 3 DEV runs (2 in
DEV01, 3 in DEV02, 3 in DEV03; see `C3_DEV_GRAPH_05_EXPERIENCE_USE.png`
and the `experience_created` column of `C3_DEV_CYCLE_TABLE.csv`).

## 2. Did Scouts reuse their own previous Experience?

**Yes.** 16 `EXPERIENCE_SELECTED` events across the 3 runs — every Scout
that got a second-or-later cycle on the same resource reused its own
stored Experience, transformed into that cycle's own local frame, and
attempted to replay it. One case did **not** get reused: DEV02 Scout 1
only ever harvested resource C once in the whole 3600 s run (no second
cycle occurred at all for it) — shown honestly as a single flat point in
`C3_DEV_GRAPH_02_BEST_ROUTE_LEARNING.png`, not hidden or extrapolated.

## 3. Did outbound path length ever become shorter?

**Yes, repeatedly.** The clearest example is DEV01 Scout 1 (resource B),
across 5 real cycles: raw outbound distance `81.12 m → 11.06 m → 8.94 m →
8.44 m → 7.88 m`. See
`C3_DEV_GRAPH_01_OUTBOUND_DISTANCE_BY_CYCLE.png` and
`C3_DEV_ROUTE_SNAPSHOTS.png` (actual walked path, cycle 1 vs 3 vs 5 —
visually goes from a wandering, looping path to a nearly direct one).
Every other Scout that got a repeat cycle shows the same pattern (shorter
on the second visit than the first).

## 4. Was the shorter route validated through a complete cycle?

**Yes, always.** A route is only ever compared/stored/replaced at
`DELIVER` — i.e. only after the Scout actually finished harvesting and
made it home with the energy. No candidate route in the data was accepted
from an incomplete cycle. (A Scout that got depleted or never made it home
mid-cycle simply never reaches this comparison — its previous stored
route is left untouched, not silently updated.)

## 5. Did shorter validated routes replace longer stored routes?

**Yes** — 7 `EXPERIENCE_BEST_ROUTE_REPLACED` events, all in
[`C3_DEV_BEST_ROUTE_REPLACEMENT_EVIDENCE.csv`](../results/c3_dev_review/C3_DEV_BEST_ROUTE_REPLACEMENT_EVIDENCE.csv).
Example: DEV01 Scout 1, cycle 3, resource B: stored best `10.96 m` →
candidate `8.94 m` → new best `8.94 m` (2.02 m improvement). Every single
replacement in the table is strictly shorter than what it replaced.

## 6. Did worse routes correctly fail to replace the best route?

**Yes**, at least one concrete case exists in this DEV data:
[`C3_DEV_ROUTE_REJECTED_EVIDENCE.csv`](../results/c3_dev_review/C3_DEV_ROUTE_REJECTED_EVIDENCE.csv) —
DEV01 Scout 1, cycle 2, resource B: stored best `10.96 m`, candidate
`11.06 m` (longer) → rejected, stored best route kept unchanged. This is
exactly the "does it correctly say no" check.

## 7. Did loop pruning behave sensibly after the bug fix?

**Yes.** 7 pruning events across the 3 runs, reductions ranging `16%` to
`86.5%` (median `81%`) — see `C3_DEV_GRAPH_03_ROUTE_PRUNING.png`. The most
extreme, `81.12 m → 10.96 m`, was re-checked and confirmed valid (origin
and resource endpoint preserved, route came from the corrected
HARVEST_COMPLETE-frozen snapshot, and the cycle was fully validated — an
`EXPERIENCE_CREATED` fired at the same instant). **Important honesty
note**: only 7 of the 16 completed cycles had any pruning at all — most
cycles have no loop to remove. Do not read the dramatic-looking 86.5%
number as a "typical" cycle; it happens on the messy first-time
exploration cycles specifically, not on later, already-shorter reuse
cycles.

## 8. Did shortcut behavior actually save distance?

**Mostly yes, and now measured honestly, separately from "reached the
waypoint."** Across the 3 runs: 100 shortcut attempts → 83 reached their
target ("navigation success") → of those, 77 also actually saved distance
(`EXPERIENCE_SHORTCUT_IMPROVED_ROUTE`) and 6 reached the target but
travelled *further* than the stored route would have (obstacle-avoidance
detour during the attempt) — logged separately as
`EXPERIENCE_SHORTCUT_NO_IMPROVEMENT`, not silently counted as an
improvement. Total distance actually saved: `35.03 m` across all 3 runs;
mean `0.45 m` per improving shortcut. See
`C3_DEV_GRAPH_04_SHORTCUT_EFFECT.png`. 15 shortcut attempts aborted
outright (target became unreachable within the bounded tick limit) — the
Scout correctly fell back to plain route-following in every one of those
cases (0 full replay abandonments caused by a shortcut abort).

## 9. Did Return still use current-cycle WM?

**Yes, unchanged.** RETURN_HOME is driven entirely by the same
`_return_command`/`CycleWorkingMemory` logic C2 already uses — Experience
Memory is never consulted during RETURN_HOME (traced in code, and
`C3_DEV_GRAPH_06_RETURN_CONTEXT.png`'s RETURN_HOME_START/NEST_REACHED/DELIVER
counts show the same shape as C1/C2's own Return behavior). This is
contextual information only — not a claim that C3 performs better or
worse than C2; that comparison needs the full R01-R20 statistical run,
not 3 DEV seeds.

## 10. Are there any behaviors that look suspicious before freeze?

Two things worth surfacing honestly, neither of which is a new
correctness bug introduced by C3:

- **One Scout got stuck in RETURN_HOME for a very long time and never
  made it home** (DEV01 Scout 2, cycle 3: `RETURN_HOME_START` at
  `t=1554.3 s`, no matching `NEST_REACHED` before the run ended at
  `t=3600 s`). Traced: this is the pre-existing, already-documented C1/C2
  RETURN_HOME behavior (`"not_every_return_must_succeed"`, already listed
  as a known, accepted limitation in `config/c1_c2_research_freeze_manifest.json`)
  — Experience Memory has no involvement in RETURN_HOME at all (Section K
  of the Pre-Freeze report), so this is not a new C3 issue.
- **A Scout can switch to a completely different resource mid-series**:
  DEV03 Scout 1 selected/replayed its Experience for resource C on cycle
  2, the replay aborted (target became unreachable), the Scout correctly
  fell back to plain reactive exploration, and ended up harvesting
  resource B instead — creating a brand-new Experience for B rather than
  updating C's. This is correct, intended fallback behavior (a failed
  replay must not block the Scout from succeeding a different way), but
  it means Graph 01 (outbound distance "by cycle") can show a jump between
  cycles that isn't route-shortening at all — it's a different resource.
  Graph 02 (best-route learning) deliberately avoids this trap by grouping
  per resource, not just per Scout.
- **~~Minor logging gap~~ FIXED, see below.** ~~`full_cycle_energy_cost` was
  blank in the cycle table for a brand-new `EXPERIENCE_CREATED` record —
  that event type doesn't currently log `energy_cost` (it's logged from
  `EXPERIENCE_UPDATED`/`EXPERIENCE_BEST_ROUTE_REPLACED`/`EXPERIENCE_ROUTE_REJECTED`
  onward).~~ **Correction**: tracing found `energy_cost` was actually
  missing from **all four** `validate_and_store()` event types (not just
  `EXPERIENCE_CREATED`), purely from the emitted log-event dicts — the
  internal `ExperienceRecord.route_energy_cost` and `resource_score`
  computation were already correct. Fixed by adding `"energy_cost":
  energy_cost` to all four event dicts in `c3_experience_memory.py`
  (logging-only; verified byte-identical `swarm_trajectory.csv` before/after
  and byte-identical C1/C2 regression). See
  [C3_EXPERIENCE_MEMORY_FINAL_LOGGING_CHECK.md](C3_EXPERIENCE_MEMORY_FINAL_LOGGING_CHECK.md).
  `C3_DEV_CYCLE_TABLE.csv` and this review's graphs/evidence tables were
  regenerated from the re-run post-fix DEV data; every row now has a
  populated, reconciled `full_cycle_energy_cost`.

## Package contents

| File | What it shows |
|---|---|
| [`C3_DEV_CYCLE_TABLE.csv`](../results/c3_dev_review/C3_DEV_CYCLE_TABLE.csv) | One row per run/Scout/cycle — the full mechanism trace |
| [`C3_DEV_RUN_SUMMARY.csv`](../results/c3_dev_review/C3_DEV_RUN_SUMMARY.csv) | Descriptive per-run outcome (Section 1) |
| [`C3_DEV_BEST_ROUTE_REPLACEMENT_EVIDENCE.csv`](../results/c3_dev_review/C3_DEV_BEST_ROUTE_REPLACEMENT_EVIDENCE.csv) | All 7 route-replacement events |
| [`C3_DEV_ROUTE_REJECTED_EVIDENCE.csv`](../results/c3_dev_review/C3_DEV_ROUTE_REJECTED_EVIDENCE.csv) | The 1 concrete "longer candidate correctly rejected" example |
| `C3_DEV_GRAPH_01_OUTBOUND_DISTANCE_BY_CYCLE.png` | Outbound distance per cycle, one line per Scout |
| `C3_DEV_GRAPH_02_BEST_ROUTE_LEARNING.png` | Best stored route length over cycles, per Scout+resource |
| `C3_DEV_GRAPH_03_ROUTE_PRUNING.png` | Raw vs pruned route length, all 7 pruning events |
| `C3_DEV_GRAPH_04_SHORTCUT_EFFECT.png` | Shortcut attempts/successes/improvements/aborts + distance saved |
| `C3_DEV_GRAPH_05_EXPERIENCE_USE.png` | Experience Memory activity, per Scout (proves it's private + reused) |
| `C3_DEV_GRAPH_06_RETURN_CONTEXT.png` | Return/delivery event counts per DEV run (contextual only) |
| `C3_DEV_ROUTE_SNAPSHOTS.png` | Scout 1's actual walked path, cycle 1 vs 3 vs 5 (world coords, OBSERVER-ONLY) |
| `C3_DEV_BEHAVIOR_REVIEW.mp4` | Debug replay video, DEV01, following Scout 1's behavior/Experience state live |

## Bottom line

On these 3 DEV seeds, Experience Memory does what it was designed to do:
it remembers a validated route, reuses it, measurably shortens it over
repeated cycles through loop pruning and bounded shortcuts, correctly
keeps the better of two candidate routes, correctly rejects a worse one,
and never lets a failed shortcut or a failed replay block the Scout from
still succeeding a different way. No new correctness issue was found in
this review; the two behaviors flagged above are either pre-existing
(RETURN_HOME sometimes not completing) or intended fallback design (a
resource switch mid-series). This document does not itself decide
readiness for freeze — see the accompanying return format below.
