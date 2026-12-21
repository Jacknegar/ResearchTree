"""Build the public demo in a disposable repository with synthetic data only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from route import snapshot, write_snapshot

DATE = "2026-05-"
SAMPLE = ROOT / "examples" / "search"
NODES = ("01-base", "02-index", "03-cache", "04-replay", "05-tokens", "06-merge", "07-start", "08-memory")


def build(repo):
    # Never read an enclosing repository, external hooks, author profile, or machine paths.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_PAGER="cat",
               GIT_AUTHOR_NAME="Demo", GIT_COMMITTER_NAME="Demo",
               GIT_AUTHOR_EMAIL="demo@example.invalid", GIT_COMMITTER_EMAIL="demo@example.invalid")

    def git(*args):
        subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=repo, env=env,
                       check=True, stdout=subprocess.DEVNULL)

    def add(i):
        name = NODES[i - 1] + ".md"
        (nodes / name).write_bytes((SAMPLE / ".research-tree" / "nodes" / name).read_bytes().replace(b"\r\n", b"\n"))
        git("add", ".research-tree/nodes/" + name)

    def commit(day, title):
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = DATE + day + "T10:00:00Z"
        git("commit", "-qm", title)

    git("init", "-q", "-b", "main", "--template=")
    meta = repo / ".research-tree"
    nodes = meta / "nodes"
    nodes.mkdir(parents=True)
    (repo / "sample.json").write_bytes((SAMPLE / "sample.json").read_bytes().replace(b"\r\n", b"\n"))
    config = json.loads((SAMPLE / ".research-tree/project.json").read_bytes())
    config.update(title="离线搜索优化 · 模拟实验", question="保持召回率，能把搜索延迟降到多低？",
                  summary="两条路线已合并。预热后 P95 从 1000 ms 降到 520 ms，冷启动仍待复测。")
    (meta / "project.json").write_bytes(json.dumps(config, ensure_ascii=False, indent=2).encode())
    git("add", "sample.json", ".research-tree/project.json")
    add(1)
    commit("04", "记录预热查询的基准延迟与召回率")
    git("branch", "cache")
    add(2)
    commit("05", "建立增量索引")
    add(4)
    commit("07", "核对索引刷新后的查询结果")
    git("checkout", "-q", "cache")
    add(3)
    commit("06", "记录整页缓存引起的延迟上升")
    add(5)
    commit("08", "缩小缓存范围，只保留分词结果")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "--no-commit", "cache")
    add(6)
    commit("09", "合并索引和分词缓存，记录同条件下的指标")
    add(7)
    add(8)
    (repo / "sample.json").write_bytes((repo / "sample.json").read_bytes().rstrip()+b"\n\n")
    (repo / "cold-queries.txt").write_text("search\n", encoding="utf8")
    data = snapshot(repo, ROOT / "demo/index.html")
    data["demo"] = True
    data["at"] = DATE + "10T12:00:00+00:00"
    if data["warnings"] or len(data["git"].get("commits", [])) != 6:
        raise ValueError("unexpected demo data")
    return data


if __name__ == "__main__":
    work = ROOT / ".work"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as folder:
        data = build(Path(folder).resolve())
    write_snapshot(data, ROOT / "demo/index.html")
