<div align="center">

<img src="assets/xtian.jpg" alt="XTian" width="140">

# llm-wiki-ytplus

**An AI agent maintains a markdown wiki for you: it compiles knowledge, and keeps track of the things you own.**

[![License: MIT](https://img.shields.io/github/license/xtianowner/llm-wiki-ytplus)](LICENSE)
[![Release](https://img.shields.io/github/v/release/xtianowner/llm-wiki-ytplus)](https://github.com/xtianowner/llm-wiki-ytplus/releases)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-compatible-6f42c1)](https://agentskills.io)

**English** | [简体中文](README_zh.md)

</div>

> **Sister repo: [YXTian-shared](https://github.com/xtianowner/YXTian-shared)** — this repo is the method; that one is what it looks like after long daily use, and the content you can take (methods, reading notes, lessons, tested skills, collector scripts). Each release here is checked against it first, and every change there is checked with the latest release here.

Servers, accounts, phone numbers, cases, clients — let an agent record them and keep them current. Built on Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f); works with Claude Code, Codex, Hermes Agent and other Agent Skills tools.

## Why

I have many VPSs, domains, API tokens and accounts, and wanted an agent to look after them. Karpathy's LLM Wiki is great at compiling what you read, but an entity page has no fixed fields (IP, renewal date, where the key lives); a changed fact is appended instead of replaced; secrets spread to every clone; and several agents editing at once overwrite each other.

So every new task began with re-explaining the same things. This skill adds records and a few maintenance rules on top of Karpathy's pattern and the Hermes Agent skill. None of it is specific to servers — a law firm tracks cases, a contractor tracks workers — so here it is, generalised.

## Start here

1. Read Karpathy's [LLM Wiki](references/karpathy-llm-wiki.md) itself (a copy of the gist; [中文翻译](references/karpathy-llm-wiki.zh.md)). Ten minutes; everything below builds on it.
2. Read what this version adds and why: the next section, then the [claim-by-claim comparison](references/karpathy-pattern.md).
3. Install it (Quick start) and tell your agent "start a wiki". The user guide it writes for your wiki is the manual.

## Why it is public, and what is different

**Why public.** I run this every day on my own wiki: people, projects, machines, chat exports, a full day of voice recordings. Every rule in it exists because something went wrong in real use, and the changelog says what. Publishing it lets you start from there instead of from a blank page. My own wiki stays private; this repository holds the method only, and every release is exported from the working copy and scanned so that none of my data ships with it.

**Compared with Karpathy's gist.** The gist is an idea file: it says "your agent will build out the specifics". This is one built-out version, checked against the gist [claim by claim](references/karpathy-pattern.md). Where the gist has an answer, we use it and add nothing; where it leaves a question open, we fill it in:

| The gist leaves open | Here |
|---|---|
| Things you own that change (an IP, a renewal date, a phone number) | records with fields; a changed fact replaces the old one |
| Passwords and personal data | three tiers, a scan, a git hook |
| A new session that does not know the wiki exists | a few lines written into each agent tool's instruction file, your working preferences included |
| Instructions that eat the context of every session | one copy per tool, budgets checked (pointer, preferences, everything a tool loads), duplicates reported |
| Old values on a page pulling the agent off course | pages hold the current value only; the old one is in git |
| Good answers lost in chat history | answers that took real work are filed back as pages, and `check` notices when none are |
| A wiki outgrowing its index | `check` says when (500 pages, or a search that missed) and how, as the gist suggests |
| Originals growing until they flood the agent's context | originals are opened only where a page cites them |
| Several agents and machines writing at once | one private online copy, pull before writing |
| Someone who is not a developer | a setup interview, a user guide in every wiki, replies that say where things went |

**Compared with other wiki skills.** Most stop at compiling what you read. This one also keeps the current state of what you track, and it is written for people who will never open a terminal.

## Features

- **The original pattern, kept**: immutable sources, an agent-owned wiki; ingest, query, lint; index and log; good answers filed back. [Claim-by-claim comparison](references/karpathy-pattern.md)
- **Records**: categories you name, each with a field template; changed facts are replaced, the old value kept in git, not on the page
- **Sensitive data in three tiers**: plain, masked (`138****1234`), pointer-only; lint scan and a git hook
- **Several machines and agents**: one central repo, pull before writing; the log merges without conflicts
- **Cheap to start a task**: a query reads the index first — one line per page, split into section indexes only past 200 entries
- **Readable for humans**: every wiki gets a user guide, and every write says where it went
- **Every session knows the wiki exists**: registering a wiki writes a short pointer into the instruction file Claude Code, Codex and Gemini CLI load on every session — where the wiki is, to search it before answering about your people and projects, and your working preferences — once per tool, within a line budget. A tool installed later is picked up at the next session

## Quick start

**Rather not type commands?** Send this to your AI (Claude Code, Codex, …) and it installs everything and starts your wiki:

> Follow https://raw.githubusercontent.com/xtianowner/llm-wiki-ytplus/main/INSTALL.md to install this skill, then help me start a wiki.

To install yourself: Python 3.8+, standard library only.

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus && python3 install.py      # into every Claude Code / Codex / Hermes found
```

Then tell your agent "**start a wiki**". It asks a few questions — which kinds of things to track ("VPS, email accounts, phone numbers"), what is sensitive, whether several machines share it — and writes the rules, field templates and a user guide, then builds a first real page with you.

The wiki lives in a folder in your home (`~/wiki-<name>`) and is registered as this computer's default, so any later session finds it. Setup asks you to choose automatic or manual synchronization. Automatic synchronization is recommended: the agent commits and synchronizes each write to the approved private repository and branch. Manual synchronization still commits locally, but asks before pushing. A wiki is never made public. On another computer, tell the AI there: "download my wiki-<name> from GitHub to this computer and make it the default."

When a new version is out, the AI tells you at the start of a conversation that uses the wiki, says what is new and asks whether to update: say yes and it installs; say "not now" and it will not ask again that day.

More options: `python3 install.py --help` (pick tools, add the example pack, rename). Or `npx skills add xtianowner/llm-wiki-ytplus -g -a claude-code -a codex` (installs the whole repository, ~260KB).

## Two parts only: records and knowledge

| Part | Holds | Rule of thumb |
|---|---|---|
| **Records** | specific things: projects, servers, domains, accounts, phone numbers, clients… | if you can say "this one", it is a record |
| **Knowledge** | how things work, how to do things, lessons, rules | if it explains "why" or "how", it is knowledge |

Records are grouped into the categories you name ("projects", "servers"); "which server does this project use" is a link between two records. The index, log and originals are kept by the AI; you never need to touch them.

**Knowledge vs. a skill?** Knowledge lives in **your wiki**: your facts and experience ("labour arbitration expires after one year"), looked up when needed. A skill lives in **your AI tool**: a method for doing a kind of task (llm-wiki-ytplus itself is a skill). Rule of thumb: what the AI should **remember** goes into knowledge; what it should **do the same way every time** becomes a skill.

## What it looks like

| You say / do | It goes to |
|---|---|
| "hk01 changed its IP" | Records › VPS › hk01, field `ip`; the old value and its source in the commit message |
| "Which of my machines costs most per year?" | an answer, and — since it took three pages to work out — a comparison page filed back |
| "Note how we fixed this" | Knowledge › a new or existing page |
| hand in a renewal email or a contract | original + source note + every affected record |
| "What renews next month?" | an answer citing the pages it used |

A wiki is a plain markdown folder; open it in Obsidian or any editor. See the complete sample in [`examples/personal-it`](examples/personal-it) (fake data), with an extension script for inventory, renewal reminders and SSH config.

## More

- **Search**: `wiki-tool.py search "words" "other words"` ranks the pages by keyword, `--raw` the originals. Nothing to install, works for Chinese, Japanese and Korean. Your agent runs it; you just ask
- **Secrets**: `wiki-tool.py hook install` adds a git hook — a small script git runs before every commit — that rejects plaintext secrets, broken links and pages missing from the index, and says how to fix them. A private wiki can set `secrets_policy: warn` to store them anyway. See [sensitive-data](references/sensitive-data.md)
- **Several machines**: one central git repository, every machine syncs only with it. See [git-and-remote](references/git-and-remote.md)
- **What we share on top of it**: [YXTian-shared](https://github.com/xtianowner/YXTian-shared) is what this method looks like after long daily use — methods, reading notes, lessons, skills we tested and found worth installing next to a wiki, and the scripts we use to bring in recordings, Feishu and agent conversations. Take what fits
- **Any source**: recordings, chat exports, what you told your agents, files from any app — your own agent gets them out and files them the same way; and a day of material can become one reviewed page: [workflows](references/workflows.md)
- **Make it yours**: rename it, change limits and rules, edit the skill itself; `install.py` backs up your edits on update

## Credits and license

Code and docs: [MIT](LICENSE). Pattern by Andrej Karpathy ([LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)); parts derived from the [Hermes Agent](https://github.com/NousResearch/hermes-agent) `llm-wiki` skill (MIT). Character art under CC BY 4.0 — keep the "by XTian" credit. See [third-party notices](THIRD_PARTY_NOTICES.md). Built by the author together with an AI agent (Claude Code).

<div align="center">

by [XTian](https://blog.xtianowner.com/)

</div>
