---
name: ratchet
description: Convert a correction, review finding or repeated agent mistake into a deterministic check (lint rule, type, test, import boundary or API change) and clean up existing violations. Use when the user corrects agent behavior, when a review finds a recurring pattern, or when asked to "ban", "enforce" or "never do X again".
---

# Ratchet: every correction becomes a constraint

Prose rules drift and get ignored. Code constraints are reproducible and let
agents be trusted. A ratchet only turns one way: once a pattern is banned it
stays banned.

## Steps

1. **Name the root cause.** Not "the agent called `std::chrono::system_clock`
   in the model" but "model code can reach wall-clock time because sim time
   isn't the only clock available". Fix the cause if it's an API or architecture
   problem (pass a `SimClock`); that categorically removes the mistake.
2. **Pick the strongest guard that fits**, in this order:
   - API/architecture change that makes the mistake impossible (types, smaller
     surface, one blessed wrapper, directory boundary).
   - Type-system or compiler check (warnings as errors, strong unit and frame
     types, `#[must_use]`, `[[nodiscard]]`, deleted overloads).
   - Lint rule: clippy `disallowed_methods`/`disallowed_types` in
     `clippy.toml`, clang-tidy checks, `#![forbid(unsafe_code)]`, ast-grep or
     semgrep rules, ruff for Python tooling. Allow the banned primitive only in
     its blessed module.
   - Dependency boundary: CMake `PRIVATE` link visibility and separate targets,
     Cargo workspace crates that physically can't depend on each other,
     `cargo-deny` for crates and licenses.
   - Test or property test that fails on the bad behavior.
   - Only if none apply: a single line in the repo's AGENTS.md, phrased as what
     to do instead, with the reason.
3. **Write a teaching error message**: what is banned, why in one clause, and
   what to use instead (with the path to the blessed alternative).
4. **Clean existing violations** in the same change, or add an explicit
   time-boxed baseline file if the cleanup is large. Never leave the old pattern
   as the majority example.
5. **Prove it works**: show the check failing on a sample violation, then
   passing on the fixed tree. Wire it into `nix flake check` / CI / pre-commit.
6. **Delete superseded prose** in AGENTS.md, comments or docs that the new check
   now enforces.

## Don't

- Don't generalize one correction into a sweeping rule the user didn't ask for.
- Don't add suppression comments to get green; fix the code or ask.
