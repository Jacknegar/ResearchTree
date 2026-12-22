"""Isolated file, command, and packaging checks. Never start an assistant or make API calls."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import clients


class ClientSetup(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.repo = self.base / "新项目 two"
        self.repo.mkdir()
        self.shared = self.repo / clients.SHARED
        self.claude = self.repo / clients.CLAUDE

    def cli(self, *flags, success=True):
        r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "launch.py"), str(self.repo),
                            *flags, "--json"], capture_output=True, timeout=12)
        self.assertEqual(r.returncode == 0, success, r.stderr)
        return json.loads(r.stdout)

    def test_check_never_writes(self):
        self.assertFalse(self.cli("--check", "all", success=False)["ok"])
        self.assertEqual([], list(self.repo.iterdir()))

    def test_source_skill_package_keeps_client_support(self):
        bundle = self.base / "skill.zip"
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/install.py"), "--package", str(bundle)],
                       capture_output=True, check=True, timeout=20)
        with ZipFile(bundle) as archive:
            self.assertEqual(archive.read("yanji/scripts/clients.py"), (ROOT / "scripts/clients.py").read_bytes())
            archive.extractall(self.base)
        result = subprocess.run([sys.executable, "-B", str(self.base / "yanji/scripts/launch.py"),
                                 str(self.repo), "--setup", "all", "--json"], capture_output=True,
                                check=True, timeout=20)
        self.assertTrue(json.loads(result.stdout)["ok"])

    def test_minimal_setup_and_check(self):
        first = self.cli("--setup", "all")
        self.assertEqual(set(first["clients"]), {"codex", "claude", "antigravity", "agy", "dsh"})
        self.assertEqual(set(first["files"]), {clients.SHARED, clients.CLAUDE})
        self.assertEqual({self.claude, self.shared}, {f for f in self.repo.rglob("*") if f.is_file()})
        for path in (self.claude, self.shared):
            body = path.read_text(encoding="utf8")
            self.assertIn("name: yanji\n", body)
            self.assertIn("yanji . --json", body)
            self.assertNotIn(str(self.repo), body)
            self.assertNotIn("http", body)
            self.assertNotIn("--setup", body)
        self.assertIn("disable-model-invocation: true", self.claude.read_text(encoding="utf8"))
        self.assertEqual(set(self.cli("--check", "all")["files"].values()), {"ready"})

    def test_deduplication_and_repeat(self):
        self.cli("--setup", "agy,angravity,antigravity-cli,dsh,codex")
        self.assertFalse(self.claude.exists())
        before = self.shared.stat().st_mtime_ns
        self.assertEqual(self.cli("--setup", "codex")["files"][clients.SHARED], "ready")
        self.assertEqual(self.shared.stat().st_mtime_ns, before)

    def test_claude_only(self):
        self.assertEqual(list(self.cli("--setup", "claude-code")["files"]), [clients.CLAUDE])
        self.assertFalse(self.shared.exists())

    def test_unknown_target(self):
        with self.assertRaises(ValueError):
            clients.configure(self.repo, "agy,not-a-client", True)
        self.assertFalse(self.shared.exists())

    def test_conflict_prevents_partial_install(self):
        self.claude.parent.mkdir(parents=True)
        self.claude.write_bytes(b"local edit")
        self.assertIn(clients.CLAUDE, self.cli("--setup", "all", success=False)["conflicts"])
        self.assertFalse(self.shared.exists())
        self.assertEqual(self.claude.read_bytes(), b"local edit")

    def test_dsh_override_conflict(self):
        other = self.repo / ".dsh/skills/yanji.md"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"override")
        self.assertFalse(self.cli("--setup", "dsh", success=False)["ok"])
        self.assertFalse(self.shared.exists())

    def test_existing_record_and_unrelated_skill_unchanged(self):
        paths = [self.repo / p for p in (".research-tree/nodes/a.md", ".research-tree/local/activity.json",
                                        ".agents/skills/other/SKILL.md", ".claude/settings.json")]
        for p in paths:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"exists")
        self.cli("--setup", "all")
        self.assertTrue(all(p.read_bytes() == b"exists" for p in paths))

    def test_not_a_directory(self):
        (self.repo / ".agents").write_bytes(b"unrelated")
        self.assertEqual(self.cli("--setup", "all", success=False)["files"][clients.SHARED], "blocked")
        self.assertFalse(self.claude.exists())

    def test_symlink_outside_project(self):
        other = self.base / "another"
        other.mkdir()
        try:
            (self.repo / ".agents").symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(self.cli("--setup", "all", success=False)["files"][clients.SHARED], "blocked")
        self.assertEqual([], list(other.iterdir()))

    def test_rollback_on_fault(self):
        saved = clients.write_file
        def write(path, *args, **kwargs):
            if path == self.claude:
                raise OSError("no space")
            return saved(path, *args, **kwargs)
        with patch.object(clients, "write_file", write), self.assertRaises(OSError):
            clients.configure(self.repo, "all", True)
        self.assertFalse(self.shared.exists())

    def test_portable_path_with_spaces_and_apostrophe(self):
        with patch.object(clients, "portable_root", return_value=self.base / "O'Brien Lab"):
            self.assertTrue(clients.configure(self.repo, "all", True)["ok"])
            self.assertTrue(clients.configure(self.repo, "all")["ok"])
        for skill in (self.shared, self.claude):
            self.assertIn("O''Brien Lab", skill.read_text(encoding="utf8"))
            self.assertEqual(skill.with_name(".gitignore").read_text(encoding="utf8"), "/SKILL.md\n")

    def test_portable_guard_conflict(self):
        self.shared.parent.mkdir(parents=True)
        guard = self.shared.with_name(".gitignore")
        guard.write_bytes(b"user rules")
        with patch.object(clients, "portable_root", return_value=self.base):
            self.assertFalse(clients.configure(self.repo, "all", True)["ok"])
        self.assertEqual(guard.read_bytes(), b"user rules")
        self.assertFalse(self.shared.exists())
