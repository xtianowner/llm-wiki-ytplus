# Starting a new wiki: the interview

Run this when the target folder has no `SCHEMA.md`. Ask one or two questions at a time, at most
ten in total, in the user's language. Skip questions the user already answered. When the user says
they will add more ("details below", "下面补充"), wait for it before building.

## Questions

1. Who uses this wiki, and for what? (one sentence)
2. Which things do you want recorded and maintained long-term? Name the categories directly,
   e.g. "VPS, email accounts, phone numbers". None is fine — then it is a pure knowledge wiki.
3. Give one or two real examples per category, and what you most often ask about them.
   → template fields, and what the index line says
4. What is sensitive (phone numbers, ID numbers, passwords, client data)? Where do the real values
   live today? → `@mask` / `@ref` fields and pointer prefixes
5. Any existing material to import (spreadsheets, documents, chat exports)? Import one at a time
   with discussion, or in batches? → `raw/`, and "Import mode" in SCHEMA
6. Who edits this wiki: only you, several agents, several people? → git remote and hooks
7. How should this wiki synchronize after setup? Offer two choices in the user's words: **automatic
   synchronization** (recommended: the agent commits and synchronizes every write with the approved
   private repository and branch) or **manual synchronization** (the agent still commits locally, but
   asks before pushing). Record `sync_mode`, `sync_remote`, `sync_branch` and
   `sync_authorization: explicit` only for the first choice.
8. Which changes must I ask you about first? → default: see SCHEMA "Ask first"
9. Which language should the wiki and my replies use?

## Building it

**Where and what name.** The folder is a stable place in the user's home: `~/wiki-<name>`
(Windows: `C:\Users\<user>\wiki-<name>`). Never build it inside your own session, temp or output
folder — the next session starts somewhere else and would not find it. `<name>` is what the user
gave; if they gave none, or pasted a placeholder such as `wiki-<your name>`, use their GitHub
username (or login name) and say so. Use the same name for the remote repository.

```bash
python3 <skill>/scripts/wiki-tool.py --wiki <path> init --lang zh|en [--git]
python3 <skill>/scripts/wiki-tool.py where     # run from another folder: must print <path>
```

`init` registers the folder as this machine's default wiki, so later sessions find it from any
folder.

**A local copy and a private online copy.** A wiki that exists on one disk is one accident away
from gone, so recommend automatic synchronization to a **private** repository under the user's own
account. During setup, let the user choose automatic synchronization or manual synchronization. In
automatic mode, commit and synchronize after each write, after pulling and checking for conflicts. In
manual mode, keep the local commit but ask before pushing. The approved remote and branch are the
scope of automatic synchronization. Before saying the online copy is ready, verify that it arrived
(`git ls-remote origin` shows the branch) and that it is private (`gh repo view --json visibility`
says `PRIVATE`, or check the repository settings). A wiki is never public. If the account can only
make public repositories, stop and say so instead of pushing.

Then:

1. Fill `SCHEMA.md` from the answers (see `schema-template.md`), including a short tag table drawn
   from the user's examples: themes that cut across categories, not the category names.
2. For each declared category: create `entities/<folder>/_template.md` with flagged fields, and an
   index section `## <label> <!-- section: entities/<folder> -->`.
3. Write the user guide (`使用说明.md` / `GUIDE.md`) from `user-guide-template.md`, using the
   user's real categories and examples.
4. Create the first real page from one of the user's examples (`wiki-tool.py new entity <name>
   --subtype <folder> --summary "..."`), fill it, run `check`, and show the user where it landed.

## Telling the user

End the setup with a short plain report in the user's language. Most users are not developers:
no SSH, push, branch, hook or "credential scan" unless they ask. Five lines, filled with real values:

```text
知识库建好了，名字叫 wiki-<name>。
· 网上：<https://github.com/<user>/wiki-<name>>（私有，只有你能看）
· 同步：<自动同步 / 手动同步>；首次备份：<已确认 / 未完成>
· 这台电脑：<C:\Users\<user>\wiki-<name>>，以后在任何对话里我都会自动用它
· 以后直接跟我说：「记一下……」「查一下……」「把这份文件收进知识库」
· 换一台电脑：在那台电脑上跟 AI 说「把我 GitHub 上的 wiki-<name> 知识库下载到这台电脑，设成默认知识库」
```

Add one more line only if something is missing ("还差：你想长期记录哪些东西，告诉我就补上"), or if
something failed — then say in plain words what did not work and the one thing the user should do.
Point to the user guide (`使用说明.md` / `GUIDE.md`) for the rest.

## Rules

**Categories come only from what the user names.** Never infer a category from examples; never
propose one on your own. If the user is vague ("maybe judges later"), read back what you heard and
ask: "Categories to record: cases, clients. Register judges now?"

Later, a direct request ("track judges too", "record email accounts from now on") is itself the
user's yes: add the category, then tell them which fields you gave it and that they can change
them. Ask only when it is unclear whether they want a category or just a mention on an existing
page ("the judge on Zhang's case is Sun" alone is a mention, not a category).

**Required fields never force a guess.** A required field nobody has told you gets `待确认` (or
`?`); `check` accepts it and lists it so you can ask later. Do not copy a value over from a related
page ("the judge is probably at the same court as the case") — ask instead.

**Examples set fields, not rules.** A trait goes into the template only if *every* item has it;
otherwise it goes into that item's page body.

Worked example — a lawyer answers questions 2–3:

> "I want to record cases and clients. Say Zhang's divorce, hearing next Tuesday; Li's contract
> dispute, the other side is a company; Wang's labour arbitration, still collecting evidence.
> Maybe judges later."

| Wrong | Right |
|---|---|
| Categories "divorce", "contract", "labour" | One category "case" with `case_type: divorce \| contract \| labour` |
| "child custody" required on every case because Zhang has children | Custody notes only in Zhang's page body |
| Required field `opponent_company` because Li's opponent is a company | Optional field `opponent` for a person or a company |
| Hearing date "next Tuesday" written into the template | Field `hearing_date`, each case fills its own |
| Create `entities/judges/` now | Ask; until the user says yes, mention judges inside case pages |

Do not pre-create folders for categories that have no declaration: an empty folder makes the next
agent guess what belongs there. A declared category gets its SCHEMA row and template at once; its
folder appears with the first page (git does not keep empty folders anyway).
