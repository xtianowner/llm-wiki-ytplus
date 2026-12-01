# Sensitive data

The wiki is plain text in git: it gets cloned to other machines and read by other agents. A value
written into it multiplies; rotating it later means hunting every copy. So pages hold pointers.

## Three tiers

| Tier | Template flag | The page holds | Example |
|---|---|---|---|
| Plain | none | the value | server IP, office address |
| Masked | `@mask` | a masked value, enough to tell records apart | `138****1234`, ID `****1234`, `a***@gmail.com` |
| Pointer | `@ref` | where the real value lives | `env:VPS_HK01_PW`, `1password:infra/hk01`, `keychain:hk01`, `crm:client#1024` |

`check` flags a `@mask` field without `*`, a `@ref` field that is not `scheme:…`, and known secret
shapes anywhere (private keys, `password=`, `sk-…`, GitHub/Slack tokens, JWT, AWS/Google keys,
plus SCHEMA `leak_patterns`). Reports show a 12-character prefix only — never echo a value.

## The user decides

These are defaults. If the user explicitly says a field or folder may hold plaintext (for example
their own low-value passwords), record it in SCHEMA (`plain_fields` / `leak_exempt_paths`, with
the date) and follow it. If they allow secrets in the whole wiki — typical for a private repo only
they can read — set `secrets_policy: warn`: values may be written, `check` still lists them, hooks no
longer reject. Never relax on your own, and never copy such a wiki's content into anything public.

## Where values can live (pick what the runtime offers)

| Channel | Pointer | Good for |
|---|---|---|
| SSH key files | `ssh-key:~/.ssh/id_ed25519_hk01` | server logins — no value to leak at all |
| `.env` of the agent runtime | `env:NAME` | tokens scripts need |
| OS keychain | `keychain:<service>` | single-machine use |
| 1Password / Bitwarden | `1password:vault/item/field`, `bw:<item>` | many machines, teams, audit |
| Agent-specific vaults (e.g. Hermes `vault`) | `vault:<handle>` | web logins filled by the agent |
| Another system of record | `crm:…`, `erp:…` | client data that already has a home |

## If a value leaked

1. Rotate it first (new password / new key). Once it was in a chat or a commit, assume it is known.
2. Replace the value on the page with a pointer.
3. If it reached git history or chat logs, clean those per the tool's own procedure.
4. Log `## [date] update | credential moved to pointer` — what was rotated, never the value.
