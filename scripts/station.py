#!/usr/bin/env python3
"""station — use one export of a wiki on a machine you do not own (a work computer), and leave
nothing behind when you go.

Everything lives under one root folder: the export's clone, the agent tools' config and session
history (CLAUDE_CONFIG_DIR, CODEX_HOME), shell and REPL history, the tmux setup, a key for the
export's repository. `bin/sj` opens a tmux session with all of that set, so agents started there read
the export, know the user's preferences, and write their history inside the root. `uninstall` stops
the session, deletes the root and what `footprint.json` lists, then checks: every file changed since
setup is searched for the canary written into the agents' instructions and for lines of the export.

Stdlib only, Python 3.8+. macOS and Linux (bash + tmux); on Windows use WSL.

    station.py setup --root ~/.work.noindex --repo URL --name work [--start-dir DIR]
                     [--token-stdin | --ssh-key PATH]   # HTTPS token (read from stdin) or an SSH key
    station.py uninstall --root ~/.work.noindex [--yes]
    station.py verify --since ISO-TIME --token TOKEN [--root DIR] [--lines FILE]
    station.py status --root ~/.work.noindex
    station.py refresh --root ~/.work.noindex       # bin/sj runs it: instructions follow the export

`bin/sj` pulls the export and rebuilds the agents' instructions from it on every start, so a change to
the preferences page reaches the next session; notes for this machine alone go in `ROOT/local.md` and
are appended. Agent hooks the export carries (`hooks/`, from `wiki-tool.py export --hooks`) are copied
to `ROOT/claude/hooks/export` and entered in Claude Code's settings there, kept up to date the same way.
Put wrappers of your own in `ROOT/bin`: it comes first on PATH.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
FOOTPRINT = "footprint.json"
MAX_SCAN_BYTES = 20 * 1024 * 1024


def run(*a, env=None, check=False, **kw):
    return subprocess.run([str(x) for x in a], capture_output=True, text=True, env=env, check=check, **kw)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def station_env(root: Path, name: str) -> dict:
    """The variables every process in the station gets."""
    return {
        "STATION_ROOT": str(root),
        "STATION_NAME": name,
        "WIKI_PATH": str(root / "wiki"),
        "LLM_WIKI_YTPLUS_HOME": str(root / "state"),
        "CLAUDE_CONFIG_DIR": str(root / "claude"),
        "CODEX_HOME": str(root / "codex"),
        # zsh reads its startup files from ZDOTDIR and keeps history there (macOS /etc/zshrc sets
        # HISTFILE=${ZDOTDIR:-$HOME}/.zsh_history, overriding the variable); bash honours HISTFILE
        "ZDOTDIR": str(root / "zsh"),
        "HISTFILE": str(root / "history" / "shell"),
        "PYTHON_HISTORY": str(root / "history" / "python"),
        "NODE_REPL_HISTORY": str(root / "history" / "node"),
        "LESSHISTFILE": str(root / "history" / "less"),
        # git: the station's own credentials only. The empty helper first clears the machine's helpers
        # (a keychain helper would otherwise keep a copy of the token outside the root).
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": "credential.helper", "GIT_CONFIG_VALUE_0": "",
        "GIT_CONFIG_KEY_1": "credential.helper",
        "GIT_CONFIG_VALUE_1": f"store --file={root / 'state' / 'git-credentials'}",
        "GIT_SSH_COMMAND": f"ssh -i {root / 'ssh' / 'id_ed25519'} -o IdentitiesOnly=yes "
                           f"-o UserKnownHostsFile={root / 'ssh' / 'known_hosts'} -o StrictHostKeyChecking=accept-new",
    }


LAUNCHER = """#!/bin/bash
# Open the station: a tmux session whose agents read only this export and keep their history here.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$(cat "$ROOT/state/name")"
export PATH="$ROOT/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
{exports}
# macOS: over SSH the login keychain is locked, and agent tools keep their logins there. Ask once.
KC="$HOME/Library/Keychains/login.keychain-db"
if [ "$(uname)" = Darwin ] && [ -n "$SSH_CONNECTION" ] && [ -f "$KC" ] && ! security show-keychain-info "$KC" >/dev/null 2>&1; then
  echo "agent logins are in the login keychain: type this Mac's login password to unlock it (not stored)"
  security unlock-keychain "$KC" || echo "(still locked: logins kept in the keychain will fail)"
