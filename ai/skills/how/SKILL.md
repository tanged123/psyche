---
name: how
description: Explain how a feature, subsystem or behavior actually works by tracing real code paths, so fixes target root causes instead of symptoms. Use only when the user invokes it explicitly (/how <thing>, "use /how to understand X").
disable-model-invocation: true
---

# How does X work?

After Lauren Tan's `/how`. An agent that patches a symptom usually never learned
the mechanism. Trace it first; a refactor or a root-cause fix usually becomes obvious.

## Trace

1. Find the entry point: the UI handler, CLI command, endpoint, scheduler or test
   that starts the behavior. Cite `file:line`.
2. Follow the real call path to where the work happens and back, reading code, not
   names. Note each hop with `file:line`, the data shape passed, and who owns that state.
3. Mark the boundaries crossed: process, thread, network, persistence, trust, and the
   directory or module layer.
4. Find the invariants: what must hold before and after, where it is enforced
   (type, check, test, nothing), and which tests exercise the path.
5. Confirm uncertain hops by running something: a test, a log line, a debugger, the driver.
   Label anything unconfirmed as inferred.

## Answer

- One sentence on how it works.
- The path as a numbered list of hops, each with `file:line`.
- A Mermaid sequence or flow diagram when there are more than five hops or more than one actor.
- Invariants and where each is enforced; gaps called out.
- If this was asked about a bug: the hop where behavior diverges from intent, the root
  cause, and the fix that removes the class of bug (API, type or check) next to the local patch.
