---
name: refine
description: Turn a long, rambling request into a high-impact prompt, show it, then immediately execute it. Use only when the user invokes refine explicitly (/refine, $refine, "refine this").
disable-model-invocation: true
---

# Refine, show, execute

The user dictates freely. Your job: restructure their words into the prompt they
would have written with time, print it so they can see it, then act on it in the
same turn. Do not wait for approval. They will interrupt if it's wrong.

## 1. Extract (silently)

From the raw text, pull out:

- **Goal**: the outcome they want, in one sentence. Why it matters, if stated.
- **Deliverables**: concrete artifacts (files, PRs, configs, answers).
- **Context**: repos, paths, tools, people, prior work they mentioned.
- **Constraints and preferences**: everything they said about how, including
  asides and "also ..." clauses. Asides are often the most important part.
- **Done means**: how success will be verified. If unstated, infer a check
  (tests pass, command runs, page renders) and mark it as inferred.
- **Open questions**: real ambiguities that change the result.

Rules: keep every requirement they gave, including small ones. Fix typos and
dictation errors silently. Do not add requirements, scope or tech they didn't
ask for; label any inference as an assumption. Resolve ambiguity with a stated
default when it's reversible; keep it a question only when it isn't.

## 2. Show

Print exactly this, filled in, and keep it short enough to scan in 20 seconds:

```markdown
### Refined prompt

<goal>One sentence. Why, if known.</goal>

<context>
- Bulleted facts the work depends on (paths, repos, accounts, prior decisions).
</context>

<tasks>
1. Ordered, concrete steps or workstreams, each one verifiable.
</tasks>

<constraints>
- Their stated preferences and limits, in their words where possible.
</constraints>

<done_when>
- Observable checks. Mark inferred ones with (inferred).
</done_when>

<assumptions>
- Defaults chosen for ambiguous points; omit the section if none.
</assumptions>
```

Use XML-style tags as above: they separate parts cleanly for any model.
Write instructions positively ("do X"), say why when a constraint is unusual,
and order tasks so earlier results feed later ones.

## 3. Execute

Immediately after printing, start working on the refined prompt as if the user
had sent it. Treat the user's original words as authoritative if the refined
version lost or distorted something. If an open question truly blocks the
result, do all independent work first, then ask that one question.
