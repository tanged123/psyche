---
name: brain
description: Read and write the user's Obsidian vault as long-term memory shared across agents and machines. Use at the start of substantial work to recall prior decisions and context, when the user says "remember", "note this", "what did we decide", or at the end of a session to record durable decisions and handoffs.
---

# Brain: the Obsidian vault as agent memory

## Location

`$PSYCHE_BRAIN` if set, else
`~/Library/CloudStorage/GoogleDrive-*/My Drive/obsidian` on macOS or
`~/Documents/obsidian` on Linux. It syncs through Google Drive. If the path is missing or reads time out, say so and
continue without it; never create a second vault.

## Layout

```text
Home.md            entry point: links to every area and active project
AGENTS.md          vault conventions (read first)
Inbox/             unsorted captures; humans triage
Projects/<name>/   active work with an end: brief.md, decisions.md, notes
Areas/             ongoing responsibilities (Career, Engineering, Personal)
Resources/         reference: Learning notes, Library (PDFs), Diagrams
Archive/           finished or inactive
Agents/
  index.md         one line per memory note, grouped by topic
  Memory/          durable facts, one per file
  Sessions/        dated handoff logs
Templates/
```

## Read

1. Read `AGENTS.md`, then `Agents/index.md`, then only the notes relevant to the
   task (grep by keyword or wikilink). Don't bulk-load the vault.
2. Treat memory as what was true when written. Verify file paths, flags and
   versions it mentions before relying on them.

## Write

- **Memory** (`Agents/Memory/<kebab-slug>.md`), one durable fact or decision:

  ```markdown
  ---
  type: decision | preference | project | reference
  created: YYYY-MM-DD
  updated: YYYY-MM-DD
  source: <agent>, <repo or conversation>
  tags: [topic]
  ---
  The fact in 1-5 sentences. **Why:** reason. **How to apply:** when it matters.
  Related: [[other-note]]
  ```

  Update an existing note instead of duplicating. Delete notes proven wrong.
  Add or update its one-line entry in `Agents/index.md`.
- **Session handoff** (`Agents/Sessions/YYYY-MM-DD-<topic>.md`): goal, what
  changed (repos, branches, PRs), what's verified, open questions, next step.
  Write one when stopping mid-task or after multi-hour work.
- **Project notes** go in `Projects/<name>/`, decisions appended to
  `decisions.md` with date and reason.

## Don't

- Don't save what the repo already records (code structure, git history,
  AGENTS.md) or anything only relevant to the current conversation.
- Never write secrets, tokens, credentials or copies of personal documents.
- Don't reorganize human-written notes unless asked; append or link instead.
- Use `[[wikilinks]]` by note name, plain Markdown, no plugin-specific syntax
  except Excalidraw files.
