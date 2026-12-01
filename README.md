# llm-wiki-ytplus

<img src="assets/xtian.jpg" alt="XTian" width="160" align="right">

**An AI agent maintains a markdown wiki for you: it compiles knowledge, and it keeps the current state of the things you track — servers, accounts, phone numbers, cases, clients…**

Built on Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) pattern and the Hermes Agent `llm-wiki` skill, with one addition: records. Works with Claude Code, Codex, Hermes Agent and other [Agent Skills](https://agentskills.io) tools.

[简体中文](./README_zh.md) · by [XTian](https://blog.xtianowner.com/)

<br clear="right">

## Why

I have many VPSs, domains, API tokens and accounts, and wanted an agent to look after them. Karpathy's LLM Wiki and the skills built on it are great at compiling what you read, but:

- an entity page is free text — no fixed "IP, port, renewal date, where the key lives" fields;
- when a server changes IP they append a new claim and flag the contradiction; I want the value replaced;
- secrets and phone numbers written into the wiki spread to every clone, unprotected;
- several agents edit the same wiki, and the later write silently overwrites the earlier one.

So every new task started with re-explaining the same things to the agent. This skill adds fields to entity pages and a few maintenance rules. Now an agent reads a 3KB index and knows where to look and what to do after a change. None of it is specific to servers — a law firm tracks cases and clients, a contractor tracks projects and workers — so here it is, generalised.

## Relation to Karpathy's LLM Wiki

Everything in the gist is kept: immutable sources, an LLM-owned wiki, a schema co-evolved with the user; ingest, query, lint; `index.md` and `log.md`; good answers filed back. Claim-by-claim comparison: [`references/karpathy-pattern.md`](references/karpathy-pattern.md).

Added:

| | The gist | llm-wiki-ytplus |
|---|---|---|
| Holds | knowledge | knowledge + the things you track |
| Entity pages | free text | grouped into categories you name, each with a field template |
| When facts change | append and flag | record fields are replaced (old value kept as one change-log line); knowledge pages: supplement / supersede / dispute |
| Sensitive data | — | plain / masked / pointer-only; lint scan; git hook |
| Several agents | — | pull and re-read before editing; `log.md` merges as union |
| Starting a task | read a lot | query reads the index (≤3KB), edits add the schema (≤6KB total) |
| Can the human follow it? | — | every wiki gets a user guide; every write reports where it went |

## Install

Python 3.8+, standard library only.

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus
python3 install.py                        # into every Claude Code / Codex / Hermes found
python3 install.py --target claude        # one tool (repeatable), or --target <skills dir>
python3 install.py --with personal-it     # add the personal-IT example pack
python3 install.py --name my-wiki         # install under another name
python3 install.py --dry-run
```

Updating is the same command: files you edited are backed up to `~/.llm-wiki-ytplus/backups/` first, files you added are left alone. `--uninstall` removes it. Without the script: `npx skills add xtianowner/llm-wiki-ytplus`, or copy `SKILL.md`, `references/` and `scripts/` into your tool's skills folder.

## First use: a short interview

Tell your agent "start a wiki". It asks at most ten questions — who the wiki is for, **which kinds of things to track** ("VPS, email accounts, phone numbers", or "cases and clients"), what you look up most, what is sensitive and where the real values live, whether several machines share it — then writes the rules, one field template per category, a user guide, and a first real page for you to check. Categories only ever come from what you say.

## What is in a wiki

| Path | What |
|---|---|
| `SCHEMA.md` | this wiki's rules: categories, fields, sensitive data, what needs your OK |
| `index.md` | one line per page; read first |
| `log.md` | what changed, when |
| `entities/<category>/` | **one real thing per page** (a server, a client) with fixed fields on top |
| `concepts/` | **how things work, how to do things** |
| `comparisons/`, `queries/` | analyses and answers worth keeping |
| `sources/`, `raw/` | your materials: originals untouched, one summary each |
| `GUIDE.md` / `使用说明.md` | the guide for you: what you say, and where it goes |

## Day to day

| You say / do | It goes to |
|---|---|
| "hk01 changed its IP" | Records › VPS › hk01, field `ip`; old value in the change log with its source |
| "I bought a new VPS" | Records › VPS › a new page, plus an index line |
| "Note how we fixed this" | Knowledge › a new or existing page |
| hand in a renewal email or a contract | originals + source note + every affected record |
| "What renews next month?" | an answer citing the pages used; analyses worth keeping are filed |
| "Lint the wiki" | plaintext secrets, broken links, index gaps, stale verifications, overdue disputes |

## Secrets and the git hook

Fields come in three tiers: plain, masked (`138****1234`), pointer (`env:VPS_HK01_PW`, `1password:infra/hk01`). Lint scans for private keys, passwords, common API tokens and patterns you add. In a git wiki, `wiki-tool.py hook install` adds a **hook** — a small script git runs before every commit (not an AI, no tokens) — that rejects plaintext secrets. A private wiki where you want secrets stored can set `secrets_policy: warn`: still listed, no longer rejected.

## Several machines, several agents

Use one central repository (Forgejo, GitLab, a private GitHub repo) and a clone per machine; machines never push to each other. Pull before writing, push right after; `log.md` merges as union so concurrent log lines never conflict. See [`references/git-and-remote.md`](references/git-and-remote.md).

## Make it yours

A starting point, not a standard: rename it (`--name`), change limits, sensitive rules and the ask-first line in `SCHEMA.md`, add industry scripts (see `examples/personal-it/scripts/it-tool.py`), let self-improving agents edit the skill. To keep your changes across upgrades, keep your version on a git branch and merge new releases into it; `install.py` also backs up what you edited.

## Repository

| Path | What |
|---|---|
| `SKILL.md` | the agent's entry point (≤5KB) |
| `references/` | read on demand: interview, schema template, operations, sensitive data, git, user-guide template, inbox, storage backends, Karpathy comparison |
| `scripts/wiki-tool.py` | init, new page, lint, inbox, git hooks |
| `examples/personal-it/` | a complete sample wiki (fake data) and an extension script |
| `install.py` | install / update / uninstall |
| `tests/` | `python3 -m unittest discover -s tests` |

## Credits and license

- Pattern: Andrej Karpathy, [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
- Parts derived from the Hermes Agent `llm-wiki` skill (MIT, © Nous Research); notice kept in [`LICENSE`](LICENSE)
- Code and docs: MIT
- Character image `assets/xtian.jpg`: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) — keep the "by XTian" credit linking to <https://blog.xtianowner.com/>; see [`assets/LICENSE.md`](assets/LICENSE.md)
- Built by the author together with an AI agent (Claude Code); accepted by a fresh agent session building a wiki from scratch for a non-IT domain (a law firm)
