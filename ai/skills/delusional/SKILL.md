---
name: delusional
description: Raise a request to an ambitious, measurable goal (100x faster, half the code deleted, every fixed bug a property test, every invariant proved), then pursue it with verified increments. Use only when the user invokes delusional explicitly (/delusional, "be delusional").
disable-model-invocation: true
---

# Delusional: ask for the outcome you'd be embarrassed to ask for

After Lauren Tan: your prompts should feel a little delusional. Agents settle at
the ambition of the prompt, and a modest prompt gets a modest diff. An absurd
target with a hard check gets work no one would have scoped by hand. The check
keeps the ambition honest.

## 1. Raise the goal

Take the request, or the code at hand if no request is given, and pick one or two
axes to push 10-100x past what you'd normally ask. Choose by where the code is weakest:

| Axis | Delusional goal | Hard bar |
| --- | --- | --- |
| Speed | make this 100x faster | benchmark before/after on real inputs, same outputs |
| Size | delete half the codebase without breaking anything | changed-line count, full check green, behavior baselines unchanged |
| Tests | turn every bug we've ever fixed into a property test | one test per fix commit in `git log`, each fails on the parent |
| Proof | find all implicit invariants, formally prove them or find counterexamples | each invariant written down with its proof, model check, or failing input |
| Types | make every illegal state in this module unrepresentable | constructors and states enumerated; old runtime checks deleted |
| Determinism | make every run bit-identical | run twice, diff outputs, across seeds and platforms |
| Dependencies | remove every dependency we only use one function of | lockfile diff, check green |
| Startup or latency | cold start under 100 ms | measured on the target, p50 and p95 |

Write the goal as one sentence with a number in it. Then print it in the same
format as `refine`'s output, adding a `<bar>` line with the exact command and
threshold that settles success, and start immediately.

## 2. Make the loop trustworthy first

Ambition without a trustworthy check makes slop faster. Before changing anything:

- Find or build the single check command (`nix flake check` or the repo's equivalent).
  It must pass on the starting tree.
- Capture a baseline for the bar: benchmark numbers, line counts, golden outputs,
  the list of fix commits, the invariant list.
- If the repo can't be run and checked end to end, the first deliverable is that
  ability (`/create-verification-skill`), not the goal.

## 3. Pursue it in verified increments

- Work in small steps that each keep the check green, and commit each one with its
  measured effect: "inline parser buffer: 3.1x, goldens unchanged".
- Re-measure after every step. Keep a short ledger of what moved the number and
  what didn't.
- Prefer deletion and structural changes over micro-tweaks; the big wins at 100x
  come from not doing work, not doing it faster.
- When a step reveals a recurring mistake, add the check that prevents it (`ratchet`).

## 4. Stop and report honestly

Stop when the bar is met, or when the ledger shows a wall (three steps in a row
with no gain). Report the bar, the baseline, where you ended, the ledger, and what
blocks the rest. Falling short of 100x with measured evidence is a fine result.

## Never

- Weaken, skip or delete a check, test or golden to hit the bar.
- Claim a number you didn't measure on this run.
- Change behavior the user relies on without saying so first.
