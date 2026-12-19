"""Iteration 4 schema, read-only queries, safe edits, and portable CLI."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import queries
from tree_data import HEADER, new_node, origin_digest

GATE = dict(id="g", title="Gate", state="passed", criterion="replicated", nodes=["a"])
BRANCH = dict(id="b", title="Background")
PAPER = dict(id="p", title="Paper", branch="b", type="paper", related_nodes=["a"])


class BackendTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.repo = self.work / "repo"
        self.repo.mkdir()
        self.root = self.repo / ".research-tree"
        self.path = self.root / "nodes/a.md"
        self.cli = SCRIPTS / "research_tree.py"

    def call(self, *args, status=0, payload=None):
        result = subprocess.run([sys.executable, "-EB", str(self.cli), "--repo", str(self.repo), "--lang", "en", *args],
                                cwd=self.work, capture_output=True, text=True, timeout=20,
                                input=json.dumps(payload) if payload is not None else None)
        self.assertEqual(result.returncode, status, (result.stderr, result.stdout))
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def data(self, *args, **kwargs):
        return json.loads(self.call(*args, "--json", **kwargs))

    def add(self, key="a", *args):
        return self.data("add", "--id", key, "--title", key.upper(), *args)

    def upsert(self, payload, **kwargs):
        return self.call("landscape", "upsert", "--from", "-", payload=payload, **kwargs)

    def checkpoint(self):
        receipt = self.call("start").split("snapshot ")[-1].splitlines()[0]
        self.call("ack", receipt)
        return receipt

    def test_legacy_digest_checkpoint_and_removal(self):
        node = new_node("x", "X")
        digest = "a0791c63bbae4213e610823486178cc1943e6953fc7fea3ff7edcaec46ab9482"
        self.assertEqual(origin_digest(node), digest)
        node["held"] = [{"text": "claim"}]
        self.assertEqual(origin_digest(node, legacy=True), digest)
        self.assertNotEqual(origin_digest(node), digest)
        self.add()
        receipt = self.checkpoint()
        path = self.root / "local/en.json"
        state = json.loads(path.read_text())
        self.assertNotIn("held", state["checkpoint_fields"]["a"])
        self.assertNotIn("landscape", state["checkpoint_project"])
        del state["checkpoint_project"], state["checkpoint_fields"]
        path.write_text(json.dumps(state))
        self.assertFalse(self.data("changes")["changed"])
        self.call("ack", receipt)
        self.call("update", "a", "--add-held", "ok")
        self.assertIn("held", self.data("changes")["details"]["a"]["fields"])
        self.checkpoint()
        self.call("update", "a", "--patch", "-", payload={"held": []})
        self.assertIn("held", self.data("changes")["details"]["a"]["fields"])

    def test_diamond_and_directions(self):
        self.add()
        self.add("b", "--link", "tests:a")
        self.add("c", "--link", "branches:a")
        self.add("d", "--link", "merges:b", "--link", "merges:c")
        one = self.data("explain", "d", "--depth", "1", "--direction", "upstream")
        self.assertTrue(one["coverage"]["truncated_upstream"])
        self.assertEqual([row["id"] for row in one["upstream"]], ["b", "c"])
        two = queries.explain_node(self.repo, "a", direction="downstream")
        self.assertEqual([(r["id"], r["distance"]) for r in two["downstream"]], [("b", 1), ("c", 1), ("d", 2)])
        self.assertEqual(len(two["downstream"][-1]["relationships"]), 2)
        self.assertFalse(two["coverage"]["truncated_downstream"])
        both = self.data("explain", "b")
        self.assertEqual(both["upstream"][0]["kind"], "tests")
        self.assertEqual(both["downstream"][0]["id"], "d")
        self.assertFalse(queries.explain_node(self.repo, "b", direction="upstream")["downstream"])
        self.assertTrue(queries.explain_node(self.repo, "b", 0)["coverage"]["truncated_upstream"])
        self.call("explain", "b", "--depth", "-1", status=1)

    def test_revise(self):
        self.add("a", "--outcome", "mixed", "--held", "retained")
        self.call("update", "a", "--patch", "-", payload={"acceptance": {"state": "accepted"},
                                                          "metrics": [{"name": "n", "value": 4}]})
        original = self.path.read_bytes()
        self.call("revise", "missing", "--id", "b", "--title", "B", status=1)
        self.call("revise", "a", "--id", "b", "--title", "B", "--retracted", '{"text":"old","target":"a#claim"}')
        self.assertEqual(original, self.path.read_bytes())
        revised = self.data("explain", "b")
        self.assertEqual(revised["revises"], ["a"])
        self.assertEqual(self.data("explain", "a")["revised_by"], ["b"])
        self.assertEqual(revised["record"]["outcome"], "unassessed")
        self.assertFalse(revised["acceptance"] or revised["record"]["metrics"])
        self.assertIn("old", self.call("explain", "b"))

    def test_pins_and_claim_warnings(self):
        evidence = self.repo / "e.csv"
        evidence.write_text("v")
        pin = hashlib.sha256(b"v").hexdigest()
        self.add("a", "--ref", "r2", "--source", "https://example.org", "--held",
                 json.dumps({"text": "ok", "sources": [{"path": "e.csv", "sha256": pin}]}),
                 "--retracted", '{"target":"gone#c","text":"withdrawn"}')
        self.call("update", "a", "--patch", "-", payload={
            "acceptance": {"state": "accepted", "revision": "r1", "sources": ["missing"]}})
        before = self.data("explain", "a")
        self.assertTrue({"verified_pin", "missing", "external"} <= {e["status"] for e in before["evidence"]})
        evidence.write_text("w")
        after = self.data("explain", "a")
        self.assertIn("mismatch", {e["status"] for e in after["evidence"]})
        warnings = self.call("check", "--strict", status=2)
        for term in ("revision", "gone", "SHA-256", "missing"):
            self.assertIn(term, warnings)
        self.call("update", "a", "--add-held", '{"text":"bad","sources":["../bad"]}', status=1)

    def test_guarded_replay_and_preview(self):
        digest = self.add()["digest"]
        args = ("update", "a", "--if-match", digest, "--request-id", "r", "--add-held", "ok")
        original = {p: p.read_bytes() for p in self.repo.rglob("*") if p.is_file()}
        preview = self.data(*args, "--dry-run")
        self.assertIn("ok", preview["diff"])
        self.assertEqual(original, {p: p.read_bytes() for p in self.repo.rglob("*") if p.is_file()})
        result = self.data(*args)
        self.assertEqual(preview["new_digest"], result["digest"])
        self.assertEqual(result, self.data(*args))
        self.assertEqual(len(self.data("explain", "a")["held"]), 1)
        self.call(*args, "--title", "conflict", status=1)
        self.assertTrue(self.data("update", "a", "--if-match", digest, status=3)["conflict"])
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), result["digest"])

    def test_concurrent_writers(self):
        digest = self.add()["digest"]
        command = [sys.executable, "-EB", str(self.cli), "--repo", str(self.repo),
                   "update", "a", "--json", "--if-match", digest, "--title"]
        procs = [subprocess.Popen(command + [title], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for title in ("First", "Second")]
        results = [proc.communicate(timeout=20) for proc in procs]
        self.assertEqual(sorted(proc.returncode for proc in procs), [0, 3], results)
        actual = hashlib.sha256(self.path.read_bytes()).hexdigest()
        for output, _ in results:
            result = json.loads(output)
            self.assertEqual(result.get("digest", result.get("actual")), actual)

    def test_project_and_landscape_guards(self):
        self.add()
        original = self.data("project", "show")["digest"]
        args = ("project", "set", "--governance", "-", "--request-id", "setup", "--if-match", original)
        data = {"gates": [GATE]}
        result = self.data(*args, payload=data)
        self.assertEqual(result, self.data(*args, payload=data))
        self.call(*args, payload={}, status=1)
        self.call("project", "set", "--if-match", original, "--summary", "bad", status=3)
        self.call("project", "set", "--governance", "-", status=1, payload={"scenarios": [
            dict(id="s", title="test", when={"unknown": "pending"}, decision="D", action="A")]})
        plan = self.data("landscape", "upsert", "--from", "-", "--dry-run", payload=BRANCH)
        self.assertFalse((self.root / "landscape.json").exists())
        self.upsert(BRANCH)
        self.assertEqual(plan["digest"], self.data("landscape", "list")["digest"])

    def test_markdown_and_unknown_keys(self):
        self.add()
        extra = "## Notes\r\n````md\r\n## Question\r\n```\r\n````\r\n## Other\r\nX\r\n"
        self.path.write_bytes((self.path.read_text().replace("{", '{"unknown":[1],', 1) + extra).encode())
        self.call("update", "a", "--question", "why")
        self.assertTrue(self.path.read_bytes().endswith(extra.encode()))
        self.assertEqual(json.loads(HEADER.match(self.path.read_text())[1])["unknown"], [1])
        self.path.write_bytes(self.path.read_bytes() + b"## Question\nagain")
        before = self.path.read_bytes()
        self.call("update", "a", "--question", "new", status=1)
        self.assertEqual(before, self.path.read_bytes())

    def test_graph_and_metrics(self):
        self.add()
        self.add("b", "--link", "tests:a")
        before = self.path.read_bytes()
        self.call("update", "a", "--add-link", "branches:b", status=1)
        self.assertEqual(before, self.path.read_bytes())
        (self.repo / "m").write_text('{"v":4}')
        self.call("update", "a", "--pin", "--add-source", "m", "--metric", "live=m#/v",
                  "--patch", "-", payload={"metrics": [{"name": "fixed", "value": 2}]})
        result = self.data("explain", "a")
        self.assertEqual([m["value"] for m in result["record"]["metrics"]], [2, 4])
        self.assertEqual(result["evidence"][0]["status"], "verified_pin")
        self.call("update", "a", "--remove-source", "m")
        self.call("update", "b", "--remove-link", "tests:a")
        self.assertFalse(self.data("explain", "b")["upstream"])

    def test_non_native_and_symlinks(self):
        (self.repo / "note.md").write_text("# Note")
        discovered = self.data("scan")["nodes"][0]["id"]
        for key in (discovered, "git-" + "0" * 40):
            self.call("update", key, "--title", "no", status=1)
        dashboard = self.repo / "dashboard"
        dashboard.mkdir()
        (dashboard / "research_tree.json").write_text('{"nodes":[{"id":"cat","title":"Cat"}]}')
        self.call("update", "cat", "--title", "no", status=1)
        self.root.mkdir()
        (self.root / "nodes").symlink_to(self.work, target_is_directory=True)
        self.call("add", "--id", "x", "--title", "no", status=1)
        self.assertFalse((self.work / "x.md").exists())

    def test_project_governance_and_focus(self):
        self.assertEqual(self.data("inspect")["overview"]["focus_source"], "none")
        self.add()
        self.assertEqual(self.data("inspect")["overview"]["focus_source"], "suggested")
        path = self.root / "project.json"
        path.write_text('{"extra":42}')
        digest = self.data("project", "show")["digest"]
        self.call("project", "set", "--if-match", digest, "--summary", "S", "--next", "N", "--focus", "a",
                  "--governance", "-", payload={"gates": [GATE], "phases": [{"title": "P", "nodes": ["a"]}],
                  "ladder": [{"title": "L", "criterion": "C"}], "scenarios": [
                      dict(id="s", title="S", when={"g": "passed"}, decision="yes", action="go")]})
        self.assertEqual(self.data("project", "show")["project"]["extra"], 42)
        info = self.data("inspect")["overview"]
        self.assertEqual((info["summary"], info["next"], info["focus_source"]), ("S", "N", "explicit"))
        self.assertEqual(self.data("explain", "a")["gates"][0]["id"], "g")
        original = path.read_bytes()
        self.call("project", "set", "--focus", "missing", status=1)
        for gates in ([GATE, GATE], [dict(GATE, state="bad")], [dict(GATE, nodes=["missing"])]):
            self.call("project", "set", "--governance", "-", payload={"gates": gates}, status=1)
        self.assertEqual(path.read_bytes(), original)
        self.call("project", "set", "--governance", "-", payload={"gates": [dict(GATE, nodes=[])]})
        self.assertIn("without evidence", self.call("check", "--strict", status=2))

    def test_landscape_layers_and_receipts(self):
        self.add()
        old = self.checkpoint()
        self.upsert(BRANCH)
        (self.repo / "source").write_text("source")
        self.upsert(dict(PAPER, sources=["source"]))
        self.upsert({"entries": [dict(PAPER, id="q")], "links": [{"from": "p", "to": "q", "kind": "cites"}]})
        self.upsert({"from": "q", "to": "p", "kind": "cites"})
        self.call("landscape", "check", "--strict")
        self.assertEqual(len(self.data("landscape", "list")["landscape"]["links"]), 2)
        self.assertEqual(self.data("inspect")["overview"]["order"], ["a"])
        self.assertEqual(len(self.data("explain", "a")["landscape"]), 2)
        self.assertIn("Paper", self.call("explain", "a"))
        self.call("ack", old, status=1)
        diff = self.data("changes")
        self.assertTrue(diff["project_changed"])
        self.assertEqual(diff["project_fields"], ["landscape"])
        self.assertFalse(diff["via"] or diff["changed"])
        self.call("ack", diff["receipt"])
        self.assertIn('"href":"../source"', (self.root / "index.html").read_text())
        self.assertFalse(self.data("changes")["project_changed"])
        self.upsert(dict(PAPER, related_nodes=["missing"]))
        for cmd in (("check",), ("landscape", "check")):
            self.assertIn("missing", self.call(*cmd, "--strict", status=2))

    def test_bad_landscape_preserves_html(self):
        self.add()
        self.upsert(BRANCH)
        self.call("sync")
        html = self.root / "index.html"
        before = html.read_bytes()
        for patch in (dict(PAPER, branch="unknown"), dict(PAPER, sources=["../escape"]),
                      {"from": "p", "to": "q", "kind": "test"}, {"entries": [PAPER, PAPER]}):
            self.upsert(patch, status=1)
        path = self.root / "landscape.json"
        path.write_text("{")
        self.call("sync", status=1)
        path.unlink()
        path.symlink_to(self.root / "project.json")
        self.call("sync", status=1)
        self.assertEqual(before, html.read_bytes())

    def test_bundle(self):
        output = self.work / "bundle.zip"
        subprocess.run([sys.executable, "-B", str(SCRIPTS / "install.py"), "--package", str(output)],
                       check=True, cwd=self.work, capture_output=True)
        with ZipFile(output) as archive:
            for name in ("landscape", "mutate", "queries"):
                self.assertIn("yanji/scripts/" + name + ".py", archive.namelist())
            archive.extractall(self.work)
        self.cli = self.work / "yanji/scripts/research_tree.py"
        self.add()
        self.call("update", "a", "--title", "Changed")
        self.upsert(BRANCH)
        self.call("landscape", "check")
        self.assertIn("Changed", self.call("explain", "a"))
