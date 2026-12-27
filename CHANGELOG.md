# Changelog

## 0.1.27 — 2026-12-27

Four lightweight mechanisms adapted from large-scale multi-agent knowledge bases, kept in pure files and
Python's standard library without adding a daemon or database.

- **`wiki-tool.py commit -m "<msg>" [--push|--no-push] <path>...`** commits only the named paths through
  an isolated temporary Git index under a local lock, strips another concurrent session's uncommitted
  `index.md` lines without touching its working files, runs the pre-commit leak and link check before
  moving `HEAD`, and merges concurrent remote commits in memory (`git merge-tree --write-tree`, with a
  3-way index fallback on older Git) instead of running `git pull --rebase` over a dirty working tree.
- **`aliases: [...]` and zero-model duplicate checks (`[dedupe]`).** Alternate names, nicknames and
  transcription homophones on a page (`new --alias`) are indexed in `search` with direct-match ranking
  (punctuation names like `C++` included), and `check` flags two cards claiming the same name or alias.
- **Source trust labels (`trust: owner | curated | external`).** `search` tags `[trust: external]` hits
  inline so outside claims are not mistaken for settled user decisions, and `check` warns (`[trust]`)
  when an unverified external page sits in `entities/` or `concepts/` without `contested: true` or when
  a `trust: owner` page rests on an external source.
- **Evidence watermarks (`based_on` / `based_on_sha` and `wiki-tool.py pin`).** Derived pages (`queries/`,
  `comparisons/`, Q&A sheets) can pin the pages they draw on (`new --based-on <page>` or
  `wiki-tool.py pin <page>`). When a cited page's body changes—even on the same day—`check` flags
  `[stale]` at zero model cost until re-verified and re-pinned.

## 0.1.26 — 2026-12-25

The gist says a wiki that outgrows its index wants "a naive search script". Until now the skill only
pointed at one; at 405 pages, 204 index lines and 34 million characters of originals it is included.

- **`wiki-tool.py search "wording" "other wording"`** ranks pages by keyword (BM25), names the line and
  shows an excerpt. Several wordings in one call are ranked together, because it matches words, not
  meaning: of 8 questions asked without the page's own words, 3 found the page in the first five with
  the question alone, all 8 in the first three with a second wording. 0.4 s; pages are indexed on every
  call, so nothing goes stale.
- `--raw` searches the originals. Their cache lives in `~/.llm-wiki-ytplus/search/`, outside the wiki,
  readable by the user only, and follows changed files by itself (10,000 files: 9 s once, then 0.3 s).
- Standard library only (SQLite). Chinese, Japanese and Korean are matched by pairs of characters.
- The pointer every session reads now names the command and asks for two wordings before "not there":
  **run `wiki-tool.py register` once on every machine after updating.**
- `check` past 500 pages says to use `search`; `missed` lines in `log.md` are the evidence for adding
  vector search later, not the number of pages.

## 0.1.25 — 2026-12-25

What a check can catch no longer depends on a rule being remembered. In a wiki several sessions write
to, 14 links pointed at pages that existed only on one machine: `check` passed there, because it reads
the folder, and every other clone had them broken. Run over the last 649 commits of that wiki, the new
check refuses 24, each one a real broken link or unlisted page.

- **A commit that would break the wiki for others is refused.** The pre-commit hook now looks at what is
  being committed, not at the folder: a link to a page that is not in the commit, a page no index lists,
  a missing required key. It says what to `git add` or fix. Problems that were there before the commit
  are only counted, so nobody is held up by somebody else's. A commit takes about 0.2 s on 400 pages.
- **`check` lists pages written over a day ago and never committed** (`uncommitted_hours`, 24), and
  `where` counts pages in no commit.
- **The preferences page has a limit in characters** (`preferences_max_chars`, 7,000). It stayed near its
  80 lines while it grew from 1,821 to 8,951 characters, because every rule carried its own story.
- **A correction is recorded at once and becomes a rule the second time**, as a check before a skill, and a
  skill before the page every session loads. In the Harness² paper (arXiv 2610.14224) edits to an agent's
  setup made without trying them lowered scores (73.4 to 63.2 on code), and removing on-demand skills cost
  more than removing the always-loaded text (5.3 against 1.5 points).
- `check` says when a clone has no pre-commit hook or one from an older version. `hook install` replaces
  a hook this tool wrote without `--force`; somebody else's hook is still left alone. **Run
  `wiki-tool.py hook install` once in every clone after updating.**
- `import --apply` returns 3 when its commit is refused; it used to return 0.

## 0.1.24 — 2026-12-21

