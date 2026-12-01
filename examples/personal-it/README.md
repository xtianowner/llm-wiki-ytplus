# Example: personal IT assets

A complete sample wiki plus an industry extension script. All data is fake (documentation IP
ranges, `example.com`, masked numbers).

The user said: "VPS should be recorded in one place; email accounts and phone numbers will come
later." So the wiki has three record categories — `vps`, `email`, `phone` — and nothing else was
invented.

## What is here

| Path | What it shows |
|---|---|
| `wiki/SCHEMA.md` | filled rules: categories, field conventions, sensitive fields, a custom leak pattern for mainland phone numbers |
| `wiki/entities/*/_template.md` | field templates with `@required`, `@mask`, `@ref`, `@verified` |
| `wiki/entities/vps/hk01.md` … | records: a jump host, a host behind it, a retired one; change-log lines with sources |
| `wiki/entities/email/`, `wiki/entities/phone/` | masked address and number, pointers for passwords |
| `wiki/concepts/wireguard-flaky.md` | a knowledge page linked from the records |
| `wiki/index.md`, `wiki/log.md` | index sections with `<!-- section: … -->` markers; grep-able log |
| `wiki/使用说明.md` | the user guide, written for this user's own categories |
| `scripts/it-tool.py` | the extension: machine inventory, renewal reminders, SSH config |

`python3 ../../scripts/wiki-tool.py --wiki wiki check --strict` passes with zero errors and zero
warnings.

## it-tool.py

```bash
python3 scripts/it-tool.py --wiki wiki inventory --total      # machines, renewal/verification flags, annual cost per currency
python3 scripts/it-tool.py --wiki wiki due --days 30          # anything (any category) renewing within 30 days
python3 scripts/it-tool.py --wiki wiki due --notify           # prints only when something is due — for cron jobs
python3 scripts/it-tool.py --wiki wiki ssh-config             # Host blocks, including ProxyJump through jump hosts
python3 scripts/it-tool.py --wiki wiki ssh-config --write     # replace only its own managed block in ~/.ssh/config (keeps a .bak)
```

## Making it yours

- **Different category name**: `--subtype hosts` if your category folder is `entities/hosts/`.
- **Different field names**: the fields it reads are listed at the top of the script; rename them in
  your copy to match your templates.
- **Where to keep it**: in your copy of the skill (for example `extensions/it-tool.py`), not in the
  wiki — the wiki holds content, the skill holds tools. If you move it, point it at the core with
  `LLM_WIKI_TOOL=/path/to/scripts/wiki-tool.py`.
- **Writing your own extension**: import the core the same way (`load_core()`), read pages with
  `core.subtypes()` / `core.read_page()`, and only use fields your templates define.
