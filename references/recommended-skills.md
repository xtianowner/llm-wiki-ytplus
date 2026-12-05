# Recommended skills

Other people's skills we tried and found worth adding next to a wiki: most bring in sources (your
videos, recordings, chats) that the wiki then files. Each comes from its publisher's own installer and
updates on its own; nothing here is copied into this repository.

Install one: `python3 install.py --with <name>` (also links it into Claude Code, which does not read
`~/.agents/skills`), or give your agent the publisher's guide link below. Offer these to the user when
their need matches; install only the ones they say yes to.

## How a skill gets on this list

1. The user found it useful in real work, and says to add it.
2. It comes from its publisher (an official account or repository), not a repackaged copy.
3. We read its installer before running it, and wrote down below what it can do and what it touches.
4. We tested it on a real account or machine, and dated the test. Re-test when the publisher ships
   a big change; drop it from the list when it stops being worth installing.
5. Adding one: a section here, an entry in `RECOMMENDED` in `install.py`, a test, a CHANGELOG line.

## douyin-open-cli — Douyin (TikTok China) official CLI

- **Publisher:** Douyin Open Platform (ByteDance). Guide:
  <https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md>
- **Tested:** 2026-12-05, version 1.0.12, macOS, a personal account.
- **What it does now:** list your own videos, get a video's transcript, list your favorites. News at
  launch (2026-12-03) also listed search, publishing, comments and AI avatars; 1.0.12 removed them and
  the platform answers "API offline". Run `douyin-open-cli --help` for what the installed version has.
- **With a wiki:** save your videos' transcripts under `raw/`, then ingest them like any source (what
  you said, which topics worked).
- **Touches:** your Douyin account, after you scan a QR code in the Douyin app (personal accounts only).
  The login is kept in the system keychain on macOS and refreshes itself. Installs
  `~/.local/bin/douyin-open-cli` and `~/.agents/skills/douyin-open-cli`; checks for a new version once
  a day and updates itself. Its installer verifies the download's checksum.
