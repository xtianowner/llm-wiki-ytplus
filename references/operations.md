# Operations: ingest, query, lint

The three operations are Karpathy's; additions are marked **(ytplus)**.

## Page anatomy

```markdown
---
title: hk01                 # display name, any language
type: entity                # entity | concept | comparison | query | source
subtype: vps                # entities in a declared category only
created: 2026-11-30
updated: 2026-11-30
tags: []                    # from SCHEMA's tag table
aliases: []                 # optional alternate names / nicknames / homophones for search & dedupe
trust: curated              # optional: owner | curated | external (outside unverified claims)
based_on: []                # optional source page stems this derived page depends on (`pin` stamps hashes)
<template fields>           # flat key: value / key: [a, b]
contested: true             # knowledge pages with an open dispute only
---
# Title

<body sections>

## Related
- [[other-page]]
```

- File name = unique name across the whole wiki; links are `[[file-name]]`.
- **No change log on the page (0.1.13).** A page says what is true now. When a value changes, the
  old value and the source go in the commit message (`renew_at 2026-03-14 → 2027-03-14, user in
  chat`) and one `log.md` line. Old values on a page are read in every session that opens it and
  pull the agent toward what is no longer true; `git log -p <page>` shows the full history when you
  need it. Sources stay in the frontmatter `sources:` and in the text where a claim needs one.
- `index.md`: one line per page, `- [[name]] — one short sentence` (about 20 words / 20 汉字),
  under the section whose heading carries `<!-- section: entities/<folder> -->` (or `entities`,
  `concepts`, …). Do not repeat what the page's fields already say (status, owner, empty
  placeholders); keep safety notes such as "ask first". A few volatile
  values (next hearing, renewal date, status) may ride along for scanning, as the gist allows —
  but the page is the source: change both in the same edit, and confirm from the page before
  telling the user a value they will act on.
- **Size limits follow published practice and count lines, not bytes**: a section past 50 entries
  and an index past 200 entries get split (Hermes `llm-wiki`); `SCHEMA.md` and pages stay under
  200 lines (Anthropic keeps always-loaded instruction files under ~200 lines). Do not split early:
  one index read is cheaper than two.
- **Splitting the index.** When a limit is passed, `check` names the largest sections.
  `wiki-tool.py index split <section>` moves that section's lines into `<section>/_index.md` and
  leaves one pointer line; `new` then registers pages there. Querying becomes: root index → the one
  section index you need → the page. Split the fastest-growing sections first (source notes from
  daily recordings, a big record category). A section index past 200 entries: split the category
  into subfolders and look things up with `search`.
  `index merge <section>` undoes a split.
- **Tags** (Hermes `llm-wiki` practice): a page's `tags` come only from the tag table in
  `SCHEMA.md` (heading marked `<!-- tag-taxonomy -->`, one line per tag with its purpose). Need a
  new one → add it to the table first, then use it, and mention it in your reply. Tags mark themes
  that cut across categories (`proxy` on a VPS, an account and a knowledge page); never repeat the
  category the folder already gives (`vps`, `project`). Folders say what a page is, tags what it is
  about, links which page it relates to. Renaming or merging a tag used on 10+ pages: ask first.
- `log.md`: append only, `## [YYYY-MM-DD] action | title` + one or two lines; actions are
  `ingest`, `create`, `update`, `query`, `lint`, `review`, `archive`, in English whatever the wiki's
  language, so `grep` finds them. One entry per change: `new` writes a `create` entry, titled with
  `--log "<what, from where>"`; do not add another for the same change. Read it with
  `grep "^## \[" log.md | tail`, never whole.

## Ingest

1. Put the original into `raw/` (never modify it). Images and files that came with it go to
   `raw/assets/` and the text points at them by path (a chat line says `[image: raw/assets/…]`, not
   just "[image]") — an original with its pictures missing is not complete. Read the text first,
   then look at images separately when they matter. Large media the wiki only points to (hours of
   audio, video) may live in a repository of their own; the summary page names where.
2. Discuss the key points with the user — one at a time or batched, as SCHEMA "Import mode" says.
   Batch and scheduled runs may skip the discussion.
