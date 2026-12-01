# Manuscript inbox (optional)

Only when SCHEMA sets `inbox_dir`. The inbox is where the human writes freely — half-formed notes,
reminders, things to sort later. It is a kind of raw source: **you read it, you never edit it.**
Its files need no frontmatter and are not listed in the index.

## When

- At the start of a session if `wiki-tool.py inbox` prints anything.
- On a schedule: `wiki-tool.py inbox --notify` prints a task message only when there are unreviewed
  changes, and nothing otherwise — suitable for cron jobs that wake the agent.

## How

1. `wiki-tool.py inbox` shows what changed since the last review (based on committed git content).
2. File facts that fit existing structure into their pages (structure changes: ask first).
3. Domain knowledge → a knowledge page; "how to do X" → suggest improving the skill.
4. Reply in four parts, omitting empty ones:
   1. **Filed**: which part → which page
   2. **Suggest filing**: which part, where, waiting for a yes
   3. **Can be deleted from the inbox**: parts now fully in the wiki (the human deletes, you do not)
   4. **Questions**: what you could not understand or need decided
5. Append to `log.md`: `## [YYYY-MM-DD] review | <inbox_dir> @<HEAD short hash>` — the next run
   starts from this commit. Use the HEAD you actually reviewed in this run, not a hash quoted in a
   scheduled notification (it may be older). Re-run `inbox` afterwards to make sure nothing new
   arrived meanwhile.
6. If the wiki has a central remote, pull before step 1 — the human may have written from another
   machine.

If the wiki has a server-side hook, it can also reject agent pushes that touch the inbox folder.
