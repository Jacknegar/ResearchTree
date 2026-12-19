"""Build an isolated, fictional two-visit demo. Requires a new directory."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent
TREE = EXAMPLES.parent / "scripts/research_tree.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    folder = args.destination.resolve()
    if folder.exists():
        parser.error("choose a new folder so no existing work is modified")
    nodes = folder / ".research-tree/nodes"
    nodes.mkdir(parents=True)
    for name in ("sample.json", ".research-tree/project.json"):
        shutil.copyfile(EXAMPLES / "search" / name, folder / name)
    for path in (EXAMPLES / "search/.research-tree/nodes").glob("*.md"):
        shutil.copyfile(path, nodes / path.name)

    def run(*command):
        return subprocess.check_output([sys.executable, "-B", str(TREE), "--repo", str(folder),
                                        *command], text=True)

    def save(path, obj):
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def record(status, outcome, observation, decision):
        meta = dict(id="07-start", title="冷启动复测", stage="验收", status=status, outcome=outcome,
                    parents=[dict(id="06-merge", kind="replicates")], sources=["cold.json"],
                    watch_metrics=[dict(name="P95", file="cold.json", pointer="/p95", unit="ms",
                                        protocol="cold-v1 · 1000 queries")])
        text = ["```research-node", json.dumps(meta, ensure_ascii=False, indent=2), "```", "",
                "## 观察结果", "", observation, "", "## 原因与解释", "",
                "冷启动耗时包含首次加载，具体开销尚未分解。", "", "## 决定与下一步", "", decision, ""]
        (nodes / "07-start.md").write_text("\n".join(text), encoding="utf-8")

    save(folder / "cold.json", {"fixture": True, "p95": 910, "threshold_ms": 1000})
    record("running", "unassessed", "首轮冷启动回放 P95 为 910 ms，等待独立复测。", "继续复测。")
    # This acknowledgement applies only to the new synthetic example.
    receipt = next(line.split()[1] for line in run("start").splitlines() if line.startswith("snapshot "))
    run("ack", receipt)
    save(folder / "cold.json", {"fixture": True, "p95": 1240, "threshold_ms": 1000})
    record("completed", "negative", "同协议复测 P95 为 1240 ms，超过 1000 ms 验收线。", "暂停发布。")
    merge = nodes / "06-merge.md"
    merge.write_text(merge.read_text(encoding="utf-8").rstrip() + "\n\n冷启动复测未通过，暂缓发布。\n",
                     encoding="utf-8")
    run("add", "--id", "09-split", "--title", "分解首次加载耗时", "--stage", "诊断",
        "--link", "revises:07-start", "--decision", "分别测量索引载入和首次查询。")
    path = nodes.parent / "project.json"
    project = json.loads(path.read_text(encoding="utf-8"))
    project.update(summary="冷启动复测超时，暂缓发布", focus="07-start",
                   next="分解首次加载耗时，低内存设备仍待验证。此项目使用虚构数据。")
    save(path, project)
    run("check", "--strict")
    print(run("changes"))
    print(run("sync", "--out", str(folder / "review.html")).strip())


if __name__ == "__main__":
    main()
