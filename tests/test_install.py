"""Tests for install.py: core-only install, optional module, rename, update that keeps the user's
edits and additions, uninstall. `python3 -m unittest discover -s tests`."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "install.py"


def run(*args, env=None):
    p = subprocess.run([sys.executable, str(INSTALL), *args], capture_output=True, text=True,
                       env={**os.environ, **(env or {})})
    return p.returncode, p.stdout + p.stderr


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.skills = Path(self.tmp.name) / "skills"
        self.dest = self.skills / "llm-wiki-ytplus"
        self.backups = Path(self.tmp.name) / "backups"
        os.environ["LLM_WIKI_YTPLUS_BACKUPS"] = str(self.backups)

    def tearDown(self):
        self.tmp.cleanup()

    def test_core_only_by_default(self):
        rc, out = run("--target", str(self.skills))
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.dest / "SKILL.md").exists())
        self.assertTrue((self.dest / "scripts" / "wiki-tool.py").exists())
        self.assertTrue((self.dest / "references" / "operations.md").exists())
        self.assertFalse((self.dest / "examples").exists())
        self.assertFalse((self.dest / "tests").exists())
        self.assertFalse((self.dest / "docs").exists())
        m = json.loads((self.dest / ".install.json").read_text())
        self.assertIn("SKILL.md", m["files"])

    def test_module_and_rename_and_description(self):
        rc, out = run("--target", str(self.skills), "--with", "personal-it", "--name", "llm-wiki",
                      "--description", "my wiki at ~/wiki")
        self.assertEqual(rc, 0, out)
        d = self.skills / "llm-wiki"
        self.assertTrue((d / "examples" / "personal-it" / "scripts" / "it-tool.py").exists())
        skill = (d / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("\nname: llm-wiki\n", skill)
        self.assertIn('description: "my wiki at ~/wiki"', skill)
        # the extension still finds the core inside the installed copy
        p = subprocess.run([sys.executable, str(d / "examples" / "personal-it" / "scripts" / "it-tool.py"),
                            "--wiki", str(d / "examples" / "personal-it" / "wiki"), "inventory"],
                           capture_output=True, text=True)
        self.assertIn("hk01", p.stdout, p.stderr)

    def test_update_keeps_user_edits_and_additions(self):
        run("--target", str(self.skills))
        (self.dest / "SKILL.md").write_text((self.dest / "SKILL.md").read_text() + "\n# my local note\n")
        (self.dest / "references" / "my-notes.md").write_text("mine\n")
        rc, out = run("--target", str(self.skills))
        self.assertEqual(rc, 0, out)
        self.assertIn("you edited 1 file(s): SKILL.md", out)
        self.assertEqual([p.name for p in self.skills.iterdir()], ["llm-wiki-ytplus"])  # nothing else in skills/
        backups = list(self.backups.iterdir())
        self.assertEqual(len(backups), 1)
        self.assertIn("# my local note", (backups[0] / "SKILL.md").read_text())
        self.assertNotIn("# my local note", (self.dest / "SKILL.md").read_text())   # replaced by the new version
        self.assertEqual((self.dest / "references" / "my-notes.md").read_text(), "mine\n")  # untouched

    def test_two_targets_same_name_back_up_separately(self):
        other = Path(self.tmp.name) / "skills2"
        for root in (self.skills, other):
            (root / "llm-wiki").mkdir(parents=True)
            (root / "llm-wiki" / "SKILL.md").write_text("hand-made copy\n")
        rc, out = run("--target", str(self.skills), "--target", str(other), "--name", "llm-wiki")
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(list(self.backups.iterdir())), 2)

    def test_clean_update_makes_no_backup(self):
        run("--target", str(self.skills))
        rc, out = run("--target", str(self.skills))
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.backups.exists())

    def test_dry_run_writes_nothing(self):
        rc, out = run("--target", str(self.skills), "--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.dest.exists())

    def test_uninstall(self):
        run("--target", str(self.skills))
        rc, out = run("--target", str(self.skills), "--uninstall")
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.dest.exists())
        run("--target", str(self.skills))
        (self.dest / "references" / "my-notes.md").write_text("mine\n")
        rc, out = run("--target", str(self.skills), "--uninstall")
        self.assertIn("moving it aside", out)
        self.assertFalse(self.dest.exists())
        self.assertTrue([p for p in self.backups.iterdir() if "-removed-" in p.name])

    def test_default_targets_from_tool_homes(self):
        home = Path(self.tmp.name) / "home"
        (home / ".claude").mkdir(parents=True)
        (home / ".codex").mkdir()
        rc, out = run(env={"HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                           "CODEX_HOME": str(home / ".codex"), "HERMES_HOME": str(home / ".hermes")})
        self.assertEqual(rc, 0, out)
        self.assertTrue((home / ".claude" / "skills" / "llm-wiki-ytplus" / "SKILL.md").exists())
        self.assertTrue((home / ".codex" / "skills" / "llm-wiki-ytplus" / "SKILL.md").exists())
        self.assertFalse((home / ".hermes").exists())


    def test_recommended_skill_already_installed_is_linked_not_downloaded(self):
        home = Path(self.tmp.name) / "home"
        skill = home / ".agents" / "skills" / "douyin-open-cli"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: douyin-open-cli\n---\n", encoding="utf-8")
        binary = home / ".local" / "bin" / "douyin-open-cli"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\n", encoding="utf-8")
        env = {"HOME": str(home), "CODEX_HOME": str(home / ".codex")}
        rc, out = run("--target", str(self.skills), "--with", "douyin-open-cli", "--dry-run", env=env)
        self.assertEqual(rc, 0, out)
        self.assertIn("already installed", out)
        self.assertIn("would link", out)
        self.assertFalse((self.skills / "douyin-open-cli").exists())
        rc, out = run("--target", str(self.skills), "--with", "douyin-open-cli", env=env)
        self.assertEqual(rc, 0, out)
        link = self.skills / "douyin-open-cli"
        self.assertTrue(link.is_symlink(), out)
        self.assertEqual(link.resolve(), skill.resolve())
        m = json.loads((self.dest / ".install.json").read_text())
        self.assertEqual(m["modules"], [])    # a recommended skill is not part of this skill's files


if __name__ == "__main__":
    unittest.main()
