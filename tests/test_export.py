"""export / import: part of a wiki leaves for another place, the rest stays home, edits come back.
`python3 -m unittest discover -s tests`."""

import json
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

from test_wiki_tool import GIT_ENV, run

SCHEMA_SECTION = textwrap.dedent("""

    ## 导出 work <!-- export: work -->

    给工作电脑用的一份。下面的词不许出现在导出件里：

    - `Acme`
    - `side-?gig` — 副业项目
    - `Bigco` → 一家公司
    - 仓库：`ssh://example.invalid/work.git`
    """)


def page(path: Path, title: str, body: str, visibility: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    vis = f"visibility: [{visibility}]\n" if visibility else ""
    path.write_text(f"---\ntitle: {title}\ntype: concept\ncreated: 2026-12-01\nupdated: 2026-12-01\n"
                    f"tags: []\nsources: []\n{vis}---\n# {title}\n\n{body}\n", encoding="utf-8")


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "home"
        self.home.mkdir()
        GIT_ENV["HOME"] = GIT_ENV["USERPROFILE"] = str(self.home)
        self.wiki, self.out = root / "wiki", root / "work-export"
        rc, out = run(self.wiki, "init", "--lang", "zh")
        self.assertEqual(rc, 0, out)
        schema = self.wiki / "SCHEMA.md"
        import re
        text = schema.read_text(encoding="utf-8")
        text = re.sub(r"^agent_preferences_page:.*$", "agent_preferences_page: concepts/prefs.md", text, count=1, flags=re.M) \
            if re.search(r"^agent_preferences_page:", text, re.M) else text.replace("---\n", "---\nagent_preferences_page: concepts/prefs.md\n", 1)
        schema.write_text(text + SCHEMA_SECTION, encoding="utf-8")
        c = self.wiki / "concepts"
        page(c / "case-rules.md", "办案规则", "执行案件的做法，参见 [[frontend-standard]]。", "work")
        page(c / "frontend-standard.md", "前端标准", "中等密度。来历见 [[diary]]，别名链接 [[diary|那天的事]]。", "share")
        page(c / "diary.md", "日记", "Acme 的事。")
        page(c / "prefs.md", "偏好", "- 先问清再动手（12-01，Acme 那次返工）\n- 用全名（12-02）")

    def tearDown(self):
        self.tmp.cleanup()

    def export(self, *extra):
        return run(self.wiki, "export", "work", "--to", str(self.out), *extra)

    def test_exports_only_marked_pages(self):
        rc, out = self.export()
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.out / "concepts" / "case-rules.md").is_file())
        self.assertTrue((self.out / "concepts" / "frontend-standard.md").is_file())
        self.assertFalse((self.out / "concepts" / "diary.md").exists())
        self.assertFalse((self.out / "concepts" / "prefs.md").exists())
        share = (self.out / "concepts" / "frontend-standard.md").read_text(encoding="utf-8")
        self.assertNotIn("[[diary", share)
        self.assertIn("（未导出）", share)
        self.assertIn("那天的事", share)
        prefs = (self.out / "preferences.md").read_text(encoding="utf-8")
        self.assertIn("先问清再动手", prefs)          # the rule stays
        self.assertNotIn("Acme", prefs)              # its story with an excluded name goes
        self.assertIn("（12-02）", prefs)            # a harmless aside stays
        schema = (self.out / "SCHEMA.md").read_text(encoding="utf-8")
        self.assertIn("export_of: work", schema)
        self.assertIn("agent_preferences_page: preferences.md", schema)
        self.assertIn("[[case-rules]]", (self.out / "index.md").read_text(encoding="utf-8"))
        self.assertTrue((self.out / "inbox.md").is_file())
        state = json.loads((self.out / ".export.json").read_text(encoding="utf-8"))
        self.assertEqual(state["writable"], ["concepts/case-rules.md"])
        for f in self.out.rglob("*.md"):
            self.assertNotIn("Acme", f.read_text(encoding="utf-8"), f)

    def test_refuses_an_excluded_term(self):
        page(self.wiki / "concepts" / "case-rules.md", "办案规则", "这条是给 side-gig 写的。", "work")
        rc, out = self.export()
        self.assertEqual(rc, 1, out)
        self.assertIn("case-rules.md:", out)
        self.assertIn("side-?gig", out)
        self.assertFalse(self.out.exists())          # nothing written
        rc, out = run(self.wiki, "check")
        self.assertIn("[export]", out)

    def test_editable_page_keeps_links_home(self):
        page(self.wiki / "concepts" / "case-rules.md", "办案规则", "见 [[diary]]。", "work")
        rc, out = self.export()
        self.assertEqual(rc, 0, out)
        self.assertIn("[[diary]]", (self.out / "concepts" / "case-rules.md").read_text(encoding="utf-8"))
        page(self.wiki / "concepts" / "case-rules.md", "办案规则", "见 [[acme-notes]]。", "work")
        rc, out = self.export()                     # a page name is text too
        self.assertEqual(rc, 1, out)

    def test_replacement_on_read_only_pages_only(self):
        page(self.wiki / "concepts" / "frontend-standard.md", "前端标准", "Bigco 的后台也这么做。", "share")
        rc, out = self.export()
        self.assertEqual(rc, 0, out)
        self.assertIn("一家公司 的后台", (self.out / "concepts" / "frontend-standard.md").read_text(encoding="utf-8"))
        self.assertIn("Bigco", (self.wiki / "concepts" / "frontend-standard.md").read_text(encoding="utf-8"))
        page(self.wiki / "concepts" / "frontend-standard.md", "前端标准", "列表默认只给最近两天（样板：Acme 看板）。", "share")
        rc, out = self.export()                     # an aside naming a hard term is dropped on read-only pages
        self.assertEqual(rc, 0, out)
        self.assertNotIn("样板", (self.out / "concepts" / "frontend-standard.md").read_text(encoding="utf-8"))
        page(self.wiki / "concepts" / "case-rules.md", "办案规则", "Bigco 的案子。", "work")
        rc, out = self.export()                     # an editable page goes out as it is: fix it at home
        self.assertEqual(rc, 1, out)
        self.assertIn("case-rules.md:", out)

    def test_hooks_go_out_checked_and_stay_without_the_flag(self):
        hooks = Path(self.tmp.name) / "hooks"
        hooks.mkdir()
        (hooks / "hooks.json").write_text('{"Stop": [{"hooks": [{"type": "command", '
                                          '"command": "python3 $HOOKS/guard.py"}]}]}', encoding="utf-8")
        (hooks / "guard.py").write_text("print('ok')\n", encoding="utf-8")
        (hooks / "__pycache__").mkdir()
        (hooks / "__pycache__" / "x.pyc").write_bytes(b"\0")
        rc, out = self.export("--hooks", str(hooks))
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.out / "hooks" / "guard.py").read_text(encoding="utf-8"), "print('ok')\n")
        self.assertFalse((self.out / "hooks" / "__pycache__").exists())
        state = json.loads((self.out / ".export.json").read_text(encoding="utf-8"))
        self.assertNotIn("hooks/guard.py", state["writable"])
        rc, out = self.export()                      # no --hooks: what is there stays
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.out / "hooks" / "guard.py").is_file())
        (hooks / "guard.py").write_text("# Acme\n", encoding="utf-8")
        rc, out = self.export("--hooks", str(hooks))  # an excluded term in a hook: refused like a page
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/guard.py", out)

    def test_unknown_export_name(self):
        page(self.wiki / "concepts" / "x.md", "X", "x", "wrok")
        rc, out = run(self.wiki, "check")
        self.assertIn("visibility `wrok`", out)
        rc, out = run(self.wiki, "export", "nope", "--to", str(self.out))
        self.assertEqual(rc, 2, out)

    def test_import_round_trip(self):
        self.assertEqual(self.export()[0], 0)
        there = self.out / "concepts" / "case-rules.md"
        there.write_text(there.read_text(encoding="utf-8") + "\n新规则：先看卷宗。\n", encoding="utf-8")
        page(self.out / "concepts" / "new-case.md", "新案", "新建的页。", "work")
        ro = self.out / "concepts" / "frontend-standard.md"
        ro.write_text(ro.read_text(encoding="utf-8") + "\n乱改\n", encoding="utf-8")
        (self.out / "inbox.md").write_text((self.out / "inbox.md").read_text(encoding="utf-8")
                                           + "- 12-15 少说「关键」\n", encoding="utf-8")
        rc, out = self.export()                     # edits there not brought back yet
        self.assertEqual(rc, 1, out)
        rc, out = run(self.wiki, "import", "work", "--from", str(self.out), "--clear-inbox")
        self.assertEqual(rc, 0, out)
        self.assertIn("先看卷宗", (self.wiki / "concepts" / "case-rules.md").read_text(encoding="utf-8"))
        self.assertTrue((self.wiki / "concepts" / "new-case.md").is_file())
        self.assertNotIn("乱改", (self.wiki / "concepts" / "frontend-standard.md").read_text(encoding="utf-8"))
        self.assertIn("少说「关键」", out)
        self.assertIn("read-only there", out)
        rc, out = run(self.wiki, "import", "work", "--from", str(self.out))   # second run: nothing to do
        self.assertEqual(rc, 0, out)
        self.assertNotIn("changed on both sides", out)
        rc, out = self.export()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("乱改", ro.read_text(encoding="utf-8"))

    def test_import_conflict_left_alone(self):
        self.assertEqual(self.export()[0], 0)
        there = self.out / "concepts" / "case-rules.md"
        there.write_text(there.read_text(encoding="utf-8") + "\n那边改\n", encoding="utf-8")
        here = self.wiki / "concepts" / "case-rules.md"
        here.write_text(here.read_text(encoding="utf-8") + "\n这边改\n", encoding="utf-8")
        rc, out = run(self.wiki, "import", "work", "--from", str(self.out))
        self.assertEqual(rc, 1, out)
        self.assertIn("changed on both sides", out)
        self.assertNotIn("那边改", here.read_text(encoding="utf-8"))

    def test_commits_in_export_repository(self):
        self.out.mkdir()
        subprocess.run(["git", "init", "-q", str(self.out)], env=GIT_ENV, check=True)
        rc, out = self.export()
        self.assertEqual(rc, 0, out)
        log = subprocess.run(["git", "-C", str(self.out), "log", "--format=%s"], capture_output=True,
                             text=True, env=GIT_ENV).stdout
        self.assertIn("export work:", log)
        self.assertNotIn("wiki", log)                # the message does not name the source

    def git(self, where, *a):
        return subprocess.run(["git", "-C", str(where), *a], capture_output=True, text=True, env=GIT_ENV)

    def test_apply_carries_everything_and_commits(self):
        self.git(self.wiki, "init", "-q")
        self.git(self.wiki, "add", "-A")
        self.git(self.wiki, "commit", "-q", "-m", "start")
        self.out.mkdir()
        self.git(self.out, "init", "-q")
        self.assertEqual(self.export()[0], 0)
        self.assertIn("merge=union", (self.out / ".gitattributes").read_text(encoding="utf-8"))
        n = len(self.git(self.out, "log", "--format=%s").stdout.splitlines())
        rc, out = self.export()                      # nothing changed: no new commit, no new log line
        self.assertEqual(rc, 0, out)
        self.assertEqual(n, len(self.git(self.out, "log", "--format=%s").stdout.splitlines()))
        there = self.out / "concepts" / "case-rules.md"
        there.write_text(there.read_text(encoding="utf-8") + "\n新规则：先看卷宗。\n", encoding="utf-8")
        page(self.out / "concepts" / "new-case.md", "新案", "新建的页。", "work")
        with (self.out / "log.md").open("a", encoding="utf-8") as fh:
            fh.write("\n## [2026-12-16] update | 办案规则加一条\n- 先看卷宗\n")
        with (self.out / "inbox.md").open("a", encoding="utf-8") as fh:
            fh.write("- 12-16 少说「关键」\n")
        self.git(self.out, "add", "-A")              # what the other machine commits and pushes
        self.git(self.out, "commit", "-q", "-m", "there")
        self.assertEqual(self.export()[0], 1)        # edits there not brought back yet
        rc, out = run(self.wiki, "import", "work", "--from", str(self.out), "--apply")
        self.assertEqual(rc, 0, out)
        log = (self.wiki / "log.md").read_text(encoding="utf-8")
        self.assertIn("update | work: 办案规则加一条", log)
        self.assertIn("inbox | work:", log)
        self.assertIn("少说「关键」", log)
        self.assertIn("[[new-case]]", (self.wiki / "index.md").read_text(encoding="utf-8"))
        self.assertEqual(self.git(self.wiki, "status", "--porcelain").stdout.strip(), "")
        self.assertIn("import work:", self.git(self.wiki, "log", "-1", "--format=%s").stdout)
        self.assertNotIn("少说", (self.out / "inbox.md").read_text(encoding="utf-8"))
        rc, out = run(self.wiki, "import", "work", "--from", str(self.out), "--apply")   # carried once only
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.wiki / "log.md").read_text(encoding="utf-8").count("办案规则加一条"), 1)
        rc, out = self.export()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git(self.out, "status", "--porcelain").stdout.strip(), "")
        n = len(self.git(self.out, "log", "--format=%s").stdout.splitlines())
        for _ in range(2):                           # the timer's steady state: nothing new, nothing committed
            self.assertEqual(run(self.wiki, "import", "work", "--from", str(self.out), "--apply")[0], 0)
            self.assertEqual(self.export()[0], 0)
        self.assertEqual(n, len(self.git(self.out, "log", "--format=%s").stdout.splitlines()))
        self.assertEqual(self.git(self.out, "status", "--porcelain").stdout.strip(), "")
        with (self.out / "log.md").open("a", encoding="utf-8") as fh:
            fh.write("\n## [2026-12-16] query | 只写了日志\n")
        self.assertEqual(self.export()[0], 1)        # a log entry alone also holds an export back

    def test_apply_leaves_someone_elses_index_alone(self):
        self.git(self.wiki, "init", "-q")
        self.git(self.wiki, "add", "-A")
        self.git(self.wiki, "commit", "-q", "-m", "start")
        self.assertEqual(self.export()[0], 0)
        page(self.out / "concepts" / "new-case.md", "新案", "新建的页。", "work")
        idx = self.wiki / "index.md"
        idx.write_text(idx.read_text(encoding="utf-8") + "\n- 别人没提交的一行\n", encoding="utf-8")
        rc, out = run(self.wiki, "import", "work", "--from", str(self.out), "--apply")
        self.assertEqual(rc, 3, out)
        self.assertIn("not committed", out)


if __name__ == "__main__":
    unittest.main()
