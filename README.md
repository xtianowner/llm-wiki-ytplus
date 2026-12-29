<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/xtian-wiki-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/xtian-wiki-light.png">
  <img src="assets/xtian-wiki-light.png" alt="XTian" width="112">
</picture>

# llm-wiki-ytplus

**Your agent keeps a Markdown wiki up to date. Git keeps the history.**

[![License: MIT](https://img.shields.io/github/license/xtianowner/llm-wiki-ytplus)](LICENSE)
[![Release](https://img.shields.io/github/v/release/xtianowner/llm-wiki-ytplus)](https://github.com/xtianowner/llm-wiki-ytplus/releases)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-compatible-6f42c1)](https://agentskills.io)

**English** | [简体中文](README_zh.md)

</div>

Tell Claude Code the new IP for `hk01`. Later, ask "What's the IP for hk01?" in a fresh Codex or Hermes Agent session. The agent reads the shared wiki and cites the updated record.

<p align="center"><img src="assets/demo-workflow.gif" alt="llm-wiki-ytplus workflow: update record in place, pre-commit guard, instant recall across sessions" width="840"></p>

*The animation summarizes pre-commit checks and automatic sync. The separate [sample record](examples/personal-it/wiki/entities/vps/hk01.md) uses `entities/vps/hk01.md`, `ip: 203.0.113.10` and `renew_at: 2027-03-14`.*

> **Sister repo [YXTian-shared](https://github.com/xtianowner/YXTian-shared)** shows the method in daily use. Each release here is tested against that wiki, and each change there is checked with the latest release here.

## Try it in 3 minutes (no setup required)

Use Git and Python 3.8+ with SQLite FTS5 to try the bundled fake data. No agent, skill installation or third-party packages required.

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus
python3 scripts/wiki-tool.py --wiki examples/personal-it/wiki check
python3 scripts/wiki-tool.py --wiki examples/personal-it/wiki search "vps" "renewal"
```

`check` should report `7 page(s)` and `0 error(s)`. The keyword `vps` finds three records and [their cost comparison](examples/personal-it/wiki/comparisons/vps-yearly-cost.md), with paths and line numbers.<br>
Search works in English, Chinese, Japanese and Korean. Try `"hk01" "到期"` for the renewal date, or open [`examples/personal-it/wiki`](examples/personal-it/wiki) as an Obsidian vault.

## Plain Markdown + Git vs. DB-backed Agent Memory

If you're considering GBrain, Mem0 or a vector store, ask which copy you'd edit and back up. That depends on the storage you choose, even when the agent connects over MCP.

| Task | llm-wiki-ytplus | When a database holds the records |
|---|---|---|
| Setup & runtime | Git and a Python script. No daemon or database service. Page search uses SQLite in memory. | Use an embedded database, run a service or connect to a hosted API. |
| IP or renewal changes | Replace the field in place. `git log -p` shows the previous values. | Update or supersede a record. The schema or service determines what history survives. |
| Read & edit | Open the same Markdown files in Obsidian or any editor. | Use a client, an API or a synchronized file view. |
| Secrets | `check` enforces field rules for plain, masked and reference-only data. A pre-commit hook scans staged text for known secret patterns. | Database permissions control access. Filtering before storage depends on the application. |
| Sync & portability | Clone a private Git remote on each machine. Each clone has the pages and their history. | Share a backend or replicate the database. Move data via backups or exports. |

A vector index can find paraphrases. This skill searches for keywords and aliases, so a hostname or a phrase from the page helps.

## Quick start

**Want your agent to install it?** Send this one line to Claude Code, Codex or another Agent Skills tool.

> Follow https://raw.githubusercontent.com/xtianowner/llm-wiki-ytplus/main/INSTALL.md to install this skill, then help me start a wiki.

**Installing it yourself?** If you just ran the example, run only the last line. The installer uses the Python standard library and copies the skill into every Claude Code, Codex and Hermes installation it finds.

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus
python3 install.py
```

Then say **"start a wiki"**. Your agent asks what to track, which fields are sensitive and whether you use several machines. It writes the rules, field templates and a user guide, then builds the first real page with you.

The wiki lives in `~/wiki-<name>` and becomes this computer's default. Choose how to sync it.

- **Automatic (recommended)** commits each change and pushes to the private repository and branch you approve.
- **Manual** commits locally and asks before pushing.

On another computer, tell your agent "Download my `wiki-<name>` from GitHub and make it the default here." When an update is available, the agent explains what changed and asks whether to install it. Say "not now" to skip reminders for the day.

Run `python3 install.py --help` to pick tools, add the example pack or rename the skill. To install the whole repository with the Skills CLI, use `npx skills add xtianowner/llm-wiki-ytplus -g -a claude-code -a codex`.

## Why

I kept telling each new session which server I meant, when it renewed and where its key lived. A chat log might contain three IPs for the same machine. I wanted to see one address on the page and still be able to find out when it changed.

I built this Agent Skill on Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) and the Hermes Agent wiki skill. It adds records with fields you choose. A law firm can track cases and clients the same way I track servers, domains and accounts.

## Start here

1. Read Karpathy's [original idea](references/karpathy-llm-wiki.md) or the [Chinese translation](references/karpathy-llm-wiki.zh.md).
2. See the table below or the [claim-by-claim comparison](references/karpathy-pattern.md).
3. Use [Quick start](#quick-start) to create a wiki. Your agent writes a guide for the categories you chose.

## Why it is public, and what is different

I use this every day for people, projects, machines, chat exports and recordings. The [changelog](CHANGELOG.md) explains which problems led to which rules. My wiki stays private. Each release exports and scans the public files.

**Compared with Karpathy's gist.** The gist describes the workflow and leaves the implementation to your agent. Here are the choices this skill makes.

| The gist leaves open | Here |
|---|---|
| Things you track that change | Each category has a field template. A new value replaces the old one. |
| Passwords and personal data | Three handling tiers, a scan and a Git hook. |
| A new session that has never seen the wiki | A short entry in the agent's instructions points to the wiki and includes your working preferences. |
| Instructions taking up context | `check` reports duplicates and measures the pointer, preferences and total instructions loaded. |
| Old values confusing an agent | Pages show the current value. Git keeps the previous ones. |
| Good answers buried in chat | The agent files substantial answers as pages. `check` flags a long gap in an active wiki. |
| A wiki outgrowing its index | `check` recommends search above 500 pages or after a logged miss. |
| Large original files | The agent opens the parts a page cites. |
| Several agents and machines writing | Pull from one private remote before editing. Commit only the files you changed. |
| People who don't use a terminal | A setup interview, a guide and a reply saying where each edit went. |

**Compared with other wiki skills.** Alongside summaries of what you read, you can keep a current inventory and query its fields. The [personal IT example](examples/personal-it) uses those fields to calculate annual costs.

## Features

- **Source tracking.** Originals stay untouched. The agent links summaries to records, maintains the index and log, and files useful answers back into the wiki.
- **Records.** Each category gets a template. Aliases help search find the right page. `check` flags duplicate names and stale answers linked to changed sources.
- **Sensitive fields.** Templates distinguish plain values, masked values like `138****1234` and references to a secret store.
- **Concurrent edits.** `wiki-tool.py commit` isolates the named files. Git's union merge keeps both agents' additions to `log.md`.
- **Small index.** Start with one line per page. Split a section past 50 entries or the main index past 200.
- **Session setup.** Registration adds the wiki location, lookup instructions and your preferences to the instruction files for Claude Code, Codex and Gemini CLI. The next session check picks up newly installed tools.
- **A guide in every wiki.** Ask a question in your own words. After an edit, the agent tells you which page changed.

## Two parts only: records and knowledge

| Part | Holds | Rule of thumb |
|---|---|---|
| **Records** | Projects, servers, domains, accounts, phone numbers, clients | Can you point to one specific thing? |
| **Knowledge** | Explanations, procedures, lessons and rules | Does it explain why or how? |

You name the categories. Link a project record to a server record to show which machine it uses. The agent maintains the index, log and originals.

**Knowledge or a skill?** A note about how you fixed a network problem belongs in your wiki. A repeatable procedure you want an agent to follow belongs in a skill installed in your AI tool.

## What it looks like

| You say or do | What the agent does |
|---|---|
| "hk01 changed its IP." | Updates `ip` in the VPS record. The commit message records the old value and source. |
| "Which machine costs the most per year?" | Reads three records, answers and files the comparison. |
| "Note how we fixed this." | Updates a knowledge page or creates one. |
| Hand in a renewal email or a contract | Keeps the original, writes a source note and updates the affected records. |
| "What renews next month?" | Answers with links to the pages it used. |

The [complete sample](examples/personal-it) includes an extension for inventory, renewal reminders and SSH configuration.

## More

- **Search.** `wiki-tool.py search "words" "other words"` ranks pages by keyword. Add `--raw` to search originals. Their local search cache lives outside the wiki.
- **Secrets.** `wiki-tool.py hook install` adds a pre-commit check for known secret patterns, new broken links, missing required metadata and unindexed pages. In a private wiki, `secrets_policy: warn` allows flagged secrets through with a warning. See [sensitive data](references/sensitive-data.md).
- **Several machines.** Each clone syncs with one central repository. See [Git and remotes](references/git-and-remote.md).
- **Companion material.** [YXTian-shared](https://github.com/xtianowner/YXTian-shared) includes reading notes, lessons, tested skills and scripts for bringing in recordings, Feishu data and agent conversations.
- **Other sources.** Turn chat exports, files and a day's recordings into linked pages or a reviewed daily summary. See [workflows](references/workflows.md).
- **Customization.** Change the name, limits, rules or skill itself. `install.py` backs up your edits before updating.

## Credits and license

Code and docs are [MIT](LICENSE) licensed. The pattern comes from Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). Parts derive from the [Hermes Agent](https://github.com/NousResearch/hermes-agent) `llm-wiki` skill (MIT). Character art is CC BY 4.0. Keep the "by XTian" credit. See [third-party notices](THIRD_PARTY_NOTICES.md). Built by the author together with an AI agent (Claude Code).

<div align="center">

by [XTian](https://blog.xtianowner.com/)

</div>
