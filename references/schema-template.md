# SCHEMA.md template

`SCHEMA.md` holds **this wiki's own conventions** — what it records and how. It never repeats the
skill's general procedures (those live in the skill, so upgrading the skill never overwrites the
user's conventions). Target size: well under 200 lines (Anthropic's guidance for files an agent
loads every time); most wikis need 40–80.

`wiki-tool.py init` writes the settings frontmatter and copies the block between the markers
below. Fill every `<…>` from the init interview, in the user's language. Delete sections that do
not apply rather than leaving them empty.

## Settings (frontmatter)

| key | default | meaning |
|---|---|---|
| `managed_by` | `llm-wiki-ytplus` | which skill may write this wiki; other wiki skills treat it as read-only |
| `requires_skill` | tool version at init | an agent with an older skill reads but does not write |
| `language` | `en` | language for headings, the user guide and replies |
| `agent_preferences_page` | the page `init` made | its whole text is copied into every tool's always-loaded instruction file (`register`) |
| `agent_start_pages` | — | further pages the pointer tells every session to open first |
| `preferences_max_lines` / `pointer_max_lines` / `loaded_max_lines` | 80 / 100 / 200 | context budgets `check` enforces: the preferences page, the whole pointer, everything one tool loads by itself |
| `preferences_max_chars` | 7000 | characters on the preferences page; lines alone miss rules that grow stories |
| `uncommitted_hours` | 24 | a page written longer ago than this and in no commit is listed by `check` |
| `start_max_chars` | 40000 | characters every session reads before work: the pointer plus `agent_start_pages` (Claude Code warns past 40,000 in one instruction file); lines alone miss one item of thousands of characters |
| `search_hint_pages` | 500 | past this many pages `check` says to look things up with `search` instead of the index (Karpathy: the index works to ~hundreds of pages) |
| `index_max_entries` / `section_max_entries` | 200 / 50 | index limits checked by `check` (Hermes `llm-wiki` practice) |
| `schema_max_lines` | 200 | SCHEMA.md limit (Anthropic: always-loaded files under ~200 lines) |
| `max_subtypes` | 8 | entity categories above this trigger a warning |
| `contested_days` | 30 | contested knowledge pages older than this are listed |
| `verified_stale_days` | 90 | `@verified` dates older than this are listed |
| `page_max_lines` | 200 | split pages longer than this |
| `required` | title, type, created, updated | frontmatter keys every page needs |
| `timezone` | machine's local date | the user's IANA time zone (`Asia/Shanghai`): every date the tool writes and every day count uses it, so machines in different zones date an edit alike and "which record is newer" stays decidable |
| `secrets_policy` | `block` | `warn` = the user explicitly allows secrets in this (private) wiki: `check` lists them, hooks let them through |
| `sync_mode` | `undecided` during setup | `auto` = the agent commits and synchronizes after writes; `manual` = the agent commits locally and asks before pushing |
| `sync_remote` / `sync_branch` | — | the approved private remote and branch for `auto` mode |
| `sync_authorization` | `not_granted` | `explicit` only after the user chooses automatic synchronization during setup |
| `plain_fields` | — | fields the user explicitly allowed in plaintext (exempt from `@mask`/`@ref`) |
| `leak_patterns` | — | extra regexes to treat as leaks (e.g. national ID, local phone format) |
| `leak_exempt_paths` | — | paths the user explicitly allowed to hold plaintext |

Lists use the indented form:

```yaml
leak_patterns:
  - (?<!\d)1[3-9]\d{9}(?!\d)
  - (?<![\dXx])\d{17}[\dXx](?![\dXx])
```

Every relaxation (`plain_fields`, `leak_exempt_paths`, raised limits) must come from something the
user said; note when and why in the Local notes section.

<!-- BEGIN SCHEMA -->
# Wiki rules

## Purpose

<one sentence: who uses this wiki and for what>

## Entity categories

Declared by the user only. Adding, renaming or merging a category is a structure change: ask first.

| Category | Folder | One page is | Unique name | Template |
|---|---|---|---|---|
| <name> | `entities/<folder>/` | <one thing> | <rule, e.g. ssh alias> | `entities/<folder>/_template.md` |

## Field conventions

- Field flags in templates: `@required`, `@mask` (write a masked value), `@ref` (write a pointer),
  `@verified` (only a date of real verification), `@plain` (documentation only).
- <local conventions, e.g. "owner: personal | company">

## Sensitive data

- Masked: <fields>
- Pointer only: <fields>; values live in <where>
- Plaintext explicitly allowed by the user: <none, or fields/paths + date the user said so>

## Ask first

Default: changes that move or rename what the user already knows — new/renamed/merged categories,
folders, page moves or renames, naming rules, more than 10 pages at once.
<local additions or relaxations>

## Import mode

<one source at a time with discussion | batch with a summary at the end>

## Tags <!-- tag-taxonomy -->

Tags mark themes that cut across categories; never repeat a category name. Every tag on a page
must be listed here; add a tag here before using it. 10–20 is plenty.

- `<tag>` — <what it marks>

## Local notes

<anything else specific to this wiki; dated>
<!-- END SCHEMA -->
