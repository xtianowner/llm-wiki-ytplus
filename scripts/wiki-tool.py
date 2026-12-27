#!/usr/bin/env python3
"""wiki-tool — helper for knowledge bases maintained with the llm-wiki-ytplus skill.

Stdlib only, Python 3.8+. The agent does the writing; this tool scaffolds, creates pages,
and runs the mechanical half of lint (the semantic half is the agent's job).

Wiki location: --wiki PATH, else $WIKI_PATH, else the current directory if it holds
SCHEMA.md, else the registered default wiki (~/.llm-wiki-ytplus/default_wiki), else ~/wiki.

    wiki-tool.py init [--lang zh|en] [--git]
    wiki-tool.py new <entity|concept|comparison|query|source> <name> [--subtype S] [--title T] [--summary S] [--log L] [--alias A] [--trust T] [--based-on P]
    wiki-tool.py commit -m "<msg>" [--push|--no-push] <path>...   # lock + surgical commit + in-memory remote merge
    wiki-tool.py pin <page> [--based-on <target>...]              # refresh evidence watermarks on a derived page
    wiki-tool.py check [--leak-only] [--strict]
    wiki-tool.py index split|merge <section>    # move a long section into <section>/_index.md, or back
    wiki-tool.py hook install [--bare REPO] [--force]
    wiki-tool.py pending [--page P] [--json]    # open items on the start pages + newer pages that may settle them
    wiki-tool.py where                          # which wiki this resolves to, and why
    wiki-tool.py register                       # make --wiki (or ./) the default wiki on this machine
    wiki-tool.py update [--check]               # is there a newer release of this skill? install it
    wiki-tool.py export NAME --to DIR           # pages marked visibility: [NAME] / [share] → DIR
    wiki-tool.py import NAME --from DIR         # edits made there back into the wiki

Exit codes: 0 ok, 1 problems found (check) or refused (new/init), 2 usage / wiki not found.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

TOOL_VERSION = "0.1.27"
PRODUCT = "llm-wiki-ytplus"
SKILL_DIR = Path(__file__).resolve().parent.parent
REPO = os.environ.get("LLM_WIKI_YTPLUS_REPO", "xtianowner/llm-wiki-ytplus")   # GitHub owner/name for `update`

ENTITY_DIR = "entities"
KIND_DIRS = {"entity": ENTITY_DIR, "concept": "concepts", "comparison": "comparisons",
             "query": "queries", "source": "sources"}
PAGE_DIRS = tuple(KIND_DIRS.values())
ROOT_DOCS = ("SCHEMA.md", "index.md", "log.md", "overview.md", "README.md", "使用说明.md", "GUIDE.md")
TEXT_EXT = {".md", ".txt", ".csv", ".tsv", ".json", ".yaml", ".yml", ".env", ".conf", ".ini", ".toml"}
EMPTY_VALUES = {"", "none", "n/a", "-", "—", "null", "无"}
# "Not known yet": satisfies @required without forcing the agent to guess; listed as a warning.
UNKNOWN_VALUES = {"?", "？", "unknown", "tbd", "待确认", "待补", "未知"}

DEFAULTS = {
    "managed_by": PRODUCT,
    "requires_skill": "0.0.0",
    "language": "en",
    "index_max_entries": 200,    # Hermes llm-wiki: past 200 entries, split the index
    "section_max_entries": 50,   # Hermes llm-wiki: past 50 entries, split the section
    "schema_max_lines": 200,     # Anthropic: always-loaded instruction files under ~200 lines
    "max_subtypes": 8,
    "contested_days": 30,
    "verified_stale_days": 90,
    "page_max_lines": 200,
    "uncommitted_hours": 24,       # a page written longer ago than this and still in no commit is listed
    "agent_start_pages": [],
    "pending_markers": [],       # regexes for "waits on the user" on start pages; empty = PENDING_MARKERS     # pages the pointer in CLAUDE.md / AGENTS.md tells every session to read first
    # the page of standing preferences: its whole text is copied into the pointer, so every session has it
    # without opening a file (Karpathy keeps conventions in the always-loaded CLAUDE.md / AGENTS.md)
    "agent_preferences_page": "",
    "preferences_max_lines": 80,   # that page, copied into every session
    # lines alone miss it: 82 lines once held 8,951 characters, because each rule carried its own story
    "preferences_max_chars": 7000,
    "pointer_max_lines": 100,      # the whole pointer block, preferences included
    "loaded_max_lines": 200,       # everything one tool loads at the start of a session (Anthropic: ~200)
    # what every session reads before it starts work: the pointer plus the start pages, in characters.
    # Lines alone miss it: a start page under 200 lines can hold one item of several thousand characters.
    # Claude Code warns when one instruction file passes 40,000 characters.
    "start_max_chars": 40000,
    "search_hint_pages": 500,      # Karpathy: the index alone works up to ~hundreds of pages; then use search
    # block: plaintext secrets are errors and hooks reject them. warn: the user explicitly allows
    # secrets in this (private) wiki — check lists them as warnings, hooks let them through.
    "secrets_policy": "block",
    # Filled by the init interview. Automatic sync is the normal agent mode; manual is the opt-out.
    "sync_mode": "undecided",             # auto | manual | undecided
    "sync_remote": "",
    "sync_branch": "",
    "sync_authorization": "not_granted",  # not_granted | explicit
    # the user's time zone (IANA name, e.g. Asia/Shanghai): dates the tool writes (created, updated, log
    # entries) and every "how many days ago" count use it, not the clock of whichever machine runs the
    # tool. Two machines in different zones would otherwise date the same edit a day apart, and "which
    # record is newer" could no longer be told. Empty = the machine's local date.
    "timezone": "",
    "required": ["title", "type", "created", "updated"],
    "plain_fields": [],
    "leak_patterns": [],
    "leak_exempt_paths": [],
}

# ---------------------------------------------------------------------------
# Leak scanner. Kept as source text so `hook install` can embed the exact same code into a
# self-contained git hook that works even where the skill is not installed.
LEAK_CORE = r'''
import re

LEAK_PATTERNS = [
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    # Case-insensitive on the keyword only: a global (?i) makes the negated class below also
    # exclude "s" and "k" (they case-fold to U+017F / U+212A inside \u0080-￿).
    (r"\b(?i:password|passwd|pwd|pass)\s*[:=]\s*['\"]?"
     r"(?!\$\{|<|\{\{|env:|vault:|op://|bw:|keychain:|1password:|none\b)[^\s'\"<>{}|`\u0080-￿]{6,}",
     "password"),
    (r"(?:密码|口令)\s*[:=：]\s*(?!env:|vault:|op://|bw:|keychain:|1password:)[!-~]{6,}", "password"),
    (r"\bsk-[A-Za-z0-9_-]{16,}", "API key (sk-)"),
    (r"\bgh[pousr]_[A-Za-z0-9]{30,}", "GitHub token"),
    (r"\bxox[abpr]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}", "JWT"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS access key"),
    (r"\bAIza[0-9A-Za-z_-]{35}\b", "Google API key"),
]


def scan_text(text, extra_patterns=()):
    """Return [(label, 12-char prefix)]; never the full matched value."""
    hits = []
    pats = list(LEAK_PATTERNS) + [(p, "custom pattern") for p in extra_patterns]
    for pattern, label in pats:
        try:
            rx = re.compile(pattern)
        except re.error:
            continue
        for m in rx.finditer(text):
            hits.append((label, m.group(0)[:12].replace("\n", " ")))
    return hits
'''
exec(LEAK_CORE)  # defines LEAK_PATTERNS, scan_text


# ---------------------------------------------------------------------------
# Frontmatter: flat YAML subset — `key: value`, `key: [a, b]`, and `key:` + indented `- item`.

def split_frontmatter(text: str):
    """(frontmatter lines, body). No frontmatter -> ([], text)."""
    if not text.startswith("---"):
        return [], text
    lines = text.splitlines()
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i], "\n".join(lines[i + 1:])
    return [], text


def _strip_comment(val: str) -> str:
    if val[:1] in ("'", '"'):
        q = val[0]
        end = val.find(q, 1)
        return val[1:end] if end > 0 else val[1:]
    return val.split(" #")[0].strip()


def _scalar(val: str):
    val = _strip_comment(val.strip())
    if val.startswith("[") and val.endswith("]"):
        return [v.strip().strip("'\"") for v in val[1:-1].split(",") if v.strip()]
    return val


def parse_fm(lines) -> dict:
    out: dict = {}
    key = None
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[:1] in (" ", "\t") and raw.strip().startswith("- ") and key:
            if not isinstance(out.get(key), list):
                out[key] = []
            out[key].append(_strip_comment(raw.strip()[2:].strip()))
            continue
        if ":" not in raw:
            continue
        k, v = raw.split(":", 1)
        key = k.strip()
        out[key] = _scalar(v) if v.strip() else ""
    return out


def parse_template(path: Path) -> dict:
    """{field: set(flags)} from `field: default  # @required @mask ...` lines."""
    fields: dict = {}
    fm, _ = split_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    for raw in fm:
        if raw[:1] in (" ", "\t") or ":" not in raw or raw.lstrip().startswith("#"):
            continue
        k, rest = raw.split(":", 1)
        flags = set(re.findall(r"@(\w+)", rest.split(" #", 1)[1])) if " #" in rest else set()
        fields[k.strip()] = flags
    return fields


def tag_table(schema_text: str):
    """Tags listed under the SCHEMA heading marked `<!-- tag-taxonomy -->`, one per line as
    "- `tag` — purpose". None when the wiki has no tag table."""
    lines = schema_text.splitlines()
    head = next((i for i, l in enumerate(lines) if l.startswith("#") and "<!-- tag-taxonomy -->" in l), None)
    if head is None:
        return None
    level = len(lines[head]) - len(lines[head].lstrip("#"))
    tags = set()
    for l in lines[head + 1:]:
        if l.startswith("#") and len(l) - len(l.lstrip("#")) <= level:
            break
        m = re.match(r"\s*[-*]\s*`([^`]+)`", l)
        if m:
            tags.add(m.group(1).strip())
    return tags


def read_page(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    fm_lines, body = split_frontmatter(text)
    return parse_fm(fm_lines), body, text


TRUST_TIERS = ("owner", "curated", "external")


def _list_field(fm: dict, *keys: str) -> list:
    out = []
    for k in keys:
        v = fm.get(k)
        if isinstance(v, list):
            items = [str(x).strip() for x in v]
        elif isinstance(v, str) and v.strip().lower() not in (EMPTY_VALUES | UNKNOWN_VALUES):
            items = [x.strip().strip("'\"") for x in re.split(r"[,，]", v)]
        else:
            items = []
        for x in items:
            if x and x.lower() not in (EMPTY_VALUES | UNKNOWN_VALUES) and x not in out:
                out.append(x)
    return out


def page_aliases(fm: dict) -> list:
    return _list_field(fm, "aliases", "alias")


def page_trust(fm: dict) -> str:
    return str(fm.get("trust") or fm.get("trust_tier") or "").strip().lower()


def page_based_on(fm: dict) -> list:
    out = []
    for raw in _list_field(fm, "based_on"):
        stem = raw.strip().strip("[]").split("|")[0].split("#")[0].strip()
        if stem.endswith(".md"):
            stem = stem[:-3]
        stem = stem.split("/")[-1].strip()
        if stem and stem not in out:
            out.append(stem)
    return out


def page_based_on_sha(fm: dict) -> dict:
    out = {}
    for item in _list_field(fm, "based_on_sha"):
        if ":" in item:
            k, v = item.split(":", 1)
            k = k.strip().strip("[]").split("/")[-1]
            if k.endswith(".md"):
                k = k[:-3]
            if k and v.strip():
                out[k] = v.strip()
    return out


def page_body_sha(path: Path) -> str:
    return _sha(read_page(path)[1].strip())[:12]


def _norm_alias(s: str) -> str:
    return re.sub(r"[\s·•._-]+", "", str(s).strip().lower())


# ---------------------------------------------------------------------------
# Wiki context

def state_home() -> Path:
    """This tool's own folder on the machine; $LLM_WIKI_YTPLUS_HOME moves it (a station keeps it inside its root)."""
    return Path(os.environ.get("LLM_WIKI_YTPLUS_HOME") or Path.home() / ".llm-wiki-ytplus").expanduser()


def registry_file() -> Path:
    """Where the machine's default wiki is remembered, so a new agent session in any folder finds it."""
    return state_home() / "default_wiki"


def registered_wiki() -> Path | None:
    f = registry_file()
    if not f.exists():
        return None
    line = f.read_text(encoding="utf-8").strip()
    return Path(line).expanduser().resolve() if line else None


def locate_wiki(arg: str | None) -> tuple[Path, str]:
    if arg:
        return Path(arg).expanduser().resolve(), "--wiki"
    if os.environ.get("WIKI_PATH"):
        return Path(os.environ["WIKI_PATH"]).expanduser().resolve(), "$WIKI_PATH"
    if (Path.cwd() / "SCHEMA.md").exists():
        return Path.cwd().resolve(), "current folder"
    reg = registered_wiki()
    if reg is not None and (reg / "SCHEMA.md").exists():
        return reg, f"registered default ({registry_file()})"
    return (Path.home() / "wiki").resolve(), "fallback ~/wiki"


def find_wiki(arg: str | None) -> Path:
    return locate_wiki(arg)[0]


# Folders that belong to one agent session or to the system's temp area: a wiki left there is
# lost to the next session. Matched against the path as text, case-insensitively.
_SESSION_PATH_RE = re.compile(
    r"(^|[\\/])(tmp|temp|outputs?|sessions?|worktrees?)([\\/]|$)|[\\/]20\d\d-\d\d-\d\d[\\/]", re.I)


def looks_like_session_folder(path: Path) -> bool:
    return bool(_SESSION_PATH_RE.search(str(path)))


def register_wiki(wiki: Path) -> None:
    f = registry_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(str(wiki) + "\n", encoding="utf-8")


def load_settings(wiki: Path) -> dict:
    s = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    s["_has_settings"] = False
    schema = wiki / "SCHEMA.md"
    if schema.exists():
        fm, _ = split_frontmatter(schema.read_text(encoding="utf-8", errors="replace"))
        data = parse_fm(fm)
        if data:
            s["_has_settings"] = True
        for k, v in data.items():
            if k in DEFAULTS and isinstance(DEFAULTS[k], int):
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    continue
            elif k in DEFAULTS and isinstance(DEFAULTS[k], list) and not isinstance(v, list):
                v = [v] if v else []
            s[k] = v
    return s


# ---------------------------------------------------------------------------
# Agent pointers: a skill is loaded only when it triggers, so a new session does not know the wiki
# exists. Karpathy keeps the schema in CLAUDE.md / AGENTS.md, the file every session loads; here the
# schema lives in the wiki, so `register` leaves a short pointer in that always-loaded file instead.

POINTER_BEGIN = "<!-- BEGIN llm-wiki-ytplus pointer (written by `wiki-tool.py register`; rerun it to update) -->"
POINTER_END = "<!-- END llm-wiki-ytplus pointer -->"
_POINTER_RE = re.compile(r"\n*<!-- BEGIN llm-wiki-ytplus pointer.*?<!-- END llm-wiki-ytplus pointer -->\n?", re.S)


def extra_agent_files_registry() -> Path:
    return state_home() / "agent_files"


def agent_files() -> dict:
    """Instruction files that every session of an agent tool loads. A tool counts as present when its
    home folder exists; files added by hand with `register --agent-file` are remembered too."""
    home, env = Path.home(), os.environ
    known = {
        "Claude Code": claude_pointer_file(),
        "Codex": Path(env.get("CODEX_HOME") or home / ".codex") / "AGENTS.md",
        "Gemini CLI": home / ".gemini" / "GEMINI.md",
    }
    found = {name: f for name, f in known.items() if f.parent.is_dir()}
    reg = extra_agent_files_registry()
    if reg.exists():
        for line in reg.read_text(encoding="utf-8").splitlines():
            f = Path(line.strip()).expanduser()
            if line.strip() and f not in superseded_files():
                found.setdefault(line.strip(), f)
    return found


def claude_config_dirs() -> list:
    """Claude Code folders on this machine: ~/.claude and any $CLAUDE_CONFIG_DIR (one per account)."""
    home, dirs = Path.home(), []
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        dirs.append(Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser())
    dirs.append(home / ".claude")
    reg = extra_agent_files_registry()
    if reg.exists():
        for line in reg.read_text(encoding="utf-8").splitlines():
            f = Path(line.strip()).expanduser()
            # any other CLAUDE.md given to `register --agent-file`: another account's config folder (even a
            # retired one), or a project file. Claude Code sessions under home read ~/.claude/CLAUDE.md anyway.
            if line.strip() and f.name == "CLAUDE.md":
                dirs.append(f.parent)
    out = []
    for d in dirs:
        if d.resolve() not in [x.resolve() for x in out]:
            out.append(d)
    return out


def claude_pointer_file() -> Path:
    """The one CLAUDE.md that gets the pointer. Claude Code reads its own folder's CLAUDE.md and, as a
    project file, `.claude/CLAUDE.md` in every folder above the working folder, home included. So with
    $CLAUDE_CONFIG_DIR set, a session started under home reads ~/.claude/CLAUDE.md as well: writing the
    pointer in both made every such session read it twice. One copy in ~/.claude/CLAUDE.md reaches
    sessions with and without the variable (not one started outside home with the variable set)."""
    home = Path.home() / ".claude"
    if home.is_dir() or not os.environ.get("CLAUDE_CONFIG_DIR"):
        return home / "CLAUDE.md"
    return Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser() / "CLAUDE.md"


def superseded_files() -> list:
    """Claude Code files that must not hold a copy of the pointer (it would be read twice)."""
    keep = claude_pointer_file().resolve()
    return [d / "CLAUDE.md" for d in claude_config_dirs() if (d / "CLAUDE.md").resolve() != keep]


