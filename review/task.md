Review pull request {{body.pull_request.number}} in {{body.repository.full_name}}.

Both values come from a webhook: if they aren't a whole number and an
`owner/name`, stop.

1. In this checkout, run `python3 review/review.py fetch <owner/name> <number>`.
   If it refuses the pull request, report its message and stop.
2. Follow `review/rules.md` for the packet it printed. Do the review yourself,
   without subagents.
3. Run `python3 review/review.py post <packet>`. If it rejects
   one of your files, correct what the message names and run it again, at most
   three times. Report any other error.

Post only through that script. Never push, approve, merge, or edit the vault.
End with the review link, or the reason there is none.
