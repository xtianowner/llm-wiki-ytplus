#!/usr/bin/env python3
"""it-tool — sample industry extension for llm-wiki-ytplus: personal IT assets.

Shows how to build domain commands on top of the core wiki-tool.py: it imports the core parser
instead of re-implementing it, and only reads fields the user's templates define.

    it-tool.py inventory [--subtype vps] [--all] [--total] [--days 30]
    it-tool.py due [--days 30] [--notify]
    it-tool.py ssh-config [--subtype vps] [--write] [--config ~/.ssh/config]

Fields used (rename them in your copy if your templates differ):
  ip, provider, region, status, renew_at, cost, last_verified, ssh_port, ssh_user, key_ref, jump

Core location: $LLM_WIKI_TOOL, else <skill>/scripts/wiki-tool.py relative to this file.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import os
import re
import sys
from pathlib import Path

MARK_BEGIN = "# >>> llm-wiki-ytplus ssh-config >>>"
MARK_END = "# <<< llm-wiki-ytplus ssh-config <<<"
LIVE = ("active", "suspended")


def load_core():
    candidates = [os.environ.get("LLM_WIKI_TOOL"), Path(__file__).resolve().parents[3] / "scripts" / "wiki-tool.py"]
    for c in candidates:
        if c and Path(c).is_file():
            spec = importlib.util.spec_from_file_location("wiki_tool", str(c))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    sys.exit("core wiki-tool.py not found; set LLM_WIKI_TOOL=/path/to/scripts/wiki-tool.py")


core = load_core()


def records(wiki: Path, subtype: str | None):
    """[(name, subtype, frontmatter)] for entity pages, optionally one category only."""
    out = []
    for name, _tpl in core.subtypes(wiki).items():
        if subtype and name != subtype:
            continue
        for p in sorted((wiki / core.ENTITY_DIR / name).glob("*.md")):
            if not core.is_template(p):
                fm, _, _ = core.read_page(p)
                out.append((p.stem, name, fm))
    return out


def text(v) -> str:
    return ", ".join(v) if isinstance(v, list) else str(v or "").strip()


COST_RE = re.compile(r"([$¥€£])?\s*(\d+(?:\.\d+)?)\s*([A-Za-z]{3}(?![A-Za-z])|[$¥€£])?")


def annual_cost(raw: str):
    """'49.99 USD/年' -> (49.99, 'USD'); '30 CNY/月' -> (360.0, 'CNY'); unknown period -> None."""
    m = COST_RE.search(raw or "")
    if not m:
        return None
    amount, cur = float(m.group(2)), (m.group(1) or m.group(3) or "?").upper()
    cur = {"$": "USD", "¥": "CNY", "€": "EUR", "£": "GBP"}.get(cur, cur)
    low = raw.lower()
    if re.search(r"月|/mo\b|month", low):
        return amount * 12, cur
    if re.search(r"年|/y\b|/yr\b|year|annual", low):
        return amount, cur
    return None


def flags(fm: dict, days: int, stale_days: int, today: dt.date) -> str:
    out = []
    renew = core.as_date(text(fm.get("renew_at")))
    if renew:
        left = (renew - today).days
        if left < 0:
            out.append("expired")
        elif left <= days:
            out.append(f"!{left}d")
    verified = core.as_date(text(fm.get("last_verified")))
    if verified:
        if (today - verified).days > stale_days:
            out.append("stale")
    elif "last_verified" in fm:
        out.append("unverified")
    return " ".join(out)


def table(rows, head):
    widths = [max(len(str(r[i])) for r in rows + [head]) for i in range(len(head))]
    fmt = lambda r: "  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)).rstrip()
    print(fmt(head))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print(fmt(r))


def cmd_inventory(wiki: Path, args) -> int:
    s = core.load_settings(wiki)
    today = core.today()
    # pages without an `ip` field (a LAN page, a key table kept in the same folder) are not machines
    recs = [r for r in records(wiki, args.subtype)
            if "ip" in r[2] and (args.all or text(r[2].get("status")) != "retired")]
    if not recs:
        print(f"no records in {core.ENTITY_DIR}/{args.subtype}/")
        return 0
    rows, totals, unparsed = [], {}, []
    for name, _sub, fm in recs:
        cost = text(fm.get("cost"))
        rows.append([name, text(fm.get("ip")), text(fm.get("provider")), text(fm.get("region")),
                     text(fm.get("status")), text(fm.get("renew_at"))[:10], cost,
                     text(fm.get("last_verified"))[:10], flags(fm, args.days, s["verified_stale_days"], today)])
        if text(fm.get("status")) in LIVE and cost:
            a = annual_cost(cost)
            if a:
                totals[a[1]] = totals.get(a[1], 0.0) + a[0]
            else:
                unparsed.append(name)
    table(rows, ["name", "ip", "provider", "region", "status", "renew", "cost", "verified", "flags"])
    if args.total:
        print("\nannual cost (active + suspended): " +
              (", ".join(f"{v:.2f} {k}" for k, v in sorted(totals.items())) or "none"))
        if unparsed:
            print(f"cost without a period (/年, /月, /yr, /mo), not counted: {', '.join(unparsed)}")
    print(f"\n{len(rows)} record(s). !Nd = renews within N days, expired = past renew_at, "
          f"stale = last verified > {s['verified_stale_days']} days ago")
    return 0


def cmd_due(wiki: Path, args) -> int:
    today = core.today()
    due = []
    for name, sub, fm in records(wiki, None):
        renew = core.as_date(text(fm.get("renew_at")))
        if renew and text(fm.get("status")) != "retired" and (renew - today).days <= args.days:
            due.append(((renew - today).days, name, sub, renew, text(fm.get("cost"))))
    due.sort()
    if not due:
        if not args.notify:
            print(f"nothing renews within {args.days} days.")
        return 0
    lines = [f"- {name} ({sub}): {renew} "
             f"({'overdue ' + str(-left) + 'd' if left < 0 else 'in ' + str(left) + 'd'}){' · ' + cost if cost else ''}"
             for left, name, sub, renew, cost in due]
    if args.notify:
        print(f"[renewals] {len(due)} record(s) renew within {args.days} days or are overdue:\n" + "\n".join(lines) +
              "\n\nTell the user, using the user-facing names from the wiki's guide. "
              "Change renew_at only after the user confirms a renewal.")
    else:
        print("\n".join(lines))
    return 0


def render_ssh(wiki: Path, subtype: str):
    recs = {n: fm for n, _s, fm in records(wiki, subtype) if text(fm.get("status")) in LIVE and text(fm.get("ip"))}
    blocks, warnings = [], []
    for name, fm in recs.items():
        b = [f"Host {name}", f"    HostName {text(fm.get('ip'))}",
             f"    Port {text(fm.get('ssh_port')) or 22}", f"    User {text(fm.get('ssh_user')) or 'root'}"]
        key = text(fm.get("key_ref"))
        if key.startswith("ssh-key:"):
            b += [f"    IdentityFile {key.split(':', 1)[1]}", "    IdentitiesOnly yes"]
        jump = text(fm.get("jump"))
        if jump:
            b.append(f"    ProxyJump {jump}")
            if jump not in recs:
                warnings.append(f"{name}: jump host {jump!r} is not an active record")
        blocks.append("\n".join(b))
    body = f"# generated from {core.ENTITY_DIR}/{subtype}/ by it-tool.py; edits inside this block are overwritten\n\n"
    return body + "\n\n".join(blocks) + "\n", len(blocks), warnings


def cmd_ssh_config(wiki: Path, args) -> int:
    block, n, warnings = render_ssh(wiki, args.subtype)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not args.write:
        print(block, end="")
        return 0
    target = Path(args.config).expanduser()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    old = target.read_text(encoding="utf-8") if target.exists() else ""
    if old:
        target.with_name(target.name + ".bak").write_text(old, encoding="utf-8")
    rest = re.sub(rf"\n*{re.escape(MARK_BEGIN)}.*?{re.escape(MARK_END)}\n?", "\n", old, flags=re.S).strip("\n")
    new = (rest + "\n\n" if rest else "") + f"{MARK_BEGIN}\n{block}{MARK_END}\n"
    target.write_text(new, encoding="utf-8")
    os.chmod(target, 0o600)
    print(f"wrote {n} host block(s) to {target}" + (f" (previous version: {target.name}.bak)" if old else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="it-tool.py", description="personal IT extension for llm-wiki-ytplus")
    ap.add_argument("--wiki")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("inventory", help="table of machines with renewal / verification flags")
    p.add_argument("--subtype", default="vps")
    p.add_argument("--all", action="store_true", help="include retired records")
    p.add_argument("--total", action="store_true", help="sum annual cost per currency")
    p.add_argument("--days", type=int, default=30, help="renewal warning window")
    p.set_defaults(func=cmd_inventory)
    p = sub.add_parser("due", help="anything (any category) renewing within N days")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--notify", action="store_true", help="print only when something is due (for cron)")
    p.set_defaults(func=cmd_due)
    p = sub.add_parser("ssh-config", help="render Host blocks; --write updates a managed block")
    p.add_argument("--subtype", default="vps")
    p.add_argument("--write", action="store_true")
    p.add_argument("--config", default="~/.ssh/config")
    p.set_defaults(func=cmd_ssh_config)
    args = ap.parse_args()
    wiki = core.find_wiki(args.wiki)
    if not wiki.exists():
        print(f"wiki folder not found: {wiki}", file=sys.stderr)
        return 2
    return args.func(wiki, args)


if __name__ == "__main__":
    raise SystemExit(main())
