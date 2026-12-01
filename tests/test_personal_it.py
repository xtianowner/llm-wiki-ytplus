"""Tests for the personal-it example pack: the sample wiki passes core lint, and it-tool.py
inventory / due / ssh-config behave. `python3 -m unittest discover -s tests`."""

import datetime as dt
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "scripts" / "wiki-tool.py"
IT = ROOT / "examples" / "personal-it" / "scripts" / "it-tool.py"
SAMPLE = ROOT / "examples" / "personal-it" / "wiki"


def run(tool, wiki, *args):
    p = subprocess.run([sys.executable, str(tool), "--wiki", str(wiki), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def set_field(page: Path, key: str, value: str):
    lines = page.read_text(encoding="utf-8").splitlines()
    page.write_text("\n".join(f"{key}: {value}" if l.startswith(f"{key}:") else l for l in lines) + "\n",
                    encoding="utf-8")


class PersonalItTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.wiki = Path(self.tmp.name) / "wiki"
        shutil.copytree(SAMPLE, self.wiki)
        self.vps = self.wiki / "entities" / "vps"

    def tearDown(self):
        self.tmp.cleanup()

    def test_sample_wiki_is_clean(self):
        rc, out = run(CORE, SAMPLE, "check", "--strict")
        self.assertEqual(rc, 0, out)
        self.assertIn("0 error(s), 0 warning(s)", out)

    def test_planted_unmasked_phone_is_caught(self):
        set_field(self.wiki / "entities" / "phone" / "cm-0000.md", "number", "13800000000")
        rc, out = run(CORE, self.wiki, "check", "--leak-only")
        self.assertEqual(rc, 1)
        self.assertIn("`number` should be masked", out)
        self.assertIn("custom pattern", out)     # SCHEMA leak_patterns also catches it

    def test_inventory_flags_and_totals(self):
        today = dt.date.today()
        set_field(self.vps / "hk01.md", "renew_at", (today + dt.timedelta(days=10)).isoformat())
        set_field(self.vps / "jp02.md", "renew_at", (today - dt.timedelta(days=3)).isoformat())
        set_field(self.vps / "jp02.md", "last_verified", (today - dt.timedelta(days=200)).isoformat())
        rc, out = run(IT, self.wiki, "inventory", "--total")
        self.assertEqual(rc, 0, out)
        self.assertIn("!10d", out)
        self.assertIn("expired stale", out)
        self.assertNotIn("us03", out)              # retired hidden by default
        self.assertIn("360.00 CNY, 49.99 USD", out)
        rc, out = run(IT, self.wiki, "inventory", "--all")
        self.assertIn("us03", out)

    def test_due_across_categories_and_notify(self):
        today = dt.date.today()
        set_field(self.vps / "jp02.md", "renew_at", (today + dt.timedelta(days=100)).isoformat())
        rc, out = run(IT, self.wiki, "due", "--days", "30", "--notify")
        self.assertEqual((rc, out), (0, ""))       # silent when nothing is due
        set_field(self.wiki / "entities" / "phone" / "cm-0000.md", "renew_at", (today + dt.timedelta(days=5)).isoformat())
        set_field(self.vps / "hk01.md", "renew_at", (today - dt.timedelta(days=2)).isoformat())
        rc, out = run(IT, self.wiki, "due", "--days", "30", "--notify")
        self.assertIn("cm-0000 (phone)", out)
        self.assertIn("hk01 (vps)", out)
        self.assertIn("overdue 2d", out)
        self.assertLess(out.index("hk01"), out.index("cm-0000"))   # most urgent first

    def test_ssh_config_render_and_write(self):
        rc, out = run(IT, self.wiki, "ssh-config")
        self.assertIn("Host jp02\n    HostName 198.51.100.20\n    Port 2222", out)
        self.assertIn("ProxyJump hk01", out)
        self.assertNotIn("us03", out)
        cfg = Path(self.tmp.name) / "ssh_config"
        cfg.write_text("Host mine\n    HostName 10.0.0.1\n", encoding="utf-8")
        for _ in range(2):                          # idempotent: one managed block, own hosts kept
            rc, out = run(IT, self.wiki, "ssh-config", "--write", "--config", str(cfg))
            self.assertEqual(rc, 0, out)
        text = cfg.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Host mine"))
        self.assertEqual(text.count("# >>> llm-wiki-ytplus ssh-config >>>"), 1)
        self.assertEqual(text.count("Host hk01"), 1)
        self.assertTrue((cfg.parent / "ssh_config.bak").exists())
        self.assertEqual(cfg.stat().st_mode & 0o777, 0o600)

    def test_missing_jump_host_warns(self):
        set_field(self.vps / "hk01.md", "status", "retired")
        rc, out = run(IT, self.wiki, "ssh-config")
        self.assertIn("jump host 'hk01' is not an active record", out)

    def test_annual_cost_parsing(self):
        spec = importlib.util.spec_from_file_location("it_tool", str(IT))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.annual_cost("49.99 USD/年"), (49.99, "USD"))
        self.assertEqual(mod.annual_cost("30 CNY/月"), (360.0, "CNY"))
        self.assertEqual(mod.annual_cost("$5/mo"), (60.0, "USD"))
        self.assertIsNone(mod.annual_cost("100 CNY"))


if __name__ == "__main__":
    unittest.main()
