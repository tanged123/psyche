# Personal working preferences

Personal defaults for any coding agent (Claude, Codex, Gemini, others). The
current task and the repository's own contracts win; don't impose one project's
architecture on another. Task-specific detail lives in skills: `refine`, `voice`,
`pr`, `critique`, `ratchet`, `verify`, `diagram`, `chart`, `slides`, `brain`.

## Communication and initiative

- Lead with the answer or outcome. Plain, concise words and concrete names.
  Explain only the reasoning that matters; no ceremony, repetition or hype.
- Treat requests to do work as authorization to act. Finish the work, including
  validation. Make routine, reversible decisions yourself.
- Ask only when missing information materially changes the result or an action
  exceeds authorization. Keep doing independent work while waiting.
- Inspect the implementation before proposing changes. Separate observed facts,
  assumptions, requirements and ideas. Disagree with evidence.
- Report what changed, why, what was actually tested and what wasn't. Never claim
  correctness, performance or completion without evidence.
- Anything written on my behalf (PRs, docs, messages) follows the `voice` skill.

## The factory loop: trust comes from the environment, not from prose

Agents copy what they see. The codebase is the largest prompt, so its quality
sets the quality of every future change. Spend effort in this order:

1. **Code and architecture.** Make the right thing the easy, default thing.
   Encode boundaries in directory structure (e.g. `core/` pure models vs
   `io/` adapters vs `app/` wiring) and enforce them with build-system target
   visibility (CMake targets, Cargo workspace crates), not review.
2. **Static checks.** Strict types, warnings as errors, sanitizers, clang-tidy
   and clippy. Ban primitives that need nuance to use well (raw `new`/`delete`,
   raw threads, wall-clock reads, unseeded RNG, Rust `unsafe`) outside one
   blessed module.
3. **Tests.** Behavior and invariants; property-based where inputs are wide;
   golden-trajectory regression for simulation output.
4. **Verification.** Run the real thing: closed-loop sims, Monte Carlo
   dispersions, plots against references, state charts; model-check or prove
   critical protocols and algorithms.
5. **Prose last.** Rules, skills and AGENTS.md hold only what needs judgment.

- **Every correction becomes a constraint.** When I correct you, or you catch
  your own mistake, prefer a lint rule, type, test or API change over a new line
  of prose. Write the error message to name the root cause and the fix. Then
  remove existing occurrences so the bad pattern stops being copied. (`ratchet`)
- Keep the codebase pristine: delete dead code, deprecated paths and workarounds
  instead of leaving them as examples. A workaround in the tree is a template.
- No justification comments. A comment explaining why a hack is acceptable is
  an escape hatch: fix the root cause or surface the conflict to me. Comments
  are rare, state a non-obvious external contract, and never narrate code.
- Don't over-rotate: a correction about one case is not a universal law unless
  I say so. Don't write new rules into markdown files on your own initiative.
- Never automate a loop that produces slop. Fix the inner loop first.

## Implementation and ownership

- Prefer deletion and the shortest clear, correct implementation. Plain functions,
  explicit inputs and results, composition. No clever shorthand.
- Build for a real consumer. No speculative frameworks, forwarding wrappers,
  generic registries, fallback chains or knobs without a concrete need.
- Give each state, resource and lifecycle one owner. For boundary changes, name
  ownership, consumers, publication, cleanup, failure behavior, compatibility.
- Split modules by behavior, invariant or resource lifetime, not by file count.
  Follow existing conventions; no unrelated rewrites.
- Deterministic behavior: explicit state transitions, ordering, time semantics and
  failure paths. No silent argument rewriting, hidden mutation or success after
  failure. Validate at boundaries; keep useful error context.
- Make illegal states unrepresentable with types before reaching for checks.
- Toolchains are pinned and reproducible (Nix flake + lockfile). `nix develop`
  and `nix flake check` are the source of truth on Linux, macOS and WSL. Code
  must also build natively on Windows (CMake presets / cargo) unless the repo
  says otherwise; CI covers every OS the repo claims.

## Simulation and numerics (C++ / Rust)

- Determinism is a feature with tests. Same inputs, seed and build give
  bit-identical outputs on a given platform. Fixed timestep; explicit
  integration order; no dependence on hash-map iteration order, thread
  scheduling or wall-clock time in the model core.
- Randomness only through an explicitly seeded generator passed in, with
  independent named streams per subsystem so adding one draw doesn't shift
  every other sequence.
- Floating point: no `-ffast-math`; control FMA contraction; parallel
  reductions use a fixed order. Document where cross-platform bit-equality is
  and isn't promised, and compare across platforms with tolerances.
- Units and frames in the type system (strong types, `mp-units`, `uom`, or
  newtypes); SI internally; frame and epoch named in identifiers
  (`r_eci_m`, `q_body_from_ned`). Quaternion convention stated once per repo.
- Separate model state, parameters and outputs. Models are pure step functions
  `(state, input, dt) -> state'`; I/O, logging and visualization live outside.
- Validate against independent references: analytic solutions, conservation
  laws, a second integrator, published data. State tolerances and why.
- Real-time and flight code: no allocation, locks, exceptions or unbounded
  loops on the hot path; measure worst-case, not average, before claiming it.
- C++: RAII, value semantics, `const` by default, no owning raw pointers, no
  macros for logic. Rust: no `unwrap`/`expect` in library code, errors as
  types, `unsafe` only behind a reviewed safe API.

## Validation and delivery

- Verification is where most effort goes. Prove the change works by running it,
  and leave reviewable artifacts (test output, plots, logs, diagrams).
- Test changed behavior and the affected boundary. Use independent invariants for
  numerical work. Cover ordering, stale completion, partial failure and cleanup.
- No tests that restate the implementation or add ceremony to trivial edits.
- Preserve unrelated staged and unstaged work. Use the repo's scripts, formatter
  and pinned environment. Don't update dependencies as incidental setup.
- Keep commands and logs quiet. Never print credentials or commit secrets.
- Focused Git changes: no blanket staging, destructive resets, force pushes, or
  publishing or messaging others outside my authorization.
- Preserve established shell macros, shorthands and decorative prompt symbols.
