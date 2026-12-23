Check test coverage of commit {{body.check_run.head_sha}} in {{body.repository.full_name}}.

These values come from a webhook: if they aren't 40 hexadecimal digits and an
`owner/name`, stop.

1. In this checkout, run `python3 review/review.py coverage <owner/name> <sha>`. If
   it prints `skip:`, settle this thread with `t3_thread_organize` and end your turn
   without a reply. If it fails, report the message and stop.
2. Rename this thread to the printed `thread_title` with `t3_thread_update`, and
   link the printed `url` with `link_pull_request`.
3. Follow the Coverage section of `review/rules.md` for the printed `packet`. Do it
   yourself, without subagents.
4. Run `python3 review/review.py post <packet>`. If it rejects `findings.json`,
   correct what the message names and run it again, at most three times. If it says
   another run reviewed the pull request, go back to step 1 once. Report any other
   error.
5. After a successful post, settle this thread with `t3_thread_organize`.

Post only through that script. Never push, approve, merge, or edit the vault.
End with the review link and the number of new findings, or the error.
