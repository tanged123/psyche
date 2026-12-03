# CHANGE ME

One paragraph: what this repo does and who consumes it.

## Commands

Everything runs inside the pinned environment (`nix develop`, or direnv) on
Linux, macOS and WSL. Native Windows builds use CHANGE ME (CMake presets or
cargo) and are covered by CI.

| Task | Command |
| --- | --- |
| All checks (CI runs exactly this) | `nix flake check` |
| Format | `nix fmt` |
| Test | CHANGE ME |
| Run | CHANGE ME |

## Layout and boundaries

Directory structure carries meaning. Imports across these boundaries are
rejected by CHANGE ME (dependency checker or lint rule), not by review.

```text
core/   pure models: (state, input, dt) -> state'; no I/O, wall clock or globals
io/     files, network, hardware, telemetry; depends on core only
app/    scenario wiring and entry points
tests/  unit, property and golden-trajectory tests; goldens in tests/golden/
```

## Banned patterns

Each line names the check that enforces it. If it isn't enforced, it doesn't
belong here; add the check (see the `ratchet` skill) instead of more prose.

- (none yet)

## Verification

- Feature map: [docs/feature-map.md](docs/feature-map.md).
- Determinism: same seed and build give bit-identical output; checked by CHANGE ME.
- Changes that affect behavior include evidence in the PR (test output,
  golden diffs, plots, state chart). See the `verify` and `pr` skills.
