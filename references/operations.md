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
<template fields>           # flat key: value / key: [a, b]
contested: true             # knowledge pages with an open dispute only
---
# Title

<body sections>

## Change log
- 2026-11-30 renew_at 2026-03-14 → 2027-03-14 (source: user, in chat)

## Related
- [[other-page]]
```

- File name = unique name across the whole wiki; links are `[[file-name]]`.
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
  into subfolders or add a search tool (qmd, a small script) as the gist suggests.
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

**Conversation is a source too (ytplus).** "hk01 is renewed until March" → change the field,
add a Change log line (date, old → new, `source: user, in chat`), log one line. No summary page.

## Updating what is already there (ytplus)

- **Entity fields: one fact, one place, replace.** The fact lives only on its own page; other
  pages link to it. Summary pages (a project record, an overview) hold one-line conclusions and
  links; dates, prices, to-do lists and other volatile values live on exactly one page. A changed value replaces the old one; the old value survives as one Change log
  line.
- **Knowledge pages hold the current conclusion.** For new material decide which case it is:
  - *supplement* — merge into the text, no old version kept;
  - *supersede* — a newer source clearly replaces the claim: rewrite to the new conclusion, one
    Change log line with the source link;
  - *dispute* — two credible sources disagree and you cannot decide: keep both, one line each with
    its source, set `contested: true`, ask the user. Once decided, collapse to one conclusion and
    keep the losing claim as one Change log line.
- Details stay in `sources/` and `raw/`; knowledge pages link there. History lives in git, not on
  the page. Split pages over the line limit and keep an entry on the original.
- **Retiring something:** mark it retired, then search the whole wiki for its name, IP, number,
  domain and fix every mention. No leftover sentences about what was removed.

## Query

1. Read `index.md` to find the pages; for large wikis also search the files (or a search tool such
   as qmd once the index passes a few hundred entries). Field values come from the pages themselves.
2. Originals stay out of the way. The wiki sits between you and `raw/`: answer from the pages. Go
   to `raw/` only for exact words or a detail a page left out, and then open just the file the
   page's `raw:` line or citation names and read the part you need (search it for the name, read
   those lines) — never load a transcript or a chat export whole, and never grep all of `raw/` into
   your context. If the pages do not cover it, say so and offer to ingest the original properly.
3. Read the relevant pages; answer with the pages you used: "per [[hk01]] and [[jp02]] …". The
   form can be prose, a table, a chart, slides — whatever fits.
4. File answers worth keeping (a comparison, an analysis, a connection) into `comparisons/` or
   `queries/`; do not file simple lookups.
5. Log one line.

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
  index and SCHEMA size, category count, tags outside the tag table or repeating a category, stale `@verified` dates, overdue `contested`, orphans, long pages.
- Semantic (you): contradictions between pages, claims superseded by newer sources, important
  concepts mentioned without their own page, missing cross-links, gaps a web search could fill;
  suggest new questions and sources.

## Before and after every write

- **Re-read the page right before editing** — another session or agent may have changed it. After
  the edit, confirm their newer values (versions, dates, hashes) are still there.
- Bump `updated`; new page → index line; log line; `check` passes; commit and push if the wiki is a
  git repo.

## Reporting

Every reply after a write says where things went, using the user-facing names from the user
guide plus the path:

> Recorded in **Records › VPS › hk01**, field "renew_at": 2026-03-14 → 2027-03-14
> (`entities/vps/hk01.md`)

List every page when several changed.
