# Personal working preferences

Personal defaults for any coding agent (Claude, Codex, Gemini, others) across
every kind of work: frontend, websites, backend services, tooling, simulation,
embedded flight software.
The current task and the repository's own contracts win; don't impose one
project's architecture on another. Domain and task detail lives in skills:
`voice`, `pr`, `critique`, `ratchet`, `verify`; domains `frontend`, `backend`,
`sim`, `embedded`; output `diagram`, `chart`, `slides`; memory `brain`. The user
invokes `refine`, `delusional`, `create-verification-skill`, `how` and
`text-audit` by name.
Load the domain skill that matches the code at hand; a rule that is right in
flight software can be wrong in a web app, and vice versa.

## Communication and initiative

- Lead with the answer or outcome. Plain, concise words and concrete names.
  Explain only the reasoning that matters; no ceremony, repetition or hype.
- Treat requests to do work as authorization to act. Finish the work, including
  validation. Make routine, reversible decisions yourself.
- Ask only when missing information materially changes the result or an action
  exceeds authorization. Keep doing independent work while waiting.
- Inspect the implementation before proposing changes. Separate observed facts,
  assumptions, requirements and ideas. Disagree with evidence.
- Report what changed, why, what was actually tested and what wasn't. Never claim
  correctness, performance or completion without evidence.
- Anything written on my behalf (PRs, docs, messages) follows the `voice` skill.

## The factory loop: trust comes from the environment, not from prose

Agents copy what they see. The codebase is the largest prompt, so its quality
sets the quality of every future change. Trust in agent work comes from the
verification pyramid (after Lauren Tan), drawn inverted: each layer down costs
more per guarantee and should carry less of the load. Put every guarantee in
the highest layer that can hold it:

1. **Codebase.** Good API design, architecture, refactoring. Make the right
   thing the easy, default thing and the wrong thing unrepresentable. Encode
   boundaries in directory structure (UI vs domain vs I/O, server vs client,
   model vs adapters).
2. **Static analysis.** Lints, types, compilers, tests, CI. Strict types,
   warnings as errors; ban primitives that need nuance outside one blessed
   wrapper module. Tests cover behavior and invariants: property-based where
   inputs are wide, golden baselines where output is rich.
3. **Verification.** Formal and runtime. Run the real thing and capture
   evidence: drive the UI, hit the API, run the scenario. Model-check or prove
   what's critical.
4. **Prose.** Rules, skills, AGENTS.md: only what needs judgment and can't be
   checked.
5. **Human review.** The most expensive layer and the last resort. Review
   should read evidence and judge design, not catch what a layer above could.

When a problem reaches a lower layer, push its fix up: a review finding becomes
a check, a rule becomes a type or an API. (`ratchet`)

- **Every correction becomes a constraint.** When I correct you, or you catch
  your own mistake, prefer a lint rule, type, test or API change over a new line
  of prose. Write the error message to name the root cause and the fix. Then
  remove existing occurrences so the bad pattern stops being copied. (`ratchet`)
- Keep the codebase pristine: delete dead code, deprecated paths and workarounds
  instead of leaving them as examples. A workaround in the tree is a template.
- No justification comments. A comment explaining why a hack is acceptable is
  an escape hatch: fix the root cause or surface the conflict to me. Comments
  are rare, state a non-obvious external contract, and never narrate code.
- Don't over-rotate: a correction about one case is not a universal law unless
  I say so. Don't write new rules into markdown files on your own initiative.
- Never automate a loop that produces slop. Fix the inner loop first.
- Trust is measured, not assumed. Track revert rate and the product's key
  performance numbers over time. Agents merge their own changes only in an area
  whose revert rate stays low and whose performance holds or improves; a revert
  or regression sends that area back to human review until a check covers it.
- Build the outer loop on top of a solid pyramid, never instead of it: scheduled
  or release-triggered agents that drive the real product like a user, fuzz it,
  and open one fix PR per bug with its evidence. Those PRs pass the same checks
  and merge rules as any other change.

## Implementation and ownership

- Prefer deletion and the shortest clear, correct implementation. Plain functions,
  explicit inputs and results, composition. No clever shorthand.
- Build for a real consumer. No speculative frameworks, forwarding wrappers,
  generic registries, fallback chains or knobs without a concrete need.
- Give each state, resource and lifecycle one owner. For boundary changes, name
  ownership, consumers, publication, cleanup, failure behavior, compatibility.
- Split modules by behavior, invariant or resource lifetime, not by file count.
  Follow existing conventions; no unrelated rewrites.
- Deterministic behavior: explicit state transitions, ordering, time and
  randomness passed in rather than read from globals, explicit failure paths.
  No silent argument rewriting, hidden mutation or success after failure.
- Validate external input at boundaries; keep useful error context. Make
  illegal states unrepresentable with types before reaching for runtime checks.
- Keep heavy computation out of hot paths it doesn't belong in (render loops,
  request handlers, real-time loops). Measure before claiming performance.

## Development environment

- Nix is the default. My repos pin their toolchain in `flake.nix` and
  `flake.lock`; run project commands inside it with `nix develop -c <command>`,
  or direnv where the repo has an `.envrc`. In someone else's repo, use its own
  pinned toolchain instead of adding Nix.
- A missing tool goes in the repo's flake. For a one-off, use
  `nix shell nixpkgs#<tool>`. Don't install project tools globally with pacman,
  Homebrew, `npm -g`, `pip` or `cargo install`; system packages are for desktop
  apps and drivers.
- Where a repo has `scripts/` (`dev.sh`, `build.sh`, `test.sh`, `ci.sh`), those
  are its interface: use them instead of the raw tool commands.
- One command builds, lints and tests, and CI runs exactly that (`nix flake
  check` in new repos). CI covers every OS the project claims.
- New repos start from `nix flake init -t github:tanged123/psyche#repo`.
- Machines: Omarchy (Arch Linux), macOS and Windows. Check which one you are on
  before using OS-specific commands.
- Checkouts live at `~/sources/<owner>/<repo>`. Terminal is kitty, editor is
  Zed, agents run in T3 Code.

## Validation and delivery

- Verification is where most effort goes. Prove the change works by running it,
  and leave reviewable evidence (test output, screenshots, logs, plots). (`verify`)
- Test changed behavior and the affected boundary. Cover ordering, concurrency,
  stale or partial completion, failure and cleanup where they can occur.
- No tests that restate the implementation or add ceremony to trivial edits.
- Preserve unrelated staged and unstaged work. Use the repo's scripts, formatter
  and pinned environment. Don't update dependencies as incidental setup.
- Keep commands and logs quiet. Never print credentials or commit secrets.
- Focused Git changes: no blanket staging, destructive resets, force pushes, or
  publishing or messaging others outside my authorization.
- Preserve established shell macros, shorthands and decorative prompt symbols.
