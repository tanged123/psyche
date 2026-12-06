---
name: text-audit
description: Audit agent-facing text in a repo (AGENTS.md, skills, rules, docs), convert what can be enforced into checks, then prove with a blinded ablation which remaining text earns its context. Use only when the user invokes it explicitly (/text-audit).
disable-model-invocation: true
---

# Text audit and ablation

After Lauren Tan: unstructured text in a codebase is mostly a liability, and evals
show it can hurt. Make rules executable, then keep only text that measurably helps.

## 1. Inventory

List every agent-facing file with its byte size: AGENTS.md, CLAUDE.md, rules,
skills, architecture and spec docs. Classify each claim:

- **Restates code or types**: delete.
- **Mechanically enforceable**: convert to a lint rule, compiler check, typed API or
  test (`ratchet`), then delete the prose.
- **Irreducible judgment**: keep only if concise.

## 2. Prune and enforce

Land the checks first, each shown failing on a seeded violation with a message that
names the fix. Then delete the superseded prose and shrink root instructions to
what no check catches. Commit this as the base for the ablation.

## 3. Blinded ablation

Write `PREREGISTRATION.md` before any run: conditions, tasks, score, prune rule.

- **Conditions**: commits that differ only in the text under test. A: all
  instructions and skills. B: repo-only instructions. C: a minimal root file.
- **Tasks**: 1-2 real tasks from the repo with objective probes, including one
  open-ended task that tempts the agent to break a convention.
- **Prune rule**, for example: keep the larger text set only if its median beats the
  smaller one by 2 or more points out of 10.
- **Replicates**: 3 fresh headless runs per condition and task, each in its own clone.

Isolation that matters in practice:

- Use `claude -p --setting-sources project,local`, and also exclude the user's
  global CLAUDE.md with `--settings '{"claudeMdExcludes": [...]}'`, since it otherwise loads.
  Verify with a canary question before scoring anything.
- Keep clones under the user's projects directory. `CLAUDE.md` does not load from
  system temp directories.
- Run in the sandbox with `bypassPermissions` so shell dotfiles in the clone are
  editable while writes to the real home are blocked. Keep deny rules narrow: a broad
  rule like `Bash(*install*)` blocks harmless reads and skews results.
- Smoke-test one run with a cheap model, and inspect the first real transcript for
  permission denials before letting the batch continue.

Grading: probes that run the real thing, for example in a temporary home, not regexes over
source. A separate judge model sees only the task text and the diff, with no branch, SHA or
condition. Audit transcripts for which instruction files and skills were actually opened.

## 4. Report and act

Scorecard per condition (scores, median, cost), what was opened, where text helped
or hurt, and any deviation from the pre-registration, with scores both ways. Delete
what fails the prune rule. Turn recurring failures into tests, not new prose. Don't
delete text whose domain the tasks never exercised; say what it would take to test it.