fi
git -C "$WIKI_PATH" pull -q --ff-only >/dev/null 2>&1 || echo "(wiki not updated: offline or diverged)"
python3 "$ROOT/claude/skills/llm-wiki-ytplus/scripts/station.py" refresh --root "$ROOT" >/dev/null 2>&1 \\
  || echo "(agent instructions not rebuilt from the export)"
exec tmux -L "$NAME" -f "$ROOT/tmux.conf" new-session -A -s "$NAME" -c "{start}"
"""


ZSH_FILES = {".zshenv": None, ".zprofile": None, ".zlogin": None, ".zshrc": 'HISTFILE="$ZDOTDIR/.zsh_history"'}


KEYCHAIN_SERVICES = re.compile(r"Claude Code|codex|openai", re.I)


def keychain_services() -> set:
    """macOS login keychain services an agent tool may add when you log in from the station
    (Claude Code keeps its login there, outside CLAUDE_CONFIG_DIR). Names only, no secrets read."""
    if sys.platform != "darwin" or not shutil.which("security"):
        return set()
    out = run("security", "dump-keychain").stdout
    return {m for m in re.findall(r'"svce"<blob>="([^"]*)"', out) if KEYCHAIN_SERVICES.search(m)}


def write_zdotdir(root: Path) -> None:
    """Startup files that load the user's own, then keep zsh history inside the root."""
    d = root / "zsh"
    d.mkdir(exist_ok=True)
    for name, tail in ZSH_FILES.items():
        body = f'[ -f "$HOME/{name}" ] && ZDOTDIR="$HOME" source "$HOME/{name}"\nZDOTDIR="{d}"\n'
        (d / name).write_text("# written by station.py\n" + body + (tail + "\n" if tail else ""), encoding="utf-8")


def write_launcher(root: Path, name: str, start: Path) -> None:
    env = station_env(root, name)
    exports = "\n".join(f'export {k}="{v}"' for k, v in env.items())
    (root / "bin").mkdir(exist_ok=True)
    sj = root / "bin" / "sj"
    sj.write_text(LAUNCHER.format(exports=exports, start=start), encoding="utf-8")
    sj.chmod(0o755)
    conf = ["# tmux for this station only (own socket: tmux -L " + name + ")",
            "set -g history-limit 50000", "set -g mouse on"]
    conf += [f'set-environment -g {k} "{v}"' for k, v in env.items()]
    (root / "tmux.conf").write_text("\n".join(conf) + "\n", encoding="utf-8")


LOCAL_NOTES = "local.md"


def pointer_text(root: Path, token: str) -> str:
    """What the agents read: the canary, the pointer built from the export (preferences included), then
    ROOT/local.md, notes for this machine alone."""
    tool = SKILL_DIR / "scripts" / "wiki-tool.py"
    env = {**os.environ, **station_env(root, "x")}
    r = run(sys.executable, tool, "--wiki", root / "wiki", "register", "--print", env=env)
    if r.returncode != 0:
        raise SystemExit(f"could not build the wiki pointer: {r.stdout}{r.stderr}")
    local = root / LOCAL_NOTES
    notes = local.read_text(encoding="utf-8").strip() if local.is_file() else ""
    return (f"<!-- station canary {token}: written by station.py; `station.py uninstall` removes this folder -->\n\n"
            + r.stdout.strip() + "\n" + ("\n\n" + notes + "\n" if notes else ""))


def write_instructions(root: Path, token: str) -> list:
    """Write the instructions for Claude Code and Codex; return the files that changed."""
    text, changed = pointer_text(root, token), []
    for f in (root / "claude" / "CLAUDE.md", root / "codex" / "AGENTS.md"):
        if not f.is_file() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
            changed.append(f)
    return changed


