"""Regression checks for summaries, fingerprints, historical import and portable exports."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "research_tree.py"


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.project = self.work / "my project"
        self.project.mkdir()

    def run_cli(self, *args, status=0):
        p = subprocess.run([sys.executable, "-B", str(CLI), "--repo", str(self.project), *args],
                           capture_output=True, text=True, timeout=20)
        self.assertEqual(p.returncode, status, (p.stdout, p.stderr))
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout

    def inspect(self, *args):
        return json.loads(self.run_cli("inspect", "--json", *args))

    def checkpoint(self, *args):
        snapshot = self.run_cli(*args, "start").split("snapshot ")[-1].splitlines()[0]
        self.run_cli(*args, "ack", snapshot)
        return snapshot

    def changes(self, *args):
        return json.loads(self.run_cli(*args, "changes", "--json"))

    def record(self, key, **meta):
        path = self.project / ".research-tree/nodes" / (key + ".md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("```research-node\n" + json.dumps(dict(id=key, title=key, **meta)) + "\n```\n")
        return path

    def test_changes_are_read_only_and_distinguish_first_visit(self):
        self.assertFalse(self.changes()["has_checkpoint"])
        self.assertFalse((self.project / ".research-tree").exists())
        self.record("one", status="blocked")
        self.assertEqual(self.changes()["added"], [])
        self.checkpoint()
        self.record("one", status="completed", outcome="negative")
        file = self.project / ".research-tree/local/zh.json"
        before = file.read_bytes()
        changes = self.changes()
        self.assertEqual(changes["details"]["one"]["status"], ["blocked", "completed"])
        self.assertEqual(changes["details"]["one"]["outcome"], ["unassessed", "negative"])
        self.assertIn("受阻 → 已完成", self.run_cli("inspect"))
        self.assertIn("未评估 → 负结果", self.run_cli("changes"))
        self.assertEqual(self.inspect()["handoff"]["details"], changes["details"])
        self.assertEqual(before, file.read_bytes())
        self.run_cli("ack", changes["receipt"])
        self.assertEqual(self.changes()["changed"], [])

    def test_live_change_preserves_editorial_version_but_rejects_old_receipt(self):
        live = self.project / "live.json"
        live.write_text('{"n": 5}')
        self.run_cli("add", "--id", "m", "--title", "Measure", "--status", "running", "--metric", "n=live.json#/n",
                     "--progress-glob", "runs/*.ok", "--expected", "4")
        receipt = self.checkpoint()
        version = self.inspect()["model"]["nodes"][0]["work_version"]
        live.write_text('{"n": 8}')
        self.run_cli("ack", receipt, status=1)
        (self.project / "runs").mkdir()
        (self.project / "runs/1.ok").touch()
        changes = self.changes()
        self.assertEqual(changes["pending"], [])
        self.assertEqual(changes["changed"], ["m"])
        self.assertEqual(changes["details"]["m"]["count"], [0, 1])
        self.assertEqual(changes["details"]["m"]["measurements"],
                         [{"name": "n", "unit": "", "before": 5, "after": 8}])
        self.assertEqual(self.inspect()["model"]["nodes"][0]["work_version"], version)
        self.run_cli("sync")
        self.assertEqual(self.changes()["details"], changes["details"])
        live.write_text('{"n":')
        broken = self.changes()
        self.assertTrue(broken["warnings"])
        self.assertEqual(broken["details"]["m"]["measurements"], [])

    def test_merge_deduplication_and_guide_order(self):
        for name, parents in (("root", []), ("a", ["root"]), ("b", ["root"]), ("join", ["a", "b"]), ("tip", ["join"])):
            self.record(name, parents=[{"id": p, "kind": "merges" if name == "join" else "branches"} for p in parents])
        self.checkpoint()
        self.record("root", status="running")
        self.record("b", parents=[{"id": "root", "kind": "revises"}], outcome="negative")
        self.record("extra", parents=[{"id": "tip", "kind": "follows"}])
        diff = self.changes()
        self.assertEqual(diff["added"], ["extra"])
        self.assertEqual(diff["via"], {"a": "root", "join": "b", "tip": "join"})
        stops = self.inspect()["overview"]["guide"]
        self.assertEqual([s["id"] for s in stops], ["root", "b", "join"])
        self.assertEqual(stops[1]["reasons"], ["negative", "revisions"])
        self.assertNotIn("tip", diff["changed"])

    def test_protocol_duplicates_and_unavailable_values_are_not_paired(self):
        m = dict(name="a", protocol="p1", value=10)
        self.record("n", metrics=[m])
        self.checkpoint()
        for update in ([dict(m, protocol="p2", value=15)], [dict(m, value="secret")],
                       [dict(m, value=15), m], [dict(m, value=True)], [dict(m, value=3, unit="ms")]):
            self.record("n", metrics=update)
            self.assertEqual(self.changes()["details"]["n"]["measurements"], [])

    def test_checkpoint_keeps_old_text_and_removed_paths_out_of_export(self):
        evidence = self.project / "now.csv"
        evidence.write_text("v1")
        old = self.record("old", sources=["private.txt"])
        self.run_cli("add", "--id", "other", "--title", "gone-secret", "--observation", "old-private",
                     "--source", "hidden.txt", "--source", "now.csv")
        self.checkpoint()
        base = self.project / ".research-tree"
        old.rename(self.work / "moved.md")
        self.record("other", sources=["now.csv"])
        evidence.write_text("v2")
        self.run_cli("sync")
        diff = self.changes()
        self.assertEqual(diff["removed"], ["old"])
        self.assertEqual(diff["details"]["other"]["files"], ["now.csv"])
        self.assertEqual(diff["details"]["other"]["removed_files"], 1)
        for path in (base / "local/zh.json", base / "index.html"):
            for secret in ("hidden.txt", "private.txt", "old-private", "gone-secret"):
                self.assertNotIn(secret, path.read_text())

    def test_old_checkpoint_and_external_ledger_are_isolated(self):
        args = ("--briefs", str(self.work / "editor"), "--lang", "en")
        self.record("a", status="planned")
        self.checkpoint(*args)
        file = self.work / "editor/local/en.json"
        state = json.loads(file.read_text())
        del state["checkpoint_fields"], state["checkpoint_project"]
        file.write_text(json.dumps(state))
        self.assertEqual(self.changes(*args)["changed"], [])
        self.record("a", status="running")
        self.assertTrue(self.changes(*args)["details"]["a"]["legacy"])
        self.assertIn("Earlier values unavailable", self.run_cli(*args, "changes"))
        self.assertFalse(self.changes("--lang", "en")["has_checkpoint"])
        file.write_text("{")
        self.run_cli(*args, "changes", status=1)

    def test_snapshot_change_without_ack(self):
        out = self.work / "readonly.html"
        self.record("a", status="planned")
        self.run_cli("sync", "--out", str(out))
        self.record("a", status="running")
        self.run_cli("sync", "--out", str(out))
        payload = json.loads(out.read_text().split('id="research-data" type="application/json">')[1].split("</script>")[0])
        self.assertEqual(payload["delta"]["changed"][0]["status"], ["planned", "running"])
        self.assertIsNone(payload["handoff"])
        self.assertFalse((self.project / ".research-tree/local").exists())

    def test_review_demo_isolated_repeat_protected(self):
        self.project = self.work / "review"
        cmd = [sys.executable, "-B", str(ROOT / "examples/review.py"), str(self.project)]
        subprocess.run(cmd, check=True, capture_output=True, timeout=20)
        diff = self.changes()
        self.assertEqual(diff["records"]["07-start"]["outcome"], "negative")
        self.assertEqual(diff["via"], {"08-memory": "06-merge"})
        self.assertEqual(diff["details"]["07-start"]["measurements"][0]["before"], 910)
        before = (self.project / "review.html").read_bytes()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True, timeout=20).returncode, 0)
        self.assertEqual(before, (self.project / "review.html").read_bytes())

    def test_case_insensitive_discovery_and_no_writes(self):
        d = self.project / "experiments" / "sft"
        d.mkdir(parents=True)
        (d / "report.md").write_text("# SFT\n\n## Decision\n\nReview truncation.")
        (d / "metrics.json").write_text("{}")
        self.assertIn("Review truncation", self.run_cli("inspect"))
        result = self.inspect()
        self.assertEqual(len(result["model"]["nodes"]), 1)
        self.assertEqual(result["overview"]["completed"], 0)
        self.assertEqual(result["overview"]["evidence"], 1)
        self.assertIsNone(result["handoff"])
        self.run_cli("sync", "--out", str(self.work / "outside.html"))
        self.assertFalse((self.project / ".research-tree").exists())

    def test_dag_not_filename_order(self):
        for name, parents in (("root", []), ("z1", ["root"]), ("z2", ["root"]), ("a", ["z1", "z2"])):
            args = [opt for p in parents for opt in ("--link", ("branches:" if p=="root" else "merges:") + p)]
            self.run_cli("add", "--id", name, "--title", name, *args)
        info = self.inspect()["overview"]
        self.assertEqual(info["forks"], ["root"])
        self.assertEqual(info["joins"], ["a"])
        self.assertEqual(info["tips"], ["a"])
        self.assertEqual(info["order"], ["root", "z1", "z2", "a"])
        self.assertEqual(info["completed"], 0)

    def test_pinned_pdf_detects_same_size_same_time_change(self):
        path = self.project / "figure.pdf"
        path.write_bytes(b"x" * (2**21+1))
        self.run_cli("add", "--id", "n", "--title", "Report", "--pin", "--source", path.name)
        self.run_cli("check", "--strict")
        before = self.inspect()
        original = path.stat()
        path.write_bytes(b"y" * original.st_size)
        os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns))
        self.assertIn("figure.pdf", self.run_cli("check", "--strict", status=2))
        after = self.inspect()
        self.assertNotEqual(before["model"]["nodes"][0]["work_version"], after["model"]["nodes"][0]["work_version"])
        self.assertEqual(len(after["model"]["warnings"]), 1)

    def test_missing_and_remote_evidence_are_not_verified(self):
        self.run_cli("add", "--id", "n", "--title", "Record", "--source", "missing.log", "--source", "https://example.org")
        self.assertIn("missing.log", self.run_cli("check"))
        strict = self.run_cli("check", "--strict", status=2)
        self.assertIn("example.org", strict)
        self.run_cli("add", "--id", "x", "--title", "Can't pin", "--source", "missing", "--pin", status=1)

    def test_stale_receipt_cannot_ack_new_summary(self):
        started = self.run_cli("start", "--title", "demo")
        receipt = started.split("snapshot ")[1].splitlines()[0]
        self.run_cli("ack", receipt)
        meta = self.project / ".research-tree/project.json"
        meta.write_text(json.dumps(dict(json.loads(meta.read_text()), summary="Different plan")))
        self.run_cli("ack", receipt, status=1)
        self.assertTrue(self.inspect()["handoff"]["project_changed"])
        self.assertIn("Different plan", self.run_cli("inspect"))

    def test_reference_outside_project_rejected(self):
        (self.work / "other.md").write_text("outside")
        self.run_cli("add", "--id", "a", "--title", "test", "--pin", "--source", "../other.md", status=1)
        self.assertFalse((self.project / ".research-tree").exists())

    def test_unknown_focus_preserves_snapshot(self):
        self.run_cli("start")
        folder = self.project / ".research-tree"
        original = (folder / "index.html").read_bytes()
        (folder / "project.json").write_text('{"focus":"not-found"}')
        self.run_cli("sync", status=1)
        self.assertEqual(original, (folder / "index.html").read_bytes())

    def test_example_smoke_and_payload_size(self):
        self.project = ROOT / "examples/search"
        result = self.inspect()
        self.assertEqual(result["overview"]["completed"], 6)
        self.assertEqual(result["overview"]["negative"], ["03-cache"])
        self.assertEqual(result["overview"]["revisions"], ["05-tokens"])
        self.assertEqual(result["overview"]["focus"], "06-merge")
        self.run_cli("check", "--strict")
        path = self.work / "offline.html"
        self.run_cli("sync", "--out", str(path))
        self.assertLess(path.stat().st_size, 100 * 1024)
        self.assertNotIn("<script src=", path.read_text())

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_git_real_fork_join_and_truncation(self):
        def git(*args):
            return subprocess.run(["git", "-C", str(self.project), "-c", "user.name=Fixture",
                                   "-c", "user.email=test@example.invalid", *args],
                                  capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q")
        git("commit", "--allow-empty", "-m", "Root")
        base = git("branch", "--show-current")
        git("checkout", "-b", "side")
        git("commit", "--allow-empty", "-m", "Right")
        git("checkout", base)
        git("commit", "--allow-empty", "-m", "Left")
        git("merge", "--no-ff", "side", "-m", "Merged")
        info = self.inspect("--git", "4")["overview"]
        self.assertEqual(len(info["forks"]), 1)
        self.assertEqual(info["joins"], ["git-" + git("rev-parse", "HEAD")])
        self.assertEqual(info["completed"], 0)
        self.assertEqual(self.inspect("--git", "1")["overview"]["boundary"], 1)
        self.run_cli("inspect", "--git", "0", status=1)
        self.assertFalse((self.project / ".research-tree").exists())


if __name__ == "__main__":
    unittest.main()