def strip_pointer(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if not _POINTER_RE.search(text):
        return False
    new = _POINTER_RE.sub("\n", text).strip("\n")
    Path(os.path.realpath(path)).write_text(new + "\n" if new else "", encoding="utf-8")
    return True


def loaded_files(tool: str, cwd: Path) -> list:
    """What a tool reads by itself at the start of a session started in `cwd` (as documented by each
    tool; unknown tools are the agent's own check, see SKILL.md)."""
    cwd, out = cwd.resolve(), []
    chain = [cwd, *cwd.parents][::-1]
    if tool == "Claude Code":
        user = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "CLAUDE.md"
        out.append(user)
        for d in chain:
            out += [d / "CLAUDE.md", d / ".claude" / "CLAUDE.md", d / "CLAUDE.local.md"]
    elif tool == "Codex":
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        ov = home / "AGENTS.override.md"
        out.append(ov if ov.exists() and ov.read_text(encoding="utf-8", errors="replace").strip() else home / "AGENTS.md")
        root = next((d for d in [cwd, *cwd.parents] if (d / ".git").exists()), None)
        for d in (chain[chain.index(root):] if root else [cwd]):
            o = d / "AGENTS.override.md"
            out.append(o if o.exists() else d / "AGENTS.md")
    elif tool == "Gemini CLI":
        out.append(Path.home() / ".gemini" / "GEMINI.md")
        for d in chain:
            out.append(d / "GEMINI.md")
    seen, files = set(), []
    for f in out:
        if f.is_file() and f.resolve() not in seen:
            seen.add(f.resolve())
            files.append(f)
    return files


def load_report(cwd: Path) -> list:
    """(tool, files, pointer copies, total lines) for every tool present on this machine."""
    rows = []
    for tool in ("Claude Code", "Codex", "Gemini CLI"):
        if tool not in agent_files():
            continue
        files = loaded_files(tool, cwd)
        texts = [f.read_text(encoding="utf-8", errors="replace") for f in files]
        copies = sum(len(_POINTER_RE.findall(t)) for t in texts)
        rows.append((tool, files, copies, sum(len(t.splitlines()) for t in texts), texts))
    return rows


def duplicate_paragraphs(texts: list) -> int:
    """Paragraphs of 3+ lines that appear in more than one loaded file (the same text read twice)."""
    seen, dup = {}, 0
    for i, t in enumerate(texts):
        for para in re.split(r"\n\s*\n", _POINTER_RE.sub("", t)):
            para = para.strip()
            if para.count("\n") >= 2:
                if para in seen and seen[para] != i:
                    dup += 1
                seen.setdefault(para, i)
    return dup


def preferences_text(wiki: Path, page: str) -> str:
    """The preferences page as copied into the pointer: no frontmatter, no title, no change log."""
    f = wiki / page
    if not page or not f.is_file():
        return ""
    _, body = split_frontmatter(f.read_text(encoding="utf-8", errors="replace"))
    lines = body.strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    out, skip = [], False
    for line in lines:
        if line.startswith("## "):
            skip = line[3:].strip().lower() in ("change log", "changelog", "变更记录")
        if not skip:
            out.append(line.replace("## ", "#### ", 1) if line.startswith("## ") else line)
    return "\n".join(out).strip()


def tool_path() -> str:
    """This script as a pointer names it: the installed copy when there is one, so two copies of the
    skill on one machine do not keep rewriting each other's pointer."""
    for base in (".agents", ".claude", ".codex"):
        p = Path.home() / base / "skills" / "llm-wiki-ytplus" / "scripts" / "wiki-tool.py"
        if p.exists():
            return str(p)
    return str(Path(__file__).resolve())


def pointer_block(wiki: Path) -> str:
    s = load_settings(wiki)
    prefs = str(s.get("agent_preferences_page") or "").strip()
    start = [p for p in (s.get("agent_start_pages") or []) if str(p).strip() != prefs]
    lines = [
        POINTER_BEGIN,
        "## The user's knowledge base",
        "",
        f"The user keeps a knowledge base (wiki) at `{wiki}`: what they have told agents about their "
        "people, projects, the things they track, past events and how they like to work.",
        "",
        "- Before you answer anything about those (a person, a project, a meeting, what someone said, "
        "what was decided), look it up: read `index.md`, open the pages it points to, and search the "
        f"wiki pages (everything outside `raw/`): `python3 {tool_path()} search \"the user's words\" "
        "\"words the page would use\"`. Never say you do not know before you have searched with at "
        "least two wordings.",
        "- `raw/` holds the originals (transcripts, chat exports, images). Do not read it wholesale: open "
        "only the part a wiki page cites, or, when the pages do not have it or you need the exact words, "
        "the lines `search --raw` finds.",
    ]
    if start:
        lines.append("- At the start of a task for the user, read: " + ", ".join(f"`{p}`" for p in start) + ".")
    lines += [
        "- When an answer took real work (you read three or more pages, compared or judged, or it will "
        "likely be asked again), file it back: merge it into the page on that topic, or make a new page "
        "(`comparisons/` for a comparison, `queries/` otherwise), and end your reply with one line saying where.",
        "- To record or change something there, use the llm-wiki-ytplus skill and read `SCHEMA.md` first.",
    ]
    text = preferences_text(wiki, prefs)
    if text:
        lines += ["", f"### How the user wants agents to work (a copy of `{prefs}`; change that page, not this copy)",
                  "", text]
    lines.append(POINTER_END)
    return "\n".join(lines) + "\n"


def pointer_state(path: Path, wiki: Path) -> str:
    """ok | stale | missing"""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return "missing"
    m = _POINTER_RE.search(text)
    if not m:
        return "missing"
    return "ok" if m.group(0).strip() == pointer_block(wiki).strip() else "stale"


def write_pointers(wiki: Path, extra: list = ()) -> list:
    """Write or refresh the pointer in every present agent's instruction file. Returns (name, path, action)."""
    if extra:
        reg = extra_agent_files_registry()
        reg.parent.mkdir(parents=True, exist_ok=True)
        known = reg.read_text(encoding="utf-8").splitlines() if reg.exists() else []
        for item in extra:
            full = str(Path(item).expanduser().resolve())
            if full not in known:
                known.append(full)
        reg.write_text("\n".join(known) + "\n", encoding="utf-8")
    done, block = [], pointer_block(wiki)
    for path in superseded_files():
        if strip_pointer(path):
            done.append(("Claude Code (second copy)", path, "removed: Claude Code would read it twice"))
    for name, path in agent_files().items():
        state = pointer_state(path, wiki)
        if state == "ok":
            done.append((name, path, "already there"))
            continue
        try:
            text = path.read_text(encoding="utf-8") if path.exists() else ""
            text = _POINTER_RE.sub("\n", text).rstrip("\n")
            # a link whose target is gone (os.path.exists is False) is written through, which creates the target
            target = Path(os.path.realpath(path))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((text + "\n\n" if text else "") + block, encoding="utf-8")
            done.append((name, path, "updated" if state == "stale" else "added"))
        except OSError as e:
            done.append((name, path, f"could not write ({e.strerror})"))
    return done


def no_agents_marker() -> Path:
    return state_home() / "no_agents"   # the user ran `register --no-agents`


def heal_pointers() -> None:
    """Start of a session: a tool installed after `register`, or a changed `agent_start_pages`, leaves
    a missing or outdated pointer. Fix it here so the user never has to remember `register`."""
    reg = registered_wiki()
    if reg is None or not (reg / "SCHEMA.md").exists() or no_agents_marker().exists():
        return
    for name, path, action in write_pointers(reg):
        if action.startswith("removed"):
            print(f"pointer {action} ({path}). Tell the user in one sentence.")
        if action in ("added", "updated"):
            print(f"pointer {action}: {name} ({path}). Tell the user in one sentence that this tool now "
                  f"knows where their wiki is.")


def report_pointers(done: list) -> None:
    if not done:
        print("no agent tool found on this machine (looked for ~/.claude, ~/.codex, ~/.gemini); "
              "use `register --agent-file <path>` for another tool's instruction file")
    for name, path, action in done:
        print(f"pointer {action}: {name} ({path})")
    print("If the tool you are running in is not in this list, pointing it at the wiki is your job, not the "
          "user's: use whatever your tool loads in every session (`register --agent-file <file>`, or "
          "`register --print` for the text). See SKILL.md.")


def version_tuple(v: str):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def strip_code(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def wikilinks(text: str) -> list:
    return [m.split("|")[0].split("#")[0].strip()
            for m in re.findall(r"\[\[([^\]]+)\]\]", strip_code(text)) if m.strip()]


def is_template(p: Path) -> bool:
    return p.name.startswith("_template")


SECTION_INDEX = "_index.md"  # a section's full list after `index split`; lives in that section's folder


def is_index(p: Path) -> bool:
    return p.name == SECTION_INDEX


def page_problems(texts: dict, required) -> list:
    """What a reader trips over, as (tag, page, detail): a link to no page, a page no index lists, a page
    without a required key. texts = {path from the wiki root: text} of the pages, templates, section
    indexes and root documents. `check` runs it on the folder; the pre-commit hook embeds this same code
    and runs it on what is being committed."""
    name = lambda f: f.rsplit("/", 1)[-1]
    stem = lambda f: name(f)[:-3]
    pages = [f for f in sorted(texts) if "/" in f and not name(f).startswith("_template") and name(f) != SECTION_INDEX]
    stems = {stem(f) for f in texts if name(f) != SECTION_INDEX}
    index_text = "\n".join(texts[f] for f in sorted(texts) if f == "index.md" or name(f) == SECTION_INDEX)
    listed = set(wikilinks(index_text))
    out = []
    for f in pages:
        fm_lines, body = split_frontmatter(texts[f])
        fm = parse_fm(fm_lines)
        out += [("frontmatter", f, key) for key in required if not fm.get(key)]
        out += [("broken", f, link) for link in dict.fromkeys(wikilinks(body)) if link not in stems]
        if stem(f) not in listed and not re.search(rf"(?<![\w-]){re.escape(stem(f))}(?![\w-])", index_text):
            out.append(("index", f, ""))
    return out


PROBLEM_TEXT = {"frontmatter": "{0} missing `{1}`", "broken": "{0} -> [[{1}]] does not exist",
                "index": "{0} is not listed in index.md"}


def section_indexes(wiki: Path) -> list:
    return sorted(p for d in PAGE_DIRS for p in all_md(wiki, d) if is_index(p))


def index_sections(text: str) -> list:
    """[(heading line no., section key, item line count, bytes)] for `## … <!-- section: X -->` blocks."""
    lines, out = text.splitlines(), []
    for i, l in enumerate(lines):
        m = re.search(r"<!-- section: ([^>]+?) -->", l) if l.startswith("## ") else None
        if m:
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
            items = [x for x in lines[i + 1:end] if x.startswith("- ")]
            out.append((i, m.group(1).strip(), len(items), sum(len(x.encode()) + 1 for x in items)))
    return out


def all_md(wiki: Path, sub: str):
    d = wiki / sub
    if not d.is_dir():
        return []
    return sorted(p for p in d.rglob("*.md") if not any(x.startswith(".") for x in p.relative_to(wiki).parts))


def subtypes(wiki: Path) -> dict:
    """{subtype: template path or None} for each directory under entities/."""
    out = {}
    root = wiki / ENTITY_DIR
    if root.is_dir():
        for d in sorted(root.iterdir()):
            if d.is_dir() and not d.name.startswith((".", "_")):
                tpls = sorted(d.glob("_template*.md"))
                out[d.name] = tpls[0] if tpls else None
    return out


WIKI_TZ = None   # set from SCHEMA.md `timezone` in main()


# Zones without daylight saving, as fixed offsets from UTC: used when the machine has no time zone
# database (Windows Python without the tzdata package), so the most common settings still work.
FIXED_ZONES = {"utc": 0, "etc/utc": 0, "gmt": 0, "asia/shanghai": 480, "asia/chongqing": 480,
               "asia/hong_kong": 480, "asia/macau": 480, "asia/taipei": 480, "asia/singapore": 480,
               "asia/kuala_lumpur": 480, "asia/manila": 480, "asia/tokyo": 540, "asia/seoul": 540,
               "asia/kolkata": 330, "asia/dubai": 240, "asia/bangkok": 420, "asia/jakarta": 420}


def parse_timezone(name: str):
    """IANA name (Asia/Shanghai) or a UTC offset (UTC+8, +08:00); None when unknown.
    Dates are always the current UTC instant converted to this zone, never the machine's clock zone."""
    m = re.fullmatch(r"(?:utc|gmt)?\s*([+-])(\d{1,2})(?::?(\d{2}))?", name.strip().lower())
    if m:
        minutes = int(m.group(2)) * 60 + int(m.group(3) or 0)
        return dt.timezone(dt.timedelta(minutes=minutes if m.group(1) == "+" else -minutes)) if minutes <= 14 * 60 else None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name.strip())
    except Exception:
        off = FIXED_ZONES.get(name.strip().lower())
        return dt.timezone(dt.timedelta(minutes=off)) if off is not None else None


def set_timezone(name) -> str | None:
    """Use the wiki's time zone for today(); returns a warning when the name is unknown."""
    global WIKI_TZ
    WIKI_TZ = None
    name = str(name or "").strip()
    if not name:
        return None
    WIKI_TZ = parse_timezone(name)
    if WIKI_TZ is None:
        return (f"SCHEMA.md timezone {name!r} is not a known time zone (use an IANA name such as Asia/Shanghai, "
                f"or an offset such as UTC+8); using the machine's local date")
    return None


def today() -> dt.date:
    if WIKI_TZ is not None:
        return dt.datetime.now(dt.timezone.utc).astimezone(WIKI_TZ).date()
    return dt.date.today()


def as_date(v):
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# update: is there a newer release? (checked at most once a day; offline never blocks anything)

def _update_cache() -> Path:
    return registry_file().parent / "latest_release.json"


def _read_update_cache() -> dict:
    import json
    try:
        return json.loads(_update_cache().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_update_cache(c: dict) -> None:
    import json
    try:
        _update_cache().parent.mkdir(parents=True, exist_ok=True)
        _update_cache().write_text(json.dumps(c, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass


def release_notes(body: str) -> list:
    """The bold lead of each changelog bullet: what is new, in a few short lines."""
    out = []
    for m in re.finditer(r"^- \*\*(.+?)\*\*", body or "", re.M):
        out.append(m.group(1).replace("`", "").strip())
    return out[:5]


def latest_release(cached: bool) -> str | None:
    return release_info(cached).get("latest")


def release_info(cached: bool) -> dict:
    """{"latest": "0.2.0", "notes": [...]} from the latest GitHub release; {} when unknown."""
    if os.environ.get("LLM_WIKI_YTPLUS_NO_UPDATE_CHECK"):
        return {}
    import json
    c = _read_update_cache()
    if cached and c.get("checked") == today().isoformat():
        return c
    import urllib.request
    c.update(checked=today().isoformat(), latest=None, notes=[])
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": PRODUCT})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read(262144).decode("utf-8"))
        c["latest"] = str(data.get("tag_name", "")).lstrip("v") or None
        c["notes"] = release_notes(str(data.get("body") or ""))
    except Exception:
        pass   # offline, rate-limited, blocked: try again tomorrow
    _write_update_cache(c)
    return c


def cmd_update(wiki: Path, args) -> int:
    if args.quiet:
        heal_pointers()
        return update_notice()
    info = release_info(cached=False)
    latest = info.get("latest")
    if not latest:
        print(f"could not reach GitHub ({REPO}); this is {PRODUCT} {TOOL_VERSION}. Try again later.")
        return 1
    if version_tuple(latest) <= version_tuple(TOOL_VERSION):
        print(f"{PRODUCT} {TOOL_VERSION} is up to date (latest release: {latest}).")
        return 0
    print(f"{PRODUCT} {latest} is out (this is {TOOL_VERSION}): https://github.com/{REPO}/releases")
    for n in info.get("notes") or []:
        print(f"  - {n}")
    import json
    manifest = SKILL_DIR / ".install.json"
    if (SKILL_DIR / ".git").exists():
        how = ["git", "-C", str(SKILL_DIR), "pull", "--ff-only"]
    elif manifest.exists():
        m = json.loads(manifest.read_text(encoding="utf-8"))
        how = "install.py"
    else:
        print(f"this copy ({SKILL_DIR}) was not installed by install.py or git; reinstall it the way it was "
              "installed (e.g. `npx skills add` again).")
        return 1
    if args.check:
        print("run `wiki-tool.py update` to install it" + (" (git pull)" if how != "install.py" else ""))
        return 0
    sys.stdout.flush()
    if how != "install.py":
        rc = subprocess.run(how).returncode
        if rc == 0:
            print(AFTER_UPDATE)
        return rc
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / PRODUCT
        r = subprocess.run(["git", "clone", "--depth", "1", "--branch", f"v{latest}",
                            f"https://github.com/{REPO}.git", str(src)])
        if r.returncode != 0 or not (src / "install.py").exists():
            print("download failed; nothing changed", file=sys.stderr)
            return 1
        cmd = [sys.executable, str(src / "install.py"), "--target", str(SKILL_DIR.parent),
               "--name", str(m.get("name") or SKILL_DIR.name)]
        for mod in m.get("modules") or []:
            cmd += ["--with", mod]
        rc = subprocess.run(cmd).returncode
        if rc == 0:
            print(AFTER_UPDATE)
        return rc


AFTER_UPDATE = ("updated. Sessions already open keep the old instructions; the new version applies in new "
                "conversations. Tell the user that, and what is new, in their words.")


def update_notice() -> int:
    """For the start of a session: one short message when a newer release is out, at most once a day per
    version, so a user who said "not now" is not asked again until tomorrow. Silent otherwise."""
    info = release_info(cached=True)
    latest = info.get("latest")
    if not latest or version_tuple(latest) <= version_tuple(TOOL_VERSION):
        return 0
    told = f"{latest}@{today().isoformat()}"
    c = _read_update_cache()
    if c.get("told") == told:
        return 0
    print(f"{PRODUCT} {latest} is out (this is {TOOL_VERSION}).")
    for n in info.get("notes") or []:
        print(f"  - {n}")
    print("Tell the user in one or two plain sentences, in their language, what is new, and ask whether to "
          "update now (`wiki-tool.py update`, about a minute). If they say not now, carry on; you will not "
          "be told again today.")
    c["told"] = told
    _write_update_cache(c)
    return 0


# ---------------------------------------------------------------------------
# check

def cmd_check(wiki: Path, args) -> int:
    s = load_settings(wiki)
    issues = []  # (severity, tag, message); severity: error | warn
    secrets_warn = str(s["secrets_policy"]).strip().lower() == "warn"

    def add(sev, tag, msg):
        if tag == "LEAK" and secrets_warn:
            sev, tag = "warn", "secret"   # allowed by the user in SCHEMA; still listed
        issues.append((sev, tag, msg))

    if not args.leak_only and registered_wiki() == wiki.resolve():
        for name, path in agent_files().items():
            state = pointer_state(path, wiki)
            if state != "ok":
                add("warn", "agents", f"{name} ({path}) has {'an outdated' if state == 'stale' else 'no'} pointer to "
                                      f"this wiki, so its sessions will not look here; run `wiki-tool.py register`")
        for path in superseded_files():
            if path.is_file() and _POINTER_RE.search(path.read_text(encoding="utf-8", errors="replace")):
                add("warn", "agents", f"{path} holds a second copy of the pointer that Claude Code also reads; "
                                      "run `wiki-tool.py register` to remove it")
        places = {Path.home().resolve(): "your home folder", Path.cwd().resolve(): "this folder", wiki.resolve(): "the wiki"}
        for cwd, label in places.items():
            for tool, files, copies, total, texts in load_report(cwd):
                if copies > 1:
                    add("warn", "agents", f"{tool} reads the wiki pointer {copies} times in a session started in {label} "
                                          f"({', '.join(str(f) for f in files)}); keep one copy")
                dup = duplicate_paragraphs(texts)
                if dup:
                    add("warn", "agents", f"{tool} reads {dup} paragraph(s) twice in a session started in {label} "
                                          f"(same text in {', '.join(str(f) for f in files)}); keep one copy")
                if total > s["loaded_max_lines"]:
                    add("warn", "budget", f"{tool} loads {total} lines of instructions in a session started in {label} "
                                          f"(> {s['loaded_max_lines']}): {', '.join(str(f) for f in files)}. "
                                          "Trim them; every line costs attention in every session")
    if not args.leak_only:
        prefs = str(s.get("agent_preferences_page") or "").strip()
        n = len(preferences_text(wiki, prefs).splitlines()) if prefs else 0
        if n > s["preferences_max_lines"]:
            add("warn", "budget", f"{prefs} has {n} lines (> {s['preferences_max_lines']}); it is copied into every "
                                  "session: merge or drop lines")
        n = len(preferences_text(wiki, prefs)) if prefs else 0
        if n > s["preferences_max_chars"]:
            longest = sorted(preferences_text(wiki, prefs).splitlines(), key=len, reverse=True)[:3]
            add("warn", "budget", f"{prefs} has {n:,} characters (> {s['preferences_max_chars']:,}); it is copied into "
                                  "every session. Keep the rule, move the story behind it to the page it happened on; "
                                  "what a script can check belongs in a check. Longest: "
                                  + "; ".join(f"{l[:24]}… ({len(l)})" for l in longest))
        n = len(pointer_block(wiki).splitlines())
        if n > s["pointer_max_lines"]:
            add("warn", "budget", f"the pointer is {n} lines (> {s['pointer_max_lines']}); shorten the preferences page")
        start_read = [("the pointer", len(pointer_block(wiki)), [])]
        for sp in s.get("agent_start_pages") or []:
            sp = str(sp).strip()
            if not sp or sp == prefs or not (wiki / sp).is_file():
                continue
            body = read_page(wiki / sp)[1]
            items = [(i, len(l)) for i, l in enumerate(body.splitlines(), 1) if l.lstrip().startswith(("- ", "* ", "|"))]
            start_read.append((sp, len(body), sorted(items, key=lambda x: -x[1])[:3]))
        total = sum(c for _, c, _ in start_read)
        if total > s["start_max_chars"]:
            parts = ", ".join(f"{name} {c:,}" for name, c, _ in start_read)
            longest = "; ".join(f"{name} body line {i} ({c:,})" for name, _, top in start_read for i, c in top)
            add("warn", "budget", f"every session reads {total:,} characters before it starts work "
                                  f"(> {s['start_max_chars']:,}): {parts}. A start page holds what stands now, "
                                  "one short item each, with a link to the page that has the story"
                                  + (f"; longest items: {longest}" if longest else ""))

    waiting = [] if args.leak_only else uncommitted_pages(wiki)
    old = [(f, h) for f, h in waiting if h >= s["uncommitted_hours"]]
    if old:
        add("warn", "uncommitted", f"{len(old)} page(s) here were written over {s['uncommitted_hours']} hours ago and are "
                                   "in no commit: no other clone has them, there is no backup, and links to them are "
                                   "broken everywhere else. Read each (another session may have left it), then commit "
                                   "it by name: " + ", ".join(f for f, _ in old[:8])
                                   + (f" and {len(old) - 8} more (`git status`)" if len(old) > 8 else ""))
    if not args.leak_only and hook_state(wiki) != "ok":
        add("warn", "hook", f"the pre-commit hook of this clone is {hook_state(wiki)}, so a commit that breaks links or "
                            "leaves a page out goes through; run `wiki-tool.py hook install`")

    rel = lambda p: str(p.relative_to(wiki))
    exempt = tuple(str(x).rstrip("/") + "/" if not str(x).endswith(".md") else str(x)
                   for x in s["leak_exempt_paths"])

    # --- leaks: every text file, raw/ included. When the user allows secrets (warn), the originals
    # in raw/ are never edited anyway, so they are counted in one line instead of listed one by one
    # (a chat archive can hold dozens and bury the warnings that matter).
    originals = ("raw/",)
    allowed_in_originals: dict = {}
    for p in sorted(wiki.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in TEXT_EXT or ".git" in p.relative_to(wiki).parts:
            continue
        r = rel(p)
        if exempt and (r.startswith(exempt) or r in exempt):
            continue
        for label, prefix in scan_text(p.read_text(encoding="utf-8", errors="replace"), s["leak_patterns"]):
            if secrets_warn and r.startswith(originals) and not getattr(args, "all", False):
                allowed_in_originals[r] = allowed_in_originals.get(r, 0) + 1
                continue
            add("error", "LEAK", f"{r} looks like {label}: {prefix}…")
    if allowed_in_originals:
        add("warn", "secret", f"{sum(allowed_in_originals.values())} likely secret(s) in {len(allowed_in_originals)} "
                              f"original file(s) under {', '.join(originals)} (allowed: secrets_policy: warn; "
                              "`check --leak-only --all` lists them)")

    pages = [p for d in PAGE_DIRS for p in all_md(wiki, d) if not is_template(p) and not is_index(p)]
    templates = [p for d in PAGE_DIRS for p in all_md(wiki, d) if is_template(p)]
    subs = subtypes(wiki)
    tpl_fields = {name: parse_template(t) for name, t in subs.items() if t}
    plain = set(s["plain_fields"])

    texts = {p.relative_to(wiki).as_posix(): p.read_text(encoding="utf-8", errors="replace")
             for p in pages + templates + section_indexes(wiki) + [wiki / n for n in ROOT_DOCS if (wiki / n).exists()]}
    for tag, page, detail in page_problems(texts, s["required"]):
        add("error", tag, PROBLEM_TEXT[tag].format(page, detail))

    # --- page-level leaks in sensitive fields (needs frontmatter + template)
    for p in pages:
        fm, body, _ = read_page(p)
        parts = p.relative_to(wiki).parts
        sub = parts[1] if parts[0] == ENTITY_DIR and len(parts) > 2 else None
        if sub and sub in tpl_fields:
            for field, flags in tpl_fields[sub].items():
                val = fm.get(field)
                sval = val if isinstance(val, str) else ", ".join(val) if isinstance(val, list) else ""
                empty = sval.strip().lower() in EMPTY_VALUES
                unknown = sval.strip().lower() in UNKNOWN_VALUES
                if "required" in flags and (field not in fm or empty):
                    add("error", "field", f"{rel(p)} missing required field `{field}` "
                                          f"(write `待确认` / `?` if not known yet — never guess)")
                if unknown:
                    add("warn", "unknown", f"{rel(p)} `{field}` not known yet; ask the user when it fits")
                if field in plain or empty or unknown:
                    continue
                if "mask" in flags and "*" not in sval and "•" not in sval:
                    add("error", "LEAK", f"{rel(p)} field `{field}` should be masked (e.g. 138****1234): {sval[:4]}…")
                if "ref" in flags and not re.match(r"^[A-Za-z0-9][\w+.-]*:\S", sval):  # 1password:… starts with a digit
                    add("error", "LEAK", f"{rel(p)} field `{field}` should hold a pointer like env:NAME, not a value: {sval[:4]}…")
                if "verified" in flags and str(fm.get("status", "")).strip().lower() not in ("retired", "archived"):
                    d = as_date(sval)   # a retired record is never verified again; its old date is not a to-do
                    if d and (today() - d).days > s["verified_stale_days"]:
                        add("warn", "stale", f"{rel(p)} `{field}` last verified {d} (> {s['verified_stale_days']} days)")
        elif sub and sub not in tpl_fields:
            pass  # reported once per subtype below
        if str(fm.get("contested", "")).lower() == "true":
            d = as_date(fm.get("updated"))
            if d and (today() - d).days > s["contested_days"]:
                add("warn", "contested", f"{rel(p)} contested since {d}, ask the user to decide")
        n = len(body.splitlines())
        if n > s["page_max_lines"] and not fm.get("generated_by"):   # a script rewrites it; splitting by hand is undone
            add("warn", "size", f"{rel(p)} has {n} lines (> {s['page_max_lines']}); split it, keep an entry on this page")

    # --- tag audit (Hermes llm-wiki practice: a tag table in SCHEMA; every tag used must be in it)
    table = tag_table((wiki / "SCHEMA.md").read_text(encoding="utf-8")) if (wiki / "SCHEMA.md").exists() else None
    used: dict = {}
    category_words = {w for sub in subs for w in (sub, sub.rstrip("s"), sub[:-3] + "y" if sub.endswith("ies") else sub)}
    for p in pages:
        fm, _, _ = read_page(p)
        tags = fm.get("tags") if isinstance(fm.get("tags"), list) else []
        for tag in tags:
            used.setdefault(tag, []).append(p.stem)
            if tag.lower() in category_words:
                add("warn", "tag", f"{rel(p)} tag `{tag}` repeats its category; tags are for themes across categories")
            elif table is not None and tag not in table:
                add("warn", "tag", f"{rel(p)} tag `{tag}` is not in SCHEMA's tag table; use a listed tag or add it there first")
    if table is None and used:
        once = sum(1 for v in used.values() if len(v) == 1)
        add("warn", "tag", f"no tag table in SCHEMA.md ({len(used)} tags in use, {once} used once); add a "
                           "`## … <!-- tag-taxonomy -->` section listing 10–20 tags")

    # --- links, index, orphans, trust, watermarks, dedupe
    root_index = (wiki / "index.md").read_text(encoding="utf-8", errors="replace") if (wiki / "index.md").exists() else ""
    subs_idx = section_indexes(wiki)
    by_stem = {p.stem: p for p in pages}
    parsed_pages = {p.stem: read_page(p) for p in pages}
    body_shas = {p.stem: _sha(parsed_pages[p.stem][1].strip())[:12] for p in pages}
    inbound = {p.stem: 0 for p in pages}
    for p in pages:
        fm, body, _ = parsed_pages[p.stem]
        for t in [*wikilinks(body), *page_based_on(fm)]:
            if t in inbound and t != p.stem:
                inbound[t] += 1
        tr = page_trust(fm)
        parts = p.relative_to(wiki).parts
        if tr and tr not in TRUST_TIERS:
            add("warn", "field", f"{rel(p)} `trust` is {tr!r}; expected one of: {', '.join(TRUST_TIERS)}")
        elif tr == "external" and parts[0] in (ENTITY_DIR, "concepts") and str(fm.get("contested", "")).lower() != "true":
            add("warn", "trust", f"{rel(p)} is a {parts[0]} page marked `trust: external`; keep unverified outside "
                                 "claims in `sources/` or mark `contested: true` until verified")
        sha_map = page_based_on_sha(fm)
        p_upd = as_date(fm.get("updated"))
        for target in page_based_on(fm):
            if target not in by_stem:
                add("error", "broken", f"{rel(p)} based_on `{target}` does not exist")
                continue
            tfm = parsed_pages[target][0]
            if tr == "owner" and page_trust(tfm) == "external":
                add("warn", "trust", f"{rel(p)} claims `trust: owner` while based on external source `{target}`")
            if target in sha_map:
                if sha_map[target] != body_shas[target]:
                    add("warn", "stale", f"{rel(p)} is stale: `{target}` changed since watermark {sha_map[target]} "
                                         f"(now {body_shas[target]}); re-verify and run `wiki-tool.py pin {rel(p)}`")
            else:
                t_upd = as_date(tfm.get("updated"))
                if p_upd and t_upd and t_upd > p_upd:
                    add("warn", "stale", f"{rel(p)} (updated {p_upd}) is older than `{target}` (updated {t_upd}) "
                                         f"which it is based on; re-verify and bump `updated` (or `wiki-tool.py pin {rel(p)}`)")

    # --- entity / alias collision audit (zero-LLM dedupe)
    distinct_pairs: set = set()
    for p in pages:
        fm, body, _ = parsed_pages[p.stem]
        for other in _list_field(fm, "distinct_from"):
            o = other.strip().strip("[]").removesuffix(".md").split("/")[-1]
            if o in by_stem:
                distinct_pairs.add(tuple(sorted((rel(p), rel(by_stem[o])))))
        for line in strip_code(body).splitlines():
            if re.search(r"不是(?:同一|一)个人|不同人|not the same (?:person|entity)", line, re.I):
                for target in wikilinks(line):
                    if target in by_stem and target != p.stem:
                        distinct_pairs.add(tuple(sorted((rel(p), rel(by_stem[target])))))
    claimed_global: dict = {}    # norm -> (Path, raw_label)
    claimed_by_sub: dict = {}    # (sub, norm) -> (Path, raw_label)
    reported_pairs: set = set()
    for p in pages:
        fm = parsed_pages[p.stem][0]
        parts = p.relative_to(wiki).parts
        sub = parts[1] if parts[0] == ENTITY_DIR and len(parts) > 2 else None
        for raw_label in (p.stem, *page_aliases(fm)):
            key = _norm_alias(raw_label)
            if len(key) < 2:
                continue
            prev = claimed_global.get(key)
            if prev and prev[0] != p:
                pair = tuple(sorted((rel(prev[0]), rel(p))))
                if pair not in reported_pairs and pair not in distinct_pairs:
                    reported_pairs.add(pair)
                    add("warn", "dedupe", f"{pair[0]} and {pair[1]} both claim name/alias {raw_label!r}; "
                                          "merge if same entity or disambiguate `aliases` (or `distinct_from`)")
            else:
                claimed_global.setdefault(key, (p, raw_label))
        if sub and str(fm.get("status", "")).strip().lower() not in ("retired", "archived"):
            title_val = str(fm.get("title") or "").strip()
            for raw_label in ([title_val] if title_val else []) + page_aliases(fm) + [p.stem]:
                key = _norm_alias(raw_label)
                if len(key) < 2:
                    continue
                prev = claimed_by_sub.get((sub, key))
                if prev and prev[0] != p:
                    pair = tuple(sorted((rel(prev[0]), rel(p))))
                    if pair not in reported_pairs and pair not in distinct_pairs:
                        reported_pairs.add(pair)
                        add("warn", "dedupe", f"{pair[0]} and {pair[1]} both claim {raw_label!r} in {ENTITY_DIR}/{sub}/; "
                                              "merge if same entity or disambiguate")
                else:
                    claimed_by_sub.setdefault((sub, key), (p, raw_label))

    for name in ROOT_DOCS:
        doc = wiki / name
        if name in ("index.md", "log.md"):
            continue  # every page is in the index; an orphan is a page no other page links to
        if doc.exists():
            for t in wikilinks(doc.read_text(encoding="utf-8", errors="replace")):
                if t in inbound:
                    inbound[t] += 1
    start = {Path(str(x)).stem for x in (load_settings(wiki).get("agent_start_pages") or [])}
    if s.get("agent_preferences_page"):
        start.add(Path(str(s["agent_preferences_page"])).stem)
    for name, count in inbound.items():
        if count == 0 and name not in start:   # a start page is reached from the pointer, not from a link
            add("warn", "orphan", f"{name} has no inbound links")

    # --- answers filed back (Karpathy: good answers become pages, so explorations compound)
    filed = [p for d in ("queries", "comparisons") for p in all_md(wiki, d) if not is_template(p) and not is_index(p)]
    recent = [p for p in filed if (lambda d: d and (today() - d).days <= 30)(as_date(read_page(p)[0].get("created")))]
    created = [d for d in (as_date(read_page(p)[0].get("created")) for p in pages) if d]
    log_dates = [as_date(d) for d in re.findall(r"^## \[(\d{4}-\d\d-\d\d)\]", (wiki / "log.md").read_text(
        encoding="utf-8", errors="replace"), re.M)] if (wiki / "log.md").exists() else []
    in_use = any(d and (today() - d).days <= 30 for d in log_dates)   # a sample or retired wiki is not nagged
    if in_use and created and (today() - min(created)).days >= 30 and not recent:
        add("warn", "filing", f"no answer filed back in 30 days ({len(filed)} in queries/ + comparisons/ in all). "
                              "When an answer takes real work, file it as a page (SKILL.md, Core rules)")

    # --- search (Karpathy: the index is enough to ~hundreds of pages; then a search tool)
    log_text = (wiki / "log.md").read_text(encoding="utf-8", errors="replace") if (wiki / "log.md").exists() else ""
    misses = len(re.findall(r"^## \[[^\]]+\] lint \| missed", log_text, re.M))
    if len(pages) > s["search_hint_pages"] or misses:
        why = (f"{len(pages)} pages (> {s['search_hint_pages']})" if len(pages) > s["search_hint_pages"]
               else f"{misses} search(es) missed a page that was there (log.md)")
        add("warn", "search", f"{why}: the index alone is no longer enough. Look things up with `wiki-tool.py search` "
                              "(several wordings in one call), not by reading the index; if pages that are there keep "
                              "being missed, see references/operations.md § Search")

    # --- subtypes, budget, schema
    for name, tpl in subs.items():
        if tpl is None:
            add("warn", "subtype", f"{ENTITY_DIR}/{name}/ has no _template.md (declared categories need a field template)")
    if len(subs) > s["max_subtypes"]:
        add("warn", "subtype", f"{len(subs)} entity categories (> {s['max_subtypes']}); confirm with the user")
    # Size limits count lines, not bytes (a CJK character is 3 bytes in UTF-8), and follow published
    # practice: Hermes llm-wiki splits a section past 50 entries and the index past 200 entries;
    # Anthropic keeps always-loaded instruction files under 200 lines.
    entry = lambda line: line.startswith("- [[")
    root_entries = sum(1 for l in root_index.splitlines() if entry(l))
    total_entries = root_entries + sum(1 for p in subs_idx for l in p.read_text(encoding="utf-8").splitlines() if entry(l))
    if root_entries > s["index_max_entries"]:
        big = sorted((sec for sec in index_sections(root_index) if sec[2]), key=lambda sec: -sec[2])[:3]
        hint = ", ".join(f"{key} ({n})" for _, key, n, _ in big)
        add("warn", "budget", f"index.md has {root_entries} entries (> {s['index_max_entries']}); largest sections: "
                              f"{hint}. Move one out with `wiki-tool.py index split <section>`")
    for _, key, n, _ in index_sections(root_index):
        if n > s["section_max_entries"]:
            add("warn", "budget", f"index section {key} has {n} entries (> {s['section_max_entries']}); "
                                  f"`wiki-tool.py index split {key}`")
    for p in subs_idx:
        n = sum(1 for l in p.read_text(encoding="utf-8").splitlines() if entry(l))
        if n > s["index_max_entries"]:
            add("warn", "budget", f"{rel(p)} has {n} entries (> {s['index_max_entries']}); "
                                  "split this category into subfolders or add a search tool")
    for p in pages:
        fm, body, _ = read_page(p)
        d = as_date(fm.get("updated")) or as_date(fm.get("created")) or today()
        for got, right in weekday_mismatches(body, d):
            add("warn", "date", f"{rel(p)}: '{got}' is a 周{right}")
    schema_lines = len((wiki / "SCHEMA.md").read_text(encoding="utf-8").splitlines()) if (wiki / "SCHEMA.md").exists() else 0
    if schema_lines > s["schema_max_lines"]:
        add("warn", "budget", f"SCHEMA.md has {schema_lines} lines (> {s['schema_max_lines']}); keep only this wiki's "
                              "conventions there")
    if not (wiki / "SCHEMA.md").exists():
        add("error", "schema", "SCHEMA.md not found; run `init` or point --wiki at the right folder")
    elif s["_has_settings"]:
        if s["managed_by"] != PRODUCT:
            add("warn", "owner", f"SCHEMA says managed_by: {s['managed_by']}; treat this wiki as read-only")
        if version_tuple(s["requires_skill"]) > version_tuple(TOOL_VERSION):
            add("error", "version", f"wiki requires {PRODUCT} >= {s['requires_skill']}, this is {TOOL_VERSION}; "
                                    "upgrade before writing (read-only until then)")
    for guide in ("使用说明.md", "GUIDE.md"):
        if (wiki / guide).exists() and "TODO(init)" in (wiki / guide).read_text(encoding="utf-8", errors="replace"):
            add("warn", "guide", f"{guide} is still the init stub; write it from references/user-guide-template.md")

    if not args.leak_only:
        for sev, msg in export_check(wiki):
            add(sev, "export", msg)

    latest = None if args.leak_only else latest_release(cached=True)
    if latest and version_tuple(latest) > version_tuple(TOOL_VERSION):
        add("warn", "update", f"{PRODUCT} {latest} is out (this is {TOOL_VERSION}); `wiki-tool.py update` installs it")

    if args.leak_only:
        leaks = [i for i in issues if i[1] in ("LEAK", "secret")]
        for _, tag, msg in leaks:
            print(f"[{tag}] {msg}")
        return 1 if any(i[1] == "LEAK" for i in leaks) else 0

    order = ["LEAK", "export", "version", "schema", "date", "broken", "frontmatter", "field", "index", "agents",
             "owner", "update", "secret", "budget", "search", "filing", "subtype", "tag", "trust", "dedupe",
             "contested", "stale", "unknown", "orphan", "size", "guide"]
    issues.sort(key=lambda i: (i[0] != "error", order.index(i[1]) if i[1] in order else 99))
    for sev, tag, msg in issues:
        print(f"{'!' if sev == 'error' else '-'} [{tag}] {msg}")
    errors = sum(1 for i in issues if i[0] == "error")
    warns = len(issues) - errors
    print(f"\n{len(pages)} page(s); {errors} error(s), {warns} warning(s); index {total_entries} entries "
          f"({root_entries} in index.md, limit {s['index_max_entries']}); SCHEMA {schema_lines}/{s['schema_max_lines']} lines; "
          f"answers filed back {len(filed)} ({len(recent)} in 30 days)")
    return 1 if errors or (args.strict and warns) else 0


# ---------------------------------------------------------------------------
# pending: open items on the start pages (now.md …) that newer pages may already have settled.
# Karpathy's lint looks for "stale claims that newer sources have superseded". A to-do waiting on the
# user is the claim that goes stale most often: the decision gets written on a topic page and the
# to-do is never closed, so the next session asks the user again. This command only gathers the
# evidence (retrieval over the other pages plus git dates); the agent reads it and decides.

PENDING_MARKERS = [
    r"等[^，。；|]{0,6}?(看|定|挑|拍板|确认|决定|点头|答复)",
    r"待定|待确认|待拍板|对不上|要统一|看过再|看过后",
    r"(?i)\bTBD\b|\bpending\b|waiting (on|for)|to be decided|undecided|needs? (a )?decision",
]
_WEEKDAYS = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
_WEEKDAY_RE = re.compile(r"(?<![\d-])(?:(20\d\d)-)?(\d{1,2})-(\d{1,2})(?![\d-])\s*[（(]?\s*(?:周|星期)([一二三四五六日天])")


def weekday_mismatches(text: str, anchor: dt.date):
    """'12-11 周四' when 12-11 is a Friday: [(match text, right weekday)]. A date without a year takes the
    year of the nearest heading above it that names one (## 2025-12), else the year that puts it closest
    to the page's own date (a plan written in December means next January)."""
    out, heading_year = [], None
    for line in strip_code(text).splitlines():
        if line.lstrip().startswith("#"):
            m = re.search(r"\b(20\d\d)\b", line)
            heading_year = int(m.group(1)) if m else heading_year
        for m in _WEEKDAY_RE.finditer(line):
            mo, da = int(m.group(2)), int(m.group(3))
            years = [int(m.group(1))] if m.group(1) else [heading_year] if heading_year else \
                [anchor.year - 1, anchor.year, anchor.year + 1]
            cands = []
            for y in years:
                try:
                    cands.append(dt.date(y, mo, da))
                except ValueError:
                    pass
            if not cands:
                continue
            d = min(cands, key=lambda c: abs((c - anchor).days))
            if d.weekday() != _WEEKDAYS[m.group(4)]:
                out.append((m.group(0), "一二三四五六日"[d.weekday()]))
    return out


def _tokens(text: str) -> list:
    text = re.sub(r"[`/~]|\[\[|\]\]|https?://\S+", " ", text.lower())
    toks = re.findall(r"[a-z][a-z0-9_.-]{1,}|\d{3,}", text)
    for run in re.findall(r"[一-鿿]+", text):
        toks += [run[i:i + 2] for i in range(len(run) - 1)] or [run]
    return toks


def _clauses(line: str) -> list:
    if line.lstrip().startswith("|"):
        line = " ".join(c.strip() for c in line.strip().strip("|").split("|"))
    line = re.sub(r"^\s*[-*]\s+|^\s*\d+\.\s+", "", line)
    return [c.strip() for c in re.split(r"(?<=[。；;!?！？])\s*", line) if c.strip()]


def _git(*a):
    return subprocess.run(["git", "-c", "core.quotePath=false", *a], capture_output=True, text=True)


_BLAME = {}


def _blame_time(wiki: Path, rel_path: str, lineno: int):
    """(epoch, tz minutes) of the commit that last wrote this line; one `git blame` per file."""
    key = (str(wiki), rel_path)
    if key not in _BLAME:
        r = _git("-C", str(wiki), "blame", "--line-porcelain", "--", rel_path)
        times, cur, t, z = {}, None, None, 0
        for line in r.stdout.splitlines() if r.returncode == 0 else []:
            m = re.match(r"^[0-9a-f]{40} \d+ (\d+)", line)
            if m:
                cur = int(m.group(1))
            elif line.startswith("author-time "):
                t = int(line.split()[1])
            elif line.startswith("author-tz "):
                v = line.split()[1]
                z = (1 if v[0] == "+" else -1) * (int(v[1:3]) * 60 + int(v[3:5]))
            elif line.startswith("\t") and cur is not None:
                times[cur] = (t, z)
        _BLAME[key] = times
    return _BLAME[key].get(lineno)


def _fmt_time(t):
    """(epoch, minutes east of UTC) in the author's own time zone, which is how they think of it."""
    if not t:
        return "?"
    tz = dt.timezone(dt.timedelta(minutes=t[1]))
    return dt.datetime.fromtimestamp(t[0], tz).strftime("%Y-%m-%d %H:%M")


def pending_items(wiki: Path, page: str, markers) -> list:
    """[(lineno, text, clauses, waits)] for each table row or list item on the page. Every item is
    audited, not only those worded as waiting: a held-out check on a real wiki found most stale items
    phrased in ways no marker list covers ("没谈拢的", "日期未定", "等我在 WPS 里看"). `waits` marks
    the ones that do say so, to show them first."""
    path = wiki / page
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    pats = [re.compile(m) for m in markers]
    start = 0
    if lines and lines[0].strip() == "---":
        start = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    sep = re.compile(r"^\|[\s|:-]+\|$")
    out = []
    for i in range(start, len(lines)):
        raw = lines[i].strip()
        if raw.startswith("|") and i + 1 < len(lines) and sep.match(lines[i + 1].strip()):
            continue              # a table's header row
        if not raw or raw.startswith(("#", ">")) or re.match(r"^\|[\s|:-]+\|$", raw):
            continue
        if not raw.startswith(("|", "-", "*")) and not re.match(r"^\d+\.\s", raw):
            continue
        cl = []
        # clauses, and the parts of an enumeration (A、B、C): each part can be settled somewhere else.
        # A part too short to search on joins the one before it.
        for c in _clauses(raw):
            for k, part in enumerate(re.split(r"(?<=[^\d])、", c)):
                if cl and (len(set(_tokens(part))) < 4):
                    cl[-1] += ("、" if k else " ") + part
                else:
                    cl.append(part)
        if cl:
            out.append((i + 1, " ".join(cl), cl, any(p.search(raw) for p in pats)))
    return out


def cmd_pending(wiki: Path, args) -> int:
    import math
    s = load_settings(wiki)
    pages = args.page or list(s.get("agent_start_pages") or [])
    if not pages:
        print("no start pages: pass --page or set agent_start_pages in SCHEMA.md", file=sys.stderr)
        return 2
    markers = s.get("pending_markers") or PENDING_MARKERS
    if isinstance(markers, str):
        markers = [markers]
    in_git = _git("-C", str(wiki), "rev-parse", "--is-inside-work-tree").returncode == 0
    skip = set(pages) | {"log.md", "index.md"}
    corpus = []  # (rel, lineno, text, tf, length)
    for d in PAGE_DIRS:
        for p in all_md(wiki, d):
            rel = str(p.relative_to(wiki))
            if rel in skip or is_template(p) or is_index(p):
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                # headings name a topic but settle nothing; a short one would win every search on its words
                if len(line.strip()) >= 8 and not line.startswith(("---", "#")):
                    toks = _tokens(line)
                    tf = {}
                    for t in toks:
                        tf[t] = tf.get(t, 0) + 1
                    corpus.append((rel, n, line.strip(), tf, len(toks)))
    df, post = {}, {}
    for i, c in enumerate(corpus):
        for t in c[3]:
            df[t] = df.get(t, 0) + 1
            post.setdefault(t, []).append(i)
    N = len(corpus) or 1
    avg = sum(c[4] for c in corpus) / N
    idf = {t: max(0.0, math.log((N - v + 0.5) / (v + 0.5))) for t, v in df.items()}
    noise = set(_tokens(" ".join(re.sub(r"\(\?i\)|\\b|[()|\\?^$\[\]{}.*+]", " ", m) for m in markers)))

    def search(text, k):
        acc = {}
        for t in set(_tokens(text)):
            if t in noise or not idf.get(t):
                continue
            for i in post[t]:
                f, ln = corpus[i][3][t], corpus[i][4]
                acc[i] = acc.get(i, 0.0) + idf[t] * f * 2.2 / (f + 1.2 * (0.5 + 0.5 * ln / avg))
        best = sorted(acc.items(), key=lambda x: -x[1])[:k]
        return [(sc, corpus[i][0], corpus[i][1], corpus[i][2]) for i, sc in best]

    report = []
    for page in pages:
        for lineno, text, clauses, waits in pending_items(wiki, page, markers):
            if args.waiting and not waits or args.lines and lineno not in args.lines:
                continue
            # each clause gets its own search; take their best lines in turn, so one long row with
            # several matters is not searched only for the wordiest of them
            per = [search(c, 3) for c in clauses]
            limit = max(args.top, 2 * len(clauses))   # the best two lines for every clause
            top, seen, per_file = [], set(), {}
            for rank in range(3):
                for hits in per:
                    if rank < len(hits) and len(top) < limit:
                        sc, rel, n, line = hits[rank]
                        if (rel, n) not in seen and per_file.get(rel, 0) < 2:
                            seen.add((rel, n))
                            per_file[rel] = per_file.get(rel, 0) + 1
                            top.append(hits[rank])
            since = _blame_time(wiki, page, lineno) if in_git else None
            ev = []
            for sc, rel, n, line in top:
                t = _blame_time(wiki, rel, n) if in_git else None
                ev.append({"file": rel, "line": n, "score": round(sc, 1), "time": _fmt_time(t),
                           "newer": bool(t and since and t[0] > since[0]), "text": line[:args.width]})
            commits = []
            links = wikilinks(text)
            if in_git and since and links:
                files = [str(p.relative_to(wiki)) for d in PAGE_DIRS for p in all_md(wiki, d) if p.stem in links]
                if files:
                    r = _git("-C", str(wiki), "log", f"--since=@{since[0] + 1}", "--format=%h %ad %s",
                             "--date=format:%Y-%m-%d %H:%M", "--", *files)
                    commits = [c[:args.width] for c in r.stdout.splitlines()[:3]]
            report.append({"page": page, "line": lineno, "written": _fmt_time(since), "waits": waits,
                           "item": text[:args.width * 2], "evidence": ev, "linked_commits_since": commits})
    # items that say they wait on the user and have newer evidence first: the likeliest stale questions
    report.sort(key=lambda r: (not r["waits"], not any(e["newer"] for e in r["evidence"]), r["page"], r["line"]))
    if args.json:
        import json
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0
    for r in report:
        tag = "WAITS " if r["waits"] else ""
        print(f"## {tag}{r['page']}:{r['line']}  (written {r['written']})\n   {r['item']}")
        for e in r["evidence"]:
            mark = "NEWER " if e["newer"] else ""
            print(f"   - {mark}{e['file']}:{e['line']} [{e['time']}] {e['text']}")
        for c in r["linked_commits_since"]:
            print(f"   * since: {c}")
        print()
    waiting = sum(r["waits"] for r in report)
    print(f"{len(report)} item(s) on {', '.join(pages)}, {waiting} worded as waiting (WAITS, listed first). "
          "For each, read the evidence: if a page already settles it (the newest dated source wins), close or "
          "rewrite the item instead of asking the user. Wording is not a reliable filter: any item can be stale.")
    return 0


# ---------------------------------------------------------------------------
# new

def _insert_sorted(lines: list, start: int, end: int, line: str) -> None:
    items = [j for j in range(start, end) if lines[j].startswith("- ")]
    pos = next((j for j in items if lines[j].lower() > line.lower()), (items[-1] + 1) if items else start)
    lines.insert(pos, line)


def _section_label(wiki: Path, section: str) -> str:
    """Heading for a new index section: the category name SCHEMA's category table gives the folder
    (`| 人物 | `entities/people/` | …`), else the built-in name of a top-level section, else the folder name."""
    schema = wiki / "SCHEMA.md"
    if schema.exists():
        for l in schema.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in l.strip().strip("|").split("|")] if l.lstrip().startswith("|") else []
            if len(cells) > 1 and any(c.strip("`").strip("/") == section for c in cells[1:]):
                if cells[0] and not cells[0].startswith("<") and set(cells[0]) - set("-: "):
                    return cells[0]
    lang = load_settings(wiki).get("language", "en")
    builtin = dict((sec, label) for label, sec in INDEX_SECTIONS.get(lang, INDEX_SECTIONS["en"]))
    return builtin.get(section, section.split("/")[-1])


def _index_insert(wiki: Path, section: str, line: str) -> None:
    sub = wiki / section / SECTION_INDEX
    if sub.exists():  # the section was split: its lines live in the section index
        lines = sub.read_text(encoding="utf-8").splitlines()
        first = next((i for i, l in enumerate(lines) if l.startswith("- ")), len(lines))
        _insert_sorted(lines, first, len(lines), line)
        sub.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
        return
    path = wiki / "index.md"
    text = path.read_text(encoding="utf-8") if path.exists() else "# Index\n"
    lines = text.splitlines()
    marks = [f"<!-- section: {section} -->"]
    if "/" in section:
        marks.append(f"<!-- section: {section.split('/')[0]} -->")
    head = next((i for mk in marks for i, l in enumerate(lines) if l.startswith("## ") and mk in l), None)
    if head is None:  # first page of a new section: title it with the category name, next to its siblings
        new = ["", f"## {_section_label(wiki, section)} <!-- section: {section} -->", line]
        top = section.split("/")[0]
        sib = [i for i, l in enumerate(lines) if l.startswith("## ")
               and re.search(rf"<!-- section: {re.escape(top)}(/[^>]*)? -->", l)]
        if sib:
            end = next((j for j in range(sib[-1] + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
            while end > sib[-1] + 1 and not lines[end - 1].strip():
                end -= 1
            lines[end:end] = new
        else:
            lines += new
    else:
        end = next((j for j in range(head + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
        _insert_sorted(lines, head + 1, end, line)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def cmd_index(wiki: Path, args) -> int:
    """`index split <section>`: move a section's lines from index.md into <section>/_index.md and leave
    one pointer line behind. Querying then reads index.md, then only the section index it needs.
    `index merge <section>` undoes it."""
    if args.action == "merge":
        return cmd_index_merge(wiki, args.section.strip().strip("/"))
    s = load_settings(wiki)
    path = wiki / "index.md"
    text = path.read_text(encoding="utf-8")
    secs = {key: (i, n) for i, key, n, _ in index_sections(text)}
    key = args.section.strip().strip("/")
    if key not in secs:
        print(f"no section {key!r} in index.md; sections: {', '.join(secs) or 'none'}", file=sys.stderr)
        return 1
    folder, sub = wiki / key, wiki / key / SECTION_INDEX
    if not folder.is_dir():
        print(f"{key}/ is not a folder in this wiki", file=sys.stderr)
        return 1
    if sub.exists():
        print(f"{key} is already split into {key}/{SECTION_INDEX}", file=sys.stderr)
        return 1
    lines = text.splitlines()
    head = secs[key][0]
    end = next((j for j in range(head + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    items = [l for l in lines[head + 1:end] if l.startswith("- ")]
    if not items:
        print(f"section {key} has no lines to move", file=sys.stderr)
        return 1
    label = re.sub(r"<!--.*?-->", "", lines[head][3:]).strip()
    zh = str(s["language"]).startswith("zh")
    intro = (f"「{label}」的完整列表，从根目录 index.md 指过来。每页一行：[[名字]] — 一句话。" if zh
             else f"Full list for “{label}”, linked from the root index.md. One line per page: [[name]] — one sentence.")
    sub.write_text(f"# {label}\n\n> {intro}\n\n" + "\n".join(items) + "\n", encoding="utf-8")
    pointer = (f"- 完整列表见 [{key}/{SECTION_INDEX}]({key}/{SECTION_INDEX})" if zh
               else f"- Full list: [{key}/{SECTION_INDEX}]({key}/{SECTION_INDEX})")
    kept = [l for l in lines[head + 1:end] if not l.startswith("- ")]
    lines = lines[:head + 1] + [pointer] + [l for l in kept if l.strip()] + [""] + lines[end:]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    _log(wiki, "update", f"index split {key}", [f"{len(items)} line(s) moved to {key}/{SECTION_INDEX}"])
    print(f"moved {len(items)} line(s) to {key}/{SECTION_INDEX}")
    return 0


def cmd_index_merge(wiki: Path, key: str) -> int:
    """Undo a split: put <section>/_index.md lines back under the section in index.md."""
    path = wiki / "index.md"
    text = path.read_text(encoding="utf-8")
    secs = {k: i for i, k, _, _ in index_sections(text)}
    sub = wiki / key / SECTION_INDEX
    if key not in secs or not sub.exists():
        print(f"{key} is not a split section (need a `{key}` section in index.md and {key}/{SECTION_INDEX})",
              file=sys.stderr)
        return 1
    items = [l for l in sub.read_text(encoding="utf-8").splitlines() if l.startswith("- ")]
    lines = text.splitlines()
    head = secs[key]
    end = next((j for j in range(head + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    kept = [l for l in lines[head + 1:end] if l.startswith("- ") and SECTION_INDEX not in l]
    body = sorted(set(kept + items), key=str.lower)
    lines = lines[:head + 1] + body + [""] + lines[end:]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    sub.unlink()
    _log(wiki, "update", f"index merge {key}", [f"{len(items)} line(s) moved back from {key}/{SECTION_INDEX}"])
    print(f"moved {len(items)} line(s) back into index.md; removed {key}/{SECTION_INDEX}")
    return 0


def _log(wiki: Path, action: str, title: str, details=()) -> None:
    path = wiki / "log.md"
    entry = f"\n## [{today().isoformat()}] {action} | {title}\n" + "".join(f"- {d}\n" for d in details)
    with path.open("a", encoding="utf-8") as f:
        f.write(entry)


SKELETONS = {
    "entity": "# {title}\n\n## Summary\n\n## Related\n",
    "concept": "# {title}\n\n## Current understanding\n\n## Sources\n\n## Related\n",
    "comparison": "# {title}\n\n## Compared\n\n| | | |\n|---|---|---|\n\n## Conclusion\n\n## Sources\n\n## Related\n",
    "query": "# {title}\n\n## Question\n\n## Answer\n\n## Based on\n\n## Related\n",
    "source": "# {title}\n\n## What it says\n\n## Pages updated\n\n## Original\n\n- raw: \n",
}


def cmd_new(wiki: Path, args) -> int:
    if not (wiki / "SCHEMA.md").exists():
        print(f"no SCHEMA.md in {wiki}; run init first", file=sys.stderr)
        return 2
    name = args.name
    if not re.match(r'^[^\s/\\:*?"<>|.][^\s/\\:*?"<>|]*$', name) or name.endswith(".md"):
        print(f"invalid name {name!r}: no spaces, slashes or extension", file=sys.stderr)
        return 1
    existing = {p.stem: p for d in PAGE_DIRS for p in all_md(wiki, d)}
    if name in existing or (wiki / f"{name}.md").exists():
        print(f"name {name!r} already used by {existing.get(name, name)}; names are unique across the wiki", file=sys.stderr)
        return 1
    kind = args.kind
    folder = wiki / KIND_DIRS[kind]
    template = None
    section = KIND_DIRS[kind]
    if args.subtype:
        if kind != "entity":
            print("--subtype only applies to entities", file=sys.stderr)
            return 1
        subs = subtypes(wiki)
        if args.subtype not in subs or subs[args.subtype] is None:
            print(f"entity category {args.subtype!r} is not declared. Categories come only from the user: "
                  f"ask first, then add it to SCHEMA.md and create {ENTITY_DIR}/{args.subtype}/_template.md",
                  file=sys.stderr)
            return 1
        folder, template, section = folder / args.subtype, subs[args.subtype], f"{ENTITY_DIR}/{args.subtype}"
    title = args.title or name
    date = today().isoformat()
    base = {"title": title, "type": kind, "created": date, "updated": date}
    if args.subtype:
        base["subtype"] = args.subtype
    aliases = [a.strip() for a in (getattr(args, "alias", None) or []) if a and a.strip()]
    trust = (getattr(args, "trust", None) or "").strip().lower()
    based_on_raw = [b.strip().strip("[]").removesuffix(".md").split("/")[-1]
                    for b in (getattr(args, "based_on", None) or []) if b and b.strip()]
    for b in based_on_raw:
        if b not in existing:
            print(f"--based-on page {b!r} does not exist in this wiki", file=sys.stderr)
            return 1
    extra_fm = []
    if aliases:
        extra_fm.append("aliases: [" + ", ".join(aliases) + "]")
    if trust:
        extra_fm.append(f"trust: {trust}")
    if based_on_raw:
        extra_fm.append("based_on: [" + ", ".join(based_on_raw) + "]")
        extra_fm.append("based_on_sha: [" + ", ".join(f"{b}:{page_body_sha(existing[b])}" for b in based_on_raw) + "]")
    if template:
        fm_lines, body = split_frontmatter(template.read_text(encoding="utf-8"))
        out, seen = [], set()
        for raw in fm_lines:
            if raw[:1] not in (" ", "\t") and ":" in raw and not raw.lstrip().startswith("#"):
                k, v = raw.split(":", 1)
                k = k.strip()
                seen.add(k)
                if k == "aliases" and aliases:
                    out.append("aliases: [" + ", ".join(aliases) + "]")
                    continue
                if k == "trust" and trust:
                    out.append(f"trust: {trust}")
                    continue
                v = f" {base[k]}" if k in base else (" " + v.split(" #")[0].strip() if v.strip() else "")
                out.append(f"{k}:{v}".rstrip() if v.strip() else f"{k}:")
            elif raw.lstrip().startswith("#"):
                continue
            else:
                out.append(raw)
        out = [f"{k}: {v}" for k, v in base.items() if k not in seen] + out + [
            line for line in extra_fm if line.split(":", 1)[0] not in seen]
        body = body.replace("{title}", title).replace("{date}", date).lstrip("\n")
    else:
        out = [f"{k}: {v}" for k, v in base.items()] + ["tags: []"] + extra_fm
        if kind == "source":
            out.append("raw: ")
        body = SKELETONS[kind].format(title=title, date=date)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.md"
    path.write_text("---\n" + "\n".join(out) + "\n---\n\n" + body.rstrip() + "\n", encoding="utf-8")
    summary = f" — {args.summary}" if args.summary else ""
    _index_insert(wiki, section, f"- [[{name}]]{summary}")
    # one entry per change: --log carries what the agent would otherwise write as a second entry
    _log(wiki, "create", args.log or f"{section}/{name}", [f"file: {path.relative_to(wiki)}"])
    print(path.relative_to(wiki))
    return 0


# ---------------------------------------------------------------------------
# init

INDEX_SECTIONS = {
    "zh": [("档案", "entities"), ("知识", "concepts"), ("对比", "comparisons"), ("问答", "queries"), ("资料摘要", "sources")],
    "en": [("Records", "entities"), ("Knowledge", "concepts"), ("Comparisons", "comparisons"),
           ("Questions", "queries"), ("Sources", "sources")],
}


# name, title, index line, body of the page init sets as agent_preferences_page
PREFS_PAGE = {
    "zh": ("我的做事习惯", "我的做事习惯", "我希望 AI 怎么和我配合；每次开工先读",
           "> 每次开工先读这一页。我说过的做事偏好、规矩，一条一行记在这里，写明哪天说的。\n\n## 偏好\n"),
    "en": ("how-i-work", "How I like to work", "how I want agents to work with me; read at the start of every task",
           "> Read this at the start of every task. Each standing preference or rule I state goes here, one line each, with the date.\n\n## Preferences\n"),
}


def cmd_init(wiki: Path, args) -> int:
    if (wiki / "SCHEMA.md").exists():
        print(f"{wiki} already has SCHEMA.md; refusing to overwrite", file=sys.stderr)
        return 1
    lang = args.lang if args.lang in INDEX_SECTIONS else "en"
    wiki.mkdir(parents=True, exist_ok=True)
    for d in PAGE_DIRS + ("raw",):
        (wiki / d).mkdir(exist_ok=True)
    date = today().isoformat()
    tpl = SKILL_DIR / "references" / "schema-template.md"
    body = ""
    if tpl.exists():
        m = re.search(r"<!-- BEGIN SCHEMA -->\n(.*?)<!-- END SCHEMA -->", tpl.read_text(encoding="utf-8"), re.S)
        body = m.group(1) if m else ""
    settings = (f"---\nmanaged_by: {PRODUCT}\nrequires_skill: {TOOL_VERSION}\nlanguage: {lang}\n"
                f"agent_preferences_page: concepts/{PREFS_PAGE[lang][0]}.md\n"
                "sync_mode: undecided\n"
                "sync_remote:\n"
                "sync_branch:\n"
                "sync_authorization: not_granted\n"
                f"created: {date}\nupdated: {date}\n---\n\n")
    (wiki / "SCHEMA.md").write_text(settings + (body or "# Wiki rules\n\nFill in from the init interview.\n"),
                                    encoding="utf-8")
    title = "目录" if lang == "zh" else "Index"
    idx = [f"# {title}", "", "> " + ("每页一行：[[名字]] — 一句话。查询先读这里。" if lang == "zh"
                                       else "One line per page: [[name]] — one sentence. Read this first.")]
    for label, sec in INDEX_SECTIONS[lang]:
        idx += ["", f"## {label} <!-- section: {sec} -->"]
    (wiki / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    (wiki / "log.md").write_text(("# 日志\n" if lang == "zh" else "# Log\n"), encoding="utf-8")
    # standing preferences: one page whose whole text `register` copies into the pointer, so a preference
    # the user states once is in every session. Karpathy keeps conventions in the always-loaded CLAUDE.md;
    # the page stays the one place they are edited.
    name, ptitle, summary, body = PREFS_PAGE[lang]
    (wiki / "concepts" / f"{name}.md").write_text(
        f"---\ntitle: {ptitle}\ntype: concept\ncreated: {date}\nupdated: {date}\ntags: []\n---\n\n# {ptitle}\n\n{body}\n",
        encoding="utf-8")
    _index_insert(wiki, "concepts", f"- [[{name}]] — {summary}")
    # log.md is append-only: two clones appending at once must merge by keeping both sides, not conflict
    ga = wiki / ".gitattributes"
    if not ga.exists() or "log.md" not in ga.read_text(encoding="utf-8"):
        with ga.open("a", encoding="utf-8") as f:
            f.write("log.md merge=union\n")
    _log(wiki, "init", "wiki created", [f"{PRODUCT} {TOOL_VERSION}", f"language: {lang}"])
    guide = "使用说明.md" if lang == "zh" else "GUIDE.md"
    (wiki / guide).write_text("TODO(init): the agent writes this guide for the user after the interview, "
                              "from references/user-guide-template.md.\n", encoding="utf-8")
    if args.git:
        if subprocess.run(["git", "init", "-q", str(wiki)]).returncode == 0:
            install_hook(wiki / ".git" / "hooks" / "pre-commit", "pre-commit", force=False)
    print(f"created {wiki}")
    if looks_like_session_folder(wiki):
        print(f"warning: {wiki} looks like a session or temporary folder; the next session will not find "
              f"it there. Move it to a stable folder such as ~/wiki-<name> and run `register`.")
    reg = registered_wiki()
    if reg is None or not (reg / "SCHEMA.md").exists():
        register_wiki(wiki)
        print(f"registered as this machine's default wiki ({registry_file()})")
        report_pointers(write_pointers(wiki))
    elif reg != wiki:
        print(f"note: the default wiki on this machine is still {reg}; run `register` to switch.")
    print(f"next: fill SCHEMA.md and {guide} from the interview "
          f"(references/init-interview.md), then `new` the first page and run `check`.")
    return 0


def cmd_where(wiki: Path, args) -> int:
    wiki, source = locate_wiki(args.wiki)
    state = "ok" if (wiki / "SCHEMA.md").exists() else "no SCHEMA.md here (not a wiki yet)"
    print(f"wiki: {wiki}\nfrom: {source}\nstate: {state}")
    reg = registered_wiki()
    print(f"registered default: {reg if reg else 'none'}")
    if state == "ok":
        print_sync_diagnostics(wiki, check_remote=args.check_remote)
        for name, path in agent_files().items():
            print(f"pointer in {name} ({path}): {pointer_state(path, wiki)}")
        for tool, files, copies, total, _ in load_report(Path.cwd()):
            print(f"{tool} in this folder loads {total} lines from {len(files)} file(s); pointer copies: {copies}")
    return 0 if state == "ok" else 2


def _git_read(wiki: Path, *args) -> tuple[int, str, str]:
    """Run a read-only git query for where; never changes refs, files or configuration."""
    p = subprocess.run(["git", "-C", str(wiki), *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def uncommitted_pages(wiki: Path) -> list:
    """[(page, hours since it was written)] for new or changed pages in no commit, longest waiting first."""
    if not (wiki / ".git").exists():
        return []
    p = subprocess.run(["git", "-C", str(wiki), "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames",
                        "--", *PAGE_DIRS], capture_output=True)
    out = []
    for item in p.stdout.decode("utf-8", "replace").split("\0"):
        f = wiki / item[3:]
        if item[3:].endswith(".md") and f.is_file():
            out.append((item[3:], (time.time() - f.stat().st_mtime) / 3600))
    return sorted(out, key=lambda x: -x[1])


def print_sync_diagnostics(wiki: Path, check_remote: bool = False) -> None:
    """Print local evidence for readable, configured and backed-up states."""
    print("wiki_read: yes")
    settings = load_settings(wiki)
    print(f"sync_mode: {settings.get('sync_mode', 'undecided')}")
    print(f"sync_authorization: {settings.get('sync_authorization', 'not_granted')}")
    if not (wiki / ".git").exists():
        print("sync: local-only (not a git repository)")
        print("write_permission: not tested")
        print("remote_check: not run (use --check-remote)")
        return
    rc, branch, _ = _git_read(wiki, "branch", "--show-current")
    if rc != 0:
        rc, head, _ = _git_read(wiki, "rev-parse", "--short", "HEAD")
        branch = f"detached@{head}" if rc == 0 else "unknown"
    print(f"branch: {branch or 'detached'}")
    remote_rc, remote, _ = _git_read(wiki, "remote", "get-url", "origin")
    upstream_rc, upstream, _ = _git_read(wiki, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    dirty_rc, dirty, _ = _git_read(wiki, "status", "--porcelain")
    print(f"upstream: {upstream if upstream_rc == 0 else 'none'}")
    waiting = len(uncommitted_pages(wiki)) if dirty else 0
    print(f"working_tree: {'dirty' if dirty else 'clean' if dirty_rc == 0 else 'unknown'}"
          + (f" ({waiting} page(s) in no commit yet)" if waiting else ""))
    ahead = behind = None
    if upstream_rc == 0:
        count_rc, counts, _ = _git_read(wiki, "rev-list", "--left-right", "--count", "HEAD...@{upstream}")
        if count_rc == 0:
            parts = counts.split()
            if len(parts) == 2 and all(p.isdigit() for p in parts):
                ahead, behind = int(parts[0]), int(parts[1])
                print(f"ahead: {ahead}")
                print(f"behind: {behind}")
        if ahead is None:
            print("ahead: unknown")
            print("behind: unknown")
    if remote_rc != 0:
        print("sync: no upstream configured (local commits have no backup target)")
    elif upstream_rc != 0:
        print(f"sync: remote configured but branch has no upstream ({remote})")
    elif ahead is not None and ahead and behind:
        print("sync: diverged (local and remote both have commits)")
    elif ahead:
        print("sync: local commits not backed up")
    elif behind:
        print("sync: remote has newer commits; pull before writing")
    else:
        print("sync: up to date against the last fetched remote ref")
    print("write_permission: not tested")
    if not check_remote:
        print("remote_check: not run (where is offline; use --check-remote)")
    elif remote_rc != 0:
        print("remote_check: skipped (no origin remote)")
    else:
        check_rc, _, err = _git_read(wiki, "ls-remote", "--heads", "origin")
        print(f"remote_check: {'reachable' if check_rc == 0 else 'failed'}"
              + (f" ({err})" if check_rc != 0 and err else ""))


def cmd_register(wiki: Path, args) -> int:
    if not (wiki / "SCHEMA.md").exists():
        print(f"{wiki} has no SCHEMA.md; refusing to register a folder that is not a wiki", file=sys.stderr)
        return 1
    if looks_like_session_folder(wiki):
        print(f"warning: {wiki} looks like a session or temporary folder; prefer a stable folder "
              f"such as ~/wiki-<name>.")
    if args.print_pointer:
        print("\n".join(l for l in pointer_block(wiki).splitlines() if not l.startswith("<!--")).strip())
        return 0
    register_wiki(wiki)
    print(f"registered {wiki} as this machine's default wiki ({registry_file()})")
    if args.no_agents:
        no_agents_marker().parent.mkdir(parents=True, exist_ok=True)
        no_agents_marker().write_text("", encoding="utf-8")
        print("agent instruction files left untouched (--no-agents); they will stay untouched until a plain `register`")
    else:
        if no_agents_marker().exists():
            no_agents_marker().unlink()
        report_pointers(write_pointers(wiki, args.agent_file or []))
    return 0


# ---------------------------------------------------------------------------
# Exports: hand part of the wiki to another place (a work machine, a team) and keep the rest home.
# A page joins export NAME with `visibility: [NAME]`: that place may edit it, and `import` brings
# the edits back. `visibility: [share]` joins every export read-only (methods, standards). No field:
# the page stays home. SCHEMA declares an export under a heading marked `<!-- export: NAME -->`;
# each "- `regex`" line in that section is a term that must never leave (names of other businesses,
# private people). The export is generated: one source of truth, the wiki.

SHARE = "share"
EXPORT_STATE = ".export.json"
EXPORT_INBOX = "inbox.md"
EXPORT_PREFS = "preferences.md"
EXPORT_HOOKS = "hooks"          # agent hooks carried to a station: `export --hooks DIR`, read-only there
_EXPORT_TERM_RE = re.compile(r"^\s*[-*]\s*`([^`]+)`\s*(?:(?:→|->)\s*(\S.*?)\s*$|(?:[—–-].*)?$)")
_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_PAREN_RE = re.compile(r"[（(][^（）()]*[）)]")

EXPORT_TEXT = {
    "zh": {
        "private": "（未导出）",
        "schema": "# 本库规则\n\n本库是导出件：只有正本里标了 `visibility: [{name}]` 和 `visibility: [share]` 的页，"
                  "由 `wiki-tool.py export {name}` 生成；别的内容不在这里，也别去找。\n\n"
                  "- 标 `visibility: [{name}]` 的页可以直接改、也可以新建（新页同样标这个字段）。改完提交、推送，"
                  "正本那边用 `wiki-tool.py import {name}` 收回。\n"
                  "- 标 `visibility: [share]` 的页、`preferences.md`、`index.md` 和本页每次导出都会被覆盖：别改。"
                  "想改的、被纠正的偏好、新学到的做法，写进 `inbox.md`，一条一行，带日期。\n"
                  "- 链接指向的页不在这里，就是正本里留在家里的页：看不到，链接照原样留着。\n"
                  "- 写法沿用正本的约定：页面只写现状，事实带说出的日期，同一事实只存一处。\n",
        "index": "# 目录\n\n导出件 `{name}` 的全部页面（{n} 页）。偏好见 [[preferences]]，要带回正本的话写进 `inbox.md`。\n",
        "prefs": "# 偏好\n\n> 从正本的偏好页导出，只读；要改写进 `inbox.md`。\n\n",
        "inbox": "# 收件箱\n\n要带回正本的话写在下面：被纠正的偏好、只读页想改的地方、新学到的做法。一条一行，带日期。\n\n",
        "log": "# 日志\n",
    },
    "en": {
        "private": "(not exported)",
        "schema": "# Rules of this wiki\n\nThis wiki is an export: only the pages marked `visibility: [{name}]` or "
                  "`visibility: [share]` in the source wiki, written by `wiki-tool.py export {name}`. Nothing else "
                  "is here; do not look for it.\n\n"
                  "- Pages marked `visibility: [{name}]` may be edited, and new ones added (mark them the same). "
                  "Commit and push; the source wiki takes them back with `wiki-tool.py import {name}`.\n"
                  "- Pages marked `visibility: [share]`, `preferences.md`, `index.md` and this page are rewritten "
                  "on every export: do not edit them. Changes you want there, corrected preferences and new "
                  "lessons go in `inbox.md`, one dated line each.\n"
                  "- A link to a page that is not here points to a page that stayed home: leave it as it is.\n"
                  "- The source wiki's conventions hold: pages say what stands now, facts carry the date they "
                  "were said, one fact in one place.\n",
        "index": "# Index\n\nEvery page of export `{name}` ({n} pages). Preferences: [[preferences]]; anything "
                 "for the source wiki goes in `inbox.md`.\n",
        "prefs": "# Preferences\n\n> Exported from the source wiki's preferences page; read-only. Changes go in `inbox.md`.\n\n",
        "inbox": "# Inbox\n\nFor the source wiki, one dated line each: corrected preferences, changes to read-only "
                 "pages, new lessons.\n\n",
        "log": "# Log\n",
    },
}


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export_decls(schema_text: str) -> dict:
    """{name: [term regex]} from SCHEMA headings marked `<!-- export: NAME -->`. A term line may end in
    "→ replacement": read-only pages then go out with the replacement instead of being refused."""
    lines, out = schema_text.splitlines(), {}
    for i, l in enumerate(lines):
        m = re.search(r"<!--\s*export:\s*([\w.-]+)\s*-->", l) if l.startswith("#") else None
        if not m:
            continue
        level, terms = len(l) - len(l.lstrip("#")), []
        for x in lines[i + 1:]:
            if x.startswith("#") and len(x) - len(x.lstrip("#")) <= level:
                break
            t = _EXPORT_TERM_RE.match(x)
            if t:
                terms.append((t.group(1), t.group(2)) if t.group(2) else t.group(1))
        out[m.group(1)] = terms
    return out


def page_visibility(fm: dict) -> list:
    v = fm.get("visibility") or []
    return [str(x).strip().lower() for x in (v if isinstance(v, list) else [v]) if str(x).strip()]


def _term_hits(text: str, terms: list) -> list:
    """[(line no., term, snippet)] for every term found, case-insensitive."""
    rxs = []
    for t in terms:
        t = t[0] if isinstance(t, tuple) else t
        try:
            rxs.append((t, re.compile(t, re.I)))
        except re.error:
            rxs.append((t, re.compile(re.escape(t), re.I)))
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for t, rx in rxs:
            m = rx.search(line)
            if m:
                a = max(0, m.start() - 20)
                hits.append((n, t, line[a:m.end() + 20].strip()))
    return hits


def _render_links(text: str, keep: set, label: str) -> str:
    def sub(m):
        inner = m.group(1)
        target = inner.split("|")[0].split("#")[0].strip()
        if target in keep:
            return m.group(0)
        return inner.split("|", 1)[1].strip() if "|" in inner else label
    return _LINK_RE.sub(sub, text)


def _replace_terms(text: str, terms: list) -> str:
    """Apply the "→ replacement" of each term that has one, longest pattern first."""
    for t, rep in sorted((x for x in terms if isinstance(x, tuple)), key=lambda x: -len(x[0])):
        try:
            rx = re.compile(t, re.I)
        except re.error:
            rx = re.compile(re.escape(t), re.I)
        text = rx.sub(rep.replace("\\", "\\\\"), text)
    return text


def _drop_parens(text: str, terms: list) -> str:
    """Remove parenthesised asides (the dated stories behind a rule) that name an excluded term."""
    def sub(m):
        return "" if _term_hits(m.group(0), terms) else m.group(0)
    prev = None
    while prev != text:
        prev, text = text, _PAREN_RE.sub(sub, text)
    return text


def export_pages(wiki: Path, name: str) -> tuple:
    """([(rel, writable)], keep stems) of the pages that join export `name`."""
    out = []
    for d in PAGE_DIRS:
        for p in all_md(wiki, d):
            if is_template(p) or is_index(p):
                continue
            vis = page_visibility(read_page(p)[0])
            if name in vis or SHARE in vis:
                out.append((p.relative_to(wiki).as_posix(), name in vis))
    return out, {Path(r).stem for r, _ in out} | {Path(EXPORT_PREFS).stem}


def hook_files(src: Path) -> tuple:
    """({hooks/rel: text}, problem) from a folder of agent hooks: `hooks.json` (Claude Code's "hooks"
    settings, `$HOOKS` standing for the folder where a station installs them) and the scripts it runs."""
    if not (src / "hooks.json").is_file():
        return {}, f"{src} has no hooks.json"
    out = {}
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if not f.is_file() or any(x.startswith(".") or x == "__pycache__" for x in rel.parts):
            continue
        try:
            out[f"{EXPORT_HOOKS}/{rel.as_posix()}"] = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return {}, f"{f} is not text; hooks go out as text only"
    import json
    try:
        json.loads(out[f"{EXPORT_HOOKS}/hooks.json"])
    except ValueError as e:
        return {}, f"{src / 'hooks.json'} is not valid JSON: {e}"
    return out, ""


def build_export(wiki: Path, name: str, terms: list, extra: dict | None = None) -> tuple:
    """(files {rel: text}, writable [rel], problems [(rel, line, message)]). Nothing is written.
    Read-only pages lose their links to pages that stay home (the link text, or a placeholder, remains).
    `extra` ({rel: text}, the agent hooks) goes out as it is, read-only, through the same checks."""
    s = load_settings(wiki)
    lang = "zh" if str(s.get("language", "")).lower().startswith("zh") else "en"
    tx = EXPORT_TEXT[lang]
    pages, keep = export_pages(wiki, name)
    files, writable, problems, index_lines = {}, [], [], []
    for rel, w in pages:
        fm, body, text = read_page(wiki / rel)
        if w:
            # kept byte for byte, so `import` can bring edits back without losing links; a link to a
            # page that stays home goes out as a name only (the term check covers names too)
            writable.append(rel)
            files[rel] = text
        else:
            hard = [t for t in terms if not isinstance(t, tuple)]
            files[rel] = _replace_terms(_render_links(_drop_parens(text, hard), keep, tx["private"]), terms)
        title = str(fm.get("title") or Path(rel).stem)
        index_lines.append((rel.split("/")[0] if not rel.startswith(ENTITY_DIR) else "/".join(rel.split("/")[:2]),
                            f"- [[{Path(rel).stem}]] — {title}"))
    prefs = str(s.get("agent_preferences_page") or "").strip()
    if prefs and (wiki / prefs).is_file():
        text = preferences_text(wiki, prefs).replace("#### ", "## ")
        text = _replace_terms(_render_links(_drop_parens(text, [t for t in terms if not isinstance(t, tuple)]),
                                            keep, tx["private"]), terms)
        files[EXPORT_PREFS] = f"---\ntitle: {tx['prefs'].splitlines()[0][2:]}\nvisibility: [{SHARE}]\n---\n" \
                              + tx["prefs"] + text.strip() + "\n"
    start = [p for p in (s.get("agent_start_pages") or []) if p in files]
    tz = s.get("timezone") or ""
    files["SCHEMA.md"] = (f"---\nmanaged_by: {PRODUCT}\nrequires_skill: {TOOL_VERSION}\nlanguage: {s.get('language', 'en')}\n"
                          + (f"timezone: {tz}\n" if tz else "")
                          + (f"agent_preferences_page: {EXPORT_PREFS}\n" if EXPORT_PREFS in files else "")
                          + f"agent_start_pages: [{', '.join(start)}]\nexport_of: {name}\n---\n\n"
                          + tx["schema"].format(name=name))
    groups: dict = {}
    for key, line in index_lines:
        groups.setdefault(key, []).append(line)
    body = tx["index"].format(name=name, n=len(pages))
    for key in sorted(groups):
        body += f"\n## {key} <!-- section: {key} -->\n" + "\n".join(sorted(groups[key])) + "\n"
    files["index.md"] = body
    files.update(extra or {})
    for rel, text in files.items():
        for n, term, snip in _term_hits(text, terms):
            problems.append((rel, n, f"names `{term}`, which must not leave: …{snip}…"))
        for label, prefix in scan_text(text):
            problems.append((rel, 0, f"looks like a secret ({label}: {prefix}…)"))
    return files, writable, problems


def _export_target(args) -> Path:
    return Path(args.to).expanduser().resolve()


def _read_state(out: Path) -> dict:
    import json
    f = out / EXPORT_STATE
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


def _log_entries(text: str) -> list:
    """The `## [date] ...` entries of a log, each with the lines under it."""
    out, cur = [], None
    for line in text.splitlines():
        if line.startswith("## ["):
            cur = [line]
            out.append(cur)
        elif cur is not None:
            cur.append(line)
    return ["\n".join(e).rstrip() for e in out]


def _new_log_entries(out: Path, state: dict) -> list:
    """Entries written there since the last export or import (the export's own lines excluded)."""
    f = out / "log.md"
    if not f.is_file():
        return []
    seen = set(state.get("log_seen", []))
    return [e for e in _log_entries(f.read_text(encoding="utf-8"))
            if _sha(e) not in seen and "] export |" not in e.splitlines()[0]]


def _inbox_notes(out: Path, wiki: Path) -> str:
    inbox = out / EXPORT_INBOX
    if not inbox.is_file():
        return ""
    lang = "zh" if str(load_settings(wiki).get("language", "")).lower().startswith("zh") else "en"
    seed, text = EXPORT_TEXT[lang]["inbox"], inbox.read_text(encoding="utf-8")
    return (text[len(seed):] if text.startswith(seed) else text).strip()


EXPORT_GITATTRIBUTES = "# both sides only append to these: keep every line when two pushes cross\nlog.md merge=union\ninbox.md merge=union\n"


def _edited_there(out: Path, state: dict, name: str, wiki: Path) -> list:
    """Editable pages changed or added in the export since it was written and not yet in the wiki."""
    def pending(rel):
        there = (out / rel).read_text(encoding="utf-8")
        here = wiki / rel
        return not (here.is_file() and here.read_text(encoding="utf-8") == there)
    edited = [rel for rel in state.get("writable", [])
              if (out / rel).is_file() and _sha((out / rel).read_text(encoding="utf-8")) != state["files"].get(rel)
              and pending(rel)]
    for d in PAGE_DIRS:
        for p in all_md(out, d):
            rel = p.relative_to(out).as_posix()
            if rel not in state.get("files", {}) and name in page_visibility(read_page(p)[0]) and pending(rel):
                edited.append(rel)
    return edited


def cmd_export(wiki: Path, args) -> int:
    import json
    name = args.name
    decls = export_decls((wiki / "SCHEMA.md").read_text(encoding="utf-8", errors="replace")) \
        if (wiki / "SCHEMA.md").exists() else {}
    if name not in decls:
        print(f"no export named {name!r} in SCHEMA.md (declared: {', '.join(decls) or 'none'}). Add a heading "
              f"`## … <!-- export: {name} -->` with the terms that must not leave, one \"- `term`\" each.",
              file=sys.stderr)
        return 2
    out = _export_target(args)
    if out == wiki.resolve() or wiki.resolve() in out.parents:
        print(f"refusing to export into the wiki itself ({out})", file=sys.stderr)
        return 2
    state = _read_state(out)
    if state and state.get("name") != name:
        print(f"{out} holds export {state.get('name')!r}, not {name!r}", file=sys.stderr)
        return 2
    edited = _edited_there(out, state, name, wiki) if state else []
    if state and _new_log_entries(out, state):
        edited.append("log.md (new entries)")
    if edited and not args.force:
        print("these pages were changed there and not brought back yet; run `wiki-tool.py import "
              f"{name} --from {out}` first (or --force to overwrite them):\n  " + "\n  ".join(edited), file=sys.stderr)
        return 1
    if args.hooks:
        extra, why = hook_files(Path(args.hooks).expanduser().resolve())
        if why:
            print(f"export {name}: nothing written: {why}", file=sys.stderr)
            return 1
    else:   # no --hooks: the hooks the last export carried stay as they were
        extra = {rel: (out / rel).read_text(encoding="utf-8") for rel in state.get("files", {})
                 if rel.startswith(EXPORT_HOOKS + "/") and (out / rel).is_file()}
    files, writable, problems = build_export(wiki, name, decls[name], extra)
    if problems:
        print(f"export {name}: nothing written, {len(problems)} problem(s) to fix in the wiki first:")
        for rel, n, msg in problems:
            print(f"  {rel}{':' + str(n) if n else ''}  {msg}")
        return 1
    lang = "zh" if str(load_settings(wiki).get("language", "")).lower().startswith("zh") else "en"
    out.mkdir(parents=True, exist_ok=True)
    touched = []
    for rel, text in files.items():
        f = out / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.is_file() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
            touched.append(rel)
    removed = [rel for rel in state.get("files", {}) if rel not in files and (out / rel).is_file()]
    for rel in removed:
        (out / rel).unlink()
    for rel, seed in ((EXPORT_INBOX, EXPORT_TEXT[lang]["inbox"]), ("log.md", EXPORT_TEXT[lang]["log"]),
                      (".gitattributes", EXPORT_GITATTRIBUTES)):
        if not (out / rel).exists():
            (out / rel).write_text(seed, encoding="utf-8")
            touched.append(rel)
    n_pages = len([r for r in files if r.split("/")[0] in PAGE_DIRS])
    changed = bool(touched or removed)
    if changed:
        with (out / "log.md").open("a", encoding="utf-8") as fh:
            fh.write(f"\n## [{today().isoformat()}] export | {n_pages} pages, {len(touched)} file(s) changed\n")
    seen = sorted({_sha(e) for e in _log_entries((out / "log.md").read_text(encoding="utf-8"))})
    commit = _git_out(wiki, "rev-parse", "HEAD")
    new_state = {"name": name, "product": PRODUCT, "version": TOOL_VERSION, "source_commit": commit,
                 "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                 "writable": sorted(writable), "files": {rel: _sha(t) for rel, t in sorted(files.items())},
                 "log_seen": seen}
    def norm(d):
        d = {k: v for k, v in d.items() if k not in ("source_commit", "exported_at", "version")}
        d["log_seen"] = sorted(set(d.get("log_seen", [])))
        return d
    same = norm(state) == norm(new_state)
    if changed or not same:
        (out / EXPORT_STATE).write_text(json.dumps(new_state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"export {name}: {n_pages} pages ({len(writable)} editable there) → {out}; "
          f"{len(touched)} written, {len(removed)} removed")
    if (out / ".git").exists() and not args.no_commit:
        dirty = subprocess.run(["git", "-C", str(out), "status", "--porcelain", "-z", "--", EXPORT_STATE, "log.md",
                                EXPORT_INBOX], capture_output=True, text=True).stdout
        paths = sorted(set(touched + removed + [e[3:] for e in dirty.split("\0") if len(e) > 3]))
        if not paths:
            print("nothing new to commit")
            return 0
        subprocess.run(["git", "-C", str(out), "add", "-A", "--", *paths], capture_output=True)
        r = subprocess.run(["git", "-C", str(out), "commit", "-q", "-m",
                            f"export {name}: {n_pages} pages ({today().isoformat()})"], capture_output=True, text=True)
        print("committed in the export repository; push it" if r.returncode == 0 else "nothing new to commit")
    return 0


def _git_out(where: Path, *a) -> str:
    r = subprocess.run(["git", "-C", str(where), *a], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def cmd_import(wiki: Path, args) -> int:
    src = Path(args.from_).expanduser().resolve()
    state = _read_state(src)
    if not state:
        print(f"{src} is not an export (no {EXPORT_STATE})", file=sys.stderr)
        return 2
    if state.get("name") != args.name:
        print(f"{src} holds export {state.get('name')!r}, not {args.name!r}", file=sys.stderr)
        return 2
    applied, created, conflicts, ignored, gone = [], [], [], [], []
    for rel in _edited_there(src, state, args.name, wiki):
        there = (src / rel).read_text(encoding="utf-8")
        here = wiki / rel
        if rel in state["files"]:
            if here.is_file() and _sha(here.read_text(encoding="utf-8")) == state["files"][rel]:
                here.write_text(there, encoding="utf-8")
                applied.append(rel)
            else:
                conflicts.append(rel)
        elif not here.exists():
            here.parent.mkdir(parents=True, exist_ok=True)
            here.write_text(there, encoding="utf-8")
            created.append(rel)
        else:
            conflicts.append(rel)
    for rel, h in state["files"].items():
        f = src / rel
        if rel in state["writable"]:
            if not f.exists():
                gone.append(rel)
        elif f.is_file() and _sha(f.read_text(encoding="utf-8")) != h:
            ignored.append(rel)
    lang = "zh" if str(load_settings(wiki).get("language", "")).lower().startswith("zh") else "en"
    seed = EXPORT_TEXT[lang]["inbox"]
    inbox = src / EXPORT_INBOX
    notes = _inbox_notes(src, wiki)
    entries = _new_log_entries(src, state)
    print(f"import {args.name} from {src}:")
    for label, items in (("updated here", applied), ("new pages here" + ("" if args.apply else " (add each to index.md)"),
                                                     created),
                         ("changed on both sides, left for you to merge by hand", conflicts),
                         ("deleted there, still here (delete by hand if meant)", gone),
                         ("read-only there but edited (ignored; the next export overwrites them)", ignored)):
        if items:
            print(f"  {label}:\n    " + "\n    ".join(items))
    if not (applied or created or conflicts or gone or ignored):
        print("  no page changes")
    if entries and not args.apply:
        print(f"  {len(entries)} new log entr(ies) there (--apply copies them into log.md here)")
    if notes:
        print("  inbox" + (" (copied into log.md here to fold into the right pages):" if args.apply else
                           " (fold each line into the right page, then run with --clear-inbox):")
              + "\n    " + "\n    ".join(notes.splitlines()))
    if not args.apply:
        if args.clear_inbox and inbox.is_file():
            inbox.write_text(seed, encoding="utf-8")
            print("  inbox cleared there; commit and push the export repository")
        if applied or created:
            print("  commit those files here by name, then export again")
        return 1 if conflicts else 0
    return _import_apply(wiki, src, state, args.name, applied, created, entries, notes, seed, conflicts)


def _import_apply(wiki, src, state, name, applied, created, entries, notes, seed, conflicts) -> int:
    """--apply: index lines for new pages, the log entries and inbox lines into log.md, one commit by name."""
    import json
    in_git = (wiki / ".git").exists()
    shared = ["index.md", "log.md"]
    dirty_before = _git_out(wiki, "status", "--porcelain", "--", *shared) if in_git else ""
    touched = list(applied) + list(created)
    for rel in created:
        meta = read_page(wiki / rel)[0]
        title = str(meta.get("title") or "").strip()
        _index_insert(wiki, str(Path(rel).parent.as_posix()), f"- [[{Path(rel).stem}]]" + (f" — {title}" if title else ""))
    if created:
        touched.append("index.md")
    add = []
    for e in entries:
        head, *rest = e.splitlines()
        add.append(re.sub(r"^(## \[[^\]]*\]\s*[^|]*\|\s*)", rf"\1{name}: ", head) + ("\n" + "\n".join(rest) if rest else ""))
    if notes:
        add.append(f"## [{today().isoformat()}] inbox | {name}: fold these into the right pages\n" + "\n".join(
            l if l.lstrip().startswith(("-", "*")) else "- " + l for l in notes.splitlines() if l.strip()))
    if add:
        with (wiki / "log.md").open("a", encoding="utf-8") as fh:
            fh.write("\n" + "\n\n".join(add) + "\n")
        touched.append("log.md")
    # what was carried is marked in the export, so it is not carried twice
    if entries:
        st = dict(state)
        st["log_seen"] = sorted(set(state.get("log_seen", [])) | {_sha(e) for e in entries})
        (src / EXPORT_STATE).write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if notes:
        (src / EXPORT_INBOX).write_text(seed, encoding="utf-8")
    if not touched:
        return 1 if conflicts else 0
    if not in_git:
        return 1 if conflicts else 0
    if dirty_before:
        print("  index.md or log.md had changes of someone else's here: written, not committed; commit by hand")
        return 3
    subprocess.run(["git", "-C", str(wiki), "add", "--", *sorted(set(touched))], capture_output=True)
    r = subprocess.run(["git", "-C", str(wiki), "commit", "-q", "-m",
                        f"import {name}: {len(applied)} updated, {len(created)} new, {len(entries)} log entr(ies)"
                        + (", inbox" if notes else "")], capture_output=True, text=True)
    print("  committed here: " + ("yes" if r.returncode == 0 else "no\n" + (r.stdout + r.stderr).strip()[-1500:]))
    return 1 if conflicts else 3 if r.returncode else 0


def export_check(wiki: Path) -> list:
    """(severity, message) for `check`: pages headed for an export that would be refused."""
    schema = wiki / "SCHEMA.md"
    decls = export_decls(schema.read_text(encoding="utf-8", errors="replace")) if schema.exists() else {}
    out = []
    known = set(decls) | {SHARE}
    for d in PAGE_DIRS:
        for p in all_md(wiki, d):
            for v in page_visibility(read_page(p)[0]):
                if v not in known:
                    out.append(("warn", f"{p.relative_to(wiki).as_posix()}: visibility `{v}` is not an export "
                                        f"declared in SCHEMA.md (declared: {', '.join(sorted(known))})"))
    for name, terms in decls.items():
        for rel, n, msg in build_export(wiki, name, terms)[2]:
            out.append(("error", f"export {name}: {rel}{':' + str(n) if n else ''} {msg}"))
    return out


# ---------------------------------------------------------------------------
# hooks

HOOK_DRIVER = r'''
import os, subprocess, sys

def git(*a):
    return subprocess.run(["git", "-c", "core.quotePath=false", *a], capture_output=True, text=True)

def settings_from(schema_text):
    pats, exempt, key = [], [], None
    global SECRETS_WARN
    SECRETS_WARN = False
    if schema_text.startswith("---"):
        for line in schema_text.splitlines()[1:]:
            if line.strip() == "---":
                break
            if line[:1] in " \t" and line.strip().startswith("- ") and key:
                (pats if key == "leak_patterns" else exempt if key == "leak_exempt_paths" else []).append(
                    line.strip()[2:].strip().strip("'\""))
            elif ":" in line:
                key, val = (x.strip() for x in line.split(":", 1))
                if key == "secrets_policy":
                    SECRETS_WARN = val.split(" #")[0].strip().strip("'\"").lower() == "warn"
    return pats, exempt

TEXT = (".md", ".txt", ".csv", ".tsv", ".json", ".yaml", ".yml", ".env", ".conf", ".ini", ".toml")
SECRETS_WARN = False

def scan(files, read):
    """Return the number of leaks."""
    pats, exempt = settings_from(read("SCHEMA.md") or "")
    leaks = 0
    for f in files:
        if not f.lower().endswith(TEXT) or any(f == e or f.startswith(e.rstrip("/") + "/") for e in exempt):
            continue
        for label, prefix in scan_text(read(f) or "", pats):
            if SECRETS_WARN:
                print(f"[secret] {f} looks like {label}: {prefix}… (allowed: secrets_policy: warn)")
            else:
                print(f"[LEAK] {f} looks like {label}: {prefix}…")
                leaks += 1
    return leaks

def blobs(listing):
    """{path: text} for `ls-files -s -z` or `ls-tree -r -z` output, read in one `cat-file --batch`."""
    want = {}
    for item in listing.split(b"\0"):
        meta, _, path = item.partition(b"\t")
        meta = meta.decode().split()
        path = path.decode("utf-8", "replace")
        if path.endswith(".md") and (meta[1] == "blob" or meta[2] == "0"):
            want[path] = meta[2] if meta[1] == "blob" else meta[1]
    p = subprocess.run(["git", "cat-file", "--batch"], input="\n".join(want.values()).encode() + b"\n", capture_output=True)
    out, at = {}, 0
    for path in want:
        end = p.stdout.index(b"\n", at)
        size = int(p.stdout[at:end].split()[2])
        out[path] = p.stdout[end + 1:end + 1 + size].decode("utf-8", "replace")
        at = end + size + 2
    return out

def page_check():
    """Problems this commit adds: links to no page, pages no index lists, missing keys. What was already
    broken before it is somebody else's and is only counted."""
    where = [*PAGE_DIRS, *ROOT_DOCS]
    raw = lambda *a: subprocess.run(["git", *a], capture_output=True).stdout
    now = blobs(raw("ls-files", "-s", "-z", "--", *where))
    if "SCHEMA.md" not in now:
        return 0
    required = parse_fm(split_frontmatter(now["SCHEMA.md"])[0]).get("required") or REQUIRED
    found = page_problems(now, required)
    parents = [r for r in ("HEAD", "MERGE_HEAD") if git("rev-parse", "-q", "--verify", r).returncode == 0]
    if not parents:
        return 0   # the first commit of a folder that existed before: `check` lists what is open
    before = set()
    for r in parents:
        before |= set(page_problems(blobs(raw("ls-tree", "-r", "-z", r, "--", *where)), required))
    new = [x for x in found if x not in before]
    here = {}
    for d in PAGE_DIRS:
        for folder, _, names in os.walk(d):
            for n in names:
                here.setdefault(n, os.path.join(folder, n).replace(os.sep, "/"))
    unstaged = git("diff", "--name-only").stdout.splitlines()
    for tag, page, detail in new:
        print(f"[{tag}] " + PROBLEM_TEXT[tag].format(page, detail))
        if tag == "broken" and detail + ".md" in here and here[detail + ".md"] not in now:
            print(f"    that page is in this folder but not in the commit: git add {here[detail + '.md']}")
        elif tag == "broken":
            print("    write that page, or change the link (a page this commit renames or removes: fix the pages linking to it)")
        elif tag == "index":
            lists = [f for f in unstaged if (f == "index.md" or f.endswith("/_index.md")) and os.path.exists(f)]
            stem = page.rsplit("/", 1)[-1][:-3]
            ready = [f for f in lists if stem in open(f, encoding="utf-8", errors="replace").read()]
            print(f"    its line is written but not in the commit: git add {ready[0]}" if ready else
                  "    add a line for it to index.md, or to the _index.md of its folder if there is one")
        else:
            print(f"    add `{detail}:` to the lines between the --- marks at the top of the page")
    if new:
        print(f"\nRejected: this commit would leave {len(new)} problem(s) for everyone who pulls it. Fix them and commit again.")
    if len(found) > len(new):
        print(f"note: {len(found) - len(new)} older problem(s) were there before this commit; `wiki-tool.py check` lists them")
    return len(new)

def main(kind):
    leaks = problems = 0
    if kind == "pre-commit":
        problems = page_check()
        files = git("diff", "--cached", "--name-only", "--diff-filter=ACMRD").stdout.splitlines()
        leaks = scan(files, lambda f: git("show", f":{f}").stdout if git("cat-file", "-e", f":{f}").returncode == 0 else "")
    else:
        for line in sys.stdin:
            old, new, _ref = line.split()
            if set(new) == {"0"}:
                continue
            rng = [new] if set(old) == {"0"} else [old, new]
            if len(rng) == 1:
                files = git("ls-tree", "-r", "--name-only", new).stdout.splitlines()
            else:
                files = git("diff", "--name-only", "--diff-filter=ACMR", old, new).stdout.splitlines()
            leaks += scan(files, lambda f, n=new: git("show", f"{n}:{f}").stdout if git("cat-file", "-e", f"{n}:{f}").returncode == 0 else "")
    if leaks:
        print("\nRejected: plaintext secrets found. Keep values in a secret store and write a pointer "
              "(env:NAME, 1password:..., keychain:...) on the page.")
    if leaks or problems:
        sys.exit(1)
'''


def hook_text(kind: str) -> str:
    """A hook that runs where the skill is not installed: the scan and the page check are copied into it."""
    import inspect
    shared = "\n\n".join(inspect.getsource(f) for f in
                         (split_frontmatter, _strip_comment, _scalar, parse_fm, strip_code, wikilinks, page_problems))
    constants = "\n".join(f"{n} = {v!r}" for n, v in (("PAGE_DIRS", PAGE_DIRS), ("ROOT_DOCS", ROOT_DOCS),
                          ("SECTION_INDEX", SECTION_INDEX), ("PROBLEM_TEXT", PROBLEM_TEXT), ("REQUIRED", DEFAULTS["required"])))
    return (f"#!/usr/bin/env python3\n# {kind} hook generated by {PRODUCT} {TOOL_VERSION} wiki-tool.py; "
            f"self-contained: secret scan" + (" and page check" if kind == "pre-commit" else "") + ".\n"
            f"{LEAK_CORE}\n{constants}\n\n{shared}\n{HOOK_DRIVER}\nmain({kind!r})\n")


def is_our_hook(target: Path) -> bool:
    head = target.read_text(encoding="utf-8", errors="replace").splitlines()[:2]
    return len(head) == 2 and f"hook generated by {PRODUCT} " in head[1]


def hook_state(wiki: Path) -> str:
    """ok | missing | from an older version. Somebody's own hook counts as ok: it is theirs to keep."""
    if not (wiki / ".git").is_dir():
        return "ok"   # not a clone, or a worktree that uses the hooks of its clone
    target = wiki / ".git" / "hooks" / "pre-commit"
    if not target.exists():
        return "missing"
    body = lambda text: text.split("\n", 2)[-1]   # without the line that names the version
    if is_our_hook(target) and body(target.read_text(encoding="utf-8", errors="replace")) != body(hook_text("pre-commit")):
        return "from an older version"
    return "ok"


def install_hook(target: Path, kind: str, force: bool) -> int:
    ours = target.exists() and is_our_hook(target)
    if target.exists() and not ours and not force:
        alt = target.with_name(target.name + ".llm-wiki-ytplus")
        print(f"{target} already exists; wrote {alt.name} instead. Merge it by hand or rerun with --force "
              f"(the old hook is then kept as {target.name}.bak).", file=sys.stderr)
        target = alt
    elif target.exists() and not ours:
        target.rename(target.with_name(target.name + ".bak"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(hook_text(kind), encoding="utf-8")
    target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"{'updated' if ours else 'installed'} {kind} hook: {target}")
    return 0


def cmd_hook(wiki: Path, args) -> int:
    if args.bare:
        return install_hook(Path(args.bare).expanduser() / "hooks" / "pre-receive", "pre-receive", args.force)
    if not (wiki / ".git").is_dir():
        print(f"{wiki} is not a git repository (git init first, or use --bare for a server repo)", file=sys.stderr)
        return 2
    return install_hook(wiki / ".git" / "hooks" / "pre-commit", "pre-commit", args.force)


# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# search (Karpathy: "a naive search script as the need arises"; keyword only, Python's own SQLite)

CJK = "\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af"
SEARCH_CHUNK = 800            # characters per indexed piece; a heading starts a new one
SEARCH_RAW_SUFFIX = {".md", ".txt"}
SEARCH_SCHEMA = "2"           # bump when tokens, pieces or tables change: the originals' cache is rebuilt


def search_tokens(text: str, query: bool = False) -> list:
    """Words as they are, Chinese / Japanese / Korean runs as overlapping pairs (SQLite cannot segment
    them). A run's last character is also kept alone, so a one-character query can match by prefix."""
    out = []
    for m in re.finditer(rf"[{CJK}]+|[^\W_{CJK}]+", text):
        w = m.group().lower()
        if re.match(rf"[{CJK}]", w):
            out += [w[i:i + 2] for i in range(len(w) - 1)]
            if not query or len(w) == 1:
                out.append(w[-1])
        else:
            out.append(w)
    return out


def search_pieces(text: str, title: str):
    """(first line, last line, title + nearest heading, text) for each piece of one file."""
    buf, start, size, head = [], 1, 0, ""
    for n, line in enumerate(text.splitlines(), 1):
        heading = re.match(r"#{1,6} +(.+)", line)
        if buf and (heading or size + len(line) > SEARCH_CHUNK):
            yield start, n - 1, f"{title} {head}", "\n".join(buf)
            buf, size = [], 0
        if heading:
            head = heading.group(1)
        if not buf:
            start = n
        buf.append(line)
        size += len(line)
    if buf:
        yield start, n, f"{title} {head}", "\n".join(buf)


def _search_tables(db) -> None:
    db.executescript("""
        create table meta(schema text);
        create table files(path text primary key, mtime integer, size integer);
        create table pieces(id integer primary key autoincrement, path text, first integer, last integer);
        create index pieces_path on pieces(path);
        create virtual table words using fts5(title, body, content='', tokenize='unicode61');""")
    db.execute("insert into meta values(?)", (SEARCH_SCHEMA,))


def _search_add(db, rel: str, text: str) -> None:
    fm = parse_fm(split_frontmatter(text)[0]) if text.startswith("---") else {}
    aliases = " ".join(page_aliases(fm))
    title = " ".join(x for x in (rel, str(fm.get("title") or ""), aliases) if x)
    for first, last, head, body in search_pieces(text, title):
        cur = db.execute("insert into pieces(path, first, last) values(?,?,?)", (rel, first, last))
        db.execute("insert into words(rowid, title, body) values(?,?,?)",
                   (cur.lastrowid, " ".join(search_tokens(head)), " ".join(search_tokens(body))))


def _search_files(wiki: Path, raw: bool) -> dict:
    """{path from the wiki root: Path}: the pages, or the text files under raw/."""
    if not raw:
        return {p.relative_to(wiki).as_posix(): p for d in PAGE_DIRS for p in all_md(wiki, d)
                if not is_template(p) and not is_index(p)}
    out = {}
    for d, dirs, names in os.walk(wiki / "raw"):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for name in names:
            if not name.startswith(".") and Path(name).suffix.lower() in SEARCH_RAW_SUFFIX:
                p = Path(d) / name
                out[p.relative_to(wiki).as_posix()] = p
    return out


def _search_refresh(db, files: dict) -> None:
    """Bring the originals' cache up to date: only files whose size or time changed are read again."""
    row = db.execute("select schema from meta").fetchone() if db.execute(
        "select 1 from sqlite_master where name='meta'").fetchone() else None
    total = db.execute("select coalesce(max(id), 0), count(*) from pieces").fetchone() if row else (0, 0)
    # a contentless table cannot drop words: pieces of changed files are only unlinked (their numbers are
    # never used again: autoincrement), so rebuild now and then
    if not row or row[0] != SEARCH_SCHEMA or total[0] > 1000 and total[1] < total[0] * 0.7:
        for t in ("meta", "files", "pieces", "words"):
            db.execute(f"drop table if exists {t}")
        _search_tables(db)
    known = {p: (m, z) for p, m, z in db.execute("select path, mtime, size from files")}
    now = {}
    for rel, p in files.items():
        try:
            st = p.stat()
            now[rel] = (st.st_mtime_ns, st.st_size)
        except OSError:
            continue
    changed = [rel for rel in now if known.get(rel) != now[rel]]
    for rel in [*changed, *(set(known) - set(now))]:
        db.execute("delete from pieces where path=?", (rel,))
        db.execute("delete from files where path=?", (rel,))
    for rel in changed:
        _search_add(db, rel, files[rel].read_text(encoding="utf-8", errors="replace"))
        db.execute("insert into files values(?,?,?)", (rel, *now[rel]))
    db.commit()


def search_db(wiki: Path, raw: bool):
    """(connection, note). Pages: indexed in memory on every call, so nothing can be out of date.
    Originals: a cache outside the wiki, safe to delete."""
    import sqlite3
    files = _search_files(wiki, raw)
    if raw:
        cache = state_home() / "search" / (hashlib.sha256(str(wiki.resolve()).encode()).hexdigest()[:12] + ".db")
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            if not cache.exists():
                os.close(os.open(cache, os.O_CREAT | os.O_WRONLY, 0o600))   # it holds words from private originals
            db = sqlite3.connect(cache, timeout=60)
            try:
                _search_refresh(db, files)
            except sqlite3.OperationalError:
                raise
            except sqlite3.DatabaseError:      # a damaged cache: it is only a copy, start over
                db.close()
                cache.write_bytes(b"")
                db = sqlite3.connect(cache, timeout=60)
                _search_refresh(db, files)
            return db, ""
        except (OSError, sqlite3.OperationalError):    # a sandbox that may read the home folder but not write it
            try:
                db = sqlite3.connect(f"{cache.as_uri()}?mode=ro", uri=True, timeout=60)
                if db.execute("select schema from meta").fetchone()[0] == SEARCH_SCHEMA:
                    return db, "(this session cannot write the search cache: originals added since the last search are missing)"
            except (sqlite3.Error, TypeError):
                pass
    db = sqlite3.connect(":memory:")
    _search_tables(db)
    for rel, p in files.items():
        _search_add(db, rel, p.read_text(encoding="utf-8", errors="replace"))
    return db, ""


def search(db, wordings: list, limit: int) -> list:
    """[(path, first, last, wordings that found it)], best first. Each wording ranks files by their best
    piece (BM25, a word in the title counts more); a file's places in the lists are then added up."""
    score, where, by = {}, {}, {}
    for wording in wordings:
        terms = [f'"{t}"*' if len(t) == 1 and re.match(rf"[{CJK}]", t) else f'"{t}"'
                 for t in dict.fromkeys(search_tokens(wording, query=True))]
        if not terms:
            continue
        rows = db.execute("select p.path, p.first, p.last from words join pieces p on p.id = words.rowid "
                          "where words match ? order by bm25(words, 3.0, 1.0) limit 400", (" OR ".join(terms),))
        seen = {}
        for path, first, last in rows:
            seen.setdefault(path, (first, last))
        for place, (path, span) in enumerate(seen.items(), 1):
            gain = 1 / (5 + place)
            if gain > max(by.get(path, {}).values(), default=0):
                where[path] = span
            by.setdefault(path, {})[wording] = gain
            score[path] = score.get(path, 0) + gain
    best = sorted(score, key=lambda p: (-score[p], p))[:limit]
    return [(p, *where[p], [w for w in wordings if w in by[p]]) for p in best]


def _search_line(lines: list, first: int, last: int, tokens: set, width: int) -> tuple:
    """(line number, excerpt) of the line in a piece that holds most of the searched words."""
    n = max(range(first, min(last, len(lines)) + 1),
            key=lambda i: (len(tokens & set(search_tokens(lines[i - 1]))), -i), default=first)
    line = " ".join(lines[n - 1].split()) if n <= len(lines) else ""
    hits = [m.start() for t in tokens for m in re.finditer(re.escape(t), line.lower())]
    at = max((sum(a <= h < a + width for h in hits), -a) for a in [0, *(max(0, h - 20) for h in hits)])[1] * -1
    return n, ("…" if at else "") + line[at:at + width] + ("…" if at + width < len(line) else "")


def _alias_matches(wiki: Path, wordings: list) -> dict:
    """{rel_path: bonus} for pages whose stem, title or `aliases` match a wording directly (handles nicknames,
    homophones and punctuation names like C++ that word tokenizers strip)."""
    out = {}
    q_norms = [(w, _norm_alias(w), w.strip().lower()) for w in wordings if w and w.strip()]
    if not q_norms:
        return out
    for rel, p in _search_files(wiki, raw=False).items():
        fm, _, text = read_page(p)
        n_lines = max(1, len(text.splitlines()))
        names = [p.stem, str(fm.get("title") or "").strip(), *page_aliases(fm)]
        best = 0.0
        matched = []
        for w, qn, ql in q_norms:
            hit = 0.0
            for nm in names:
                if not nm:
                    continue
                nn, nl = _norm_alias(nm), nm.strip().lower()
                if nl == ql or (qn and nn == qn):
                    hit = max(hit, 0.6)
                elif len(ql) >= 2 and (ql in nl or (len(qn) >= 2 and qn in nn)):
                    hit = max(hit, 0.25)
            if hit > 0:
                best += hit
                matched.append(w)
        if best > 0:
            out[rel] = (best, (1, min(20, n_lines)), matched)
    return out


def cmd_search(wiki: Path, args) -> int:
    try:
        db, note = search_db(wiki, args.raw)
    except Exception as e:
        if "fts5" not in str(e):
            raise
        print("this Python's SQLite has no full-text search (fts5); search the pages with grep instead", file=sys.stderr)
        return 2
    found = search(db, args.wording, args.limit * 2 if not args.raw else args.limit)
    if not args.raw:
        direct = _alias_matches(wiki, args.wording)
        if direct:
            merged_score, spans, words_by = {}, {}, {}
            for rank, (rel, first, last, ws) in enumerate(found, 1):
                merged_score[rel] = 1.0 / (2 + rank)
                spans[rel] = (first, last)
                words_by[rel] = list(ws)
            for rel, (bonus, span, ws) in direct.items():
                merged_score[rel] = merged_score.get(rel, 0.0) + bonus
                spans.setdefault(rel, span)
                words_by[rel] = list(dict.fromkeys([*words_by.get(rel, []), *ws]))
            ordered = sorted(merged_score, key=lambda r: (-merged_score[r], r))[:args.limit]
            found = [(r, *spans[r], words_by[r]) for r in ordered]
        else:
            found = found[:args.limit]
    for i, (rel, first, last, _) in enumerate(found, 1):
        text = (wiki / rel).read_text(encoding="utf-8", errors="replace") if (wiki / rel).exists() else ""
        fm = parse_fm(split_frontmatter(text)[0]) if text.startswith("---") else {}
        title = fm.get("title") or ""
        aliases = page_aliases(fm) if not args.raw else []
        tr = page_trust(fm) if not args.raw else ""
        badges = ""
        if aliases:
            badges += f" (aliases: {', '.join(aliases[:4])})"
        if tr == "external":
            badges += " [trust: external]"
        if not args.raw and str(fm.get("contested", "")).lower() == "true":
            badges += " [contested]"
        n, excerpt = _search_line(text.splitlines(), first, last,
                                  {t for w in args.wording for t in search_tokens(w, query=True)}, args.width)
        print(f"{i}. {rel}:{n}" + (f"  {title}" if title else "") + badges + f"\n   {excerpt}")
    if note:
        print(note)
    if not found:
        print("nothing found")
    if not found or len(args.wording) < 2:
        print("Not it? Search again with the words the page itself would use (names, products, the plain term), "
              'several wordings in one call: search "wording 1" "wording 2".'
              + ("" if args.raw else " Still nothing: --raw searches the originals.")
              + " Not found is not the same as not there.")
    return 0 if found else 1


# ---------------------------------------------------------------------------
# pin: refresh `based_on_sha` evidence watermarks on a derived page

def _resolve_page_arg(wiki: Path, raw_arg: str) -> Path | None:
    cand = wiki / raw_arg
    if cand.is_file():
        return cand
    if not raw_arg.endswith(".md") and (wiki / f"{raw_arg}.md").is_file():
        return wiki / f"{raw_arg}.md"
    stem = Path(raw_arg).stem
    hits = [p for d in PAGE_DIRS for p in all_md(wiki, d) if p.stem == stem and not is_template(p) and not is_index(p)]
    return hits[0] if len(hits) == 1 else None


def cmd_pin(wiki: Path, args) -> int:
    page = _resolve_page_arg(wiki, args.page)
    if page is None:
        print(f"page not found: {args.page!r}", file=sys.stderr)
        return 1
    by_stem = {p.stem: p for d in PAGE_DIRS for p in all_md(wiki, d) if not is_template(p) and not is_index(p)}
    fm_lines, body = split_frontmatter(page.read_text(encoding="utf-8"))
    if not fm_lines:
        print(f"{page.relative_to(wiki)} has no frontmatter", file=sys.stderr)
        return 1
    fm = parse_fm(fm_lines)
    targets = page_based_on(fm)
    for extra in args.based_on or []:
        t = extra.strip().strip("[]").removesuffix(".md").split("/")[-1]
        if t and t not in targets:
            targets.append(t)
    if not targets:
        print(f"{page.relative_to(wiki)} has no `based_on` targets; pass `--based-on <page>`", file=sys.stderr)
        return 1
    missing = [t for t in targets if t not in by_stem]
    if missing:
        print(f"based_on page(s) not found: {', '.join(missing)}", file=sys.stderr)
        return 1
    shas = [f"{t}:{page_body_sha(by_stem[t])}" for t in targets]
    date = today().isoformat()
    new_fm, skip_list = [], False
    seen_based, seen_sha, seen_upd = False, False, False
    for raw in fm_lines:
        if skip_list:
            if raw[:1] in (" ", "\t") and raw.strip().startswith("- "):
                continue
            skip_list = False
        if raw[:1] not in (" ", "\t") and ":" in raw and not raw.lstrip().startswith("#"):
            k = raw.split(":", 1)[0].strip()
            if k == "based_on":
                new_fm.append("based_on: [" + ", ".join(targets) + "]")
                seen_based, skip_list = True, True
                continue
            if k == "based_on_sha":
                new_fm.append("based_on_sha: [" + ", ".join(shas) + "]")
                seen_sha, skip_list = True, True
                continue
            if k == "updated":
                new_fm.append(f"updated: {date}")
                seen_upd = True
                continue
        new_fm.append(raw)
    if not seen_upd:
        new_fm.append(f"updated: {date}")
    if not seen_based:
        new_fm.append("based_on: [" + ", ".join(targets) + "]")
    if not seen_sha:
        new_fm.append("based_on_sha: [" + ", ".join(shas) + "]")
    page.write_text("---\n" + "\n".join(new_fm) + "\n---\n" + body + ("\n" if not body.endswith("\n") else ""),
                    encoding="utf-8")
    print(f"pinned {page.relative_to(wiki).as_posix()} -> {', '.join(shas)}")
    return 0


# ---------------------------------------------------------------------------
# commit: multi-session safe commit + in-memory remote merge push

class _FileLock:
    def __init__(self, path: Path, timeout: float = 60.0):
        self.path = path
        self.timeout = timeout
        self.fh = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(self.path, "a+", encoding="utf-8")
        deadline = time.time() + self.timeout
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.fh.seek(0)
                    msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.time() >= deadline:
                    self.fh.close()
                    self.fh = None
                    raise TimeoutError(f"commit lock busy after {self.timeout:.0f}s: {self.path}")
                time.sleep(0.1)

    def __exit__(self, *_):
        if self.fh is not None:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.fh.seek(0)
                    msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            self.fh.close()
            self.fh = None


def _blobs_from_listing(wiki: Path, listing: bytes) -> dict:
    want = {}
    for item in listing.split(b"\0"):
        meta, _, path = item.partition(b"\t")
        parts = meta.decode().split()
        rel = path.decode("utf-8", "replace")
        if len(parts) >= 3 and rel.endswith(".md") and (parts[1] == "blob" or parts[2] == "0"):
            want[rel] = parts[2] if parts[1] == "blob" else parts[1]
    if not want:
        return {}
    p = subprocess.run(["git", "-C", str(wiki), "cat-file", "--batch"],
                       input="\n".join(want.values()).encode() + b"\n", capture_output=True)
    out, at = {}, 0
    for rel in want:
        end = p.stdout.index(b"\n", at)
        size = int(p.stdout[at:end].split()[2])
        out[rel] = p.stdout[end + 1:end + 1 + size].decode("utf-8", "replace")
        at = end + size + 2
    return out


def _filter_index_for_commit(disk_text: str, head_text: str, uncommitted_other_stems: set) -> str:
    """Drop newly added `- [[other]]` index lines whose page exists on disk only in another session's
    uncommitted work; leave the working-tree index.md untouched so that session keeps its line."""
    if not uncommitted_other_stems:
        return disk_text
    head_lines = set(head_text.splitlines())
    kept = []
    for line in disk_text.splitlines():
        if line not in head_lines and line.lstrip().startswith(("- [[", "* [[")):
            links = wikilinks(line)
            if links and links[0] in uncommitted_other_stems:
                continue
        kept.append(line)
    return "\n".join(kept) + ("\n" if disk_text.endswith("\n") else "")


def _merge_trees_in_memory(wiki: Path, remote_sha: str, local_sha: str) -> tuple:
    """Return (ok: bool, tree_sha_or_error: str) without touching the working tree or shared git index."""
    r = _git("-C", str(wiki), "merge-tree", "--write-tree", remote_sha, local_sha)
    if r.returncode == 0:
        return True, r.stdout.splitlines()[0].strip()
    if r.returncode == 1:
        conflicts = [l for l in (r.stdout + "\n" + r.stderr).splitlines() if "CONFLICT" in l]
        return False, "\n".join(conflicts) or (r.stdout + r.stderr).strip()
    # Fallback for Git < 2.38 without `merge-tree --write-tree`: temporary index 3-way merge
    import tempfile
    base_r = _git("-C", str(wiki), "merge-base", remote_sha, local_sha)
    base = base_r.stdout.strip() if base_r.returncode == 0 else ""
    with tempfile.TemporaryDirectory() as td:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(td) / "idx")}
        g = lambda *a: subprocess.run(["git", "-c", "core.quotePath=false", "-C", str(wiki), *a],
                                      capture_output=True, text=True, env=env)
        trees = [x for x in (base, remote_sha, local_sha) if x]
        if g("read-tree", "-m", *trees).returncode != 0:
            return False, "3-way read-tree failed"
        unmerged = g("ls-files", "-u").stdout.splitlines()
        if unmerged:
            by_path: dict = {}
            for line in unmerged:
                meta, _, path = line.partition("\t")
                stage = meta.split()[2]
                by_path.setdefault(path, {})[stage] = meta.split()[1]
            for path, stages in by_path.items():
                if not all(k in stages for k in ("1", "2", "3")):
                    return False, f"CONFLICT (add/delete): {path}"
                f1, f2, f3 = Path(td) / "s1", Path(td) / "s2", Path(td) / "s3"
                for st, fp in (("1", f1), ("2", f2), ("3", f3)):
                    fp.write_bytes(subprocess.check_output(["git", "-C", str(wiki), "cat-file", "blob", stages[st]]))
                union = ["--union"] if path.endswith(("log.md", "inbox.md")) else []
                mf = subprocess.run(["git", "-C", str(wiki), "merge-file", "-p", *union, str(f2), str(f1), str(f3)],
                                    capture_output=True)
                if mf.returncode != 0:
                    return False, f"CONFLICT (content): Merge conflict in {path}"
                blob = subprocess.run(["git", "-C", str(wiki), "hash-object", "-w", "--stdin"],
                                      input=mf.stdout, capture_output=True, check=True).stdout.decode().strip()
                g("update-index", "--force-remove", "--", path)
                g("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
        wt = g("write-tree")
        return (True, wt.stdout.strip()) if wt.returncode == 0 else (False, wt.stderr.strip())


def _apply_incoming_files(wiki: Path, from_sha: str, to_sha: str) -> list:
    """Bring files changed between `from_sha` and `to_sha` (remote side of an in-memory merge) into the
    shared index and working tree without clobbering another local session's dirty edits."""
    notes = []
    diff = _git("-C", str(wiki), "diff-tree", "-r", "-z", "--name-status", from_sha, to_sha)
    parts = diff.stdout.split("\0")
    i = 0
    while i + 1 < len(parts):
        status, rel = parts[i], parts[i + 1]
        i += 2
        if not status:
            continue
        full = wiki / rel
        had_before = _git("-C", str(wiki), "cat-file", "-e", f"{from_sha}:{rel}").returncode == 0
        old_bytes = subprocess.run(["git", "-C", str(wiki), "cat-file", "blob", f"{from_sha}:{rel}"],
                                   capture_output=True).stdout if had_before else None
        if status.startswith("D"):
            if not full.exists() or (old_bytes is not None and full.read_bytes() == old_bytes):
                if full.exists():
                    full.unlink()
            else:
                notes.append(f"kept dirty local file {rel} (deleted upstream)")
            _git("-C", str(wiki), "update-index", "--force-remove", "--", rel)
            continue
        meta = _git("-C", str(wiki), "ls-tree", to_sha, "--", rel).stdout.split()
        if len(meta) < 3:
            continue
        mode, blob = meta[0], meta[2]
        new_bytes = subprocess.run(["git", "-C", str(wiki), "cat-file", "blob", blob], capture_output=True).stdout
        _git("-C", str(wiki), "update-index", "--add", "--cacheinfo", f"{mode},{blob},{rel}")
        disk_clean = (not full.exists() and old_bytes is None) or (
            full.is_file() and old_bytes is not None and full.read_bytes() == old_bytes)
        if disk_clean:
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_bytes(new_bytes)
        elif full.is_file() and old_bytes is not None:
            import tempfile
            with tempfile.TemporaryDirectory() as td:
                fb, fd, fn = Path(td) / "base", Path(td) / "disk", Path(td) / "new"
                fb.write_bytes(old_bytes)
                fd.write_bytes(full.read_bytes())
                fn.write_bytes(new_bytes)
                union = ["--union"] if rel.endswith(("log.md", "inbox.md")) else []
                mf = subprocess.run(["git", "-C", str(wiki), "merge-file", "-p", *union, str(fd), str(fb), str(fn)],
                                    capture_output=True)
                if mf.returncode == 0:
                    full.write_bytes(mf.stdout)
                else:
                    notes.append(f"left dirty local edits in {rel} untouched (overlaps remote change)")
        else:
            notes.append(f"left untracked local file {rel} untouched")
    return notes


def cmd_commit(wiki: Path, args) -> int:
    if not (wiki / ".git").exists():
        print(f"{wiki} is not a git repository", file=sys.stderr)
        return 2
    wiki_real = wiki.resolve()
    rels = []
    for raw_p in args.paths:
        if raw_p.strip() in (".", "..", "*") or "*" in raw_p or "?" in raw_p:
            print(f"refusing {raw_p!r}: pass explicit file paths so another session's work is not swept in",
                  file=sys.stderr)
            return 2
        cand = Path(raw_p)
        full = (cand if cand.is_absolute() else (wiki / cand)).resolve()
        try:
            rel = full.relative_to(wiki_real).as_posix()
        except ValueError:
            print(f"path outside wiki: {raw_p}", file=sys.stderr)
            return 2
        if full.is_dir():
            print(f"refusing folder {rel!r}: name the exact files you changed", file=sys.stderr)
            return 2
        if rel not in rels:
            rels.append(rel)

    import tempfile
    lock_path = wiki / ".git" / "wiki-tool-commit.lock"
    try:
        with _FileLock(lock_path, timeout=60.0):
            has_head = _git("-C", str(wiki), "rev-parse", "-q", "--verify", "HEAD").returncode == 0
            head_sha = _git("-C", str(wiki), "rev-parse", "HEAD").stdout.strip() if has_head else ""
            head_tree = _git("-C", str(wiki), "rev-parse", "HEAD^{tree}").stdout.strip() if has_head else ""

            with tempfile.TemporaryDirectory() as td:
                tmp_idx = Path(td) / "index"
                env = {**os.environ, "GIT_INDEX_FILE": str(tmp_idx)}
                g_idx = lambda *a: subprocess.run(["git", "-c", "core.quotePath=false", "-C", str(wiki), *a],
                                                  capture_output=True, text=True, env=env)
                if has_head:
                    r = g_idx("read-tree", "HEAD")
                    if r.returncode != 0:
                        print(r.stderr.strip(), file=sys.stderr)
                        return 1

                head_files = set(_git("-C", str(wiki), "ls-tree", "-r", "--name-only", "HEAD").stdout.splitlines()) \
                    if has_head else set()
                known_stems = {Path(f).stem for f in head_files if f.endswith(".md") and Path(f).name != SECTION_INDEX}
                for rel in rels:
                    if rel.endswith(".md") and Path(rel).name != SECTION_INDEX:
                        if (wiki / rel).is_file():
                            known_stems.add(Path(rel).stem)
                        else:
                            known_stems.discard(Path(rel).stem)
                disk_stems = {p.stem for d in PAGE_DIRS for p in all_md(wiki, d)
                              if not is_template(p) and not is_index(p)}
                uncommitted_other_stems = disk_stems - known_stems

                staged_entries = {}  # rel -> (mode, blob_sha) or None if deleted
                for rel in rels:
                    full = wiki / rel
                    if full.is_file():
                        data = full.read_bytes()
                        if (rel == "index.md" or rel.endswith("/" + SECTION_INDEX)) and uncommitted_other_stems:
                            head_idx = _git("-C", str(wiki), "show", f"HEAD:{rel}").stdout \
                                if (has_head and rel in head_files) else ""
                            filtered = _filter_index_for_commit(
                                data.decode("utf-8", "replace"), head_idx, uncommitted_other_stems)
                            data = filtered.encode("utf-8")
                        blob = subprocess.run(["git", "-C", str(wiki), "hash-object", "-w", "--stdin"],
                                              input=data, capture_output=True, check=True).stdout.decode().strip()
                        mode = "100755" if (os.name != "nt" and os.access(full, os.X_OK)) else "100644"
                        r = g_idx("update-index", "--add", "--cacheinfo", f"{mode},{blob},{rel}")
                        if r.returncode != 0:
                            print(r.stderr.strip(), file=sys.stderr)
                            return 1
                        staged_entries[rel] = (mode, blob)
                    elif has_head and rel in head_files:
                        g_idx("update-index", "--force-remove", "--", rel)
                        staged_entries[rel] = None
                    else:
                        print(f"path does not exist: {rel}", file=sys.stderr)
                        return 1

                new_tree = g_idx("write-tree").stdout.strip()
                if has_head and new_tree == head_tree:
                    commit_sha = head_sha
                    committed_new = False
                else:
                    # Run pre-commit page & secret checks against the isolated temp index before moving HEAD
                    where = [*PAGE_DIRS, *ROOT_DOCS]
                    now_blobs = _blobs_from_listing(
                        wiki, subprocess.run(["git", "-C", str(wiki), "ls-files", "-s", "-z", "--", *where],
                                             capture_output=True, env=env).stdout)
                    s = load_settings(wiki)
                    if "SCHEMA.md" in now_blobs and has_head:
                        required = parse_fm(split_frontmatter(now_blobs["SCHEMA.md"])[0]).get("required") or DEFAULTS["required"]
                        found = page_problems(now_blobs, required)
                        before = set(page_problems(_blobs_from_listing(
                            wiki, subprocess.run(["git", "-C", str(wiki), "ls-tree", "-r", "-z", "HEAD", "--", *where],
                                                 capture_output=True).stdout), required))
                        added_problems = [x for x in found if x not in before]
                        if added_problems:
                            for tag, page_rel, detail in added_problems:
                                print(f"[{tag}] " + PROBLEM_TEXT[tag].format(page_rel, detail), file=sys.stderr)
                            print(f"\nRejected: this commit would leave {len(added_problems)} problem(s).",
                                  file=sys.stderr)
                            return 1
                    secrets_warn = str(s.get("secrets_policy", "block")).strip().lower() == "warn"
                    exempt = tuple(str(x).rstrip("/") + "/" if not str(x).endswith(".md") else str(x)
                                   for x in s.get("leak_exempt_paths", []))
                    leaks = 0
                    for rel, entry in staged_entries.items():
                        if entry is None or not rel.lower().endswith(tuple(TEXT_EXT)):
                            continue
                        if exempt and (rel.startswith(exempt) or rel in exempt):
                            continue
                        txt = subprocess.run(["git", "-C", str(wiki), "cat-file", "blob", entry[1]],
                                             capture_output=True).stdout.decode("utf-8", "replace")
                        for label, prefix in scan_text(txt, s.get("leak_patterns", [])):
                            if secrets_warn:
                                print(f"[secret] {rel} looks like {label}: {prefix}… (allowed: secrets_policy: warn)")
                            else:
                                print(f"[LEAK] {rel} looks like {label}: {prefix}…", file=sys.stderr)
                                leaks += 1
                    if leaks:
                        print("\nRejected: plaintext secrets found.", file=sys.stderr)
                        return 1

                    parents = ["-p", head_sha] if has_head else []
                    ct = _git("-C", str(wiki), "commit-tree", new_tree, *parents, "-m", args.message)
                    if ct.returncode != 0:
                        print(ct.stderr.strip(), file=sys.stderr)
                        return 1
                    commit_sha = ct.stdout.strip()
                    ur = _git("-C", str(wiki), "update-ref", "-m",
                              f"commit: {args.message.splitlines()[0][:72]}",
                              "HEAD", commit_sha, *([head_sha] if has_head else []))
                    if ur.returncode != 0:
                        print(ur.stderr.strip(), file=sys.stderr)
                        return 1
                    for rel, entry in staged_entries.items():
                        if entry is None:
                            _git("-C", str(wiki), "update-index", "--force-remove", "--", rel)
                        else:
                            _git("-C", str(wiki), "update-index", "--add", "--cacheinfo",
                                 f"{entry[0]},{entry[1]},{rel}")
                    committed_new = True

            s = load_settings(wiki)
            should_push = args.push or (not args.no_push and str(s.get("sync_mode", "")).strip().lower() == "auto")
            if not should_push:
                print(f"committed {commit_sha[:8]} ({len(rels)} path(s))" if committed_new
                      else "nothing to commit for named paths")
                return 0

            remote = str(s.get("sync_remote") or "").strip()
            branch = str(s.get("sync_branch") or "").strip()
            if not remote or not branch:
                up = _git("-C", str(wiki), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
                if up.returncode == 0 and "/" in up.stdout.strip():
                    r_up, b_up = up.stdout.strip().split("/", 1)
                    remote = remote or r_up
                    branch = branch or b_up
            if not remote and _git("-C", str(wiki), "remote", "get-url", "origin").returncode == 0:
                remote = "origin"
            if not branch:
                branch = _git("-C", str(wiki), "branch", "--show-current").stdout.strip()
            if not remote or not branch or _git("-C", str(wiki), "remote", "get-url", remote).returncode != 0:
                if args.push:
                    print(f"committed {commit_sha[:8]} locally; no remote/branch configured to push", file=sys.stderr)
                    return 1
                print(f"committed {commit_sha[:8]} ({len(rels)} path(s), local only)")
                return 0

            push_r = _git("-C", str(wiki), "push", remote, f"{commit_sha}:refs/heads/{branch}")
            if push_r.returncode == 0:
                print(f"committed {commit_sha[:8]} and pushed to {remote}/{branch}")
                return 0

            cur_sha = commit_sha
            for _ in range(4):
                fetch_r = _git("-C", str(wiki), "fetch", remote, f"refs/heads/{branch}")
                if fetch_r.returncode != 0:
                    print(f"committed {commit_sha[:8]} locally; fetch from {remote}/{branch} failed: "
                          f"{fetch_r.stderr.strip()}", file=sys.stderr)
                    return 1
                remote_sha = _git("-C", str(wiki), "rev-parse", "FETCH_HEAD").stdout.strip()
                if _git("-C", str(wiki), "merge-base", "--is-ancestor", cur_sha, remote_sha).returncode == 0:
                    notes = _apply_incoming_files(wiki, cur_sha, remote_sha)
                    _git("-C", str(wiki), "update-ref", "-m", "commit: fast-forward to remote", "HEAD", remote_sha, cur_sha)
                    print(f"already on {remote}/{branch} ({remote_sha[:8]})"
                          + (f"; {'; '.join(notes)}" if notes else ""))
                    return 0
                if _git("-C", str(wiki), "merge-base", "--is-ancestor", remote_sha, cur_sha).returncode == 0:
                    pr = _git("-C", str(wiki), "push", remote, f"{cur_sha}:refs/heads/{branch}")
                    if pr.returncode == 0:
                        print(f"committed {cur_sha[:8]} and pushed to {remote}/{branch}")
                        return 0
                    continue
                ok, tree_or_err = _merge_trees_in_memory(wiki, remote_sha, cur_sha)
                if not ok:
                    print(f"committed {commit_sha[:8]} locally; push conflicted in memory with {remote}/{branch} "
                          f"(working tree untouched):\n{tree_or_err}", file=sys.stderr)
                    return 1
                mc = _git("-C", str(wiki), "commit-tree", tree_or_err, "-p", remote_sha, "-p", cur_sha,
                          "-m", f"Merge {remote}/{branch}")
                if mc.returncode != 0:
                    print(mc.stderr.strip(), file=sys.stderr)
                    return 1
                merge_sha = mc.stdout.strip()
                pr = _git("-C", str(wiki), "push", remote, f"{merge_sha}:refs/heads/{branch}")
                if pr.returncode == 0:
                    _git("-C", str(wiki), "update-ref", f"refs/remotes/{remote}/{branch}", merge_sha)
                    notes = _apply_incoming_files(wiki, cur_sha, merge_sha)
                    _git("-C", str(wiki), "update-ref", "-m", "commit: in-memory remote merge",
                         "HEAD", merge_sha, cur_sha)
                    print(f"committed {commit_sha[:8]} and pushed {merge_sha[:8]} to {remote}/{branch} "
                          f"(merged remote {remote_sha[:8]} in memory)"
                          + (f"; {'; '.join(notes)}" if notes else ""))
                    return 0
            print(f"committed {commit_sha[:8]} locally; remote {remote}/{branch} kept moving after 4 merge attempts",
                  file=sys.stderr)
            return 1
    except TimeoutError as e:
        print(str(e), file=sys.stderr)
        return 3


def main() -> int:
    ap = argparse.ArgumentParser(prog="wiki-tool.py", description=f"{PRODUCT} helper")
    ap.add_argument("--wiki", help="wiki folder (default: $WIKI_PATH, ./ if it has SCHEMA.md, "
                                   "the registered default, else ~/wiki)")
    ap.add_argument("--version", action="version", version=f"{PRODUCT} wiki-tool {TOOL_VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="scaffold a new wiki")
    p.add_argument("--lang", default="en", choices=sorted(INDEX_SECTIONS))
    p.add_argument("--git", action="store_true", help="git init and install the pre-commit leak hook")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("new", help="create a page and register it in index/log")
    p.add_argument("kind", choices=sorted(KIND_DIRS))
    p.add_argument("name")
    p.add_argument("--subtype", help="declared entity category (entities/<subtype>/)")
    p.add_argument("--title")
    p.add_argument("--summary", help="one sentence for index.md")
    p.add_argument("--log", help="title of the log.md entry (what was recorded and from where); "
                                 "default: the page path. Do not add a second entry for the same change")
    p.add_argument("--alias", action="append", help="alternate name / nickname / homophone for search & dedupe; repeatable")
    p.add_argument("--trust", choices=TRUST_TIERS, help="source trust tier: owner, curated, or external")
    p.add_argument("--based-on", dest="based_on", action="append",
                   help="source page stem this page's conclusion depends on (records evidence watermark); repeatable")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("commit", help="commit only named paths under a lock and push with in-memory remote merge")
    p.add_argument("-m", "--message", required=True, help="commit message (old -> new values and source)")
    p.add_argument("paths", nargs="+", help="explicit wiki-relative file paths to commit (never '.' or folders)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--push", action="store_true", help="push after committing (merges remote commits in memory)")
    g.add_argument("--no-push", action="store_true", help="keep the commit local even in sync_mode: auto")
    p.set_defaults(func=cmd_commit)

    p = sub.add_parser("pin", help="refresh `based_on_sha` evidence watermarks on a derived page after re-verifying")
    p.add_argument("page", help="page path or stem (e.g. queries/pricing-faq.md)")
    p.add_argument("--based-on", dest="based_on", action="append", help="additional source page stem to pin; repeatable")
    p.set_defaults(func=cmd_pin)

    p = sub.add_parser("search", help="find pages by keyword, best first (originals in raw/ with --raw)")
    p.add_argument("wording", nargs="+", help="what to look for; quote each wording and give several: the "
                                              "user's own words, and the words the page would use")
    p.add_argument("--raw", action="store_true", help="search the originals instead of the pages (first run builds a cache)")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--width", type=int, default=120, help="characters shown per result")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("check", help="mechanical lint")
    p.add_argument("--leak-only", action="store_true", help="only the plaintext-secret scan")
    p.add_argument("--strict", action="store_true", help="warnings also fail")
    p.add_argument("--all", action="store_true", help="list allowed secrets in raw/ one by one")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("index", help="index maintenance")
    p.add_argument("action", choices=["split", "merge"])
    p.add_argument("section", help="section key from index.md, e.g. entities/hosts or concepts")
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("hook", help="git hooks")
    p.add_argument("action", choices=["install"])
    p.add_argument("--bare", help="install pre-receive into this bare repository instead")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_hook)

    p = sub.add_parser("pending", help="open items on the start pages (now.md) and the newer pages "
                                       "that may already settle them; run before listing what waits on the user")
    p.add_argument("--page", action="append", help="page to audit (default: agent_start_pages); repeatable")
    p.add_argument("--top", type=int, default=5, help="evidence lines per item")
    p.add_argument("--width", type=int, default=120, help="characters shown per line")
    p.add_argument("--json", action="store_true")
    p.add_argument("--waiting", action="store_true", help="only items worded as waiting on the user")
    p.add_argument("--lines", type=lambda v: {int(x) for x in v.split(",") if x.strip()},
                   help="only these line numbers, e.g. the items you are about to list for the user: 19,22,31")
    p.set_defaults(func=cmd_pending)

    p = sub.add_parser("where", help="show which wiki is used and its local sync state")
    p.add_argument("--check-remote", action="store_true",
                   help="perform an explicit read-only git ls-remote check; default is offline")
    p.set_defaults(func=cmd_where)

    p = sub.add_parser("register", help="make this wiki the default on this machine and point every "
                                        "agent tool's instruction file at it")
    p.add_argument("--agent-file", action="append", metavar="PATH",
                   help="also write the pointer into this instruction file (a tool not detected); repeatable, remembered")
    p.add_argument("--no-agents", action="store_true", help="do not touch any agent instruction file")
    p.add_argument("--print", action="store_true", dest="print_pointer",
                   help="only print the pointer text, for the agent to put wherever its own tool loads "
                        "instructions in every session (memory, rules, a settings field)")
    p.set_defaults(func=cmd_register)

    p = sub.add_parser("export", help="write the pages marked for export NAME (visibility: [NAME] / [share]) "
                                      "into another folder, usually a clone of that export's repository")
    p.add_argument("name")
    p.add_argument("--to", required=True, help="the export folder (a git clone: the change is committed there)")
    p.add_argument("--force", action="store_true", help="overwrite pages edited there and not imported yet")
    p.add_argument("--no-commit", action="store_true")
    p.add_argument("--hooks", help="a folder of agent hooks to carry (hooks.json + scripts; read-only there); "
                                   "a station installs them. Without it the hooks already in the export stay")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("import", help="bring edits made in export NAME back into the wiki; prints its inbox")
    p.add_argument("name")
    p.add_argument("--from", dest="from_", required=True, help="the export folder")
    p.add_argument("--clear-inbox", action="store_true", help="empty the export's inbox once its lines are filed")
    p.add_argument("--apply", action="store_true",
                   help="for unattended sync: also index new pages, copy the log entries and inbox lines written "
                        "there into log.md here, empty the inbox there, and commit here by name")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("update", help="check for a newer release of this skill and install it")
    p.add_argument("--check", action="store_true", help="only report; change nothing")
    p.add_argument("--quiet", action="store_true", help="for the start of a session: print only when a newer "
                                                         "release is out, once a day per version; change nothing")
    p.set_defaults(func=cmd_update)

    args = ap.parse_args()
    wiki = find_wiki(args.wiki)
    if (wiki / "SCHEMA.md").exists():
        warn = set_timezone(load_settings(wiki).get("timezone"))
        if warn:
            print(warn, file=sys.stderr)
    if args.cmd not in ("init", "hook", "where", "update") and not wiki.exists():
        print(f"wiki folder not found: {wiki}", file=sys.stderr)
        return 2
    return args.func(wiki, args)


if __name__ == "__main__":
    raise SystemExit(main())
