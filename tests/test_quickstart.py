"""The guided public example and CLI must work independently of the local project."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


def payload(path):
    return json.loads(path.read_text(encoding="utf8").split('id="data" type="application/json">')[1].split("</script>")[0])


class Quickstart(unittest.TestCase):
    def test_demo_links_and_guided_steps(self):
        data = payload(ROOT / "demo/index.html")
        self.assertTrue(data["demo"])
        self.assertEqual(6, len(data["git"]["commits"]))
        self.assertEqual(4, len(data["git"]["changes"]))
        self.assertEqual([], data["warnings"])
        nodes = {n["id"]: n for n in data["nodes"]}
        self.assertEqual([1150, 820, 520], [nodes[key]["metrics"][0]["value"]
                                           for key in ("03-cache", "05-tokens", "06-merge")])
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertIn("https://jacknegar.github.io/ResearchTree/", readme)
        self.assertIn('id="quick-start"', readme)

    def test_json_reports_counts_without_project_contents(self):
        with TemporaryDirectory() as folder:
            report = Path(folder) / "中文 目录" / "result.html"
            raw = subprocess.check_output([
                sys.executable, "-B", str(ROOT / "scripts/launch.py"),
                str(ROOT / "examples/search"), "--out", str(report), "--json"
            ])
            meta = json.loads(raw)
            self.assertEqual(8, meta["nodes"])
            self.assertEqual(0, meta["warnings"])
            self.assertEqual(report.resolve(), Path(meta["path"]))
            data = payload(report)
            self.assertNotIn("demo", data)
            self.assertNotIn(data["nodes"][0]["title"], raw.decode("utf8"))

    def test_version_is_consistent(self):
        version = subprocess.check_output([sys.executable, "-B", str(ROOT / "scripts/launch.py"), "--version"],
                                          text=True).split()[1]
        self.assertIn('version = "' + version + '"', (ROOT / "pyproject.toml").read_text(encoding="utf8"))
        link = "releases/download/v{0}/yanji_tree-{0}-py3-none-any.whl".format(version)
        for name in ["README.md", "skills/yanji/SKILL.md"]:
            self.assertIn(link, (ROOT / name).read_text(encoding="utf8"))
