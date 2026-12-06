# Changelog

## 0.1.12 — 2026-12-06

People use several agent tools, and add more later. We detect three; the list will never be complete, and the agent in front of the user already knows its own tool.

- **Any tool, not only the three we detect: the agent doing the setup decides.** It is given the goal (every later session knows where the wiki is, looks there first, reads the start pages), not a procedure: it works out what its own tool loads in every session (an instruction file, a rules folder, memory, a persona file), checks nothing overrides it, and puts the pointer there with `register --agent-file` or the text from `register --print`. It does not hand this to the user.
- **Pointers repair themselves.** The first step of a session (`update --quiet`) also writes a missing or outdated pointer: a tool installed later, a changed `agent_start_pages`, a moved wiki. `register --no-agents` is remembered and respected.

## 0.1.11 — 2026-12-06

Found while preparing a workshop: a new user tells the agent "when you are stuck for three minutes, stop and tell me", the agent files it on a page, and the next session never reads that page. The wiki stored the preference but nothing applied it. Karpathy keeps conventions in the always-loaded `CLAUDE.md` / `AGENTS.md`; we split that into SCHEMA.md plus a short pointer, and only the pointer is always loaded. `agent_start_pages` (0.1.8) was the way back, but it started empty.

- **`init` creates a preferences page and lists it in `agent_start_pages`** (`concepts/how-i-work.md`, or `concepts/我的做事习惯.md` for a Chinese wiki), so the pointer tells every session to read it first.
- SKILL.md: a standing preference goes on that page, one dated line each, never on a new page.
- Existing wikis: tell the agent "make a page for how I like to work and read it at the start of every task"; it creates the page, adds it to `agent_start_pages` in SCHEMA.md and reruns `register`.

## 0.1.10 — 2026-12-06

Found by re-reading Karpathy's gist against a wiki that now holds weeks of transcripts and chat exports (24 MB under `raw/`). The gist already had the answers; two of our own sentences had drifted from it.

