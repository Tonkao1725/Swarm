# Automated headless execution V1

2026-10-06. Explicitly authorized infrastructure addition to the Stage 5 publication. No physics/controller/WM/EM/sensor/recovery/condition parameter changes.

## Cause and boundary

Installed IR-SIM 2.10.1 `EnvConfig.initialize_objects()` unconditionally constructs `EnvPlot`. `EnvPlot.__init__()` calls `matplotlib.pyplot.subplots()`. `EnvBase.__init__()` then constructs keyboard and mouse handlers. Default `irsim.make()` therefore creates an interactive figure even when the controller's own `render_enabled=False`. `display=False` alone selects Agg but still initializes plotting and input objects; minimizing a window afterward would not solve creation/focus.

`src/swarm_simulate/simulation_execution.py` is the shared factory, compatible with existing make arguments and an explicit `headless` keyword. Default creation is headless. During headless construction only, serialized scoped substitutions bypass IR-SIM's plot/keyboard/mouse constructors. The returned environment has no figure or axes; rendering is disabled. Original constructors are restored immediately, including on exceptions. World/object construction, seed initialization, collision/tree building, commands, stepping, control cadence, sensor reads and scientific logging remain IR-SIM's existing implementation. No vendor/site-packages files are modified. Noninteractive keyboard/mouse placeholders contain only neutral input values; these automated fixtures use their existing automatic control mode.

Supported boundary is the canonical 2D environment. Headless animation/full-screen or 3D requests fail explicitly rather than initializing a window. For future unsupported GUI-dependent operations, choose explicit manual visualization; no altered physical implementation is substituted.

## Automated execution

All automated certification/regression/batch scripts should use:

```powershell
.venv/Scripts/python.exe -B tests/run_automated.py tests/TEST_SCRIPT.py ARGUMENTS
```

The launcher installs the same common factory before running legacy scripts. Frozen Gate 2 source/tests remain byte-identical; their pre-existing explicit display=False calls now bypass plot constructors through this launcher. Direct canonical non-frozen test creation sites also import this factory, including the Stage 0 parity fixture, Stage 4 physical fixture and Stage 5 integration/fresh-seed fixture. This is presentation import routing only; no assertions or scientific setup changed. Untracked historical/audit scripts are preserved; running them through the launcher selects the same headless default without adopting them into the commit.

`main.py` also uses the common factory and defaults IRSIM_RENDER to false. Existing batch entry points already default to rendering disabled and remain unchanged. No environment source/configuration files are rewritten for this infrastructure change.

## Explicit manual visualization

```python
from simulation_execution import make
env = make(world_path, headless=False)
```

Existing explicit `display=True` is also supported. For interactive main execution set `$env:IRSIM_RENDER='1'`, with FAST_HEADLESS_RESEARCH_MODE disabled. Original visual construction/rendering/input handling remains available. The factory restores the original display backend for a later explicit manual session after a headless environment. Rendering is not globally removed. Offscreen rendering with Agg is used only as an automated parity oracle, never claimed as an actual desktop/manual-window test.

## Regression and scientific equivalence

`tests/validate_headless_execution.py --output-root OUTPUT` passes 14 checks. It poisons EnvPlot, KeyboardControl, MouseControl, pyplot.figure/subplots/gcf and runs seven real-loop cases; headless execution calls none of them. It verifies scoped constructors are restored and a legacy script run through the common launcher stays headless. A separate explicit manual dispatch check confirms visualization remains callable. The actual main entry point also runs with IRSIM_RENDER unset, rejects figure creation, and preserves its scientific summary/trajectory output. This controlled probe uses an isolated run identifier and does not overwrite the inherited runtime YAML.

The same seven deterministic seeds/configurations run through real visual construction/rendering on Agg (154 rendered steps, no OS window). Full characterization records match exactly: controller before/after state including RNG and source state, commands, sensor-derived results, physics/collision states, simulation timestamps, final states, summaries and scientific CSV output. Cases: exploration, harvest/delivery, target termination priority, all-depleted, WM cycle, EM cycle and source identity tie. Rendering itself and wall-clock display/event-loop pauses are intentionally excluded from scientific results; simulation dt/cadence remain identical. No scientific parameters were tuned.

All 30 final protection commands are rerun through the headless launcher into fresh outputs. Their exact argv/return codes and results are recorded under `results/git_gate1_stage5_checkpoint_v1/headless_tests.json` and `headless_certification/`. The accepted Stage 5 report/evidence is preserved as historical certification. Its Stage 5 integration source hash now differs only because of the explicitly authorized presentation import; the new companion evidence records current infrastructure hashes and prior accepted hashes. Historical architecture source-hash assertion remains the documented key; `main.py` is additionally changed by this authorized infrastructure routing/default, alongside the two accepted Stage 5 migration files. This static no-edit assertion is not represented as a pass. Runtime parity and all twelve actual frozen hashes are independently checked.

The publication report records final protection counts, exact expanded allowlist, commit/remote verification and exclusions. Companion machine-readable evidence: `docs/headless_automated_execution_v1_evidence.json`. Large generated parity traces remain ignored and regenerate from committed tests/source/configuration and the previously committed historical golden.

Gate 1 PROVISIONAL; Gate 2 RE-FROZEN; Stages 0–5 PASS; Stage 6 and Gate 3 NOT STARTED.
