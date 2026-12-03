---
name: sim
description: Rules for deterministic simulation, numerics and GNC algorithms (C++, Rust, Python), including 6-DOF flight dynamics, integrators, estimation, control and Monte Carlo. Use when writing, reviewing or verifying simulation models or numerical code, or anything with units and reference frames. For code running on target hardware or under hard deadlines, use embedded.
---

# Simulation and numerics

## Determinism

- Same inputs, seed and build give bit-identical output on a given platform.
  Treat this as a tested feature: run twice and diff.
- Fixed timestep and explicit update order. No dependence on hash-map iteration
  order, thread scheduling, or wall-clock time inside the model core; sim time
  is passed in.
- Randomness only through an explicitly seeded generator passed in, with
  independent named streams per subsystem, so adding one draw doesn't shift
  every other sequence.
- Floating point: no `-ffast-math`; control FMA contraction; parallel
  reductions in a fixed order. State where cross-platform bit-equality is and
  isn't promised; compare across platforms with tolerances.

## Modeling

- Units and frames in the type system (strong types, `mp-units`, `uom`,
  newtypes). SI internally. Frame and epoch in identifiers (`r_eci_m`,
  `q_body_from_ned`). Quaternion convention (scalar-first/last, Hamilton/JPL,
  active/passive) stated once per repo and tested.
- Separate state, parameters and outputs. Models are pure step functions
  `(state, input, dt) -> state'`; I/O, logging and visualization live outside.
- Integrators, frames and atmosphere/gravity models are swappable components
  with documented accuracy and validity ranges.

## Validation

- Compare against independent references: analytic solutions, conservation
  laws, a second integrator at a smaller step, published or flight data.
  Tolerances are explicit and justified.
- Golden-trajectory regression with per-channel tolerances; changing a golden
  requires a stated reason and a before/after plot.
- Monte Carlo dispersions with fixed seeds for GNC changes; report mean, 3σ,
  worst case and failure count against requirements.
- Property tests for transforms and math: unit-norm quaternions, round trips,
  frame composition, monotonic time.

## Real-time and flight code

Code that runs on target hardware or under hard deadlines follows the
`embedded` skill as well.

## Language specifics

- C++: RAII, value semantics, `const` by default, no owning raw pointers, no
  macros for logic, sanitizers in CI, clang-tidy with warnings as errors.
- Rust: no `unwrap`/`expect` in library code, errors as types, `unsafe` only
  behind a reviewed safe API (`#![forbid(unsafe_code)]` elsewhere), clippy
  `disallowed_methods` for wall clock and unseeded RNG in model crates.
- Python (analysis and tooling): typed, vectorized NumPy, no hidden global
  state; plotting follows the `chart` skill.
