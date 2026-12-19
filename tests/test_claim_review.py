import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import queries
from tree_data import local_url


class ClaimReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "atlas"
        shutil.copytree(ROOT / "examples/atlas", self.repo)

    def change(self, key, edit):
        path = self.repo / ".research-tree" / "nodes" / (key + ".md")
        before, payload, after = path.read_text(encoding="utf8").split("```")[0:3]
        header, contents = payload.split("\n", 1)
        record = json.loads(contents)
        edit(record)
        path.write_text(before + "```" + header + "\n" + json.dumps(record) + "\n```" + after, encoding="utf8")

    def test_old_node_keeps_history_but_separates_withdrawal(self):
        self.assertTrue(queries.check_project(self.repo, strict=True)["ok"])
        row = queries.explain_node(self.repo, "packed", depth=0)
        self.assertEqual(row["held"][0]["id"], "launch")
        self.assertEqual(row["not_explicitly_withdrawn"], [])
        self.assertEqual(row["withdrawn_hereafter"][0]["withdrawals"][0]["by"], "limit")
        self.assertIn("已被撤回的历史主张", queries.format_explanation_markdown(row))

    def test_unknown_fragment(self):
        self.change("limit", lambda r: r["retracted"][0].update(target="packed#typo"))
        data = queries.check_project(self.repo, strict=True)
        self.assertFalse(data["ok"])
        self.assertIn("packed#typo", str(data["warnings"]))

    def test_duplicate_does_not_auto_match(self):
        self.change("packed", lambda r: r["held"].append(dict(id="launch", text="Other")))
        self.assertFalse(queries.check_project(self.repo, strict=True)["ok"])
        self.assertFalse(queries.explain_node(self.repo, "packed")["withdrawn_hereafter"])

    def test_one_untouched_claim(self):
        self.change("packed", lambda r: r["held"].append(dict(id="other", text="Other")))
        row = queries.explain_node(self.repo, "packed")
        self.assertEqual([r["id"] for r in row["not_explicitly_withdrawn"]], ["other"])

    def test_no_version_no_accepted_pair(self):
        self.change("limit", lambda r: r.update(acceptance={"state": "accepted"}))
        self.assertFalse(queries.check_project(self.repo, strict=True)["ok"])

    def test_other_drive_never_leaks_path(self):
        self.assertIsNone(local_url({"ref": "report.md"}, PureWindowsPath("D:/work"), PureWindowsPath("C:/Temp")))

    def test_wrong_number_in_note(self):
        self.change("packed", lambda r: r["metrics"][0].update(value=55))
        self.assertIn("metric mismatch", str(queries.check_project(self.repo, strict=True)["warnings"]))

    def test_passed_gate_conflicts_with_results(self):
        path = self.repo / ".research-tree/project.json"
        data = json.loads(path.read_text(encoding="utf8"))
        data["governance"]["gates"][1]["state"] = "passed"
        path.write_text(json.dumps(data), encoding="utf8")
        self.assertIn("gate mismatch", str(queries.check_project(self.repo, strict=True)["warnings"]))

    def test_missing_binding_and_wrong_scope(self):
        self.change("cold", lambda r: r["metrics"][0].update(scope="warm"))
        self.assertIn("unverified gate", str(queries.check_project(self.repo, strict=True)["warnings"]))
        self.change("cold", lambda r: r["metrics"][0].update(scope="cold", binding={"file":"../outside","pointer":"/m"}))
        self.assertIn("unverified metric", str(queries.check_project(self.repo, strict=True)["warnings"]))
