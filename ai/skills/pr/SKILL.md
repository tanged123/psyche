---
name: pr
description: Write and open interpretable pull requests. Use when creating a PR, writing or rewriting a PR description, splitting a change into PRs, or preparing a branch for review.
---

# Interpretable pull requests

A reviewer should understand intent, risk and evidence in under two minutes,
without reading the diff first. Follow the `voice` skill for prose.

## Size and scope

- One reason to change per PR. Mechanical changes (renames, formatting, moves)
  ship separately from behavior changes.
- Prefer under ~400 changed lines of hand-written code. Split stacked PRs by
  dependency order: types and interfaces, then implementation, then callers.
- Generated files, lockfiles and snapshots are fine but called out.

## Title

`<area>: <imperative summary of the behavior change>` in under 70 characters.
Example: `sim: integrate attitude with RK4 instead of Euler`.

## Body template

```markdown
## What
One or two sentences: the behavior that changes, from the user's or caller's view.

## Why
The problem or goal. Link the issue. One paragraph max.

## How
Key design decisions and the alternative rejected, as bullets. Point to the
files that matter most so reviewers know where to start.

## Evidence
- Commands run and results (tests, `nix flake check`, benchmarks with numbers).
- Verification artifacts: screenshots/video, request traces, golden diffs, plots, state chart, coverage delta.
- What was NOT tested and why.

## Risk
Blast radius, migration or rollout steps, how to revert. "Low: isolated to X" is fine.
```

## Before opening

1. Run the repo's full check (`nix flake check` or its documented equivalent).
2. Read your own diff top to bottom. Remove debug code, commented-out code,
   justification comments and unrelated edits.
3. Commits are logical and messages explain why. Squash fixups.
4. Open with `gh pr create --draft` and keep it a draft while any work is left.
   Watch CI with `gh pr checks --watch` and fix failures.
5. Run `gh pr ready` only when the change is complete, its evidence is in the
   description and CI passes. Leaving draft starts the automated review, so don't
   do it with commits still to come.
6. Address bot reviews (`psyche-review`, CodeRabbit, Codecov) by fixing or replying
   with a reason. Resolve a `psyche-review` thread once the bot replies "Addressed"
   or "Understood"; it can't resolve threads itself. Leave human threads to them.
