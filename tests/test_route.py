"""The one-file reader must be usable without setting up any client integrations."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from route import render


class RouteTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name).resolve() / "研究 项目"
        self.repo.mkdir()
        self.out = self.repo.parent / "tree.html"

    def test_demo(self):
        data = render(ROOT / "examples/search", self.out)
        self.assertEqual(len(data["nodes"]), 8)
        nodes = {n["id"]: n for n in data["nodes"]}
        self.assertEqual(len(nodes["06-merge"]["parents"]), 2)
        self.assertEqual(nodes["03-cache"]["outcome"], "negative")
        self.assertTrue(nodes["03-cache"]["reason"])
        self.assertEqual(data["warnings"], [])

    def test_offline_and_safe_output(self):
        folder = self.repo / ".research-tree"
        folder.mkdir()
        name = "</script><script>alert(1)</script>"
        (folder / "project.json").write_text(json.dumps(dict(title=name, version=1)), encoding="utf8")
        before = set(self.repo.rglob("*"))
        data = render(self.repo, self.out)
        page = self.out.read_text(encoding="utf8")
        self.assertEqual(data["title"], name)
        self.assertNotIn(name, page)
        self.assertNotIn("<script src=", page)
        self.assertNotIn("setInterval(", page)
        self.assertEqual(set(self.repo.rglob("*")), before)
        self.out.write_text("unrelated", encoding="utf8")
        with self.assertRaises(ValueError):
            render(self.repo, self.out)
        self.assertEqual(self.out.read_text(encoding="utf8"), "unrelated")

    @unittest.skipUnless(shutil.which("git"), "needs Git")
    def test_refresh(self):
        def git(*args):
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                            "-c", "commit.gpgSign=false", *args], cwd=self.repo, capture_output=True, check=True)
        git("init")
        first = self.repo / "a b.md"
        first.write_text("one")
        git("add", ".")
        git("commit", "-m", "first")
        first.write_text("two")
        git("add", ".")
        first.write_text("three")
        (self.repo / "新文件.txt").write_text("four")
        data = render(self.repo, self.out)["git"]
        self.assertEqual({f["path"]: f["xy"] for f in data["changes"]}, {"a b.md": "MM", "新文件.txt": "??"})
        git("add", ".")
        git("commit", "-m", "next")
        git("mv", "a b.md", "b.md")
        data = render(self.repo, self.out)["git"]
        self.assertEqual(data["changes"], [{"xy": "R.", "old": "a b.md", "path": "b.md"}])
        self.assertEqual(data["commits"][1]["parents"][0]["id"], data["commits"][0]["id"])
        self.assertNotIn("新文件.txt", self.out.read_text(encoding="utf8"))