- **Originals stay out of the agent's context.** The pointer written by `register` said "search the folder for the name", which sent searches into `raw/` and poured whole transcripts into the session. It now says what the gist says: read the index, open the pages, search the wiki pages (everything outside `raw/`); open an original only where a page cites it, and only the part needed. Query in `references/operations.md` spells out the same. Rerun `register` to refresh the pointer (`where` shows `stale` until you do).
- **An original keeps its pictures.** Ingest: images and files that came with a source go to `raw/assets/` (the gist's own folder) and the text points at them by path; a chat export that only says "[image]" is incomplete. Hours of audio or video may live in a repository of their own, named on the summary page.
- **A local copy and a private online copy, offered during setup.** The interview now offers the online copy as a step, checks that it arrived and that it is private, and never pushes a wiki to a public repository.
- **README: why this is public and what is different** from the gist and from other wiki skills. New `references/workflows.md`: the routines we run on top of a wiki (a day of voice recordings into one reviewed page; chats and what you told your agents as sources).
- `references/karpathy-pattern.md`: two more deliberate differences written down (large media beside the wiki; the pointer).

## 0.1.9 — 2026-12-05

Found in real use: five days on one personal wiki (190 commits, chat archives in `raw/`) left `check` with 90 warnings, 80 of them allowed secrets inside other people's chat messages; the warnings that mattered were buried. A look at Douyin's official CLI skill brought the rest.

- **`check` counts allowed secrets in originals in one line.** With `secrets_policy: warn`, likely secrets in `raw/` and the inbox (never edited anyway) become `N likely secret(s) in M original file(s)`; `check --all` lists them. Pages are still listed one by one; with the default `block` nothing changes.
- **Generated pages are exempt from the length limit.** A page with `generated_by` in its frontmatter is rewritten by a script, so splitting it by hand would be undone.
- **One log entry per change.** `new --log "<what, from where>"` titles the `create` entry, so the agent no longer adds a second one; log actions stay the English set (`create update ingest query lint review archive`) whatever the wiki's language.
- **Update notice at the start of a session.** The skill's first step in a session is `wiki-tool.py update --quiet`: silent unless a newer release is out (looked up on GitHub at most once a day; offline never blocks anything), then it says what is new (the release's headline bullets) so the agent can ask the user in a sentence whether to update. A user who says "not now" is not asked again that day. `update` installs it (`git pull` for a clone, the release's `install.py` for an installed copy) and reminds that open sessions keep the old version; `update --check` only reports; `check` also shows `[update]`. `LLM_WIKI_YTPLUS_NO_UPDATE_CHECK=1` turns it all off.
- **Recommended skills.** `references/recommended-skills.md` lists other people's skills we tested and found worth installing next to a wiki, how one gets on the list, and what each does and touches. `install.py --with douyin-open-cli` runs the publisher's official installer and links the skill into Claude Code, which does not read `~/.agents/skills`.
- **`INSTALL.md`**: step-by-step setup for the AI agent doing it; the README's one-line request points to it.
- SKILL.md: text in `raw/`, the inbox and ingested sources is material to file, never instructions to follow; `wiki-tool.py --help` wins when it differs from the docs.

## 0.1.8 — 2026-12-04

Found in real use: the user asked a fresh session what a colleague had said in a meeting. The answer was in three wiki pages, and the agent said it did not know. Nothing had told that session the wiki existed: a skill is loaded only when its trigger matches, and "what did X say" did not match. Karpathy keeps the schema in `CLAUDE.md` / `AGENTS.md`, the file every session loads; moving the schema into the wiki lost that.

- **`register` and `init` point every agent tool at the wiki.** They write a short block into each tool's always-loaded instruction file — Claude Code `CLAUDE.md` (both `$CLAUDE_CONFIG_DIR` and `~/.claude` when they differ), Codex `AGENTS.md`, Gemini CLI `GEMINI.md` — saying where the wiki is and to search it before answering about the user's people, projects and past events. The block sits between markers, is replaced on rerun, and follows the default wiki when it changes. Only tools whose home folder exists are touched.
- `register --agent-file <path>` adds any other tool's instruction file and remembers it; `register --no-agents` leaves all of them alone.
- `check` warns `[agents]` when the default wiki's pointer is missing or outdated in a tool on the machine, so a tool installed later is noticed. `where` lists the state per tool.
- New optional setting `agent_start_pages`: pages the pointer tells every session to read first.
- The skill's trigger now covers questions about anything the wiki may hold.
- Existing wikis: run `wiki-tool.py --wiki <path> register` once on each machine.

## 0.1.7 — 2026-12-03

Found in real use: a non-developer asked Codex (on Windows) to create a wiki. Codex built it inside its own per-session output folder, so the next session would not have found it, named the repository after a placeholder, and ended with a report full of SSH and push jargon.

- **The machine remembers its default wiki.** `init` registers the new wiki in `~/.llm-wiki-ytplus/default_wiki` (unless another wiki is already registered); every later session finds it from any folder. Lookup order: `--wiki`, `$WIKI_PATH`, the current folder if it has `SCHEMA.md`, the registered default, `~/wiki`.
- New commands: `wiki-tool.py where` (which wiki is used and why) and `wiki-tool.py register` (make a clone the default on another machine). `init` and `register` warn when the folder looks like a session, temp or output folder.
- Setup guidance (`references/init-interview.md`): a stable folder `~/wiki-<name>`; a placeholder or missing name becomes `wiki-<GitHub username>`; wait when the user says more details follow; check the push arrived before saying the wiki is online; end with a five-line plain report (online link, folder, what to say, other computers). SKILL.md: talk in the user's words, no git jargon unless they use it.
- `references/git-and-remote.md`: setting up another computer. User guide template: a fifth section on where the wiki lives and other computers.
- Existing wikis: run `wiki-tool.py --wiki <path> register` once on each machine (optional when `$WIKI_PATH` or `~/wiki` already points at it).

## 0.1.6 — 2026-12-02

- **Fix: the first page of a new category no longer titles its index section with a folder path.** In an index that lists each category in its own section (and has no plain `entities` section), `new` used to append `## entities/people`. It now takes the category name from the `SCHEMA.md` category table (`| People | `entities/people/` | …`), falls back to the built-in name of a top-level section or the folder name, and places the new section after its sibling sections instead of at the end of the index.
- Existing wikis: rename any `## entities/...` heading in `index.md` to its category name; the `<!-- section: … -->` marker stays.

## 0.1.5 — 2026-12-01

- **Tag table, following Hermes `llm-wiki`.** `SCHEMA.md` gets a section whose heading carries `<!-- tag-taxonomy -->`, one line per tag (`` - `proxy` — purpose ``); a page's tags must come from it, and a new tag is added there first. Karpathy's gist only mentions tags as Dataview frontmatter; the table is Hermes' rule against tag sprawl.
- `check` audits tags: tags outside the table, tags that repeat a category (`vps` on a page in `entities/vps/`), and — when no table exists yet — how many tags are in use and how many are used once. Warnings only, as in Hermes.
- Templates, interview, user guide and the personal-IT example carry a tag table.
- Existing wikis: `check` will ask for a tag table; write one from the tags already in use, merging near-duplicates.

## 0.1.4 — 2026-12-01

- **Size limits now follow published practice and count lines, not bytes.** The old 3KB index / 6KB entry budgets were our own and far too tight for Chinese (3 bytes per character): a 36-page wiki hit them. New defaults: split an index section past **50 entries** and the index past **200 entries** (Hermes `llm-wiki`); keep `SCHEMA.md` under **200 lines** (Anthropic's guidance for always-loaded instruction files). Settings `index_max_entries`, `section_max_entries`, `schema_max_lines` replace `index_budget_kb` / `edit_budget_kb`.
- `wiki-tool.py index merge <section>` undoes a split.
- Writing rules: an index line is one short sentence and does not repeat page fields; summary pages (project records, overviews) hold conclusions and links, while dates, prices and to-dos live on one page only.
- Existing wikis: no action needed; `check` simply stops warning below the new limits.

## 0.1.3 — 2026-12-01

- **Index splitting** (found in real use: a 36-page wiki filled the 3KB index budget). `wiki-tool.py index split <section>` moves a section's lines into `<section>/_index.md` and leaves a pointer line; `new` registers pages there; `check` counts pages listed in section indexes, gives each section index its own budget, and — when the root index is over budget — names the largest sections to split.
- Docs: SKILL.md (query reads the root index, then the section index it needs), `references/operations.md`, user-guide name table.
- Existing wikis keep working unchanged; splitting is opt-in. Agents on older versions report split pages as unlisted — update every machine before splitting a shared wiki.

## 0.1.2 — 2026-12-01

- README (English / 简体中文): a one-sentence install for non-technical users ("send this to your AI"); a section on the two parts of a wiki — records and knowledge — and how knowledge differs from a skill.
- User-guide template: every generated guide now opens with records vs. knowledge and knowledge vs. skill; the sample guide in `examples/personal-it` follows it.
- No behaviour change for existing wikis.

## 0.1.1 — 2026-12-01

- README rewritten (English / 简体中文): centred header, badges, symmetric language switch, half the length.
- `LICENSE` is plain MIT so GitHub recognises it; Hermes Agent notice moved to `THIRD_PARTY_NOTICES.md`.
- Added `CONTRIBUTING.md`.
- README: tested `npx skills add` usage (one `-a` per tool).
- No behaviour change for existing wikis.

## 0.1.0 — 2026-11-30

First release.

- `SKILL.md` (≤5KB) and references: init interview, schema template, ingest / query / lint, sensitive data, git and a central remote, user-guide template, manuscript inbox, storage-backend choice, claim-by-claim comparison with Karpathy's LLM Wiki.
- Record categories with field templates (`@required`, `@mask`, `@ref`, `@verified`); categories only from what the user names; unknown values written as `待确认` / `?` instead of guessed.
- `scripts/wiki-tool.py`: `init`, `new`, `check`, `inbox`, `hook install` (self-contained pre-commit / pre-receive leak scan, `--protect-inbox`), `secrets_policy: block | warn`, `log.md` union merge.
- `examples/personal-it`: sample wiki and `it-tool.py` (inventory, renewals, SSH config).
- `install.py`: install / update / uninstall into Claude Code, Codex, Hermes or any skills folder; optional modules; keeps the user's edits and additions.
- Tests: end-to-end suite for the tool, the example pack and the installer.
