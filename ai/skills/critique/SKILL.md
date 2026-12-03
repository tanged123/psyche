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
2. **Evidence.** Do tests, CI, golden diffs, plots or proofs actually exercise
   the change? Missing verification is a finding, not a nit.
3. **Correctness.** Trace changed paths with concrete inputs. Look for wrong
   ordering, stale async completion, partial failure, leaks, off-by-one, unit
   and frame mismatches, quaternion convention flips, integer overflow, UB,
   data races, nondeterminism (unordered iteration, unseeded RNG, wall clock,
   thread-count-dependent reductions), silent fallbacks, success after failure.
4. **Design.** Single owner per state and resource. Boundaries respected.
   Directory conventions followed. No speculative abstraction.
5. **Slop signals.** Justification comments, copy-pasted blocks, sleeps or
   retries patching races, catch-all handlers, `unwrap`, magic numbers without
   units, epsilon fudges, new deprecated-pattern usages,
   tests that restate the implementation, dead code, unexplained config knobs.

## Output

For each finding: `file:line`, severity (`bug`, `risk`, `design`, `nit`), the
concrete failure scenario (inputs → wrong outcome), and the fix. Most severe
first. Skip nits unless asked. If nothing survives scrutiny, say so plainly.

## Close the loop

For every finding that could recur, propose the deterministic guard that would
have caught it (lint rule, type, test, dependency boundary) per the `ratchet`
skill. A review that finds the same class of bug twice has failed.
