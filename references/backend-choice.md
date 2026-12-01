# Choosing the Backend — plain markdown vs a hosted knowledge suite

The human says "I want it in Feishu / Notion / Confluence" and usually means *"I want to read and edit
it from my phone and share it with people"*. Decide on round-trip capability first, because a wiki the
agent must query and maintain needs to come back out as text.

## The one question

**Can the content leave the platform as markdown?** If yes, either backend works. If no, that platform
can only ever be a publication target, never the source of truth — the agent's frontmatter-driven
tooling (lint, extension scripts) parses the files, and a block-based export path destroys it.

## Feishu / Lark 知识库 — verified limits

From the open-platform docs (server API):

| Need | Reality |
|---|---|
| Import | `medias/upload_all` + `import_tasks` accepts `{"obj_type":"docx","file_extension":"md"}` — markdown goes in cleanly, one import task per file |
| Update in place | **No overwrite API.** An import always creates a new doc; updating a page means deleting the node and re-importing (new `node_token`, every link to it breaks) or rewriting block-by-block via the docx block API |
| Export | Word / Excel / PDF / CSV. Markdown export is **not** offered, so pulling edits back needs docx → pandoc, which mangles tables, callouts and nested lists |
| Structure | Documents are block JSON. YAML frontmatter arrives as plain paragraphs, so typed fields stop being fields |
| Setup | Self-built app, scopes `wiki:wiki`, `docx:document`, `drive:drive`, published, then **added as a member of the target space**; `tenant_access_token`; rate limits |
| Wiki specifics | `wiki/v2` lists spaces and nodes; a node carries `obj_token` + `obj_type`, which is what the export/download flow consumes |

There is no official Feishu CLI — a thin wrapper over the REST API is the normal approach (push:
upload → import task → move node; pull: export docx → pandoc → `raw/`).

## The shape that survives contact with both

1. **Markdown + git is the truth.** Pages, frontmatter, scripts, hooks, history.
2. **Publish one-way to the suite** as a read-only mirror for phone reading and sharing. Markdown→docx
   import is the good direction; treat it as a build artifact, not a second editor.
3. **Never run two-way sync** unless the human accepts that the platform's edits win or lose silently —
   with no markdown export there is no diff to reconcile, only a rewrite.
4. If they push back with "but I want to edit it on my phone", say what it costs: mobile editing in the
   suite means the asset tooling stops working; mobile editing of *markdown* means Obsidian mobile +
   a git client, which keeps one source of truth.

## Other suites, same test

- **Notion**: markdown export exists (blocks → md, lossy for some block types), API is block-based; a
  publish-only mirror is still the sane shape for an agent-maintained wiki.
- **Confluence / SiYuan**: Confluence storage format is HTML-ish, export is limited; SiYuan has a local
  API and markdown storage, so it can be the primary store if the human already runs it — point the
  agent at its data directory instead of re-implementing sync.
- **Anything with a local folder of `.md`** (Obsidian, SiYuan, Logseq): keep the folder, drop the sync
  problem entirely; the human's app reads the same files git moves.
