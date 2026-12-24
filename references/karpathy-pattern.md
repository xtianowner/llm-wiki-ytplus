# Karpathy's LLM Wiki, and what this skill adds

Source: Andrej Karpathy, "LLM Wiki" idea file —
https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f (a copy is in this folder:
`karpathy-llm-wiki.md`, Chinese translation `karpathy-llm-wiki.zh.md`)
Built on the Hermes Agent `llm-wiki` skill (MIT). Read the gist itself when in doubt; this page is
a checklist, not a replacement.

## The pattern, claim by claim

| # | The gist says | This skill | |
|---|---|---|---|
| 1 | Not RAG: the LLM **compiles knowledge once and keeps it current**; the wiki is a persistent, compounding artifact | same | kept |
| 2 | You never (or rarely) write the wiki; you curate sources, explore, ask. The LLM summarizes, cross-references, files, keeps the books | same; a sentence the user says in chat counts as a source | kept |
| 3 | Three layers: raw sources (immutable, **the source of truth**), the wiki (LLM-owned: "you read it; the LLM writes it"), the schema (CLAUDE.md / AGENTS.md: structure, conventions, workflows, **co-evolved** with the user) | same, with two deliberate differences below | kept + differs |
| 4 | Pages: summaries, entity pages, concept pages, comparisons, an overview, a synthesis | `sources/` (summaries), `entities/`, `concepts/`, `comparisons/`, `queries/`; optional `overview.md` (can hold the evolving synthesis) | kept |
| 5 | Ingest: discuss takeaways, write a summary page, update index and every relevant page (10–15 per source), log it; one at a time or batched — **your choice, written into the schema** | same; the choice is asked in the interview and stored in SCHEMA | kept |
| 6 | Query: read the index, then pages; answer with citations, in any form; **file good answers back** so exploration compounds. The wiki "sits between you and the raw sources" | same; the pointer in each agent's instruction file says it in three lines, and originals are opened only where a page cites them | kept |
| 7 | Lint, periodically: contradictions, superseded claims, orphans, missing pages, missing cross-references, gaps a web search could fill; suggest questions and sources | mechanical half in `wiki-tool.py check`, semantic half by the agent; plus stale `@verified` dates | kept + extends |
| 8 | `index.md`: content catalog by category, one line + summary per page; read first | same; sizes follow Hermes `llm-wiki` (split a section past 50 entries, the index past 200) | kept + extends |
| 9 | `log.md`: chronological, append-only, ingests / queries / lint passes, prefix `## [date] action \| title` for grep | same | kept |
| 10 | Grow into a search tool (qmd, or a small script) when the index is no longer enough | the small script is included: `wiki-tool.py search`, keywords only; qmd or another vector search when `missed` lines show words are not enough | kept |
| 11 | Tips: Obsidian, Web Clipper, images in `raw/assets/`, graph view, Marp, **Dataview over frontmatter**, the wiki is a git repo | same; record fields are exactly the frontmatter Dataview queries | kept |
| 12 | Why it works: the tedious part is bookkeeping, and LLMs make its cost near zero | same | kept |
| 13 | The gist is intentionally abstract: structure, formats, tooling depend on your domain; everything is optional | this is one concrete instantiation; every number and default can be overridden in SCHEMA | kept |
| 14 | New data that contradicts old claims gets noted; the synthesis is strengthened or challenged | knowledge pages: supplement / supersede / dispute (only disputes keep both claims, until the user decides); entity fields: replace | kept + extends |

## What this skill adds

1. **Record categories with field templates.** Entities can be grouped into categories the user
   names; each category has a template of fields. Grouping alone would be tags — the fields are
   what allow replace-in-place, masking checks and Dataview tables.
2. **Sensitive data in three tiers**: plain, masked, pointer.
3. **Several agents, one wiki**: re-read before editing, verify after.
4. **Structure changes need a yes**: the concrete form of "co-evolve the schema with the user".
6. **A tag table, taken from Hermes `llm-wiki`.** The gist only mentions tags in passing (Dataview
   over frontmatter). Hermes lists 10–20 tags in the schema and lints for tags outside it; this
   skill does the same and also flags tags that repeat a category.
7. **A user guide** in every wiki, and replies that always say where things were recorded.

## Deliberate differences

- **Facts told in chat have no original.** The gist makes raw sources the source of truth; "hk01 is
  renewed" never becomes a file, so the record page holds the current value. The old value and the
  source go in the commit message and one log line, as the gist's "version history for free" (git)
  and log. Until 0.1.12 they also went on the page; that made every session that opened the page
  read values that were no longer true, so 0.1.13 keeps pages to the current value only.
- **The schema is split in two.** Procedures shared by every wiki live in the skill; this wiki's own
  conventions live in `SCHEMA.md`, so upgrading the skill never overwrites them.
- **Large media may live beside the wiki.** The gist keeps images in `raw/assets/` and so does this
  skill. Hours of audio or video are too heavy for a repository every machine clones, so they may
  sit in a repository of their own; the transcript is the original in `raw/`, and the summary page
  says where the audio is.
- **A pointer in every agent's instruction file.** The gist's schema *is* CLAUDE.md / AGENTS.md, so
  every session reads it. That works because his agent is opened in the wiki to work on the wiki.
  People who use their agent everywhere would pay for the whole schema in every unrelated session,
  so here the procedures live in a skill (loaded when the work is on the wiki) and `register` writes
  into those files only what every session needs: where the wiki is, look there first, file good
  answers back, originals only on demand, and the whole preferences page. One copy per tool, and
  `check` measures what each tool loads (a pointer read twice, the same paragraph from two files,
  more than ~200 lines).
- **Read by task, not everything at start.** Query reads the index only; edits add SCHEMA; the log
  is grepped. Long-lived wikis pay this cost on every new task.
