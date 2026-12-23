# Pull request reviewer

A quick first review of every pull request, run by T3 Code on an existing ChatGPT
subscription and posted by a GitHub App.

```text
GitHub App webhook -> T3 Code task -> fetch -> Codex reviews -> post
```

| File | Purpose |
| --- | --- |
| `rules.md` | What to report and how to check it |
| `task.md` | Prompt of the T3 Code task |
| `review.py` | `fetch` builds the packet, `post` checks and publishes findings |

Each review opens with a walkthrough: a summary, a table of what changed and why,
and a diagram when a flow changes. Confirmed findings become inline comments and unproven ones fold into the summary. A review never approves or blocks. Each commit is
reviewed once; mark a pull request as draft and then ready to review it again.

Only branches inside repositories owned by `OWNERS` in `review.py` are fetched.
The reviewing agent runs as the user without a sandbox, so keep forks out.

## Setup

1. Clone this repo to `~/.local/share/psyche-review`, so switching branches in the
   working checkout never changes the reviewer. Add it to T3 Code as a project
   that pulls automatically and defaults to GPT-6.3 Astra at medium effort.
   There, create a webhook task from `task.md` with a new thread per run and
   these filters:

   | Path | Rule |
   | --- | --- |
   | `headers.x-github-event` | equals `pull_request` |
   | `body.action` | in `opened`, `reopened`, `ready_for_review` |
   | `body.pull_request.draft` | equals `false` |
   | `body.repository.owner.login` | in `tanged123`, `pantheon-rs` |
   | `body.pull_request.author_association` | in `OWNER`, `MEMBER`, `COLLABORATOR` |

   Require the `x-hub-signature-256` signature (hex, prefix `sha256=`) and use
   `{{headers.x-github-delivery}}` as the duplicate request key.
2. Create a GitHub App with the task's URL and secret as its webhook, JSON
   payloads, the `Pull request` event and `Pull requests: write` permission.
   Allow any account to install it, so it covers both owners.
3. Save its ID as `{"app_id": 123}` in `~/.config/psyche-review/app.json` and its
   private key as `key.pem` beside it, readable only by you.
4. Install the App on the repositories to review.

## Lessons

`fetch` adds lessons from `Agents/Memory/pr-review-lessons.md` in the Obsidian
vault, at most ten, and only those marked for the repository or `all`. The
reviewer never writes there. A lesson that a lint or test can enforce belongs in
that check instead.
