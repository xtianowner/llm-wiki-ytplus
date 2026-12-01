# Starting a new wiki: the interview

Run this when the target folder has no `SCHEMA.md`. Ask one or two questions at a time, at most
ten in total, in the user's language. Skip questions the user already answered.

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
7. Which changes must I ask you about first? → default: see SCHEMA "Ask first"
8. Do you want a manuscript inbox (a folder you write in freely, which I only read and file from)?
   Default: no.
9. Which language should the wiki and my replies use?

## Building it

```bash
python3 <skill>/scripts/wiki-tool.py --wiki <path> init --lang zh|en [--inbox <folder>] [--git]
```

Then:

1. Fill `SCHEMA.md` from the answers (see `schema-template.md`), including a short tag table drawn
   from the user's examples: themes that cut across categories, not the category names.
2. For each declared category: create `entities/<folder>/_template.md` with flagged fields, and an
   index section `## <label> <!-- section: entities/<folder> -->`.
3. Write the user guide (`使用说明.md` / `GUIDE.md`) from `user-guide-template.md`, using the
   user's real categories and examples.
4. Create the first real page from one of the user's examples (`wiki-tool.py new entity <name>
   --subtype <folder> --summary "..."`), fill it, run `check`, and show the user where it landed.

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
