"""One offline project tree. Read the local checkout once; never start a watcher."""

from datetime import datetime
from pathlib import Path
import subprocess

from mutate import encoded, write_file
from tree_data import SECTIONS, git_nodes, load, validate

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "route.html"
MARK = '<meta name="generator" content="yanji-route/v1">'
LIMIT = 200


def checkout(repo, out):
    """Porcelain v2 preserves both index and worktree status and unusual filenames."""
    def run(*args):
        return subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
            capture_output=True, timeout=20, check=True,
        ).stdout.decode("utf-8", "replace")

    try:
        if run("rev-parse", "--show-prefix").strip():
            return {"error": "当前目录是仓库的子目录。选择仓库根目录可查看 Git 全貌。"}
        raw = run("status", "--porcelain=v2", "--branch", "--untracked-files=all", "-z")
    except FileNotFoundError:
        return {"error": "本机未找到 Git。"}
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return {"error": "未找到可读取的 Git 仓库。"}
    headers, changes = {}, []
    items = iter(raw.split("\0"))
    for line in items:
        if not line:
            continue
        if line.startswith("# "):
            key, _, value = line[2:].partition(" ")
            headers[key] = value
            continue
        kind = line[0]
        if kind == "?":
            row = {"xy": "??", "path": line[2:]}
        elif kind in ("1", "2", "u"):
            parts = line.split(" ", {"1": 8, "2": 9, "u": 10}[kind])
            row = {"xy": parts[1], "path": parts[-1]}
            if kind == "2":
                row["old"] = next(items)
            if kind == "u":
                row["conflict"] = True
        else:
            continue
        if repo / row["path"] != out:
            changes.append(row)
    head = headers.get("branch.oid", "")
    commits = []
    if head and head != "(initial)":
        for n in git_nodes(repo, LIMIT):
            commits.append(dict(id=n["id"], title=n["title"], date=n["stage"], refs=n["original"],
                                revision=n["revision"], parents=n["parents"], outside=n["omitted_parents"]))
    return dict(branch=headers.get("branch.head", ""), head=head, changes=changes, commits=commits,
                upstream=headers.get("branch.upstream", ""), delta=headers.get("branch.ab", ""), limit=LIMIT)


def snapshot(repo, out):
    model = load(repo)
    warnings = validate(model)
    keys = ("id", "title", "stage", "origin", "status", "outcome", "revision", "parents", "metrics", *SECTIONS)
    records = []
    for n in model["nodes"]:
        row = {k: n[k] for k in keys}
        row["files"] = [s["ref"] for s in n["sources"]]
        if n["report"]:
            row["files"].append(n["report"]["ref"])
        if n["origin"] != "git" and n["brief_kind"] != "inventory" and not any(n[k] for k in SECTIONS):
            row["text"] = n["brief"]
        records.append(row)
    return dict(title=model["title"], question=model["question"], summary=model["summary"],
                focus=model["focus"], next=model["next"], nodes=records, warnings=warnings,
                git=checkout(repo, out), at=datetime.now().astimezone().isoformat(timespec="seconds"))


def write_snapshot(data, out):
    if out.is_symlink() or out.suffix.lower() != ".html":
        raise ValueError("Use a regular .html output file")
    out = out.resolve()
    if out.exists():
        with out.open(encoding="utf-8") as f:
            if MARK not in f.read(500):
                raise ValueError("Refusing to overwrite another document: " + str(out))
    body = encoded(data).replace("<", "\\u003c").replace("&", "\\u0026")
    write_file(out, TEMPLATE.read_text(encoding="utf-8").replace("__ROUTE_DATA__", body))


def render(repo, out):
    data = snapshot(repo.resolve(), out.resolve())
    write_snapshot(data, out)
    return data
