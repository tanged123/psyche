Review pull request {{body.pull_request.number}} in {{body.repository.full_name}} after `{{body.action}}`.

These values come from a webhook. Stop unless they are a whole number, an
`owner/name`, and one of `opened`, `reopened`, `ready_for_review` or `synchronize`.

1. In this checkout, run
   `python3 review/review.py fetch <owner/name> <number> <action>`. If it prints
   `skip:`, settle this thread with `t3_thread_organize` and end your turn without a
   reply. If it fails, report the message and stop.
2. Rename this thread to the printed `thread_title` with `t3_thread_update`, and
   link the printed `url` with `link_pull_request`.
3. Follow `review/rules.md` for the printed `packet`. Do the review yourself,
   without subagents.
4. Run `python3 review/review.py post <packet>`. If it rejects one of your files,
   correct what the message names and run it again, at most three times. If it
   says another run reviewed the pull request, go back to step 1 once. Report any
   other error.
5. After a successful post, settle this thread with `t3_thread_organize`.

Post only through that script. Never push, approve, merge, or edit the vault.
End with the review link and the number of open findings, or the error.