3. Search `index.md` and the wiki for pages that already cover what the source mentions.
4. Write one summary page in `sources/`; update every affected entity and knowledge page
   (one source often touches 10–15 pages); new pages link to at least two existing ones.
5. Update `index.md`; log `## [date] ingest | <source title>` listing the files touched.
6. Tell the user what changed and where (see "Reporting").

**Conversation is a source too (ytplus).** "hk01 is renewed until March" → change the field;
the commit message and one log line say `renew_at old → new, user in chat`. No summary page.

## Updating what is already there (ytplus)

- **Entity fields: one fact, one place, replace.** The fact lives only on its own page; other
  pages link to it. Summary pages (a project record, an overview) hold one-line conclusions and
  links; dates, prices, to-do lists and other volatile values live on exactly one page. A changed value replaces the old one; the old value survives in git
  (commit message + one log line), not on the page.
- **Knowledge pages hold the current conclusion.** For new material decide which case it is:
  - *supplement* — merge into the text, no old version kept;
  - *supersede* — a newer source clearly replaces the claim: rewrite to the new conclusion; the
    old claim stays in git (commit message names the source). Newer means said or changed later (the
    source's own time, in SCHEMA `timezone`), not filed later: yesterday evening's chat beats a
    recording of yesterday afternoon filed this morning;
  - *dispute* — two credible sources disagree and you cannot decide: this is the contradiction the
    gist says to flag. Keep both on one line, each with its source, set `contested: true`, ask the
    user (and put it wherever the user looks for open questions). Once decided, delete the losing
    claim; git keeps it.
- Details stay in `sources/` and `raw/`; knowledge pages link there. History lives in git, not on
  the page. Split pages over the line limit and keep an entry on the original.
- **Retiring something:** mark it retired, then search the whole wiki for its name, IP, number,
  domain and fix every mention. No leftover sentences about what was removed.

## Query

1. Read `index.md` to find the pages; if it does not show them, `wiki-tool.py search`
   with two or more wordings (§ Search). Field values come from the pages themselves.
2. Originals stay out of the way. The wiki sits between you and `raw/`: answer from the pages. Go
   to `raw/` only for exact words or a detail a page left out, and then open just the file the
   page's `raw:` line or citation names and read the part you need (search it for the name, read
   those lines) — never load a transcript or a chat export whole, and never grep all of `raw/` into
   your context; `search --raw` returns a few lines. If the pages do not cover it, say so and offer to ingest the original properly.
3. Read the relevant pages; answer with the pages you used: "per [[hk01]] and [[jp02]] …". The
   form can be prose, a table, a chart, slides — whatever fits.
4. **File the answer back when it took real work** — the gist: "a comparison you asked for, an
   analysis, a connection you discovered — these are valuable and shouldn't disappear into chat
   history." Test: you read three or more pages, compared or judged, or the question will likely
   come again. Then merge it into the page on that topic if there is one (knowledge is kept by
   topic), else write a page in `comparisons/` (a comparison) or `queries/` (question + answer +
   the pages it is based on), link it from those pages, and end your reply with one line saying
   where. A plain lookup ("what is hk01's IP") is not filed. What the user tells you in the same
   conversation is a source (ingest), not a query; a conclusion you reached together and the user
   agreed with is a query result.
5. Log one line (`query | <question> → <page>`). If a page existed that your search did not find,
   also log `lint | missed: <what>`; `check` counts these.

## Search (when the index is not enough)

The gist: the index works "at moderate scale (~100 sources, ~hundreds of pages)"; past that, add
search, and "a naive search script" will do. That script is here:

```bash
wiki-tool.py search "what the user said" "words the page would use"   # pages, best first
wiki-tool.py search --raw "exact words" "a name"                      # the originals in raw/
```

- **Give several wordings in one call**: the user's words and the words the wiki itself uses (names,
  products, the plain term). It matches words, not meaning: "which model hears how someone feels" finds
  little, "recording tone Gemini" finds the page. Read the page before answering; an excerpt is not a fact.
