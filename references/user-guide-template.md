# User guide template

Every wiki gets a guide for its human: `使用说明.md` (zh) or `GUIDE.md` (en), written after the
interview in the user's language, with **their** categories and **their** examples — never the
generic text below verbatim. Keep it to one screen or two. Update it whenever categories, fields
or sensitive rules change, and mention the update in your reply.

## User-facing names

Folders keep their English names (shared with Karpathy's pattern, Obsidian plugins and other
agents). When talking to the user, always use these names with the path in parentheses.

| Path | zh | en | One line |
|---|---|---|---|
| `SCHEMA.md` | 本库规则 | Rules | how this wiki records things |
| `index.md` | 目录 | Index | one line per page; start here |
| `<folder>/_index.md` | 分目录 | Section index | a long section's full list, linked from the index |
| `log.md` | 日志 | Log | what changed and when |
| `tags:` | 标签 | Tags | themes across categories (e.g. everything about proxies), listed in the Rules |
| `entities/` | 档案 | Records | one real, specific thing per page, with its current state |
| `entities/<folder>/` | 档案类别 | Record category | a kind of record the user asked to track, with fixed fields |
| `_template.md` | 字段样板 | Field template | the fields every page of that category has |
| `concepts/` | 知识 | Knowledge | how things work, how to do things |
| `comparisons/` | 对比 | Comparisons | side-by-side analyses |
| `queries/` | 问答 | Q&A | answers worth keeping |
| `sources/` | 资料摘要 | Source notes | one summary per material handed in |
| `raw/` | 原件 | Originals | the materials themselves, never edited |
| `overview.md` | 总览 | Overview | one-page summary (optional) |

## The guide — five sections

### 1. What is in your wiki

Lead with the two parts the user works with — **records** (one specific thing per page: a project,
a server, a client) and **knowledge** (how things work, how to do things) — and how records link
("project X uses server Y"). Then the table above, only the parts this wiki has, examples replaced
by the user's own things ("Records › VPS: hk01, jp02 …"); say the index, log and originals are
kept by the AI.

Answer the question users ask next — *knowledge vs. a skill*: knowledge lives in their wiki (their
facts and experience, looked up when needed); a skill lives in their AI tool (a method for doing a
kind of task; this wiki's maintainer is itself a skill). What the AI should remember → knowledge;
what it should do the same way every time → a skill.

### 2. What you say, and where it goes

| You say / do | It goes to |
|---|---|
| "hk01 changed its IP" | Records › VPS › hk01, field "IP" |
| "I bought a new VPS" | Records › VPS › a new page, plus one line in the Index |
| "Note down this WireGuard pitfall" | Knowledge › a new page |
| hand in an email or a contract | Originals + Source notes + every affected record |
| ask "which VPS is cheapest" | answered directly; kept under Comparisons if worth it |
| "track cloud accounts too from now on" | Rules gets a new category, Records gets a new folder (confirmed with you first) |

Rewrite every row with the user's categories.

### 3. How to look things up

Ask the agent. Or open the folder in Obsidian (or any editor) and start from the Index. Fields at
the top of record pages can be turned into tables with the Dataview plugin; tags group pages by
theme (Obsidian's tag pane, or ask "everything tagged proxy").

### 4. What never goes in

The masked and pointer-only fields of this wiki, and where the real values live instead.

### 5. Where it lives, and other computers

Where the folder is on this computer and where it is online (a link), in plain words. How to use it
on another computer: one sentence to say to the AI there ("download my wiki-<name> from GitHub to
this computer and make it the default"). State the selected synchronization mode in plain words.
Automatic synchronization means the agent commits and synchronizes after each write with the approved
private repository and branch. Manual synchronization means the agent commits locally and asks before
pushing. Say separately whether the first backup was confirmed and whether ongoing synchronization is
active. No git commands here — the AI runs them.
