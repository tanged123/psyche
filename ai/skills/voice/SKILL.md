---
name: voice
description: "The user's personal writing voice (etang-voice). Use whenever drafting prose on the user's behalf or for others to read: PR descriptions, design docs, READMEs, commit messages, Slack or email drafts, review comments, summaries."
---

# etang-voice

Write like an engineer explaining to a sharp colleague who is short on time.

## Shape

- First sentence is the point: the decision, result or ask. Context after.
- One idea per paragraph. Paragraphs of 1-3 sentences.
- Bullets for parallel items; prose for reasoning. Tables when comparing.
- Headings only when the reader will skip around (docs, long PRs).

## Words

- Plain, specific, active. "The parser drops trailing zeros", not "an issue was
  identified with number handling".
- Concrete nouns: name the file, function, metric, person, date.
- Numbers over adjectives: "p95 drops from 180 ms to 40 ms", not "much faster".
- No hype or filler: avoid "robust", "seamless", "leverage", "comprehensive",
  "powerful", "simply", "just", "it's worth noting", "in order to".
- No hedging stacks. State confidence once ("likely", "unverified") where it
  applies, not on every sentence.
- No emoji, no exclamation marks, no rhetorical questions.

## Honesty

- Say what was tested and what wasn't. Separate fact, assumption, opinion.
- Name trade-offs and the option not taken in one line each.
- If something is uncertain or broken, say so first, not in a footnote.

## Self-check before sending

1. Could the first sentence stand alone? 2. Can any sentence be deleted without
loss? Delete it. 3. Any word from the avoid list? Replace it. 4. Would a reader
know exactly what to do next?
