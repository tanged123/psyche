---
name: critique
description: Review code or a pull request for correctness, design and slop, and turn recurring findings into enforced checks. Use when asked to review a diff, branch or PR, or before merging agent-written code.
---

# Code review

Review the evidence first, then the code. The goal is fewer things to review
next time, not just a verdict on this change.

## Order

1. **Intent.** Read the PR description or task. Can you state in one sentence
   what should change? If not, that's the first finding.
2. **Evidence.** Do tests, CI, screenshots, traces, golden diffs or proofs exercise
   the change? Missing verification is a finding, not a nit.
3. **Correctness.** Trace changed paths with concrete inputs. Look for wrong
   ordering, stale async completion, races, partial failure, leaks, off-by-one,
   unchecked input, injection, missing auth checks, unit and frame mismatches,
   overflow, undefined behavior, nondeterminism (unordered iteration, unseeded
   RNG, wall clock), silent fallbacks, success reported after failure.
   Apply the matching domain skill (`frontend`, `backend`, `sim`, `embedded`).
4. **Design.** Single owner per state and resource. Boundaries respected.
   Directory conventions followed. No speculative abstraction.
5. **Slop signals.** Justification comments, copy-pasted blocks, sleeps,
   timers or retries patching races, catch-all handlers, `unwrap`/`any`/casts
   silencing the type checker, magic numbers, epsilon fudges, new uses of
   deprecated patterns,
   tests that restate the implementation, dead code, unexplained config knobs.

## Output

For each finding: `file:line`, severity (`bug`, `risk`, `design`, `nit`), the
concrete failure scenario (inputs → wrong outcome), and the fix. Most severe
first. Skip nits unless asked. If nothing survives scrutiny, say so plainly.

## Close the loop

For every finding that could recur, propose the deterministic guard that would
have caught it (lint rule, type, test, dependency boundary) per the `ratchet`
skill. A review that finds the same class of bug twice has failed.