def install_hooks(root: Path) -> list:
    """Copy the export's agent hooks (`wiki/hooks/`: hooks.json + scripts) to ROOT/claude/hooks/export and
    enter them in ROOT/claude/settings.json, replacing what an earlier refresh entered; hooks you added
    there by hand stay. No hooks in the export: the ones entered before are taken out. Returns what changed."""
    src, dest = root / "wiki" / "hooks", root / "claude" / "hooks" / "export"
    spec = {}
    if (src / "hooks.json").is_file():
        spec = json.loads((src / "hooks.json").read_text(encoding="utf-8"))
        spec = spec.get("hooks", spec)
    changed = []
    files = {f.relative_to(src): f.read_bytes() for f in src.rglob("*") if f.is_file()} if spec else {}
    have = {f.relative_to(dest): f.read_bytes() for f in dest.rglob("*") if f.is_file()} if dest.is_dir() else {}
    if files != have:
        shutil.rmtree(dest, ignore_errors=True)
        for rel, data in files.items():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            (dest / rel).write_bytes(data)
            if data.startswith(b"#!"):
                (dest / rel).chmod(0o755)
        changed.append(dest)
    sf = root / "claude" / "settings.json"
    settings = json.loads(sf.read_text(encoding="utf-8")) if sf.is_file() else {}
    before = json.dumps(settings, sort_keys=True)
    ours = str(dest) + "/"
    hooks = settings.get("hooks", {})
    for event in list(hooks):
        hooks[event] = [g for g in hooks[event]
                        if not any(ours in str(h.get("command", "")) for h in g.get("hooks", []))]
    quoted = shlex.quote(str(dest))
    for event, groups in spec.items():
        for g in groups:
            g = json.loads(json.dumps(g))
            for h in g.get("hooks", []):
                if "command" in h:
                    h["command"] = h["command"].replace("$HOOKS", quoted)
            hooks.setdefault(event, []).append(g)
    hooks = {e: gs for e, gs in hooks.items() if gs}
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    if json.dumps(settings, sort_keys=True) != before:
        sf.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        changed.append(sf)
    return changed


def also_read(root: Path) -> list:
    """Instruction files of the machine's own that a station session reads too: Claude Code reads
    `.claude/CLAUDE.md` and `CLAUDE.md` in every folder above the working folder, home included, so with
    CLAUDE_CONFIG_DIR pointing into the station it still reads ~/.claude/CLAUDE.md."""
    home = Path.home()
    return [str(f) for f in (home / ".claude" / "CLAUDE.md", home / "CLAUDE.md")
            if f.is_file() and f.stat().st_size and root not in f.resolve().parents]


def install_skill(root: Path) -> list:
    out = []
    for tool in ("claude", "codex"):
        dest = root / tool / "skills"
        r = run(sys.executable, SKILL_DIR / "install.py", "--target", dest,
                env={**os.environ, "LLM_WIKI_YTPLUS_BACKUPS": str(root / "state" / "backups"),
                     "LLM_WIKI_YTPLUS_NO_UPDATE_CHECK": "1"})
        out.append(f"{tool}: {'ok' if r.returncode == 0 else 'failed ' + r.stderr.strip()[:200]}")
    return out


