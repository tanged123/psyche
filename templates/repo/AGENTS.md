# CHANGE ME

One paragraph: what this repo does and who consumes it.

## Commands

Everything runs inside the pinned environment (`nix develop`, or direnv) on
Linux, macOS and WSL. If native Windows is supported, document its command
here and add a Windows job to CI.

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
CHANGE ME, for example:
core/   domain logic; no I/O, clocks, randomness or globals (passed in)
io/     network, storage, UI, hardware; depends on core only
app/    wiring and entry points
tests/  unit, property and regression tests
```

Domain rules: the `frontend`, `backend`, `sim` or `embedded` skill, as
applicable. Repo-specific deviations from them are listed here.

## Banned patterns

Each line names the check that enforces it. If it isn't enforced, it doesn't
belong here; add the check (see the `ratchet` skill) instead of more prose.

- (none yet)

## Verification

- Feature map: [docs/feature-map.md](docs/feature-map.md).
- Changes that affect behavior include evidence in the PR (test output,
  screenshots, traces, golden diffs, plots). See the `verify` and `pr` skills.