- `where` now reports whether the wiki is readable, whether a branch has an upstream, whether local
  commits are backed up, and whether the working tree is dirty. It stays offline by default. Add
  `--check-remote` for an explicit read-only `git ls-remote` check.
- Initialization records a synchronization choice in `SCHEMA.md`. Automatic synchronization is the
  recommended full-agent mode. Manual synchronization keeps local commits but asks before pushing.
  The approved private remote and branch are recorded with the authorization choice.
- Added tests for an unconfigured wiki, local commits not backed up, and explicit remote diagnostics.

## 0.1.23 — 2026-12-16

Found on a station in use: its agents had the preferences page but kept breaking two rules that the
home machine enforces with hooks, not with words (a form of address, and telling the time in the
wiki's zone). Hooks stayed on the home machine, so moving the preferences moved only half of them.

- `wiki-tool.py export NAME --to DIR --hooks DIR` carries a folder of agent hooks (`hooks.json` in
  Claude Code's "hooks" format, `$HOOKS` for the folder they land in, plus the scripts it runs) to
  `hooks/` in the export, read-only there and through the same term and secret checks as a page.
  Without `--hooks` the hooks already in the export stay.
- `station.py setup` and `refresh` (run by `bin/sj` on every start) copy them to
  `ROOT/claude/hooks/export` and enter them in `ROOT/claude/settings.json`, replacing what an earlier
  refresh entered; hooks added there by hand stay, and an export without hooks takes them out. They
  live under the root, so `uninstall` removes them with it.

## 0.1.22 — 2026-12-15

- station: the agents' instructions were written once at setup, so a later change to the preferences page never reached the station. `station.py refresh` rebuilds them from the export, and `bin/sj` runs it after pulling; notes for that machine alone go in `ROOT/local.md` and are appended.
- station: `ROOT/bin` comes first on PATH, for wrappers of your own; on macOS over SSH, `bin/sj` asks once to unlock the login keychain, where agent tools keep their logins.
- station: `status` and `setup` name the machine's own `~/.claude/CLAUDE.md` when it is not empty: Claude Code reads it in station sessions under home too.

## 0.1.21 — 2026-12-15

- An unattended export with nothing new no longer commits a fresh `.export.json` every run (the list of carried log entries was written in two different orders), and `import --apply` leaves `.export.json` alone when it carried no log entry.

## 0.1.20 — 2026-12-15

- `import --apply` for unattended sync: index lines for new pages, log entries and inbox lines written there go into the wiki's `log.md`, one commit by name (exit 3, nothing committed, when `index.md` or `log.md` hold someone else's changes). `export` refuses while log entries there are not imported.
- `export` with nothing new writes and commits nothing (no log line, no state rewrite); the export carries a `.gitattributes` with `merge=union` for `log.md` and `inbox.md`.

## 0.1.19 — 2026-12-15

A user wanted to work on a company computer with what the wiki knows about that company and their
own working preferences, without the rest of the wiki going there, and with nothing left behind
when they leave.

- **`visibility` on a page** (`[NAME]` editable in export NAME, `[share]` read-only in every export;
  none: stays home) and **an export declared in SCHEMA.md** (heading marked `<!-- export: NAME -->`,
  one "- `term`" per term that must never leave; "- `term` → words" replaces it on read-only pages).
- **`wiki-tool.py export NAME --to DIR`** writes the marked pages plus a preferences page, an index,
  rules and an inbox; refuses with file:line when a term or a secret would go out. Editable pages go
  out byte for byte (links home stay as names), read-only ones lose links home. **`wiki-tool.py import NAME --from DIR`** brings edits back, leaves two-sided changes
  to merge by hand, prints the inbox. `check` reports `[export]` problems.
- **`scripts/station.py`**: setup keeps the clone, agent config and history, shell history, tmux and
  a repository key under one folder, opened with `bin/sj`; uninstall removes it and searches every
  file changed since setup for a canary and lines of the export.
- `$LLM_WIKI_YTPLUS_HOME` moves the tool's own folder (default `~/.llm-wiki-ytplus`), so a station
  writes nothing outside its root.
- station: the repository is reached over HTTPS with a token read from stdin (`--token-stdin`; give one limited to that repository) or over SSH; git inside the station clears the machine's credential helpers and keeps the token in the root, so no keychain copy is left.
- station: zsh startup and history stay in the root (`ZDOTDIR`; macOS `/etc/zshrc` overrides `HISTFILE`).
- station: agent logins added to the macOS keychain after setup (names matched against Claude Code, Codex, OpenAI; recorded at setup) are removed on uninstall, and `verify` reports any that remain.

## 0.1.18 — 2026-12-15

Found on a wiki written from two machines: one ran on US Eastern time, the other on Shanghai time,
so the same edit could be dated a day apart, and "which record is newer" could not be told. The user
then asked that the wiki be the one source of truth over chats, calendar and a cloud doc store, with
conflicts settled by time.

- **`timezone` in SCHEMA.md** (an IANA name such as `Asia/Shanghai`, or a UTC offset such as `UTC+8`):
  the tool takes the current UTC time and converts it, so the dates it writes (`created`, `updated`,
  log entries) and its day counts follow the wiki, not the machine's clock zone. Common zones without
  daylight saving work even where Python has no time zone database (Windows without `tzdata`). Empty
  keeps the old behaviour; an unknown name is reported and the machine's date is used.
- **The wiki is the one source of truth** (SKILL.md core rules, `operations.md`): other places are
  sources when they say something new and copies when the wiki writes to them; a disagreement is
  settled by when each thing was said or changed, not when it was filed.
- `check` no longer lists a stale `@verified` date on a `retired` or `archived` record: it will never
  be verified again. (The sample wiki's retired `us03` had started failing the clean-sample test.)

## 0.1.17 — 2026-12-13

- 0.1.16 shipped with the tool still reporting 0.1.15, so a fresh install was told at once that it
  was out of date. Both version numbers now say 0.1.17, and a test fails when they differ, which
  stops the release before it is published.

## 0.1.16 — 2026-12-13

Found on a wiki in daily use: its start page (now.md) passed every check at 197 lines, yet held
36,786 characters, because single items had grown into the full history of a task (one table cell
listed ten versions of a slide deck). With the pointer, every session read 44,609 characters before
doing anything.

- **`check` counts characters, not only lines, for what every session reads first**: the pointer plus
  the pages in `agent_start_pages`, against `start_max_chars` (default 40,000, the size at which Claude
  Code warns about one instruction file). Past it, `[budget]` gives the size of each part and names
  the three longest items, so the fix is clear: a start page holds what stands now, one short item
  each, with a link to the page that has the story.
- **Commit only the files you changed, by name.** `git add -A` in a wiki that several sessions write
  to takes another session's unfinished pages and publishes them under your message; it happened
  twice on the same wiki in two days. SKILL.md (Every write), `operations.md` and `git-and-remote.md`
  now say so, with `git show --stat HEAD` to check afterwards.

## 0.1.15 — 2026-12-11

Found while writing the prompt that workshop students paste after dropping their work files into one
desktop folder: the prompt had to spell out how to read a pile (count, screenshots, versions, who the
user is, what to report), which means the skill did not know how.

- **A pile of files** (`references/workflows.md`). The user drops whatever they work with into one
  folder, unsorted, and says "take this in": the agent counts it, reads every file in batches
  (text on screenshots and scans included) without stopping for confirmation, picks the latest of
  several versions and says which, says who the user is from the material, files each matter with
  where it stands, money and unkept promises, and reports open matters, problems found, what is
  missing, at most five questions, untracked kinds with counts, and three things it can do now.
  Later runs take only new and changed files.
- **The report is the last reply, six headings in order** (what you do / open matters / problems found /
  what is missing / questions / three things to do now). Measured on one made-up design studio folder
  (33 files: two versions of a quote, chat screenshots, a scanned contract, a handwritten note, a
  drawing file that cannot be opened beside its PDF; 10 planted facts) with Codex and one sentence,
  "把我桌面「我的AI资料」文件夹收进知识库。": the first wording filed all 10 facts in the wiki but its last
  reply dropped four of the six parts; with the template, 8 of 10 facts are in the report in full and
  2 in part, all six parts present, the 33 originals unchanged, 10 minutes.
- Kinds of things that recur without a category are counted and asked about, never made into a
  category on the agent's own.

## 0.1.14 — 2026-12-10

Found when an agent read the start page (now.md) and asked the user to decide three things already
decided on other pages two days earlier, and wrote 12-11 (a Friday) as 周四. In each case the decision
had been filed on a topic page, a source summary or a price comparison, and the to-do on the start
page was never closed; the reading agent trusted the start page as it stood.

- **`pending`.** Takes every item on the start pages and lists the lines elsewhere in the wiki that
  may already settle it: each clause, and each part of an enumeration, is searched on its own (BM25 over
  the pages' lines, headings left out, at most two lines a file), dated from `git blame`; `NEWER` marks
  lines written after the item, `WAITS` the items worded as waiting on the user, listed first.
  `--lines` audits only the items about to be listed for the user. The agent reads the evidence and
  decides; the tool only gathers it. Measured on 33 hand-labelled items from four earlier versions of
  one wiki's now.md, labelled by an agent that never saw the tool: a first version that kept only items
  worded as waiting found 5 of 30 held-out items and the evidence for 1 of 11 stale ones; auditing
  every item finds 29 of 30 and the deciding line for 8 of 11 (7 of 11 before the retrieval was tuned on
  those same items, so the 8 is optimistic).
- **Close the loop.** Recording a decision closes the open item it answers on the start pages in the
  same change (SKILL.md "Every write", operations.md). Two pages that disagree, one newer and dated:
  the newer wins and the older is fixed, without asking the user.
- **Weekday check.** `check` warns about '12-11 周四' when the date is a Friday. A date without a year
  takes the year of the heading above it (## 2025-12), else the year nearest the page's date.

## 0.1.13 — 2026-12-06

Found by measuring what the agents on one machine actually load at the start of a session, and by
re-reading Karpathy's gist with the user: Claude Code read the wiki pointer twice, Codex loaded 191
lines of an old configuration that contradicted the wiki, and in two weeks of daily use not one
answer had been filed back.

- **One copy per tool, and a budget.** Claude Code reads its own `CLAUDE.md` and, as a project file,
  `~/.claude/CLAUDE.md` in any session started under home; with `$CLAUDE_CONFIG_DIR` set, `register`
  wrote the pointer into both and every such session read it twice. It now writes one copy
  (`~/.claude/CLAUDE.md`) and removes the others, including a `CLAUDE.md` once given to `register --agent-file` (another account's folder, even a retired one). `check` works out what Claude Code, Codex and
  Gemini CLI load in a session started in your home, the current folder and the wiki, and reports a
  pointer read twice, a paragraph that comes in from two files, and more than 200 lines loaded
  (`loaded_max_lines`). For any other tool the agent checks what it loaded itself (SKILL.md).
- **Your working preferences in every session.** New setting `agent_preferences_page` (set by `init`):
  the page's whole text is copied into the pointer, so a preference you state once is in front of
  every session without opening a file — Karpathy keeps conventions in the always-loaded
  `CLAUDE.md` / `AGENTS.md`; the page stays the one place to edit it. Budgets: 80 lines for the page,
  100 for the whole pointer; `register` and the start of a session refresh the copy.
- **Answers that took real work are filed back.** The pointer itself now says so (most questions are
  asked in sessions where the skill is not loaded, which is why nothing was filed): read three or more
  pages, compared or judged, or likely to be asked again → merge into the topic's page or write one
  in `comparisons/` / `queries/`, and say where. `check` reports how many were filed and warns after
  30 days of use with none.
- **Pages hold the current value only.** No change log on the page: the old value and its source go
  in the commit message and one log line; `git log -p <page>` is the history. Old values on a page
  were read by every session that opened it. A dispute (two sources, no decision) is still flagged on
  the page until the user decides, as the gist says. `new` no longer adds a Change log section.
- **Search when the index is not enough.** `check` says so past 500 pages (`search_hint_pages`) or
  when `log.md` records searches that missed a page (`lint | missed: …`), and points to the gist's
  answer: qmd or a small search script (`operations.md` § Search). Display tools (graph view,
  Dataview, Marp) are left out: they do not help the agent find anything.
- **Karpathy's gist is in the repository**, with a Chinese translation (`references/karpathy-llm-wiki.md`,
  `.zh.md`), and the README starts with where to begin reading.
- **Sources of any kind** (`references/workflows.md`): the user's own agent gets the original out of
  wherever it is — recordings, chats, agent conversations, any app's export — and files it the same way.
- **Moved out: recommended skills** (`references/recommended-skills.md`, `install.py --with douyin-open-cli`).
  This repository is the method only; skills worth installing next to a wiki, collector scripts and
  shared material now live in [YXTian-shared](https://github.com/xtianowner/YXTian-shared), which
  changes often without asking every user to update. `--with personal-it` stays.
- **Removed: the manuscript inbox** (`inbox` command, `inbox_dir`, `hook --protect-inbox`,
  `references/inbox.md`). Nobody used it; a note the user writes is a source like any other.
- Existing wikis: delete the Change log sections from pages (history is in git); set
  `agent_preferences_page` to your preferences page (and drop it from `agent_start_pages`); remove
  `inbox_dir`; run `wiki-tool.py register` on each machine and read what `check` says under
  `[agents]` and `[budget]`.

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
