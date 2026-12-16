"""station: one export on a borrowed machine, gone without a trace. `python3 -m unittest discover -s tests`."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_export import SCHEMA_SECTION, page
from test_wiki_tool import GIT_ENV, run

STATION = Path(__file__).resolve().parent.parent / "scripts" / "station.py"


class StationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.home.mkdir()
        self.env = {**GIT_ENV, "HOME": str(self.home), "USERPROFILE": str(self.home), "TMPDIR": str(base / "t"),
                    "STATION_SCAN_ROOTS": os.pathsep.join([str(self.home), str(base / "t")])}
        (base / "t").mkdir()
        GIT_ENV["HOME"] = str(self.home)
        wiki = base / "wiki"
        self.assertEqual(run(wiki, "init", "--lang", "zh")[0], 0)
        (wiki / "SCHEMA.md").write_text((wiki / "SCHEMA.md").read_text(encoding="utf-8") + SCHEMA_SECTION, encoding="utf-8")
        page(wiki / "concepts" / "case-rules.md", "办案规则",
             "执行案件先查被执行人名下的全部财产线索，再决定申请哪一种强制措施。", "work")
        export = base / "export"
        subprocess.run(["git", "init", "-q", str(export)], env=self.env, check=True)
        rc, out = run(wiki, "export", "work", "--to", str(export))
        self.assertEqual(rc, 0, out)
        self.repo = export
        shutil.rmtree(self.home / ".llm-wiki-ytplus", ignore_errors=True)   # left by init above, not by station
        self.root = (self.home / ".work.noindex").resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def station(self, *a):
        p = subprocess.run([sys.executable, str(STATION), *a], capture_output=True, text=True, env=self.env)
        return p.returncode, p.stdout + p.stderr

    def setup_station(self):
        rc, out = self.station("setup", "--root", str(self.root), "--repo", str(self.repo), "--name", "work")
        self.assertEqual(rc, 0, out)
        return out

    def test_setup_puts_everything_under_root(self):
        out = self.setup_station()
        self.assertTrue((self.root / "wiki" / "concepts" / "case-rules.md").is_file())
        claude = (self.root / "claude" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("station canary stn-", claude)
        self.assertIn(str(self.root / "wiki"), claude)
        self.assertTrue((self.root / "claude" / "skills" / "llm-wiki-ytplus" / "scripts" / "station.py").is_file())
        sj = (self.root / "bin" / "sj").read_text(encoding="utf-8")
        for var in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "HISTFILE", "WIKI_PATH", "ZDOTDIR"):
            self.assertIn(f'export {var}="{self.root}', sj)
        self.assertIn("tmux -L", sj)
        self.assertIn('export GIT_CONFIG_VALUE_0=""', sj)     # the machine's credential helpers are cleared
        self.assertIn('HISTFILE="$ZDOTDIR/.zsh_history"', (self.root / "zsh" / ".zshrc").read_text(encoding="utf-8"))
        self.assertFalse((self.home / ".llm-wiki-ytplus").exists(), "nothing written outside the root")
        self.assertFalse((self.home / ".claude").exists())
        self.assertIn("canary: stn-", out)

    def test_refresh_follows_the_export_and_keeps_local_notes(self):
        self.setup_station()
        claude = self.root / "claude" / "CLAUDE.md"
        token = claude.read_text(encoding="utf-8").split("station canary ", 1)[1].split(":", 1)[0]
        (self.root / "local.md").write_text("## 本机\n\n这台机器只做执行案件。\n", encoding="utf-8")
        rc, out = self.station("refresh", "--root", str(self.root))
        self.assertEqual(rc, 0, out)
        for f in (claude, self.root / "codex" / "AGENTS.md"):
            text = f.read_text(encoding="utf-8")
            self.assertIn(token, text)
            self.assertIn(str(self.root / "wiki"), text)
            self.assertTrue(text.rstrip().endswith("这台机器只做执行案件。"))
        rc, out = self.station("refresh", "--root", str(self.root))
        self.assertIn("up to date", out)
        sj = (self.root / "bin" / "sj").read_text(encoding="utf-8")
        self.assertIn("station.py\" refresh --root", sj)
        self.assertLess(sj.index("git -C"), sj.index("refresh --root"))

    def test_refresh_installs_the_exports_hooks_and_keeps_hand_added_ones(self):
        hooks = Path(self.tmp.name) / "hooks"
        hooks.mkdir()
        (hooks / "hooks.json").write_text('{"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", '
                                          '"command": "python3 $HOOKS/guard.py"}]}]}', encoding="utf-8")
        (hooks / "guard.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
        wiki = Path(self.tmp.name) / "wiki"
        rc, out = run(wiki, "export", "work", "--to", str(self.repo), "--hooks", str(hooks))
        self.assertEqual(rc, 0, out)
        self.setup_station()
        dest = self.root / "claude" / "hooks" / "export"
        sf = self.root / "claude" / "settings.json"
        import json
        cmd = json.loads(sf.read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertEqual(cmd, f"python3 {dest}/guard.py")
        self.assertTrue(os.access(dest / "guard.py", os.X_OK))
        settings = json.loads(sf.read_text(encoding="utf-8"))   # one added by hand on that machine
        settings["hooks"]["Stop"] = [{"hooks": [{"type": "command", "command": "mine.sh"}]}]
        settings["model"] = "x"
        sf.write_text(json.dumps(settings), encoding="utf-8")
        rc, out = self.station("refresh", "--root", str(self.root))
        self.assertIn("up to date", out)
        (self.root / "wiki" / "hooks" / "hooks.json").unlink()   # the export stops carrying hooks
        rc, out = self.station("refresh", "--root", str(self.root))
        self.assertEqual(rc, 0, out)
        settings = json.loads(sf.read_text(encoding="utf-8"))
        self.assertEqual(settings["hooks"], {"Stop": [{"hooks": [{"type": "command", "command": "mine.sh"}]}]})
        self.assertEqual(settings["model"], "x")
        self.assertFalse(dest.exists())

    def test_status_names_the_home_claude_md(self):
        self.setup_station()
        (self.home / ".claude").mkdir(exist_ok=True)
        (self.home / ".claude" / "CLAUDE.md").write_text("old rules\n", encoding="utf-8")
        rc, out = self.station("status", "--root", str(self.root))
        self.assertEqual(rc, 0, out)
        self.assertIn(str(self.home / ".claude" / "CLAUDE.md"), out)

    def test_old_footprint_touches_no_keychain(self):
        self.setup_station()
        import json
        fp = json.loads((self.root / "footprint.json").read_text(encoding="utf-8"))
        self.assertIn("keychain_before", fp)
        fp.pop("keychain_before")
        (self.root / "footprint.json").write_text(json.dumps(fp), encoding="utf-8")
        rc, out = self.station("uninstall", "--root", str(self.root), "--yes")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("removed keychain item", out)

    def test_uninstall_clean(self):
        self.setup_station()
        rc, out = self.station("uninstall", "--root", str(self.root), "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("clean", out)
        self.assertFalse(self.root.exists())

    def test_uninstall_finds_a_copy_left_outside(self):
        self.setup_station()
        token = (self.root / "claude" / "CLAUDE.md").read_text(encoding="utf-8").split()[3]
        (self.home / "notes.txt").write_text("copied: " + token, encoding="utf-8")
        (self.home / "Documents").mkdir()
        (self.home / "Documents" / "draft.md").write_text(
            "执行案件先查被执行人名下的全部财产线索，再决定申请哪一种强制措施。\n", encoding="utf-8")
        rc, out = self.station("uninstall", "--root", str(self.root), "--yes")
        self.assertEqual(rc, 1, out)
        self.assertIn("notes.txt: holds the canary", out)
        self.assertIn("draft.md: holds a line of the export", out)
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
