---
name: verify
description: Prove a change works by running it and leaving reviewable evidence (test output, golden-trajectory diffs, Monte Carlo summaries, plots, state charts, property tests, model checks). Use after implementing a change, before opening a PR, or when asked to verify, test end to end, or check that something really works.
---

# Verification

Review shifts from reading code to reading evidence. Most effort belongs here.

## Ladder (go as far as the risk warrants)

1. **Static**: `nix flake check` (or the repo's documented entry point):
   build with warnings as errors, clang-tidy/clippy, unit tests, sanitizers
   (ASan/UBSan/TSan) where configured.
2. **Run it**: execute the real binary or scenario with real inputs. For
   simulations, run the affected scenarios end to end and save outputs.
3. **Determinism**: run twice with the same seed and diff outputs bit for bit;
   run with a different thread count and confirm the result doesn't change.
4. **Golden regression**: compare trajectories/telemetry against checked-in
   golden data with stated tolerances per channel. If a golden changes, the PR
   says why and shows the before/after plot.
5. **Independent references**: analytic solutions, conservation of energy and
   momentum, a second integrator at a smaller step, published or flight data.
6. **Property-based**: wide generated inputs (RapidCheck, proptest) for
   parsers, frame transforms, quaternion math, serialization, state machines.
   Assert invariants (unit norm, round-trip, monotonic time), not examples.
7. **Dispersions**: Monte Carlo with fixed seeds for GNC changes; report
   statistics (mean, 3σ, worst case, failure count) against requirements.
8. **Model the behavior**: for modes and sequencing, draw a state chart
   (Mermaid `stateDiagram-v2`) and check transitions against the code. For
   concurrent protocols, model-check in TLA+/PlusCal. For small algorithms
   with crisp specs, consider Lean or Kani proofs.

## Repo support worth building once

- **Feature map** (`docs/feature-map.md`): every scenario, mode and output the
  sim supports, how to run it, and how to check it. Shared vocabulary.
- **Driver CLI** (`scripts/run-scenario` or a `just` recipe): one stable,
  tested command to run a scenario, diff against goldens and render plots.
  Reuse it instead of re-deriving the pipeline each time.

## Report

List each check, its command and result, and link the artifacts (plots,
diff summaries, logs). State what was not verified. Never call something
verified that you didn't run.
