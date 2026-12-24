# Git, hooks and wikis on servers

"The wiki is just a git repo of markdown files." Git gives history, so pages never need to keep
old versions, and lets several machines or agents share one wiki.

## One central remote, every machine a peer

Put the wiki in one hosted repository (Forgejo, Gitea, GitLab, GitHub — private if it holds
anything internal) and give every machine its own clone. Machines never push to each other:
pushing into another machine's working copy couples them, and a dirty working copy there blocks
everyone. Protect the main branch on the server: no force pushes, no deletion.

## Synchronization choice at setup

Automatic synchronization is the recommended mode for a full agent wiki. Ask once during setup and
record `sync_mode: auto`, the approved private `sync_remote` and `sync_branch`, and
`sync_authorization: explicit`. After each write, the agent pulls, checks for conflicts, commits the
changed files and pushes to that approved target. The user may choose `sync_mode: manual` instead.
That mode still commits locally and runs checks, but the agent asks before pushing. The initial backup
must be reported separately from ongoing synchronization.

Two different situations, two different protections:

| Situation | Risk | Protection |
|---|---|---|
| Several sessions on one machine, one clone | a later write overwrites an earlier one; simultaneous commits hit git's lock | re-read the page right before editing; commit right after, adding only the files you changed by name (never `git add -A`: it takes another session's unfinished pages with yours); retry a failed commit |
| Sessions on different machines, separate clones | edits must be merged; the same line edited twice conflicts | pull before writing, push right after; on conflict keep both sides' newer values per the update rules, ask if unclear; never force-push |

## Another computer

Clone into the same kind of stable folder (`~/wiki-<name>`), then make it that machine's default:

```bash
git clone <remote> ~/wiki-<name>
python3 <skill>/scripts/wiki-tool.py --wiki ~/wiki-<name> register
python3 <skill>/scripts/wiki-tool.py --wiki ~/wiki-<name> hook install
```

The user only needs to say "download my wiki-<name> from GitHub to this computer and make it the
default"; you do the rest. If git cannot reach the remote yet (no login on this machine), say so
plainly and walk them through signing in, rather than printing SSH key instructions.

## Hooks

```bash
python3 <skill>/scripts/wiki-tool.py --wiki <path> hook install            # pre-commit in the wiki
python3 <skill>/scripts/wiki-tool.py hook install --bare /srv/repos/wiki.git # pre-receive on a server
```

Hosted services usually do not allow custom server hooks; then install the pre-commit hook in
every clone. A local hook can be skipped with
`git commit --no-verify` — never do that.

The pre-commit hook refuses two things: plaintext secrets, and a commit that leaves the wiki broken for
whoever pulls it (a link to a page that is not in the commit, a page no index lists, a missing required
key). It judges what is being committed, so a page that exists only in this folder does not hide a broken
link, and it only counts problems that were there before. When it refuses, do what the line under each
problem says and commit again. `check` says when a clone has no hook or an old one.

The generated hook is self-contained: it embeds the leak scan and the page check and reads `leak_patterns` /
`leak_exempt_paths` from the `SCHEMA.md` being committed, so it keeps working on a server where the
skill is not installed. `hook install` replaces a hook this tool wrote. Somebody else's hook is never
overwritten silently: the new one is written beside it as `<hook>.llm-wiki-ytplus` unless `--force`
(which keeps the old one as `.bak`).

`log.md` is append-only, so two clones appending at the same time would conflict on every
concurrent write. `init` writes `.gitattributes` with `log.md merge=union`: git then keeps both
sides' lines automatically. Add that line to existing wikis too.

## When a push is rejected

A non-fast-forward rejection means another clone wrote first: pull, re-read the pages you touched,
re-apply your change, push again. If SCHEMA's `requires_skill` is newer than your skill, read but
do not write.

## The wiki lives on a server, the human on a laptop

Decide how the human reads it before scaffolding.

| Channel | Setup | Trade-off |
|---|---|---|
| Git + local editor (default) | bare repo on the server; `git clone ssh://…` on the laptop | versioned, nothing exposed publicly |
| SFTP / sshfs | point a file client at the wiki folder | no history, easy to overwrite each other |
| Browser editor | filebrowser / code-server on the server | needs a port and authentication |
| Agent only | the human asks, the agent edits | slow for bulk reading |

Check what you are on: `echo $DISPLAY` (empty on servers), `ls /.dockerenv` (container),
`findmnt -T "$WIKI"` (shows the host-side path behind a bind mount — the path the human needs).

Containers write as their own uid. If the host user cannot read the repo, grant access with ACLs
(`setfacl -R -m u:<user>:rwx …` plus `-d` for defaults), not `chown`, which breaks the agent's
writes.

Give clone commands with the target in a variable (`export VPS="user@host"; git clone
"ssh://$VPS/path/wiki.git"`): a credential-shaped URL written into a file can be masked by secret
scrubbers and then fails for the user.
