#!/usr/bin/env python3
"""Install or update the llm-wiki-ytplus skill. Stdlib only, Python 3.8+, any OS.

    python3 install.py                          # core into every agent tool found (Claude Code, Codex, Hermes)
    python3 install.py --target claude          # one tool; repeat --target for several
    python3 install.py --target ~/my/skills     # any skills directory
    python3 install.py --with personal-it       # also the personal-IT example pack
    python3 install.py --with douyin-open-cli   # also a recommended skill (references/recommended-skills.md)
    python3 install.py --name llm-wiki          # install under another name
    python3 install.py --dry-run                # show what would happen
    python3 install.py --uninstall --target claude

Updating is the same command. Your own changes are respected: files you edited are backed up to
~/.llm-wiki-ytplus/backups/ before being replaced (outside every skills folder, so a backup is never
loaded as a second skill), and files you added are never touched.

Recommended skills are other people's skills we tried and found worth adding next to a wiki. They are
installed with their publisher's own official installer, never copied into this repository.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

PRODUCT = "llm-wiki-ytplus"
SRC = Path(__file__).resolve().parent
MANIFEST = ".install.json"
CORE = ["SKILL.md", "LICENSE", "references", "scripts/wiki-tool.py"]
MODULES = {"personal-it": ["examples/personal-it"]}
# Recommended skills: what the official installer is and where it puts the skill. Why each one is on the
# list, what it can do and what it touches: references/recommended-skills.md.
RECOMMENDED = {
    "douyin-open-cli": {
        "installer": "https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh",
        "guide": "https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md",
        "binary": Path.home() / ".local" / "bin" / "douyin-open-cli",
        "skill": Path.home() / ".agents" / "skills" / "douyin-open-cli",
        "after": "log in: tell your agent \"log in to Douyin\" (it shows a QR code to scan with the Douyin app)",
    },
}
BACKUPS = Path(os.environ.get("LLM_WIKI_YTPLUS_BACKUPS", Path.home() / ".llm-wiki-ytplus" / "backups"))


def tool_dirs() -> dict:
    home = Path.home()
    return {
        "claude": Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude")) / "skills",
        "codex": Path(os.environ.get("CODEX_HOME", home / ".codex")) / "skills",
        "hermes": Path(os.environ.get("HERMES_HOME", home / ".hermes")) / "skills" / "research",
    }


def unique_backup(label: str) -> Path:
    """A fresh folder under BACKUPS; several targets with the same skill name may back up in one second."""
    base = BACKUPS / f"{label}-{dt.datetime.now():%Y%m%d-%H%M%S}"
    path, n = base, 2
    while path.exists():
        path, n = base.with_name(f"{base.name}-{n}"), n + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def version() -> str:
    m = re.search(r"^version:\s*(\S+)", (SRC / "SKILL.md").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "0"


def package_files(modules) -> list:
    out = []
    for entry in CORE + [p for m in modules for p in MODULES[m]]:
        path = SRC / entry
        if path.is_dir():
            out += [p for p in sorted(path.rglob("*")) if p.is_file() and "__pycache__" not in p.parts
                    and not p.name.startswith(".")]
        elif path.is_file():
            out.append(path)
        else:
            sys.exit(f"missing in source: {entry}")
    return out


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(src: Path, rel: str, name: str, description: str | None) -> bytes:
    data = src.read_bytes()
    if rel != "SKILL.md":
        return data
    text = data.decode("utf-8")
    text = re.sub(r"^name:\s*.*$", f"name: {name}", text, count=1, flags=re.M)
    if description:
        desc = description.replace('"', "'")
        text = re.sub(r"^description:\s*.*$", f'description: "{desc}"', text, count=1, flags=re.M)
    return text.encode("utf-8")


def install(dest: Path, args) -> None:
    files = package_files(args.with_modules)
    new = {str(p.relative_to(SRC)).replace(os.sep, "/"): render(p, str(p.relative_to(SRC)).replace(os.sep, "/"),
                                                                 args.name, args.description) for p in files}
    old_manifest = {}
    if (dest / MANIFEST).exists():
        old_manifest = json.loads((dest / MANIFEST).read_text(encoding="utf-8")).get("files", {})
    edited = [rel for rel, h in old_manifest.items() if (dest / rel).is_file() and sha(dest / rel) != h]
    unknown_install = dest.exists() and not old_manifest and any(dest.iterdir())
    stale = [rel for rel in old_manifest if rel not in new and rel not in edited and (dest / rel).exists()]
    action = "update" if dest.exists() else "install"
    print(f"{action} {PRODUCT} {version()} as '{args.name}' -> {dest}")
    if edited:
        print(f"  you edited {len(edited)} file(s): {', '.join(edited)}")
    if unknown_install:
        print("  existing folder was not installed by this script")
    if args.dry_run:
        print(f"  would write {len(new)} file(s), remove {len(stale)} stale file(s)"
              + (", back up the current folder first" if edited or unknown_install else ""))
        return
    if edited or unknown_install:
        backup = unique_backup(dest.name)
        shutil.copytree(dest, backup)
        print(f"  backup of the previous folder: {backup}  (merge your edits back from there if needed)")
    for rel in stale:
        (dest / rel).unlink()
    for rel, data in new.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    manifest = {"product": PRODUCT, "version": version(), "name": args.name, "modules": args.with_modules,
                "installed_at": dt.datetime.now().isoformat(timespec="seconds"),
                "files": {rel: hashlib.sha256(data).hexdigest() for rel, data in new.items()}}
    (dest / MANIFEST).write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  done: {len(new)} file(s)" + (f", removed {len(stale)} stale" if stale else ""))


def uninstall(dest: Path, args) -> None:
    if not dest.exists():
        print(f"nothing at {dest}")
        return
    manifest = json.loads((dest / MANIFEST).read_text(encoding="utf-8")) if (dest / MANIFEST).exists() else {}
    files = manifest.get("files", {})
    edited = [rel for rel, h in files.items() if (dest / rel).is_file() and sha(dest / rel) != h]
    extra = [str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file()
             and str(p.relative_to(dest)).replace(os.sep, "/") not in files and p.name != MANIFEST]
    print(f"uninstall {dest}")
    if not manifest or edited or extra:
        print("  folder has edits or files not installed by this script; moving it aside instead of deleting")
        if not args.dry_run:
            aside = unique_backup(f"{dest.name}-removed")
            shutil.move(str(dest), str(aside))
            print(f"  moved to {aside}")
        return
    if not args.dry_run:
        shutil.rmtree(dest)
        print("  removed")


def install_recommended(key: str, roots: list, args) -> None:
    """Run the publisher's installer once (it puts the skill in ~/.agents/skills, which Codex reads), then
    link the skill into the other tools' folders: Claude Code and Hermes do not read ~/.agents/skills."""
    r = RECOMMENDED[key]
    print(f"recommended skill {key} (official installer: {r['installer']})")
    if os.name == "nt":
        print(f"  on Windows follow the official guide, or give your agent this link: {r['guide']}")
        return
    if r["binary"].exists() and r["skill"].is_dir():
        print(f"  already installed ({r['binary']}); it updates itself")
    elif args.dry_run:
        print(f"  would download and run the official installer")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "install.sh"
            urllib.request.urlretrieve(r["installer"], script)
            sys.stdout.flush()   # keep our lines before the installer's own output
            if subprocess.run(["sh", str(script)]).returncode != 0:
                print(f"  the official installer failed; see {r['guide']}")
                return
    codex = tool_dirs()["codex"]
    for root in roots:
        link = root / key
        if root.resolve() == r["skill"].parent.resolve() or root == codex:
            continue   # the skill already lives here, or the tool also reads ~/.agents/skills (a link would load it twice)
        if link.exists() or link.is_symlink():
            print(f"  {link} already exists; left as is")
        elif args.dry_run:
            print(f"  would link {link} -> {r['skill']}")
        else:
            root.mkdir(parents=True, exist_ok=True)
            link.symlink_to(r["skill"], target_is_directory=True)
            print(f"  linked {link} -> {r['skill']}")
    if not args.dry_run:
        print(f"  next: {r['after']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=f"install / update / remove the {PRODUCT} skill")
    ap.add_argument("--target", action="append", default=[],
                    help="claude | codex | hermes | a skills directory; repeatable (default: every tool found)")
    ap.add_argument("--name", default=PRODUCT, help=f"installed skill name (default {PRODUCT})")
    ap.add_argument("--description", help="replace the skill description (e.g. mention where your wiki lives)")
    ap.add_argument("--with", dest="with_modules", action="append", default=[],
                    choices=sorted(MODULES) + sorted(RECOMMENDED),
                    help="optional module or recommended skill (references/recommended-skills.md); repeatable")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    args = ap.parse_args()
    recommended = [m for m in args.with_modules if m in RECOMMENDED]
    args.with_modules = [m for m in args.with_modules if m in MODULES]
    if not re.match(r"^[a-z0-9][a-z0-9._-]{0,63}$", args.name):
        sys.exit("--name: lowercase letters, digits, '.', '_' or '-', at most 64 characters")

    known = tool_dirs()
    if args.target:
        roots = [known[t] if t in known else Path(t).expanduser() for t in args.target]
    else:
        # a tool counts as present when its home folder exists (~/.claude, ~/.codex, ~/.hermes)
        roots = [d for t, d in known.items() if (d.parent if t != "hermes" else d.parent.parent).exists()]
        if not roots:
            sys.exit("no Claude Code / Codex / Hermes folder found; pass --target <skills directory>")
    for root in roots:
        dest = root / args.name
        (uninstall if args.uninstall else install)(dest, args)
    if not args.uninstall:
        for key in recommended:
            install_recommended(key, roots, args)
    if not args.uninstall and not args.dry_run:
        print("\nnext: ask your agent to \"start a wiki\" (first use runs a short interview), "
              "or point WIKI_PATH at an existing one.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
