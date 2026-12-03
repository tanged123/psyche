---
name: ratchet
description: Convert a correction, review finding or repeated agent mistake into a deterministic check (lint rule, type, test, import boundary or API change) and clean up existing violations. Use when the user corrects agent behavior, when a review finds a recurring pattern, or when asked to "ban", "enforce" or "never do X again".
---

# Ratchet: every correction becomes a constraint

Prose rules drift and get ignored. Code constraints are reproducible and let
agents be trusted. A ratchet only turns one way: once a pattern is banned it
stays banned.

## Steps

1. **Name the root cause.** Not "the agent added a `setTimeout`" but "UI code
   patches an imperative/declarative mismatch with timers"; not "it called the
   system clock in the model" but "model code can reach wall-clock time". Fix
   the cause if it's an API or architecture problem (a declarative wrapper, a
   `SimClock` parameter); that categorically removes the mistake.
2. **Pick the strongest guard that fits**, in this order:
   - API/architecture change that makes the mistake impossible (types, smaller
     surface, one blessed wrapper, directory boundary).
   - Type-system or compiler check: strict mode, warnings as errors, branded
     or newtypes for IDs and units, Ada ranged subtypes, `#[must_use]`,
     `[[nodiscard]]`, exhaustive matches.
   - Lint rule in the ecosystem's tool: ESLint `no-restricted-imports` /
     `no-restricted-syntax`, ruff, clippy `disallowed_methods`, clang-tidy,
     MISRA checkers, GNATprove/`pragma Restrictions`, or an ast-grep/semgrep
     rule. Allow the banned primitive only in its blessed module.
   - Dependency boundary: import linters (dependency-cruiser, import-linter),
     build-target visibility (CMake `PRIVATE`, Bazel, Cargo workspace crates),
     separate packages that physically can't depend on each other.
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
