"""End-to-end tests for scripts/wiki-tool.py: build a wiki from an empty folder and exercise
every command. Stdlib only: `python3 -m unittest discover -s tests`."""

import datetime as dt
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "scripts" / "wiki-tool.py"
GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
GIT_ENV.pop("WIKI_PATH", None)
for _k in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):   # never let a test write into the real agent config
    GIT_ENV.pop(_k, None)
GIT_ENV["LLM_WIKI_YTPLUS_NO_UPDATE_CHECK"] = "1"  # no network in tests; test_update_notice_from_cache turns it on

VPS_TEMPLATE = textwrap.dedent("""\
    ---
    title: ""
    type: entity
    subtype: vps
    ip: ""              # @required
    ssh_port: 22
    secret_ref: ""      # @ref
    phone: ""           # @mask
    renew_at: ""
    last_verified: ""   # @verified
    ---
    # {title}

    ## Summary

    ## Change log

    - {date} created

    ## Related
    """)


def load_tool():
    import importlib.util
    spec = importlib.util.spec_from_file_location("wiki_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(wiki, *args, cwd=None):
    # cwd outside the real home: `check` reads the instruction files above the working folder
    p = subprocess.run([sys.executable, str(TOOL), "--wiki", str(wiki), *args],
                       capture_output=True, text=True, env=GIT_ENV, cwd=cwd or tempfile.gettempdir())
    return p.returncode, p.stdout + p.stderr


def git(wiki, *args):
    return subprocess.run(["git", "-C", str(wiki), *args], capture_output=True, text=True, env=GIT_ENV)


def set_fields(path: Path, **fields):
    text = path.read_text(encoding="utf-8")
    for k, v in fields.items():
        lines = text.splitlines()
        lines = [f"{k}: {v}" if l.startswith(f"{k}:") else l for l in lines]
        text = "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8")


class VersionTest(unittest.TestCase):
    def test_tool_and_skill_versions_match(self):
        # `update` compares releases with TOOL_VERSION; a release that bumps only SKILL.md tells every
        # fresh install it is out of date (0.1.16 did).
        skill = re.search(r"^version:\s*(\S+)", (TOOL.parent.parent / "SKILL.md").read_text(encoding="utf-8"), re.M).group(1)
        tool = re.search(r'^TOOL_VERSION = "([^"]+)"', TOOL.read_text(encoding="utf-8"), re.M).group(1)
        self.assertEqual(tool, skill)


class WikiToolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # every test gets its own home, so `init` never registers a test wiki in the real ~/.llm-wiki-ytplus
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        GIT_ENV["HOME"] = GIT_ENV["USERPROFILE"] = str(self.home)
        self.wiki = Path(self.tmp.name) / "wiki"
        rc, out = run(self.wiki, "init", "--lang", "zh", "--git")
        self.assertEqual(rc, 0, out)

    def tearDown(self):
        self.tmp.cleanup()

    def declare_vps(self):
        d = self.wiki / "entities" / "vps"
        d.mkdir(parents=True)
        (d / "_template.md").write_text(VPS_TEMPLATE, encoding="utf-8")
        idx = self.wiki / "index.md"
        idx.write_text(idx.read_text(encoding="utf-8") + "\n## VPS <!-- section: entities/vps -->\n",
                       encoding="utf-8")

    def make_hk01(self, **fields):
        self.declare_vps()
        rc, out = run(self.wiki, "new", "entity", "hk01", "--subtype", "vps", "--summary", "香港代理机")
        self.assertEqual(rc, 0, out)
        page = self.wiki / "entities" / "vps" / "hk01.md"
        set_fields(page, **{"ip": "203.0.113.10", "secret_ref": "1password:infra/hk01", "phone": "138****1234",
                            **fields})
        return page

    # --- init -----------------------------------------------------------------------------
    def test_init_scaffold(self):
        for f in ("SCHEMA.md", "index.md", "log.md", "使用说明.md"):
            self.assertTrue((self.wiki / f).exists(), f)
        for d in ("entities", "concepts", "comparisons", "queries", "sources", "raw"):
            self.assertTrue((self.wiki / d).is_dir(), d)
        self.assertIn("managed_by: llm-wiki-ytplus", (self.wiki / "SCHEMA.md").read_text(encoding="utf-8"))
        self.assertIn("<!-- section: entities -->", (self.wiki / "index.md").read_text(encoding="utf-8"))
        self.assertTrue((self.wiki / ".git" / "hooks" / "pre-commit").exists())
        self.assertIn("log.md merge=union", (self.wiki / ".gitattributes").read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)            # only warnings (guide stub)
        self.assertIn("[guide]", out)
        rc, out = run(self.wiki, "init")
        self.assertEqual(rc, 1, out)            # refuses to overwrite

    # --- new ------------------------------------------------------------------------------
    def test_timezone_dates_follow_the_wiki_not_the_machine(self):
        from zoneinfo import ZoneInfo
        schema = self.wiki / "SCHEMA.md"
        for zone in ("Etc/GMT-14", "Etc/GMT+12"):   # 26 hours apart: one of them is never the machine's date
            text = schema.read_text(encoding="utf-8")
            text = "\n".join(l for l in text.splitlines() if not l.startswith("timezone:")) + "\n"
            schema.write_text(text.replace("---\n", f"---\ntimezone: {zone}\n", 1), encoding="utf-8")
            name = "tz-" + zone.replace("/", "-").replace("+", "p").lower()
            rc, out = run(self.wiki, "new", "concept", name, "--summary", "时区")
            self.assertEqual(rc, 0, out)
            want = dt.datetime.now(ZoneInfo(zone)).date().isoformat()
            page = (self.wiki / "concepts" / f"{name}.md").read_text(encoding="utf-8")
            self.assertIn(f"created: {want}", page)
            self.assertIn(f"## [{want}] create | concepts/{name}", (self.wiki / "log.md").read_text(encoding="utf-8"))
        tool = load_tool()
        for name, minutes in (("UTC+8", 480), ("+05:30", 330), ("utc-3", -180), ("Asia/Shanghai", 480)):
            self.assertEqual(tool.parse_timezone(name).utcoffset(dt.datetime(2026, 12, 15)),
                             dt.timedelta(minutes=minutes), name)
        self.assertIsNone(tool.parse_timezone("UTC+15"))
        self.assertIsNone(tool.parse_timezone("Mars/Olympus"))
        text = schema.read_text(encoding="utf-8").replace("timezone: Etc/GMT+12", "timezone: Mars/Olympus")
        schema.write_text(text, encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("not a known time zone", out)

    def test_new_from_template_registers_index_and_log(self):
        page = self.make_hk01()
        text = page.read_text(encoding="utf-8")
        self.assertIn("title: hk01", text)
        self.assertIn("subtype: vps", text)
        self.assertNotIn("@required", text)     # template annotations are not copied
        self.assertIn(f"- {dt.date.today().isoformat()} created", text)
        idx = (self.wiki / "index.md").read_text(encoding="utf-8")
        self.assertIn("## VPS <!-- section: entities/vps -->\n- [[hk01]] — 香港代理机", idx)
        self.assertIn("create | entities/vps/hk01", (self.wiki / "log.md").read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)

    def test_new_first_page_of_category_titles_section_with_category_name(self):
        # an index with one section per category and no plain `entities` section
        idx = self.wiki / "index.md"
        idx.write_text(idx.read_text(encoding="utf-8").replace(
            "## 档案 <!-- section: entities -->", "## 主机 <!-- section: entities/hosts -->\n- [[hk01]] — 香港机"),
            encoding="utf-8")
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8") + textwrap.dedent("""
            | 类别 | 文件夹 | 一页是什么 |
            |---|---|---|
            | 人物 | `entities/people/` | 一个人 |
            """), encoding="utf-8")
        d = self.wiki / "entities" / "people"
        d.mkdir(parents=True)
        (d / "_template.md").write_text("---\ntitle: \"\"\ntype: entity\n---\n# {title}\n", encoding="utf-8")
        rc, out = run(self.wiki, "new", "entity", "zhang-san", "--subtype", "people", "--summary", "朋友")
        self.assertEqual(rc, 0, out)
        text = idx.read_text(encoding="utf-8")
        self.assertIn("## 人物 <!-- section: entities/people -->\n- [[zhang-san]] — 朋友", text)
        self.assertNotIn("## entities/people", text)
        # placed right after the other record sections, not at the end of the index
        self.assertLess(text.index("entities/people"), text.index("<!-- section: concepts -->"))
        # a category missing from SCHEMA's table falls back to its folder name, never a path
        d2 = self.wiki / "entities" / "pets"
        d2.mkdir()
        (d2 / "_template.md").write_text("---\ntitle: \"\"\ntype: entity\n---\n# {title}\n", encoding="utf-8")
        rc, out = run(self.wiki, "new", "entity", "mimi", "--subtype", "pets")
        self.assertEqual(rc, 0, out)
        self.assertIn("## pets <!-- section: entities/pets -->", idx.read_text(encoding="utf-8"))

    def test_new_refuses_undeclared_category_and_duplicates(self):
        rc, out = run(self.wiki, "new", "entity", "gmail-main", "--subtype", "email")
        self.assertEqual(rc, 1)
        self.assertIn("not declared", out)
        self.assertFalse((self.wiki / "entities" / "email").exists())
        self.make_hk01()
        rc, out = run(self.wiki, "new", "concept", "hk01")
        self.assertEqual(rc, 1)
        self.assertIn("already used", out)
        rc, out = run(self.wiki, "new", "concept", "bad name")
        self.assertEqual(rc, 1)

    def test_new_plain_kinds(self):
        for kind, name in (("concept", "wg-debug"), ("source", "price-mail"), ("query", "why-slow"),
                           ("comparison", "vps-vendors"), ("entity", "acme-corp")):
            rc, out = run(self.wiki, "new", kind, name)
            self.assertEqual(rc, 0, out)
        self.assertTrue((self.wiki / "sources" / "price-mail.md").exists())
        self.assertIn("[[wg-debug]]", (self.wiki / "index.md").read_text(encoding="utf-8"))

    # --- check: fields and leaks ----------------------------------------------------------
    def test_required_field_missing(self):
        page = self.make_hk01(ip='""')
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 1)
        self.assertIn("missing required field `ip`", out)

    def test_unknown_value_satisfies_required_but_is_listed(self):
        self.make_hk01(ip="待确认", phone="?")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("missing required field", out)
        self.assertIn("[unknown] entities/vps/hk01.md `ip` not known yet", out)
        self.assertNotIn("should be masked", out)   # "?" in a @mask field is not a leak

    def test_mask_and_ref_fields(self):
        self.make_hk01(phone="13812345678", secret_ref="hunter2pass")
        rc, out = run(self.wiki, "check", "--leak-only")
        self.assertEqual(rc, 1)
        self.assertIn("`phone` should be masked", out)
        self.assertIn("`secret_ref` should hold a pointer", out)
        self.assertNotIn("13812345678", out)    # never echo the value
        self.assertNotIn("hunter2pass", out)

    def test_plain_fields_respects_user_choice(self):
        self.make_hk01(phone="13812345678")
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace("agent_preferences_page:", "plain_fields: [phone]\nagent_preferences_page:", 1),
                          encoding="utf-8")
        rc, out = run(self.wiki, "check", "--leak-only")
        self.assertEqual(rc, 0, out)

    def test_secret_shapes_anywhere(self):
        run(self.wiki, "new", "concept", "notes")
        page = self.wiki / "concepts" / "notes.md"
        page.write_text(page.read_text(encoding="utf-8") + "\npassword: Sup3rSecret!\nkey sk-abcdefghijklmnopqrstu\n"
                        "ok: password: env:SOME_VAR\n", encoding="utf-8")
        (self.wiki / "raw" / "mail.txt").write_text("token ghp_" + "a" * 36 + "\n", encoding="utf-8")
        rc, out = run(self.wiki, "check", "--leak-only")
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("[LEAK]"), 3, out)
        self.assertIn("raw/mail.txt", out)

    def test_secrets_policy_warn_allows_but_lists(self):
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace("agent_preferences_page:", "secrets_policy: warn\nagent_preferences_page:", 1),
                          encoding="utf-8")
        self.make_hk01(secret_ref="hunter2pass")
        (self.wiki / "raw" / "creds.md").write_text("password=Sup3rSecret!\n", encoding="utf-8")
        (self.wiki / "raw" / "note.md").write_text("key sk-abcdefghijklmnopqrstu\n", encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)
        # originals in raw/ are counted in one line; pages are still listed one by one
        self.assertNotIn("[secret] raw/creds.md", out)
        self.assertIn("2 likely secret(s) in 2 original file(s) under raw/", out)
        self.assertIn("[secret] entities/vps/hk01.md field `secret_ref`", out)
        rc, out = run(self.wiki, "check", "--all")
        self.assertIn("[secret] raw/creds.md", out)
        self.assertIn("[secret] raw/note.md", out)
        rc, out = run(self.wiki, "check", "--leak-only")
        self.assertEqual(rc, 0, out)
        git(self.wiki, "add", "-A")
        r = git(self.wiki, "commit", "-qm", "secrets allowed")          # hook lets it through
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("[secret] raw/creds.md", r.stdout + r.stderr)

    def test_custom_leak_pattern_and_exempt_path(self):
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace(
            "agent_preferences_page:", "leak_patterns:\n  - (?<!\\d)1[3-9]\\d{9}(?!\\d)\nleak_exempt_paths:\n  - raw/private\nagent_preferences_page:", 1),
            encoding="utf-8")
        (self.wiki / "raw" / "private").mkdir()
        (self.wiki / "raw" / "private" / "a.md").write_text("13812345678\n", encoding="utf-8")
        (self.wiki / "raw" / "b.md").write_text("call 13912345678\n", encoding="utf-8")
        rc, out = run(self.wiki, "check", "--leak-only")
        self.assertEqual(rc, 1)
        self.assertIn("raw/b.md", out)
        self.assertNotIn("raw/private", out)

    # --- check: structure -----------------------------------------------------------------
    def test_weekday_mismatch_is_flagged(self):
        run(self.wiki, "new", "concept", "plan")
        page = self.wiki / "concepts" / "plan.md"
        set_fields(page, updated="2026-12-10")
        page.write_text(page.read_text(encoding="utf-8") + "\n| 12-11 周四 | x |\n| 12-13 周日 | y |\n"
                        "12-26 起每周六\n`12-11 周一`\n| 01-02 周六 | next January |\n"
                        "## 2025-12\n| 12-31 周三 | last year |\n", encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("'12-11 周四' is a 周五", out)
        self.assertNotIn("12-13", out)
        self.assertNotIn("12-26", out)
        self.assertNotIn("周一", out)
        self.assertNotIn("01-02", out)
        self.assertNotIn("12-31", out)

    def test_pending_points_at_the_page_that_settled_it(self):
        for name in ("now", "alice", "bob"):
            run(self.wiki, "new", "concept", name)
        now = self.wiki / "concepts" / "now.md"
        now.write_text(now.read_text(encoding="utf-8") + "\n| 12-08 | 封面候选三张，等我挑 |\n"
                       "| 12-08 | 买菜清单已发 |\n", encoding="utf-8")
        git(self.wiki, "add", "-A")
        git(self.wiki, "commit", "-qm", "now", "--date=2026-12-08T10:00:00+08:00")
        (self.wiki / "concepts" / "alice.md").write_text(
            "---\ntitle: alice\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\n---\n"
            "- 封面定了：用石墨那张候选（我 12-09 定）\n- 和这件事无关的一行字\n", encoding="utf-8")
        git(self.wiki, "add", "-A")
        git(self.wiki, "commit", "-qm", "alice", "--date=2026-12-09T10:00:00+08:00")
        rc, out = run(self.wiki, "pending", "--page", "concepts/now.md")
        self.assertEqual(rc, 0, out)
        self.assertIn("## WAITS concepts/now.md", out)
        self.assertLess(out.index("等我挑"), out.index("买菜"))   # worded as waiting: listed first
        self.assertIn("NEWER concepts/alice.md", out)
        self.assertIn("2 item(s)", out)
        self.assertIn("1 worded as waiting", out)
        rc, out = run(self.wiki, "pending", "--page", "concepts/now.md", "--json")
        self.assertIn('"newer": true', out)

    def test_links_index_orphans(self):
        run(self.wiki, "new", "concept", "a")
        run(self.wiki, "new", "concept", "b")
        a = self.wiki / "concepts" / "a.md"
        a.write_text(a.read_text(encoding="utf-8") + "\nsee [[b]] and [[missing]] and `[[code-example]]`\n",
                     encoding="utf-8")
        (self.wiki / "concepts" / "c.md").write_text("---\ntitle: c\ntype: concept\ncreated: 2026-01-01\n"
                                                    "updated: 2026-01-01\n---\n# c\n", encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 1)
        self.assertIn("[[missing]] does not exist", out)
        self.assertNotIn("code-example", out)
        self.assertIn("concepts/c.md is not listed in index.md", out)
        self.assertIn("a has no inbound links", out)
        self.assertNotIn("b has no inbound links", out)

    def test_contested_and_stale_verified(self):
        old = (dt.date.today() - dt.timedelta(days=120)).isoformat()
        page = self.make_hk01(last_verified=old)
        run(self.wiki, "new", "concept", "dispute")
        c = self.wiki / "concepts" / "dispute.md"
        set_fields(c, updated=old)
        c.write_text(c.read_text(encoding="utf-8").replace("tags: []", "tags: []\ncontested: true"), encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("[stale]", out)
        self.assertIn("[contested]", out)
        rc_strict, _ = run(self.wiki, "check", "--strict")
        self.assertEqual(rc_strict, 1)

    def test_index_split(self):
        for name in ("alpha", "beta", "gamma"):
            run(self.wiki, "new", "concept", name)
        rc, out = run(self.wiki, "index", "split", "concepts")
        self.assertEqual(rc, 0, out)
        root = (self.wiki / "index.md").read_text(encoding="utf-8")
        sub = (self.wiki / "concepts" / "_index.md").read_text(encoding="utf-8")
        self.assertNotIn("[[alpha]]", root)
        self.assertIn("[concepts/_index.md](concepts/_index.md)", root)
        self.assertIn("- [[alpha]]", sub)
        self.assertIn("index split concepts", (self.wiki / "log.md").read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)                          # pages in the section index count as listed
        self.assertNotIn("_index", out)                       # not treated as a page or an orphan
        rc, out = run(self.wiki, "new", "concept", "delta")   # new pages land in the section index
        self.assertEqual(rc, 0, out)
        sub = (self.wiki / "concepts" / "_index.md").read_text(encoding="utf-8")
        self.assertLess(sub.index("[[beta]]"), sub.index("[[delta]]"))
        self.assertNotIn("[[delta]]", (self.wiki / "index.md").read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "index", "split", "concepts")
        self.assertEqual(rc, 1)
        self.assertIn("already split", out)
        rc, out = run(self.wiki, "index", "split", "nope")
        self.assertEqual(rc, 1)

    def add_index_entries(self, n, section="concepts"):
        idx = self.wiki / "index.md"
        text = idx.read_text(encoding="utf-8")
        mark = f"<!-- section: {section} -->"
        head = next(l for l in text.splitlines() if mark in l)
        lines = "\n".join(f"- [[entry-{i:03d}]] — one line" for i in range(n))
        idx.write_text(text.replace(head, head + "\n" + lines, 1), encoding="utf-8")

    def test_limits_count_entries_not_bytes(self):
        self.add_index_entries(39)          # 39 + the preferences page init made: within every limit
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[budget]", out)
        self.assertIn("index 40 entries", out)

    def test_section_over_50_entries(self):
        self.add_index_entries(50)          # + the preferences page init made
        rc, out = run(self.wiki, "check")
        self.assertIn("index section concepts has 51 entries (> 50)", out)
        self.assertIn("index split concepts", out)

    def test_index_over_200_entries_names_largest_sections(self):
        self.add_index_entries(200)         # + the preferences page init made
        rc, out = run(self.wiki, "check")
        self.assertIn("index.md has 201 entries (> 200); largest sections: concepts (201)", out)
        run(self.wiki, "index", "split", "concepts")
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[budget] index.md has", out)              # root is back within limits
        self.assertIn("concepts/_index.md has 201 entries", out)    # a section index has its own limit

    def test_index_merge_undoes_split(self):
        for name in ("alpha", "beta"):
            run(self.wiki, "new", "concept", name)
        run(self.wiki, "index", "split", "concepts")
        rc, out = run(self.wiki, "index", "merge", "concepts")
        self.assertEqual(rc, 0, out)
        root = (self.wiki / "index.md").read_text(encoding="utf-8")
        self.assertIn("- [[alpha]]", root)
        self.assertNotIn("_index.md", root)
        self.assertFalse((self.wiki / "concepts" / "_index.md").exists())
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)
        rc, out = run(self.wiki, "index", "merge", "concepts")
        self.assertEqual(rc, 1)

    def test_schema_over_200_lines(self):
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8") + "\n".join("- rule" for _ in range(220)), encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("SCHEMA.md has", out)

    def tag_page(self, name, tags):
        run(self.wiki, "new", "concept", name)
        page = self.wiki / "concepts" / f"{name}.md"
        page.write_text(page.read_text(encoding="utf-8").replace("tags: []", f"tags: [{', '.join(tags)}]"),
                        encoding="utf-8")

    def set_tag_table(self, tags):
        schema = self.wiki / "SCHEMA.md"
        text = schema.read_text(encoding="utf-8")
        head = text.index("## Tags <!-- tag-taxonomy -->")
        end = text.index("\n## ", head + 1)
        table = "## Tags <!-- tag-taxonomy -->\n\n" + "\n".join(f"- `{t}` — purpose" for t in tags) + "\n"
        schema.write_text(text[:head] + table + text[end:], encoding="utf-8")

    def test_tag_audit_against_table(self):
        self.set_tag_table(["proxy", "billing"])
        self.tag_page("alpha", ["proxy", "gpu"])
        rc, out = run(self.wiki, "check")
        self.assertIn("concepts/alpha.md tag `gpu` is not in SCHEMA's tag table", out)
        self.assertNotIn("tag `proxy`", out)
        self.assertEqual(rc, 0, out)                 # warnings only, like Hermes' lint

    def test_tag_repeating_category(self):
        (self.wiki / "entities" / "vps").mkdir(parents=True, exist_ok=True)
        (self.wiki / "entities" / "vps" / "_template.md").write_text(VPS_TEMPLATE, encoding="utf-8")
        self.set_tag_table(["vps", "proxy"])
        self.tag_page("beta", ["vps"])
        rc, out = run(self.wiki, "check")
        self.assertIn("tag `vps` repeats its category", out)

    def test_no_tag_table(self):
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace(" <!-- tag-taxonomy -->", ""), encoding="utf-8")
        self.tag_page("gamma", ["a", "b"])
        rc, out = run(self.wiki, "check")
        self.assertIn("no tag table in SCHEMA.md (2 tags in use, 2 used once)", out)

    def test_category_without_template(self):
        (self.wiki / "entities" / "email").mkdir()
        rc, out = run(self.wiki, "check")
        self.assertIn("entities/email/ has no _template.md", out)

    def test_requires_newer_skill(self):
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(re.sub(r"requires_skill: \S+", "requires_skill: 9.0.0", schema.read_text(encoding="utf-8")),
                          encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 1)
        self.assertIn("[version]", out)

    def test_wiki_found_from_cwd(self):
        p = subprocess.run([sys.executable, str(TOOL), "check"], capture_output=True, text=True,
                           env=GIT_ENV, cwd=self.wiki)
        self.assertIn("page(s)", p.stdout)

    # --- hooks ----------------------------------------------------------------------------
    def test_pre_commit_hook_blocks_secrets(self):
        self.make_hk01()
        git(self.wiki, "add", "-A")
        r = git(self.wiki, "commit", "-qm", "clean")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (self.wiki / "raw" / "leak.md").write_text("password=Sup3rSecret!\n", encoding="utf-8")
        git(self.wiki, "add", "-A")
        r = git(self.wiki, "commit", "-qm", "leak")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("[LEAK] raw/leak.md", r.stdout + r.stderr)

    def test_pre_receive_hook_on_bare_repo(self):
        bare = Path(self.tmp.name) / "wiki.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        rc, out = run(self.wiki, "hook", "install", "--bare", str(bare))
        self.assertEqual(rc, 0, out)
        (self.wiki / ".git" / "hooks" / "pre-commit").unlink()   # let the leak reach the server
        git(self.wiki, "add", "-A")
        git(self.wiki, "commit", "-qm", "init")
        git(self.wiki, "remote", "add", "origin", str(bare))
        r = git(self.wiki, "push", "-q", "origin", "HEAD:master")
        self.assertEqual(r.returncode, 0, r.stderr)
        (self.wiki / "raw" / "leak.md").write_text("key sk-abcdefghijklmnopqrstu\n", encoding="utf-8")
        git(self.wiki, "add", "-A")
        git(self.wiki, "commit", "-qm", "leak")
        r = git(self.wiki, "push", "-q", "origin", "HEAD:master")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("[LEAK] raw/leak.md", r.stderr)

    def test_hook_install_keeps_somebody_elses_hook_and_updates_its_own(self):
        hook = self.wiki / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        rc, out = run(self.wiki, "hook", "install")
        self.assertIn("already exists", out)
        self.assertEqual(hook.read_text(encoding="utf-8"), "#!/bin/sh\nexit 0\n")
        self.assertTrue(hook.with_name("pre-commit.llm-wiki-ytplus").exists())
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[hook]", out)
        # a hook this tool wrote earlier is replaced without --force, and check says when it is old or gone
        hook.write_text("#!/usr/bin/env python3\n# pre-commit hook generated by llm-wiki-ytplus 0.1.0 wiki-tool.py; "
                        "self-contained leak scan.\n", encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("[hook] the pre-commit hook of this clone is from an older version", out)
        rc, out = run(self.wiki, "hook", "install")
        self.assertIn("updated pre-commit hook", out)
        self.assertNotIn("[hook]", run(self.wiki, "check")[1])
        hook.unlink()
        self.assertIn("this clone is missing", run(self.wiki, "check")[1])

    def commit(self, *files, msg="x"):
        git(self.wiki, "add", "--", *files)
        r = git(self.wiki, "commit", "-m", msg)
        return r.returncode, r.stdout + r.stderr

    def first_commit(self):
        self.make_hk01()
        rc, out = self.commit(".")
        self.assertEqual(rc, 0, out)

    def test_pre_commit_refuses_link_to_a_page_left_out_of_the_commit(self):
        # the page exists in this folder, so `check` here passes, while every other clone gets a broken link
        self.first_commit()
        run(self.wiki, "new", "query", "为什么慢", "--summary", "慢因")
        page = self.wiki / "entities" / "vps" / "hk01.md"
        page.write_text(page.read_text(encoding="utf-8") + "\n见 [[为什么慢]]。\n", encoding="utf-8")
        self.assertIn("0 error(s)", run(self.wiki, "check")[1])
        rc, out = self.commit("entities/vps/hk01.md")
        self.assertNotEqual(rc, 0)
        self.assertIn("[broken] entities/vps/hk01.md -> [[为什么慢]] does not exist", out)
        self.assertIn("git add queries/为什么慢.md", out)
        rc, out = self.commit("queries/为什么慢.md")
        self.assertNotEqual(rc, 0)
        self.assertNotIn("[broken]", out)
        self.assertIn("[index] queries/为什么慢.md is not listed in index.md", out)
        self.assertIn("git add index.md", out)
        rc, out = self.commit("index.md", "log.md")
        self.assertEqual(rc, 0, out)

    def test_pre_commit_lets_through_what_was_already_broken(self):
        self.first_commit()
        page = self.wiki / "entities" / "vps" / "hk01.md"
        page.write_text(page.read_text(encoding="utf-8") + "\n见 [[nowhere]]。\n", encoding="utf-8")
        git(self.wiki, "add", "-A")
        git(self.wiki, "commit", "--no-verify", "-qm", "broken by another clone")
        page.write_text(page.read_text(encoding="utf-8") + "又一句。\n", encoding="utf-8")
        rc, out = self.commit("entities/vps/hk01.md")
        self.assertEqual(rc, 0, out)
        self.assertIn("1 older problem(s) were there before", out)

    def test_pre_commit_refuses_removing_a_linked_page_and_a_missing_key(self):
        self.first_commit()
        run(self.wiki, "new", "query", "q1", "--summary", "s")
        page = self.wiki / "entities" / "vps" / "hk01.md"
        page.write_text(page.read_text(encoding="utf-8") + "\n见 [[q1]]。\n", encoding="utf-8")
        rc, out = self.commit(".")
        self.assertEqual(rc, 0, out)
        git(self.wiki, "rm", "-q", "queries/q1.md")
        rc, out = self.commit(".")
        self.assertNotEqual(rc, 0)
        self.assertIn("-> [[q1]] does not exist", out)
        git(self.wiki, "reset", "-q", "--hard")
        page.write_text(re.sub(r"(?m)^created:.*\n", "", page.read_text(encoding="utf-8")), encoding="utf-8")
        rc, out = self.commit(".")
        self.assertNotEqual(rc, 0)
        self.assertIn("[frontmatter] entities/vps/hk01.md missing `created`", out)

    def test_pre_commit_does_not_blame_a_merge_for_the_other_side(self):
        self.first_commit()
        branch = git(self.wiki, "branch", "--show-current").stdout.strip()
        page = self.wiki / "entities" / "vps" / "hk01.md"
        base = page.read_text(encoding="utf-8")
        git(self.wiki, "checkout", "-qb", "other")
        page.write_text(base + "\n他们写的 [[nowhere]]。\n", encoding="utf-8")
        git(self.wiki, "commit", "--no-verify", "-qam", "theirs")
        git(self.wiki, "checkout", "-q", branch)
        page.write_text(base + "\n我们写的。\n", encoding="utf-8")
        git(self.wiki, "commit", "-qam", "ours")
        self.assertNotEqual(git(self.wiki, "merge", "other").returncode, 0)   # same line: a conflict to settle by hand
        page.write_text(base + "\n我们写的。他们写的 [[nowhere]]。\n", encoding="utf-8")
        rc, out = self.commit("entities/vps/hk01.md", msg="merge")
        self.assertEqual(rc, 0, out)

    def test_check_lists_pages_written_long_ago_and_never_committed(self):
        self.first_commit()
        run(self.wiki, "new", "query", "忘了提交", "--summary", "s")
        page = self.wiki / "queries" / "忘了提交.md"
        self.assertNotIn("[uncommitted]", run(self.wiki, "check")[1])   # just written: the session is still at it
        self.assertIn("in no commit yet", run(self.wiki, "where")[1])
        old = page.stat().st_mtime - 30 * 3600
        os.utime(page, (old, old))
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)
        self.assertIn("[uncommitted] 1 page(s)", out)
        self.assertIn("queries/忘了提交.md", out)
        self.commit(".")
        self.assertNotIn("[uncommitted]", run(self.wiki, "check")[1])

    def test_preferences_character_budget(self):
        prefs = self.wiki / "concepts" / "我的做事习惯.md"
        prefs.write_text(prefs.read_text(encoding="utf-8") + "- 卡住就说" + "，那天的经过" * 1300 + "\n", encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("characters (> 7,000); it is copied into", out)   # one line, far under the line limit
        self.assertNotIn("lines (> 80)", out)

    # --- agent pointers (0.1.8) ---

    def test_register_writes_pointer_into_every_present_agent_and_is_idempotent(self):
        (self.home / ".claude").mkdir()
        (self.home / ".codex").mkdir()
        (self.home / ".codex" / "AGENTS.md").write_text("# mine\n\nkeep this line\n", encoding="utf-8")
        rc, out = run(self.wiki, "register")
        self.assertEqual(rc, 0, out)
        claude = (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        codex = (self.home / ".codex" / "AGENTS.md").read_text(encoding="utf-8")
        for text in (claude, codex):
            self.assertIn(str(self.wiki.resolve()), text)
            self.assertIn("Never say you do not know before you have searched", text)
            self.assertEqual(text.count("BEGIN llm-wiki-ytplus pointer"), 1)
            self.assertIn("everything outside `raw/`", text)  # originals stay out of context (0.1.10)
            self.assertNotIn("search the folder", text)
        self.assertTrue(codex.startswith("# mine\n\nkeep this line\n"))
        self.assertFalse((self.home / ".gemini").exists())          # absent tools are not created
        rc, out = run(self.wiki, "register")
        self.assertIn("already there", out)
        self.assertEqual((self.home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"), codex)

    # --- 0.1.13: one copy per tool, preferences in the pointer, answers filed back, search hint ---
    def run_env(self, *args, cwd=None, **env):
        e = {**GIT_ENV, **env}
        p = subprocess.run([sys.executable, str(TOOL), "--wiki", str(self.wiki), *args],
                           capture_output=True, text=True, env=e, cwd=cwd or self.tmp.name)
        return p.returncode, p.stdout + p.stderr

    def test_claude_pointer_written_once_with_config_dir(self):
        (self.home / ".claude").mkdir()
        acct = self.home / "acct"
        acct.mkdir()
        (acct / "projects").mkdir()
        # an older version wrote the pointer into both files
        run(self.wiki, "register")
        old = (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        (acct / "CLAUDE.md").write_text("# my account notes\n\n" + old, encoding="utf-8")
        rc, out = self.run_env("check", cwd=self.home, CLAUDE_CONFIG_DIR=str(acct))
        self.assertIn("reads the wiki pointer 2 times", out)
        self.assertIn("second copy of the pointer", out)
        rc, out = self.run_env("register", CLAUDE_CONFIG_DIR=str(acct))
        self.assertIn("removed: Claude Code would read it twice", out)
        self.assertEqual((acct / "CLAUDE.md").read_text(encoding="utf-8"), "# my account notes\n")
        self.assertEqual((self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8").count("BEGIN llm-wiki-ytplus"), 1)
        rc, out = self.run_env("check", cwd=self.home, CLAUDE_CONFIG_DIR=str(acct))
        self.assertNotIn("[agents]", out)
        rc, out = self.run_env("update", "--quiet", CLAUDE_CONFIG_DIR=str(acct))   # session start does not add it back
        self.assertNotIn("BEGIN", (acct / "CLAUDE.md").read_text(encoding="utf-8"))
        # a retired account's folder, registered by hand once: no projects/, no settings.json
        old_acct = self.home / "old-acct"
        old_acct.mkdir()
        (old_acct / "CLAUDE.md").write_text(old, encoding="utf-8")          # written by an older version
        with (self.home / ".llm-wiki-ytplus" / "agent_files").open("a", encoding="utf-8") as f:
            f.write(f"{old_acct / 'CLAUDE.md'}\n")
        rc, out = run(self.wiki, "register")
        self.assertIn("removed: Claude Code would read it twice", out)
        self.assertNotIn("BEGIN", (old_acct / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_same_paragraph_in_two_loaded_files_and_budget(self):
        (self.home / ".claude").mkdir()
        run(self.wiki, "register")
        para = "## Rules\n- one\n- two\n- three\n"
        with (self.home / ".claude" / "CLAUDE.md").open("a", encoding="utf-8") as f:
            f.write("\n" + para)
        (self.home / "CLAUDE.md").write_text(para + "\n" + "".join(f"line {i}\n" for i in range(220)), encoding="utf-8")
        rc, out = self.run_env("check", cwd=self.home)
        self.assertIn("paragraph(s) twice", out)
        self.assertIn("lines of instructions in a session started in", out)

    def test_preferences_page_copied_into_pointer_and_kept_short(self):
        (self.home / ".claude").mkdir()
        prefs = self.wiki / "concepts" / "我的做事习惯.md"
        prefs.write_text(prefs.read_text(encoding="utf-8") + "- 卡住三分钟就停下来告诉我（2026-12-06）\n\n## 变更记录\n\n- 旧值不进来\n",
                         encoding="utf-8")
        run(self.wiki, "register")
        text = (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("卡住三分钟就停下来告诉我", text)
        self.assertNotIn("旧值不进来", text)
        self.assertIn("file it back", text)
        prefs.write_text(prefs.read_text(encoding="utf-8").replace("- 卡住三分钟", "".join(f"- 规矩 {i}\n" for i in range(90)) + "- 卡住三分钟"),
                         encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("is copied into every session", out)
        self.assertIn("has an outdated pointer", out)            # the copy follows the page
        rc, out = run(self.wiki, "update", "--quiet")
        self.assertIn("pointer updated", out)
        self.assertIn("规矩 89", (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_start_pages_character_budget(self):
        now = self.wiki / "concepts" / "now.md"
        now.write_text("---\ntitle: now\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\n---\n# now\n\n"
                       "- short item\n| 12-19 | " + "改了一版" * 10500 + " |\n", encoding="utf-8")
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace("\n---\n", "\nagent_start_pages: [concepts/now.md]\n---\n", 1),
                          encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("characters before it starts work (> 40,000)", out)   # 4 lines, but one item of 42,000 characters
        self.assertIn("concepts/now.md body line 4 (42,", out)
        now.write_text(now.read_text(encoding="utf-8").replace("改了一版" * 10500, "现状一句，见 [[x]]"), encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertNotIn("before it starts work", out)

    # --- 0.1.26: keyword search ---
    def test_search(self):
        home = {"LLM_WIKI_YTPLUS_HOME": str(self.home / "state")}
        page = lambda name, title, body: (self.wiki / "concepts" / f"{name}.md").write_text(
            f"---\ntitle: {title}\ntype: concept\ncreated: 2026-01-01\nupdated: 2026-01-01\n---\n# {title}\n\n{body}\n", encoding="utf-8")
        page("tone", "多家模型分工", "填充一行\n\n听录音里的语气用 Neon")
        page("lan", "示例人物", "别名小蓝，在示例市")
        for i in range(12):
            page(f"other-{i}", f"别的页 {i}", "模型、录音、会议，还有别的事")
        find = lambda *a: self.run_env("search", *a, **home)
        rc, out = find("录音 语气")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("1. concepts/tone.md:11  多家模型分工"), out)   # best first, the line itself
        self.assertIn("听录音里的语气用 Neon", out)
        self.assertIn("several wordings in one call", out)             # one wording: told to try another
        rc, out = find("谁的情绪最难听懂", "NEON")                       # any wording may find it; case does not matter
        self.assertIn("concepts/tone.md", out)
        self.assertNotIn("Not it?", out)
        self.assertIn("concepts/lan.md", find("蓝")[1])                 # one character, at the end of a word
        rc, out = find("zzzz")
        self.assertEqual(rc, 1)
        self.assertIn("nothing found", out)
        self.assertEqual(find("？！")[0], 1)                            # nothing to search for: no crash
        self.assertNotIn("_template", find("type entity")[1])
        page("tone", "多家模型分工", "改成别的说法")                     # pages are never out of date
        self.assertNotIn("concepts/tone.md", find("语气")[1])

    def test_search_originals_cache_follows_changes(self):
        home = {"LLM_WIKI_YTPLUS_HOME": str(self.home / "state")}
        chat = self.wiki / "raw" / "chat" / "2026-01-02.md"
        chat.parent.mkdir(parents=True)
        chat.write_text("第一行\n**10:00 甲**：备用钥匙放在前台\n", encoding="utf-8")
        find = lambda *a: self.run_env("search", *a, **home)
        self.assertNotIn("raw/", find("备用钥匙")[1])                    # originals only when asked
        rc, out = find("--raw", "备用钥匙")
        self.assertIn("raw/chat/2026-01-02.md:2", out)
        cache = next((self.home / "state" / "search").glob("*.db"))
        if os.name != "nt":
            self.assertEqual(cache.stat().st_mode & 0o077, 0)           # words from private originals
        chat.write_text("备用雨伞在门口，换了地方\n", encoding="utf-8")
        self.assertNotIn("raw/", find("--raw", "钥匙")[1])               # changed file: old words gone
        self.assertIn("raw/chat/2026-01-02.md:1", find("--raw", "雨伞")[1])
        chat.unlink()
        self.assertNotIn("raw/", find("--raw", "雨伞")[1])
        chat.write_text("雨伞又回来了\n", encoding="utf-8")
        cache.write_bytes(b"not a database, " * 100)                    # a broken cache is replaced, not fatal
        rc, out = find("--raw", "雨伞")
        self.assertIn("raw/chat/2026-01-02.md:1", out)

    def test_filing_back_and_search_hint(self):
        page = self.wiki / "concepts" / "我的做事习惯.md"
        set_fields(page, created="2026-01-01")
        rc, out = run(self.wiki, "check")
        self.assertIn("[filing] no answer filed back in 30 days", out)
        rc, out = run(self.wiki, "new", "comparison", "a-vs-b", "--summary", "A 和 B 比较")
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[filing]", out)
        self.assertIn("answers filed back 1 (1 in 30 days)", out)
        self.assertNotIn("[search]", out)
        with (self.wiki / "log.md").open("a", encoding="utf-8") as f:
            f.write(f"\n## [{dt.date.today().isoformat()}] lint | missed: a page about X was there, search did not find it\n")
        rc, out = run(self.wiki, "check")
        self.assertIn("search(es) missed a page", out)
        self.assertIn("wiki-tool.py search", out)
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace("\n---\n", "\nsearch_hint_pages: 1\n---\n", 1), encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("pages (> 1): the index alone is no longer enough", out)

    def test_pointer_follows_default_wiki_start_pages_and_dangling_link(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "CLAUDE.md").symlink_to(self.home / ".claude" / "real.md")   # target missing
        schema = self.wiki / "SCHEMA.md"
        schema.write_text(schema.read_text(encoding="utf-8").replace("\n---\n", "\nagent_start_pages: [concepts/now.md]\n---\n", 1), encoding="utf-8")
        rc, out = run(self.wiki, "register")
        self.assertEqual(rc, 0, out)
        text = (self.home / ".claude" / "real.md").read_text(encoding="utf-8")
        self.assertIn("`concepts/now.md`", text)
        wiki2 = Path(self.tmp.name) / "wiki2"
        run(wiki2, "init")
        rc, out = run(wiki2, "register")
        text = (self.home / ".claude" / "real.md").read_text(encoding="utf-8")
        self.assertIn(str(wiki2.resolve()), text)
        self.assertNotIn(f"`{self.wiki.resolve()}`", text)
        self.assertEqual(text.count("BEGIN llm-wiki-ytplus pointer"), 1)

    def test_check_warns_when_an_agent_has_no_pointer_and_no_agents_flag(self):
        rc, out = run(self.wiki, "register", "--no-agents")
        (self.home / ".codex").mkdir()
        rc, out = run(self.wiki, "check")
        self.assertIn("[agents]", out)
        other = self.home / "tool" / "RULES.md"
        other.parent.mkdir()
        rc, out = run(self.wiki, "register", "--agent-file", str(other))
        self.assertIn(str(self.wiki.resolve()), other.read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[agents]", out)

    # --- default wiki registration (0.1.7) ---

    def where(self, cwd):
        p = subprocess.run([sys.executable, str(TOOL), "where"], capture_output=True, text=True,
                           env=GIT_ENV, cwd=cwd)
        return p.returncode, p.stdout + p.stderr

    def test_init_makes_preferences_page_every_session_reads(self):
        (self.home / ".claude").mkdir(exist_ok=True)
        (self.home / ".claude" / "CLAUDE.md").write_text("", encoding="utf-8")
        w = Path(self.tmp.name) / "wiki-zh"
        rc, out = run(w, "init", "--lang", "zh")
        self.assertEqual(rc, 0, out)
        self.assertTrue((w / "concepts" / "我的做事习惯.md").exists())
        self.assertIn("agent_preferences_page: concepts/我的做事习惯.md", (w / "SCHEMA.md").read_text(encoding="utf-8"))
        self.assertIn("[[我的做事习惯]]", (w / "index.md").read_text(encoding="utf-8"))
        run(w, "register")
        pointer = (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("a copy of `concepts/我的做事习惯.md`", pointer)     # the whole page is in every session
        self.assertIn("每次开工先读这一页", pointer)
        self.assertNotIn("read: `concepts/我的做事习惯.md`", pointer)     # not also listed as a page to open
        rc, out = run(w, "check")
        self.assertEqual(rc, 0, out)

    def test_session_start_heals_pointer_of_tool_installed_later(self):
        (self.home / ".codex").mkdir()                              # Codex installed after the wiki was set up
        rc, out = run(self.wiki, "update", "--quiet")
        self.assertIn("pointer added: Codex", out)
        self.assertIn(str(self.wiki.resolve()), (self.home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "update", "--quiet")
        self.assertNotIn("pointer", out)                           # silent once everything is in place
        run(self.wiki, "register", "--no-agents")
        (self.home / ".gemini").mkdir()
        rc, out = run(self.wiki, "update", "--quiet")
        self.assertFalse((self.home / ".gemini" / "GEMINI.md").exists())   # the user opted out

    def test_init_registers_first_wiki(self):
        reg = self.home / ".llm-wiki-ytplus" / "default_wiki"
        self.assertEqual(Path(reg.read_text(encoding="utf-8").strip()), self.wiki.resolve())
        elsewhere = Path(self.tmp.name) / "elsewhere"
        elsewhere.mkdir()
        rc, out = self.where(elsewhere)
        self.assertEqual(rc, 0, out)
        self.assertIn(str(self.wiki.resolve()), out)
        self.assertIn("registered default", out)

    def test_where_reports_readable_wiki_without_an_upstream(self):
        git(self.wiki, "add", ".")
        self.assertEqual(git(self.wiki, "commit", "-m", "initial").returncode, 0)
        rc, out = self.where(self.wiki)
        self.assertEqual(rc, 0, out)
        self.assertIn("wiki_read: yes", out)
        self.assertIn("upstream: none", out)
        self.assertIn("sync: no upstream configured", out)
        self.assertIn("remote_check: not run", out)

    def test_init_records_sync_choice_fields_for_the_interview(self):
        schema = (self.wiki / "SCHEMA.md").read_text(encoding="utf-8")
        self.assertIn("sync_mode: undecided", schema)
        self.assertIn("sync_remote:", schema)
        self.assertIn("sync_branch:", schema)
        self.assertIn("sync_authorization: not_granted", schema)

    def test_where_reports_local_commits_not_backed_up(self):
        bare = Path(self.tmp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], env=GIT_ENV, check=True)
        git(self.wiki, "add", ".")
        self.assertEqual(git(self.wiki, "commit", "-m", "initial").returncode, 0)
        self.assertEqual(git(self.wiki, "remote", "add", "origin", str(bare)).returncode, 0)
        branch = git(self.wiki, "branch", "--show-current").stdout.strip() or "master"
        self.assertEqual(git(self.wiki, "push", "-u", "origin", branch).returncode, 0)
        (self.wiki / "notes.md").write_text("new\n", encoding="utf-8")
        git(self.wiki, "add", "notes.md")
        self.assertEqual(git(self.wiki, "commit", "-m", "second").returncode, 0)
        rc, out = self.where(self.wiki)
        self.assertEqual(rc, 0, out)
        self.assertIn("ahead: 1", out)
        self.assertIn("behind: 0", out)
        self.assertIn("sync: local commits not backed up", out)

    def test_where_remote_check_is_explicit_and_read_only(self):
        bare = Path(self.tmp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], env=GIT_ENV, check=True)
        git(self.wiki, "add", ".")
        self.assertEqual(git(self.wiki, "commit", "-m", "initial").returncode, 0)
        self.assertEqual(git(self.wiki, "remote", "add", "origin", str(bare)).returncode, 0)
        branch = git(self.wiki, "branch", "--show-current").stdout.strip() or "master"
        self.assertEqual(git(self.wiki, "push", "-u", "origin", branch).returncode, 0)
        rc, out = self.where(self.wiki)
        self.assertEqual(rc, 0, out)
        self.assertIn("remote_check: not run", out)
        rc, out = run(self.wiki, "where", "--check-remote")
        self.assertEqual(rc, 0, out)
        self.assertIn("remote_check: reachable", out)

    def test_second_init_keeps_default_and_register_switches(self):
        wiki2 = Path(self.tmp.name) / "wiki2"
        rc, out = run(wiki2, "init")
        self.assertIn("still", out)
        reg = self.home / ".llm-wiki-ytplus" / "default_wiki"
        self.assertEqual(Path(reg.read_text(encoding="utf-8").strip()), self.wiki.resolve())
        rc, out = run(wiki2, "register")
        self.assertEqual(rc, 0, out)
        self.assertEqual(Path(reg.read_text(encoding="utf-8").strip()), wiki2.resolve())

    def test_register_refuses_non_wiki_and_where_reports_missing(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        rc, out = run(empty, "register")
        self.assertEqual(rc, 1)
        self.assertIn("refusing", out)
        rc, out = run(empty, "where")
        self.assertEqual(rc, 2)
        self.assertIn("no SCHEMA.md", out)

    def test_wiki_path_env_beats_registry(self):
        other = Path(self.tmp.name) / "other"
        run(other, "init")
        env = {**GIT_ENV, "WIKI_PATH": str(other)}
        p = subprocess.run([sys.executable, str(TOOL), "where"], capture_output=True, text=True, env=env,
                           cwd=self.tmp.name)
        self.assertIn(str(other.resolve()), p.stdout)
        self.assertIn("$WIKI_PATH", p.stdout)

    def test_raw_secrets_still_errors_when_blocked(self):
        (self.wiki / "raw" / "chat.md").write_text("password=Sup3rSecret!\n", encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 1, out)
        self.assertIn("[LEAK] raw/chat.md", out)

    def test_generated_page_exempt_from_size(self):
        run(self.wiki, "new", "concept", "timeline")
        run(self.wiki, "new", "concept", "long-notes")
        for name, extra in (("timeline", "generated_by: scripts/day_index.py\n"), ("long-notes", "")):
            page = self.wiki / "concepts" / f"{name}.md"
            text = page.read_text(encoding="utf-8").replace("tags: []\n", "tags: []\n" + extra, 1)
            page.write_text(text + "line\n" * 250, encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertIn("[size] concepts/long-notes.md", out)
        self.assertNotIn("[size] concepts/timeline.md", out)

    def test_new_log_title_makes_one_entry(self):
        self.declare_vps()
        rc, out = run(self.wiki, "new", "entity", "hk01", "--subtype", "vps", "--log", "登记香港代理机（来源：用户对话）")
        self.assertEqual(rc, 0, out)
        log = (self.wiki / "log.md").read_text(encoding="utf-8")
        self.assertIn("] create | 登记香港代理机（来源：用户对话）\n- file: entities/vps/hk01.md\n", log)
        self.assertNotIn("create | entities/vps/hk01", log)

    def test_update_notice_from_cache(self):
        cache = self.home / ".llm-wiki-ytplus" / "latest_release.json"
        cache.parent.mkdir(exist_ok=True)
        cache.write_text('{"checked": "%s", "latest": "99.0.0"}' % dt.date.today().isoformat(), encoding="utf-8")
        GIT_ENV.pop("LLM_WIKI_YTPLUS_NO_UPDATE_CHECK")
        try:
            rc, out = run(self.wiki, "check")
        finally:
            GIT_ENV["LLM_WIKI_YTPLUS_NO_UPDATE_CHECK"] = "1"
        self.assertEqual(rc, 0, out)          # a newer release is a warning, never a failure
        self.assertIn("[update] llm-wiki-ytplus 99.0.0 is out", out)
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[update]", out)     # switched off

    def test_session_start_notice_once_a_day_with_whats_new(self):
        cache = self.home / ".llm-wiki-ytplus" / "latest_release.json"
        cache.parent.mkdir(exist_ok=True)
        cache.write_text('{"checked": "%s", "latest": "99.0.0", "notes": ["Faster search"]}'
                         % dt.date.today().isoformat(), encoding="utf-8")
        GIT_ENV.pop("LLM_WIKI_YTPLUS_NO_UPDATE_CHECK")
        try:
            rc, first = run(self.wiki, "update", "--quiet")
            rc2, second = run(self.wiki, "update", "--quiet")
        finally:
            GIT_ENV["LLM_WIKI_YTPLUS_NO_UPDATE_CHECK"] = "1"
        self.assertEqual((rc, rc2), (0, 0), first + second)
        self.assertIn("99.0.0 is out", first)
        self.assertIn("- Faster search", first)
        self.assertIn("ask whether to update now", first)
        self.assertEqual(second.strip(), "")   # the user was told today; not again

    def test_release_notes_take_bold_leads(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("wt", TOOL)
        wt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wt)
        body = "Intro.\n\n- **`check` is quieter.** details\n- plain line\n- **New `update`.** more\n"
        self.assertEqual(wt.release_notes(body), ["check is quieter.", "New update."])

    def test_session_folder_warning(self):
        sess = Path(self.tmp.name) / "Codex" / "2026-12-03" / "task" / "outputs" / "wiki-x"
        rc, out = run(sess, "init")
        self.assertEqual(rc, 0, out)
        self.assertIn("session or temporary folder", out)

    # --- 0.1.27: surgical multi-session commit + in-memory remote merge, aliases/dedupe, trust, watermarks ---

    def test_aliases_search_and_dedupe_check(self):
        self.declare_vps()
        rc, out = run(self.wiki, "new", "entity", "hk01", "--subtype", "vps", "--title", "香港一号",
                      "--alias", "港机", "--alias", "C++", "--summary", "主力机")
        self.assertEqual(rc, 0, out)
        set_fields(self.wiki / "entities" / "vps" / "hk01.md",
                   ip="203.0.113.10", secret_ref="env:HK01", phone="138****1234")
        # Noise pages mentioning 港机 in body should rank behind the entity card that owns the alias
        for i in range(6):
            rc, _ = run(self.wiki, "new", "concept", f"note-{i}", "--title", f"笔记 {i}", "--summary", "s")
            self.assertEqual(rc, 0)
            p = self.wiki / "concepts" / f"note-{i}.md"
            p.write_text(p.read_text(encoding="utf-8") + "\n顺便提一句港机。\n", encoding="utf-8")
        rc, out = run(self.wiki, "search", "港机", "hk")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("1. entities/vps/hk01.md:"), out)
        self.assertIn("(aliases: 港机, C++)", out)
        # Punctuation alias C++ also hits #1 directly
        rc, out = run(self.wiki, "search", "C++", "节点")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("1. entities/vps/hk01.md:"), out)

        # Duplicate alias across two cards flags [dedupe], until marked distinct
        rc, out = run(self.wiki, "new", "entity", "hk02", "--subtype", "vps", "--title", "香港二号",
                      "--alias", "港机", "--summary", "备用机")
        self.assertEqual(rc, 0, out)
        p2 = self.wiki / "entities" / "vps" / "hk02.md"
        set_fields(p2, ip="203.0.113.11", secret_ref="env:HK02", phone="138****5678")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)
        self.assertIn("[dedupe] entities/vps/hk01.md and entities/vps/hk02.md", out)
        p2.write_text(p2.read_text(encoding="utf-8").replace("---\n", "---\ndistinct_from: [hk01]\n", 1),
                      encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertNotIn("[dedupe]", out)

    def test_trust_tiers_search_and_boundary_check(self):
        rc, out = run(self.wiki, "new", "source", "rumor-post", "--title", "外部传言文章",
                      "--trust", "external", "--summary", "网贴")
        self.assertEqual(rc, 0, out)
        sp = self.wiki / "sources" / "rumor-post.md"
        sp.write_text(sp.read_text(encoding="utf-8") + "\n听说某平台免费无限量。\n", encoding="utf-8")
        rc, out = run(self.wiki, "search", "免费无限量", "外部传言")
        self.assertEqual(rc, 0, out)
        self.assertIn("[trust: external]", out)
        self.assertNotIn("[trust]", run(self.wiki, "check")[1])   # sources/ may hold external claims

        # Settled concept page marked external without contested: true triggers [trust]
        rc, out = run(self.wiki, "new", "concept", "unverified-rule", "--title", "未核实结论",
                      "--trust", "external", "--summary", "s")
        self.assertEqual(rc, 0, out)
        self.assertIn("[trust] concepts/unverified-rule.md", run(self.wiki, "check")[1])
        cp = self.wiki / "concepts" / "unverified-rule.md"
        cp.write_text(cp.read_text(encoding="utf-8").replace("---\n", "---\ncontested: true\n", 1), encoding="utf-8")
        self.assertNotIn("[trust] concepts/unverified-rule.md", run(self.wiki, "check")[1])

        # Owner-trust answer resting on an external source triggers [trust]
        rc, out = run(self.wiki, "new", "query", "q-from-rumor", "--title", "能否免费用",
                      "--trust", "owner", "--based-on", "rumor-post", "--summary", "s")
        self.assertEqual(rc, 0, out)
        self.assertIn("claims `trust: owner` while based on external source `rumor-post`",
                      run(self.wiki, "check")[1])

    def test_based_on_evidence_watermark_and_pin(self):
        rc, out = run(self.wiki, "new", "concept", "pricing", "--title", "收费标准", "--summary", "现行价")
        self.assertEqual(rc, 0, out)
        pricing = self.wiki / "concepts" / "pricing.md"
        pricing.write_text(pricing.read_text(encoding="utf-8") + "\n年费 1380 元。\n", encoding="utf-8")
        rc, out = run(self.wiki, "new", "query", "faq-price", "--title", "社群多少钱",
                      "--based-on", "pricing", "--summary", "报价问答")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("[stale]", run(self.wiki, "check")[1])

        # Same-day edit to pricing.md immediately marks faq-price.md stale at zero LLM cost
        pricing.write_text(pricing.read_text(encoding="utf-8").replace("1380 元", "2580 元"), encoding="utf-8")
        rc, out = run(self.wiki, "check")
        self.assertEqual(rc, 0, out)
        self.assertIn("[stale] queries/faq-price.md is stale: `pricing` changed since watermark", out)

        # Re-pinning after updating the FAQ clears [stale]
        rc, out = run(self.wiki, "pin", "queries/faq-price.md")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("[stale]", run(self.wiki, "check")[1])

    def test_commit_surgical_multi_session_and_in_memory_remote_merge(self):
        bare = Path(self.tmp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], env=GIT_ENV, check=True)
        git(self.wiki, "add", ".")
        self.assertEqual(git(self.wiki, "commit", "-qm", "initial").returncode, 0)
        branch = git(self.wiki, "branch", "--show-current").stdout.strip() or "master"
        self.assertEqual(git(self.wiki, "remote", "add", "origin", str(bare)).returncode, 0)
        self.assertEqual(git(self.wiki, "push", "-qu", "origin", branch).returncode, 0)

        # Peer clone pushes a concurrent commit touching index.md, log.md, and a new page
        peer = Path(self.tmp.name) / "peer"
        subprocess.run(["git", "clone", "-q", str(bare), str(peer)], env=GIT_ENV, check=True)
        rc, out = run(peer, "new", "concept", "peer-page", "--title", "远端新页", "--summary", "同伴写的")
        self.assertEqual(rc, 0, out)
        git(peer, "add", "concepts/peer-page.md", "index.md", "log.md")
        self.assertEqual(git(peer, "commit", "-qm", "peer edit").returncode, 0)
        self.assertEqual(git(peer, "push", "-q", "origin", branch).returncode, 0)

        # Meanwhile on self.wiki, Session B leaves dirty work (including an uncommitted line in index.md!)
        prefs = self.wiki / "concepts" / "我的做事习惯.md"
        prefs.write_text(prefs.read_text(encoding="utf-8") + "- Session B 正在改的一行\n", encoding="utf-8")
        (self.wiki / "queries" / "draft-b.md").write_text(
            "---\ntitle: B草稿\ntype: query\ncreated: 2026-12-27\nupdated: 2026-12-27\n---\n# B\n", encoding="utf-8")
        idx = self.wiki / "index.md"
        idx.write_text(idx.read_text(encoding="utf-8").replace(
            "## 问答 <!-- section: queries -->\n",
            "## 问答 <!-- section: queries -->\n- [[draft-b]] — B 还没写完的页\n", 1), encoding="utf-8")

        # Session A creates its own page and commits+pushes ONLY its files
        rc, out = run(self.wiki, "new", "comparison", "comp-a", "--title", "A对比", "--summary", "A 写完的")
        self.assertEqual(rc, 0, out)
        # Refuses '.' or broken links without touching HEAD
        self.assertEqual(run(self.wiki, "commit", "-m", "bad", ".")[0], 2)
        comp_a = self.wiki / "comparisons" / "comp-a.md"
        comp_a.write_text(comp_a.read_text(encoding="utf-8") + "\n断链 [[missing-page]]\n", encoding="utf-8")
        rc, out = run(self.wiki, "commit", "-m", "broken", "comparisons/comp-a.md", "index.md", "log.md")
        self.assertEqual(rc, 1, out)
        self.assertIn("[[missing-page]] does not exist", out)

        # Fix broken link, commit & push with in-memory remote merge
        comp_a.write_text(comp_a.read_text(encoding="utf-8").replace("[[missing-page]]", "正常内容"), encoding="utf-8")
        rc, out = run(self.wiki, "commit", "-m", "add comp-a", "--push",
                      "comparisons/comp-a.md", "index.md", "log.md")
        self.assertEqual(rc, 0, out)
        self.assertIn("merged remote", out)

        # Verify remote has both comp-a and peer-page, and NEVER received Session B's draft-b or dirty prefs
        verify = Path(self.tmp.name) / "verify"
        subprocess.run(["git", "clone", "-q", str(bare), str(verify)], env=GIT_ENV, check=True)
        self.assertTrue((verify / "comparisons" / "comp-a.md").is_file())
        self.assertTrue((verify / "concepts" / "peer-page.md").is_file())
        self.assertFalse((verify / "queries" / "draft-b.md").exists())
        remote_idx = (verify / "index.md").read_text(encoding="utf-8")
        self.assertIn("[[comp-a]]", remote_idx)
        self.assertIn("[[peer-page]]", remote_idx)
        self.assertNotIn("draft-b", remote_idx)
        self.assertNotIn("Session B 正在改的一行",
                         (verify / "concepts" / "我的做事习惯.md").read_text(encoding="utf-8"))

        # Verify Session B's dirty local work and its index.md line are still intact on self.wiki!
        self.assertTrue((self.wiki / "queries" / "draft-b.md").is_file())
        self.assertIn("Session B 正在改的一行", prefs.read_text(encoding="utf-8"))
        local_idx = idx.read_text(encoding="utf-8")
        self.assertIn("[[draft-b]]", local_idx)
        self.assertIn("[[peer-page]]", local_idx)
        self.assertIn("[[comp-a]]", local_idx)


if __name__ == "__main__":
    unittest.main()