def cmd_setup(args) -> int:
    root = Path(args.root).expanduser().resolve()
    if root.exists() and any(root.iterdir()):
        print(f"{root} already exists and is not empty; refusing", file=sys.stderr)
        return 1
    start = Path(args.start_dir).expanduser().resolve() if args.start_dir else Path.home()
    token = "stn-" + secrets.token_hex(12)
    for d in ("state", "claude", "codex", "history", "ssh", "bin"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "state" / "name").write_text(args.name + "\n", encoding="utf-8")
    fp = {"name": args.name, "root": str(root), "setup_at": now_iso(), "token": token,
          "host": os.uname().nodename if hasattr(os, "uname") else "", "entries": [],
          "keychain_before": sorted(keychain_services())}
    repo_token = sys.stdin.readline().strip() if args.token_stdin else ""
    ssh_repo = bool(args.repo) and not re.match(r"^https?://", args.repo)
    if repo_token and args.repo:
        from urllib.parse import urlsplit
        u = urlsplit(args.repo)
        cred = root / "state" / "git-credentials"
        cred.write_text(f"{u.scheme}://station:{repo_token}@{u.netloc}\n", encoding="utf-8")
        cred.chmod(0o600)
        fp["repo_token_sha256"] = __import__("hashlib").sha256(repo_token.encode()).hexdigest()
    if args.ssh_key:
        shutil.copy2(Path(args.ssh_key).expanduser(), root / "ssh" / "id_ed25519")
        (root / "ssh" / "id_ed25519").chmod(0o600)
    elif ssh_repo:
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", f"station-{args.name}-{fp['host']}",
            "-f", root / "ssh" / "id_ed25519", check=True)
    env = {**os.environ, **station_env(root, args.name)}
    if args.repo:
        r = run("git", "clone", "-q", args.repo, root / "wiki", env=env)
        if r.returncode != 0:
            hint = ("add this key to the repository (read and write):\n"
                    + (root / "ssh" / "id_ed25519.pub").read_text(encoding="utf-8")) if ssh_repo else \
                "give a token with read and write on this repository only (--token-stdin)"
            print(f"clone failed: {r.stderr.strip()}\n{hint}", file=sys.stderr)
            return 1
        run("git", "-C", root / "wiki", "config", "user.name", f"station-{args.name}", env=env)
        run("git", "-C", root / "wiki", "config", "user.email", f"station-{args.name}@localhost", env=env)
    if (root / "wiki" / "SCHEMA.md").exists():
        write_instructions(root, token)
        install_hooks(root)
        for line in install_skill(root):
            print("skill " + line)
    write_zdotdir(root)
    write_launcher(root, args.name, start)
    if sys.platform == "darwin" and shutil.which("tmutil"):
        if run("tmutil", "addexclusion", root).returncode == 0:
            fp["entries"].append({"kind": "tm-exclusion", "path": str(root), "note": "sticky; leaves with the folder"})
    if not root.name.endswith(".noindex") and sys.platform == "darwin":
        print("note: a root not ending in .noindex is indexed by Spotlight", file=sys.stderr)
    (root / FOOTPRINT).write_text(json.dumps(fp, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    key = root / "ssh" / "id_ed25519.pub"
    print(f"station {args.name} ready at {root}\n  open it: {root / 'bin' / 'sj'}  (from another machine: "
          f"ssh -t <host> {root / 'bin' / 'sj'})\n"
          + (f"  public key for the export repository: {key.read_text(encoding='utf-8').strip()}\n" if key.exists() else "")
          + f"  canary: {token}")
    for f in also_read(root):
        print(f"note: sessions started under home also read {f}; rules there apply on top of the station's",
              file=sys.stderr)
    return 0


def fingerprint_lines(wiki: Path, per_page: int = 3) -> list:
    """Distinctive lines of the export, to look for in files changed since setup."""
    out = []
    if not wiki.is_dir():
        return out
    for p in sorted(wiki.rglob("*.md")):
        if ".git" in p.parts:
            continue
        lines = [l.strip() for l in p.read_text(encoding="utf-8", errors="replace").splitlines()]
        cand = [l for l in lines if len(l) >= 30 and not l.startswith(("#", "---", "|---", "<!--"))
                and ":" not in l[:20]]
        cand.sort(key=len, reverse=True)
        out += [c[:120] for c in cand[:per_page]]
    return sorted(set(out))


def scan_roots() -> list:
    """Home and the temp folders; $STATION_SCAN_ROOTS (path list) replaces them."""
    if os.environ.get("STATION_SCAN_ROOTS"):
        return [Path(x) for x in os.environ["STATION_SCAN_ROOTS"].split(os.pathsep) if x]
    roots = [Path.home()]
    for t in (os.environ.get("TMPDIR"), "/tmp", "/private/tmp", "/var/tmp"):
        if t and Path(t).is_dir() and Path(t).resolve() not in [r.resolve() for r in roots]:
            roots.append(Path(t))
    return roots


def verify(since: float, token: str, lines: list, root: Path | None, name: str = "", secret: str = "",
           keychain_before=None) -> list:
    """Files changed since `since` that hold the canary or an export line; plus leftovers."""
    found = []
    if root and root.exists():
        found.append(f"root still there: {root}")
    if name and shutil.which("tmux") and run("tmux", "-L", name, "has-session").returncode == 0:
        found.append(f"tmux server -L {name} still running")
    if keychain_before is not None:
        for svc in sorted(keychain_services() - set(keychain_before)):
            found.append(f"keychain item {svc!r} added after setup is still there")
    needles = [token] + ([secret] if secret else []) + lines
    skip = {".git", "node_modules"}
    t0, n_files = time.time(), 0
    for base in scan_roots():
        for dirpath, dirnames, filenames in os.walk(base, onerror=lambda e: None):
            dirnames[:] = [d for d in dirnames if d not in skip and not (root and Path(dirpath, d) == root)]
            for f in filenames:
                p = os.path.join(dirpath, f)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if st.st_mtime < since or st.st_size > MAX_SCAN_BYTES or not os.path.isfile(p):
                    continue
                n_files += 1
                try:
                    with open(p, "rb") as fh:
                        data = fh.read().decode("utf-8", errors="ignore")
                except OSError:
                    continue
                for nd in needles:
                    if nd and nd in data:
                        what = "the canary" if nd == token else "the repository token" if nd == secret \
                            else "a line of the export: " + nd[:50]
                        found.append(f"{p}: holds {what}")
                        break
    if sys.platform == "darwin" and shutil.which("mdfind"):
        r = run("mdfind", token)
        for p in r.stdout.splitlines():
            found.append(f"Spotlight still finds the canary in {p}")
    print(f"checked {n_files} file(s) changed since setup in {time.time() - t0:.0f}s "
          f"({', '.join(str(b) for b in scan_roots())})")
    return found


def cmd_uninstall(args) -> int:
    root = Path(args.root).expanduser().resolve()
    fpf = root / FOOTPRINT
    if not fpf.is_file():
        print(f"no {FOOTPRINT} in {root}; not a station", file=sys.stderr)
        return 2
    fp = json.loads(fpf.read_text(encoding="utf-8"))
    name, token = fp["name"], fp["token"]
    since = dt.datetime.fromisoformat(fp["setup_at"]).timestamp()
    lines = fingerprint_lines(root / "wiki")
    cred = root / "state" / "git-credentials"
    secret = cred.read_text(encoding="utf-8").strip().rsplit("@", 1)[0].rsplit(":", 1)[-1] if cred.is_file() else ""
    # without the list taken at setup, nothing in the keychain can be told apart: touch none of it
    added = sorted(keychain_services() - set(fp["keychain_before"])) if "keychain_before" in fp else []
    print(f"uninstall station {name} at {root}: tmux server, {len(fp['entries'])} footprint entr(ies), the folder"
          + (f"; keychain items added since setup: {', '.join(added)}" if added else ""))
    if not args.yes:
        if input("type the station name to go on: ").strip() != name:
            print("stopped")
            return 1
    if shutil.which("tmux"):
        run("tmux", "-L", name, "kill-server")
    r = run("pgrep", "-f", str(root))
    for pid in r.stdout.split():
        if pid.isdigit() and int(pid) != os.getpid():
            run("kill", pid)
    for svc in added + [e["service"] for e in fp["entries"] if e.get("kind") == "keychain"]:
        while run("security", "delete-generic-password", "-s", svc).returncode == 0:
            print(f"removed keychain item {svc!r} (added after setup)")
    shutil.rmtree(root, ignore_errors=True)
    found = verify(since, token, lines, root, name, secret, fp.get("keychain_before"))
    if found:
        print("left behind:\n  " + "\n  ".join(found))
        return 1
    print(f"clean: nothing of station {name} found (canary {token})")
    return 0


def cmd_refresh(args) -> int:
    root = Path(args.root).expanduser().resolve()
    fpf = root / FOOTPRINT
    if not fpf.is_file():
        print(f"no {FOOTPRINT} in {root}; not a station", file=sys.stderr)
        return 2
    if not (root / "wiki" / "SCHEMA.md").exists():
        print(f"no export at {root / 'wiki'}", file=sys.stderr)
        return 1
    changed = write_instructions(root, json.loads(fpf.read_text(encoding="utf-8"))["token"]) + install_hooks(root)
    print("rebuilt " + ", ".join(str(f) for f in changed) if changed else "instructions and hooks up to date")
    return 0


def cmd_verify(args) -> int:
    since = dt.datetime.fromisoformat(args.since).timestamp()
    lines = Path(args.lines).read_text(encoding="utf-8").splitlines() if args.lines else []
    found = verify(since, args.token, lines, Path(args.root).expanduser().resolve() if args.root else None)
    print("left behind:\n  " + "\n  ".join(found) if found else "clean")
    return 1 if found else 0


def cmd_status(args) -> int:
    root = Path(args.root).expanduser().resolve()
    fpf = root / FOOTPRINT
    if not fpf.is_file():
        print(f"no station at {root}")
        return 1
    fp = json.loads(fpf.read_text(encoding="utf-8"))
    size = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    print(json.dumps({**fp, "size_mb": round(size / 1e6, 1), "also_read_by_sessions": also_read(root)},
                     indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="station.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup")
    p.add_argument("--root", required=True)
    p.add_argument("--repo", help="the export's git repository")
    p.add_argument("--name", required=True)
    p.add_argument("--start-dir", help="where new tmux windows open (default: home)")
    p.add_argument("--ssh-key", help="use this private key for an SSH repository instead of a new one")
    p.add_argument("--token-stdin", action="store_true",
                   help="read an HTTPS token for the repository from stdin (keep it out of the command line); "
                        "give one limited to this repository")
    p.set_defaults(func=cmd_setup)
    p = sub.add_parser("uninstall")
    p.add_argument("--root", required=True)
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=cmd_uninstall)
    p = sub.add_parser("verify")
    p.add_argument("--since", required=True)
    p.add_argument("--token", required=True)
    p.add_argument("--root")
    p.add_argument("--lines", help="file with export lines to look for, one per line")
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("status")
    p.add_argument("--root", required=True)
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("refresh", help="rebuild the agents' instructions and hooks from the export and ROOT/local.md")
    p.add_argument("--root", required=True)
    p.set_defaults(func=cmd_refresh)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