- Pages first. `--raw` when the pages do not have it or the exact words matter: it returns the line, so
  read around that line, not the file. Tell the user when an answer comes from an original only.
- Pages are indexed afresh on every call, so nothing is out of date. The originals have a cache in
  `~/.llm-wiki-ytplus/search/`, updated on each search and safe to delete. It holds words from private
  originals, like the wiki itself: never copy it anywhere else.
- Python's standard library only. Chinese, Japanese and Korean are matched by pairs of characters.

A page existed and two or three wordings did not find it → log `lint | missed: <the question> → <page>`.
Those lines are the evidence for going further: a few in a month mean word matching has reached its
limit. Then consider semantic (vector) search beside this one, for example qmd
(<https://github.com/tobi/qmd>), measured against `search` on real questions the user asked. Number of
pages alone is no reason.
Tools that only show the wiki to a person (Obsidian graph view, Dataview tables, Marp slides) do not
help the agent find pages; `check` already reports orphans and missing links.

**The wiki is the current state.** Use what you read without asking the user to re-confirm it;
the update rules exist to keep that true. It holds current values only: for "which IP did this use
last week?" look at the page's history (`git log -p -- <page>`) or the user's backups, and never
present a current value as a past one.

## When your own work changes reality

Deploying, migrating, renewing, retiring — if a task you carried out changed something the wiki
records, update the record in the same task and remove claims it superseded. Do not leave it for
"later".

## Lint

When the user asks, or on a schedule. Log `## [date] lint | N issues`.

- Mechanical: `wiki-tool.py check` — leaks, broken links, index gaps, required fields, entry
  index and SCHEMA size, category count, tags outside the tag table or repeating a category, duplicate entity names or colliding `aliases` (`[dedupe]`), `trust: external` placed on settled `entities/` or `concepts/` pages without `contested: true` (`[trust]`), derived pages whose `based_on` source page changed (`[stale]`, refreshed via `wiki-tool.py pin`), stale `@verified` dates, overdue `contested`, orphans, long pages,
  the pointer read twice or past its budget in a tool's always-loaded files, the pointer plus start pages past
  `start_max_chars` (with the longest items named), answers not filed
  back for 30 days, when the index alone is no longer enough, and a weekday that does not match its date ('12-11 周四').
- Start pages: `wiki-tool.py pending` takes every item there (table row or list item; each clause and
  each part of an enumeration searched on its own) and lists the lines elsewhere that may already settle
  it, dated from git; `NEWER` marks lines written after the item, `WAITS` items worded as waiting on the
  user (等…看/定/挑, 待定, 对不上, TBD, pending; `pending_markers` in SCHEMA sets your own) and they come
  first. Wording is not a filter: on a real wiki most stale items said "没谈拢的" or "日期未定". Read the
  evidence: settled → close or rewrite the item; still open → leave it. Before telling the user what is
  still open, run it on the items you are about to list (`--lines 19,22,31`); when the start page is
  updated from new sources or on the weekly lint, run it whole (long: read the WAITS and NEWER first). An item that stays on the start page after
  its decision was filed elsewhere is the stale claim Karpathy's lint looks for: the next session asks
  the user a question already answered.
- Semantic (you): contradictions between pages, claims superseded by newer sources, important
  concepts mentioned without their own page, missing cross-links, gaps a web search could fill;
  suggest new questions and sources.

## Exports: part of the wiki somewhere else

For when part of what the wiki holds is needed where the rest must not go: a work computer, a team.
The wiki stays the one source of truth; the export is generated from it.

- **Mark pages.** `visibility: [NAME]` puts a page in export NAME, and that place may edit it.
  `visibility: [share]` puts it in every export, read-only there (methods, standards, design rules).
  No field: it stays home. Visibility goes by who may read it, not by topic: the user's private view
  of a colleague stays home even when it is about the work.
- **Declare the export in SCHEMA.md**: a heading marked `<!-- export: NAME -->`, and under it one
  "- `term`" line per term that must never leave (other businesses, private people; a term is a regex).
  "- `term` → words" also gives a replacement: read-only pages and the preferences page go out with it
  (attribution kept at home, a neutral word there), and on them an aside in brackets that names a term
  without one is dropped; editable pages go out as they are and must be free of every term.
- **`wiki-tool.py export NAME --to DIR`** writes the marked pages, a preferences page made from
  `agent_preferences_page` (asides in brackets that name a term are dropped; the rules stay), its own
  `SCHEMA.md`, `index.md`, `log.md` and an `inbox.md`. Links to pages that stay home become plain text.
  An editable page goes out byte for byte, so its links to pages that stay home go out as names that
  do not open there, and `import` loses nothing. It writes nothing and lists file:line when a page
  (link names included) names a term or looks like a secret: fix the page in the wiki (rewrite the example in
  general words, or move it to a page that stays home), never by loosening the terms. `check` reports
  the same as `[export]`. In a git clone it commits with a message that does not name the wiki; push it.
- **`wiki-tool.py import NAME --from DIR`** brings back pages edited or added there, leaves a page
  changed on both sides for you to merge, and prints the inbox. File each inbox line into the right
  page (preferences into the preferences page), commit by name, run with `--clear-inbox`, then export again.
  `export` refuses while edits or log entries there are not imported.
- **Unattended sync** (a timer on a machine that holds both clones): pull the export, run
  `import NAME --from DIR --apply`, push the wiki, `export NAME --to DIR`, push the export. `--apply`
  also adds index lines for pages made there, copies the log entries written there into the wiki's
  `log.md` (title prefixed with the export name), copies the inbox lines into one `inbox` log entry
  and empties the inbox, then commits by name. Fold those inbox lines into the right pages later; they
  are in the log, not lost. If `index.md` or `log.md` held someone else's changes it writes but does
  not commit (exit 3). An export with nothing new writes nothing and commits nothing; `log.md` and
  `inbox.md` merge by union, so two pushes that cross keep both sides' lines.
- **Rules the home machine enforces with hooks go too.** A preference kept by an agent hook (a check
  that blocks a reply or a command) is not in the preferences page, and the agents there will not
  know it is missing. Give `export` the folder of those hooks with `--hooks DIR`: `hooks.json` in
  Claude Code's "hooks" format with `$HOOKS` for where they land, and the scripts it runs. A station
  installs them on every start. Corrections an agent tool keeps in its own memory are in the same
  position: fold the ones about this export's work into the wiki before exporting.
- **On the other machine, `scripts/station.py setup --root ~/.NAME.noindex --repo URL --name NAME`**
  keeps everything under one folder: the clone, the agent tools' config and session history
  (`CLAUDE_CONFIG_DIR`, `CODEX_HOME`), shell and REPL history, the tmux setup, its own repository key.
  `bin/sj` (over SSH: `ssh -t host ~/.NAME.noindex/bin/sj`) opens tmux with all of it set. Give the
  repository only that station's access: an HTTPS token limited to that one repository
  (`--token-stdin`) or an SSH key; revoking it on the server cuts the machine off without touching it.
  `station.py uninstall` stops the session, deletes the folder, then searches every file changed since
  setup for the canary written into the agents' instructions and for lines of the export, and lists
  what it found. "clean" is the evidence to report.

## Before and after every write

- **Re-read the page right before editing** — another session or agent may have changed it. After
  the edit, confirm their newer values (versions, dates, hashes) are still there.
- **Close the loop on the start pages.** A decision or a settled fact goes on its topic page; the open
  item it answers on a start page (now.md) is closed or rewritten in the same change. Writing the
  decision in one place and leaving the to-do in the other is how a settled question gets asked again.
- Bump `updated`; new page → index line; log line; `check` passes; commit and push if the wiki is a
  git repo (`wiki-tool.py commit -m "..." <page> index.md log.md`), adding only the files you changed by name, never `git add -A`.

## Reporting

Every reply after a write says where things went, using the user-facing names from the user
guide plus the path:

> Recorded in **Records › VPS › hk01**, field "renew_at": 2026-03-14 → 2027-03-14
> (`entities/vps/hk01.md`)

List every page when several changed.
