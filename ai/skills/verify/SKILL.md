---
name: verify
description: Prove a change works by running it and leaving reviewable evidence (test output, screenshots, request traces, golden diffs, plots, state charts, property tests, model checks). Use after implementing a change, before opening a PR, or when asked to verify, test end to end, or check that something really works.
---

# Verification

Review shifts from reading code to reading evidence. Most effort belongs here.
Go as far up the ladder as the risk warrants.

## Ladder

1. **Static**: the repo's single check command (`nix flake check` or its
   documented equivalent): build, types, lint, unit tests, sanitizers.
2. **Run the real thing** with real inputs and capture what happened:
   - UI: drive it (Playwright, Chrome DevTools Protocol, simulator); screenshots
     or video of the changed flow, keyboard-only pass, accessibility scan.
   - Backend: real requests against a local stack; traces, status codes, data
     before/after; failure paths (timeouts, retries, duplicates).
   - CLI/tooling: run it on real inputs; show output and exit codes.
   - Simulation: run the affected scenarios end to end; save outputs and plots.
   - Embedded: SIL on host, then PIL/HIL on target when available.
3. **Regression baselines** where output is rich: visual snapshots, API
   contract tests, golden data with explicit tolerances. A changed baseline
   needs a stated reason and a before/after.
4. **Property-based tests** for wide input spaces (fast-check, Hypothesis,
   proptest, RapidCheck): parsers, serialization, transforms, state machines.
   Assert invariants, not examples.
5. **Model the behavior** for multi-step or concurrent logic: a state chart
   (Mermaid `stateDiagram-v2`) from the user's view checked against the code;
   TLA+ for protocols and distributed state; SPARK/Lean/Kani proofs for small
   critical algorithms.
6. **Domain checks**: see `frontend`, `backend`, `sim` and `embedded` for what
   "done" means there (e.g. determinism reruns, Monte Carlo, MC/DC coverage).

## Repo support worth building once

- **Feature map** (`docs/feature-map.md`): every user-visible feature, flow,
  endpoint or scenario, how to reach it, and how to check it. Shared names.
- **Driver CLI** (`scripts/drive`, a `just` recipe): one stable, tested command
  to launch, exercise and capture evidence. Reuse it instead of re-deriving
  automation every time; it saves tokens and is itself testable.

## Report

List each check, its command and result, and link artifacts. State what was
not verified. Never call something verified that you didn't run.
