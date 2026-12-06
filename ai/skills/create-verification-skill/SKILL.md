---
name: create-verification-skill
description: Write a repo-specific verification skill that teaches agents to build, launch, drive and check this app, with a feature map and a tested driver command. Use only when the user invokes it explicitly (/create-verification-skill), or to refresh one after features change.
disable-model-invocation: true
---

# Create a verification skill for this repo

After Lauren Tan's pstack. Verification is the most basic agent loop: an agent
that can run and check the app itself catches the "added a save button that does
nothing" class of bug. The generic `verify` skill says what to check; this
skill writes down how to check it in this repo, once, so no agent re-derives it.

## 1. Discover

Read the README, AGENTS.md, the flake or build files, CI workflows and entry points.
Answer each question with the exact command:

- How to get the environment (`nix develop`, direnv, containers).
- How to build, run every check, and start the app or service locally.
- How to reach each user-visible feature: UI route, CLI subcommand, API endpoint,
  simulation scenario.
- How to observe results: screenshots (Playwright, Chrome DevTools Protocol),
  HTTP responses, logs, output files, plots.
- Test accounts, fixtures and seed data, with where they're defined. Never real credentials.

## 2. Build the driver

Write one small command (`scripts/drive` or the ecosystem's task runner) with
subcommands for repeated steps: `up`, `down`, `reset`, `open <feature>`, `capture <feature>`.
Each subcommand has a test or a self-check. A driver is cheaper and more reliable than
an agent improvising the same automation every run.

## 3. Write the feature map

Create or update `docs/feature-map.md`: one row per feature with its name, entry
point and how to verify it (driver subcommand plus what to look for). These names
become the shared vocabulary in issues, prompts and PRs.

## 4. Write the skill

Write `.claude/skills/verify-app/SKILL.md` in the repo (and the same file under
`.agents/skills/` for Codex), with frontmatter `name: verify-app` and a description
naming the app. Its body is short and only commands:

1. Setup and the one check command.
2. Start, reset and stop with the driver.
3. Per feature: the driver command, the evidence to capture, and the expected result.
4. Known flakiness and how to tell it from a real failure.

Link it from AGENTS.md in one line.

## 5. Prove it

Use the new skill to verify one real feature end to end, and attach the evidence.
Then break that feature on purpose, confirm the skill's steps catch it, and restore it.
A verification skill that has never caught a bug is unverified.

## Maintain

When features change, rerun steps 1, 3 and 5 and update the skill in the same PR.
Delete entries for removed features. This works well as a scheduled routine that
opens a PR when the map and the app disagree.
