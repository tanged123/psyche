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
| `coverage-task.md` | Prompt of the T3 Code task for coverage |
| `review.py` | `fetch` and `coverage` build a packet, `post` checks and publishes the review |
| `codecov.py` | Untested changed lines from Codecov |
| `render.py` | Markdown and Mermaid for the reviews |
| `github.py` | Reading through `gh`, writing as the App |

Each review opens with a walkthrough: a summary, a table of what changed and why,
and a diagram when a flow changes. Confirmed findings become inline comments and unproven ones fold into the summary. A review never approves or blocks.

Each push gets a follow-up review of what changed since the last one. It replies to
findings that were fixed or that you declined, posts only new problems, and updates
the first review in place. Merging or rebasing onto the base changes nothing, so it
is skipped. After three follow-ups it pauses until the pull request goes to draft
and back to ready with new commits. The bot can't close threads: GitHub requires
write access to the code for that.

When Codecov finishes, usually well after the review, a second task records patch
coverage in the review. If changed lines are untested, the reviewer picks the ones
where a bug would matter and asks for a specific test. Thresholds stay in each
repository's `codecov.yml`. It only covers the commit that was last reviewed, so
paused pull requests stay quiet.

In T3 Code, each run names its thread after the pull request and settles it when
done. A thread still in the list failed or is running.

Only branches inside repositories owned by `OWNERS` in `review.py` are fetched.
The reviewing agent runs as the user without a sandbox, so keep forks out.

## Setup

The reviewer runs on Linux and macOS.

1. Clone this repo to `~/.local/share/psyche-review`, so switching branches in the
   working checkout never changes the reviewer. Add it to T3 Code as a project
   that pulls automatically and defaults to GPT-6.3 Astra at medium effort.
   There, create a webhook task from `task.md` with a new thread
   per run and these filters:

   | Path | Rule |
   | --- | --- |
   | `headers.x-github-event` | equals `pull_request` |
   | `body.action` | in `opened`, `reopened`, `ready_for_review`, `synchronize` |
   | `body.pull_request.draft` | equals `false` |
   | `body.repository.owner.login` | in `tanged123`, `pantheon-rs` |
   | `body.pull_request.head.repo.owner.login` | in `tanged123`, `pantheon-rs` |

   Require the `x-hub-signature-256` signature (hex, prefix `sha256=`) and use
   `{{headers.x-github-delivery}}` as the duplicate request key.
   T3 Code keeps its own copy of the prompt, so update the task when `task.md` changes.
2. Create a GitHub App with the task's URL and secret as its webhook, JSON
   payloads, the `Pull request` event and `Pull requests: write` permission.
   Allow any account to install it, so it covers both owners.
3. Save its ID as `{"app_id": 123}` in `~/.config/psyche-review/app.json` and its
   private key as `key.pem` beside it, readable only by you.
4. Install the App on the repositories to review.

### Coverage

For each public repository whose CI uploads to Codecov:

1. Create a second webhook task from `coverage-task.md`, once, with the same
   signature and duplicate key settings and these filters:

   | Path | Rule |
   | --- | --- |
   | `headers.x-github-event` | equals `check_run` |
   | `body.action` | equals `completed` |
   | `body.check_run.app.slug` | equals `codecov` |
   | `body.check_run.name` | equals `codecov/patch` |
   | `body.repository.owner.login` | in `tanged123`, `pantheon-rs` |

2. Add a webhook to the repository with that task's URL and secret, JSON payloads
   and only the `Check runs` event. The App needs no new permission.

## Lessons

`fetch` adds lessons from `Agents/Memory/pr-review-lessons.md` in the Obsidian
vault, at most ten, and only those marked for the repository or `all`. The
reviewer never writes there. A lesson that a lint or test can enforce belongs in
that check instead.
