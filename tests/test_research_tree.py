"""Behavioral checks using isolated projects. Run with python3 -B -m unittest discover -s tests."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
CLI = SKILL / "scripts/research_tree.py"
OPEN = '<script id="research-data" type="application/json">'


class ResearchTreeTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name) / "project with space"
        self.root.mkdir()
        self.out = self.root / ".research-tree/index.html"

    def call(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", str(CLI), "--repo", str(self.root), *args],
                                capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def data(self):
        return json.loads(self.out.read_text().split(OPEN, 1)[1].split("</script>", 1)[0])

    def node(self, name):
        return next(n for n in self.data()["model"]["nodes"] if n["id"] == name)

    def test_empty_start_and_reopen(self):
        self.call("start", "--title", "New project", "--question", "What changes?")
        previous = self.out.read_bytes()
        self.call("start", "--title", "Different title")
        self.assertEqual(previous, self.out.read_bytes())
        self.assertEqual(self.data()["model"]["nodes"], [])
        self.assertEqual(self.data()["model"]["title"], "New project")

    def test_evidence_revision_and_stable_refresh(self):
        self.call("add", "--id", "first", "--title", "Pilot", "--status", "completed", "--outcome", "negative",
                  "--observation", "Missed threshold", "--reason", "Unknown", "--lesson", "Pair seeds",
                  "--progress-glob", "runs/seed*.json", "--expected", "2",
                  "--metric", "heldout=runs/stats.json#/a~1b/0")
        self.call("sync")
        self.assertEqual(self.node("first")["outcome"], "negative")
        self.assertEqual(self.node("first")["progress"]["count"], 0)
        self.assertTrue(self.data()["model"]["warnings"])
        runs = self.root / "runs"
        runs.mkdir()
        (runs / "seed1.json").write_text("{}")
        (runs / "stats.json").write_text('{"a/b":[0.75]}')
        self.call("add", "--id", "audit", "--title", "Corrected explanation", "--link", "revises:first",
                  "--status", "completed", "--issue", "Needs another task family")
        self.call("sync")
        self.assertEqual(self.node("first")["metrics"][0]["value"], .75)
        self.assertEqual(self.node("first")["progress"]["count"], 1)
        self.assertEqual(self.node("audit")["parents"], [{"id": "first", "kind": "revises"}])
        self.assertEqual(self.node("first")["lesson"], "Pair seeds")
        self.assertIn("first", [n["id"] for n in self.data()["delta"]["changed"]])
        self.assertEqual(self.data()["delta"]["added"][0]["id"], "audit")
        snapshot = self.out.read_bytes()
        self.call("sync")
        self.assertEqual(self.out.read_bytes(), snapshot)
        (runs / "stats.json").write_text("{")
        self.call("sync")
        self.assertTrue(self.data()["model"]["warnings"])
        self.assertEqual(self.node("first")["metrics"][0]["value"], "暂无可读取数值")

    def test_invalid_graph_keeps_previous_output(self):
        self.call("add", "--id", "a", "--title", "A")
        self.call("add", "--id", "b", "--title", "B", "--link", "follows:a")
        self.call("sync")
        previous = self.out.read_bytes()
        path = self.root / ".research-tree/nodes/a.md"
        path.write_text(path.read_text().replace('"parents": []', '"parents": [{"kind":"follows","id":"b"}]'))
        self.assertIn("cycle", self.call("sync", ok=False).stderr)
        self.assertEqual(self.out.read_bytes(), previous)

    def test_input_safety_and_nonowned_output(self):
        self.call("add", "--id", "safe", "--title", "</script><script>throw 42</script>")
        self.call("add", "--id", "bad", "--title", "Bad", "--source", "../outside", ok=False)
        self.call("add", "--id", "bad", "--title", "Bad", "--source", "javascript:alert(1)", ok=False)
        self.call("add", "--id", "bad", "--title", "Bad", "--link", "revises:missing", ok=False)
        self.call("sync")
        self.assertNotIn("<script>throw 42", self.out.read_text())
        self.assertIn("<script>throw 42", self.node("safe")["title"])
        existing = self.root / "other.html"
        existing.write_text("independent page")
        self.call("sync", "--out", str(existing), ok=False)
        self.assertEqual(existing.read_text(), "independent page")

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_existing_project_and_history(self):
        def git(*args):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        git("init", "-q")
        report = self.root / "reports/pilot.md"
        report.parent.mkdir()
        report.write_text("# Baseline experiment\n\n## Open questions\n\nWhy this gap?")
        git("add", "reports/pilot.md")
        git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "Archive pilot")
        git("tag", "node/v1")
        self.call("start")
        nodes = self.data()["model"]["nodes"]
        self.assertEqual({n["origin"] for n in nodes}, {"git", "discovered"})
        self.assertTrue(all(n["outcome"] == "unassessed" for n in nodes))
        self.assertIn("Archive pilot", self.call("history", "--limit", "0").stdout)
        discovered = next(n for n in nodes if n["origin"] == "discovered")
        self.assertEqual(discovered["issue"], "Why this gap?")
        self.call("add", "--id", discovered["id"], "--title", "Reviewed pilot", "--report", "reports/pilot.md")
        self.call("sync")
        self.assertEqual(self.node(discovered["id"])["origin"], "record")
        self.assertEqual(len(self.data()["model"]["nodes"]), 2)

    def test_portable_project_install(self):
        command = [sys.executable, "-B", str(SKILL / "scripts/install.py"), "--project", str(self.root)]
        subprocess.run(command, check=True, capture_output=True)
        subprocess.run(command, check=True, capture_output=True)
        shared = self.root / ".agents/skills/yanji"
        alias = self.root / ".claude/skills/yanji"
        self.assertEqual((alias / "SKILL.md").read_bytes(), (shared / "SKILL.md").read_bytes())
        if alias.is_symlink():
            self.assertFalse(Path(os.readlink(alias)).is_absolute())
        (shared / "SKILL.md").write_text("maintainer edit")
        result = subprocess.run(command, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((shared / "SKILL.md").read_text(), "maintainer edit")

    def test_language_overlay_preserves_and_tracks_source(self):
        notes = self.root / "notes/older-study.md"
        notes.parent.mkdir()
        notes.write_text("# Previous study\n\n- **Node ID**: `previous-study`\n\n## Observation\n\nTwo models tied.")
        self.call("--lang", "en", "start")
        auto = self.data()["model"]["nodes"][0]["id"]
        self.assertEqual(auto, "previous-study")
        self.assertIn('lang="en"', self.out.read_text())
        self.assertIn("Read original report", self.out.read_text())
        external = self.root.parent / "localized.md"
        external.write_text("# 历史实验\n\n## 观察结果\n\n两种模型打平。")
        self.call("--lang", "zh", "brief", "--id", auto, "--from", str(external))
        self.call("--lang", "zh", "sync")
        n = self.node(auto)
        self.assertEqual(n["title"], "历史实验")
        self.assertEqual(n["brief_state"], "current")
        self.assertIn("Two models tied.", n["brief"])
        notes.write_text(notes.read_text() + "\nA third run broke the tie.")
        self.call("--lang", "zh", "sync")
        self.assertEqual(self.node(auto)["brief_state"], "review")
        self.assertTrue(any("待复核" in w for w in self.data()["model"]["warnings"]))
        self.call("sync")
        self.assertEqual(self.data()["model"]["lang"], "en")
        self.assertEqual(self.node(auto)["title"], "Previous study")
        self.assertEqual(self.node(auto)["stage"], "Unreviewed")
        self.call("add", "--id", "replication", "--title", "Repeat the old study", "--link", "replicates:" + auto)
        self.call("sync")
        self.assertEqual(self.node("replication")["parents"][0]["id"], self.node(auto)["id"])

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_code_only_git_anchor_and_nested_scope(self):
        def git(*args):
            return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True)
        git("init", "-q")
        (self.root / "model.py").write_text("seed = 42")
        git("add", "model.py")
        git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "Initial code")
        self.call("--lang", "en", "start")
        anchor = self.data()["model"]["nodes"][0]
        self.assertIn("Archived material", anchor["brief"])
        self.call("add", "--id", "first", "--title", "First experiment", "--link", "follows:" + anchor["id"])
        self.call("sync")
        self.assertEqual(self.node(anchor["id"])["revision"], anchor["revision"])
        git("tag", "node/initial-code")
        self.root = self.root / "unrelated project"
        self.root.mkdir()
        self.out = self.root / ".research-tree/index.html"
        self.call("start")
        self.assertEqual(self.data()["model"]["nodes"], [])

    def test_async_metric_churn_and_one_winner(self):
        self.call("add", "--id", "pilot", "--title", "Pilot", "--status", "running",
                  "--progress-glob", "runs/seed-*.json", "--expected", "5",
                  "--metric", "loss=runs/metric.json#/value")
        runs = self.root / "runs"
        runs.mkdir()
        def queue(*opts):
            return json.loads(self.call(*opts, "queue").stdout)
        def claim(*opts):
            return json.loads(self.call(*opts, "claim").stdout)
        for i in range(1, 6):
            (runs / ("seed-%d.json" % i)).write_text("{}")
            (runs / "metric.json").write_text(json.dumps({"value": 10-i}))
            self.call("sync")
            self.assertEqual(queue()["total"], int(i == 5))
        cmd = [sys.executable, "-B", str(CLI), "--repo", str(self.root), "claim"]
        procs = [subprocess.Popen(cmd, stdout=subprocess.PIPE) for _ in range(4)]
        answers = [json.loads(p.communicate(timeout=10)[0]) for p in procs]
        self.assertEqual(sum(x is not None for x in answers), 1)
        owner = next(x for x in answers if x)
        self.assertIsNotNone(claim("--lang", "en"))
        report = self.root.parent / "note.md"
        report.write_text("# 一轮复测\n\n## 观察结果\n\n五份结果齐备。")
        self.call("brief", "--id", "pilot", "--from", str(report), ok=False)
        args = ("brief", "--id", "pilot", "--claim", owner["claim"], "--from", str(report))
        self.call(*args)
        self.call(*args)
        (runs / "metric.json").write_text('{"value":0.01}')
        self.call("sync")
        self.assertEqual(self.node("pilot")["brief_state"], "current")
        self.assertEqual(queue()["total"], 0)
        self.assertEqual(self.node("pilot")["metrics"][0]["value"], 0.01)

    def test_handoff_checkpoint_evidence_change_and_lease_recovery(self):
        result = self.root / "final.csv"
        result.write_text("result\n2")
        self.call("add", "--id", "final", "--title", "Final", "--source", "final.csv",
                  "--status", "completed", "--observation", "Measured two.", "--reason", "Replicated.")
        first = self.call("start").stdout
        receipt = first.split("snapshot ")[1].splitlines()[0]
        self.assertIn("Measured two.", first)
        self.assertEqual(json.loads(self.call("queue").stdout)["total"], 0)
        self.call("ack", receipt)
        self.assertIn("交接变化 0 项", self.call("start").stdout)
        result.write_text("result\n3")
        self.call("sync")
        self.call("ack", receipt, ok=False)
        old = json.loads(self.call("claim").stdout)
        result.write_text("result\n4")
        brief = self.root.parent / "brief.md"
        brief.write_text("# 更正\n\n## 观察结果\n\n读数为四。")
        self.call("brief", "--id", "final", "--claim", old["claim"], "--from", str(brief), ok=False)
        new = json.loads(self.call("claim").stdout)
        self.assertNotEqual(new["version"], old["version"])
        ledger = self.root / ".research-tree/local/zh.json"
        state = json.loads(ledger.read_text())
        state["nodes"]["final"]["expires"] = 0
        ledger.write_text(json.dumps(state))
        recovered = json.loads(self.call("claim").stdout)
        self.assertNotEqual(new["claim"], recovered["claim"])
        self.call("brief", "--id", "final", "--claim", new["claim"], "--from", str(brief), ok=False)
        self.call("brief", "--id", "final", "--claim", recovered["claim"], "--from", str(brief))
        self.assertIsNone(json.loads(self.call("claim").stdout))

    def test_paging_readonly_and_legacy_upgrade(self):
        self.call("add", "--id", "one", "--title", "One", "--status", "failed")
        self.call("add", "--id", "two", "--title", "Two", "--status", "blocked")
        self.call("sync", "--out", str(self.root.parent / "outside.html"))
        self.assertFalse((self.root / ".research-tree/local").exists())
        self.assertIn("--offset 1", self.call("start", "--limit", "1").stdout)
        self.assertIn("two", self.call("start", "--offset", "1").stdout)
        note = self.root.parent / "note.md"
        note.write_text("# One\n\n## Observation\n\nNo output")
        self.call("brief", "--id", "one", "--from", str(note))
        brief = self.root / ".research-tree/briefs/zh/one.md"
        brief.write_text(brief.read_text().replace("origin-v2:", "origin:"))
        self.call("sync")
        self.assertEqual(self.node("one")["brief_state"], "current")
        self.assertIn("origin-v2:", brief.read_text())

    def test_foreground_watch_observes_disk(self):
        self.call("add", "--id", "test", "--title", "Watch", "--status", "running",
                  "--progress-glob", "run/*.json", "--expected", "1")
        self.call("sync")
        proc = subprocess.Popen([sys.executable, "-B", str(CLI), "--repo", str(self.root),
                                 "watch", "--interval", "1"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            time.sleep(.15)
            (self.root / "run").mkdir()
            (self.root / "run/done.json").write_text("{}")
            for _ in range(60):
                if self.node("test")["progress"]["count"] == 1:
                    break
                time.sleep(.1)
            self.assertEqual(self.node("test")["progress"]["count"], 1)
            self.assertEqual(self.node("test")["status"], "running")
        finally:
            proc.terminate()
            proc.communicate(timeout=5)


if __name__ == "__main__":
    unittest.main()
