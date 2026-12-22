"""On-demand project skill discovery. No client processes or global configuration."""
import json
import os
from pathlib import Path
import shutil
import sys

from mutate import write_file

ROOT = Path(__file__).resolve().parents[1]
SHARED = ".agents/skills/yanji/SKILL.md"
CLAUDE = ".claude/skills/yanji/SKILL.md"
CLIENTS = dict(codex=SHARED, claude=CLAUDE, antigravity=SHARED, agy=SHARED, dsh=SHARED)
ALIASES = {"claude-code": "claude", "claudecode": "claude", "angravity": "antigravity",
           "antigravity-cli": "agy", "deepseek-harness": "dsh"}


def names(value):
    selected = []
    for part in value.lower().split(","):
        name = ALIASES.get(part.strip(), part.strip())
        if name == "all":
            selected.extend(CLIENTS)
        elif name in CLIENTS:
            selected.append(name)
        else:
            raise ValueError("Choose all or a comma-separated list of " + ", ".join(CLIENTS))
    return list(dict.fromkeys(selected))


def portable_root():
    if os.name == "nt" and Path(sys.executable).resolve() == ROOT / "runtime/python.exe":
        return ROOT
    return None


def instructions(claude, portable):
    # Keep the model-visible index small. Never include the current project path.
    front = "disable-model-invocation: true\n" if claude else ""
    command = "yanji . --json"
    if portable:
        def quote(path):
            s = str(path)
            if any(c in s for c in "\r\n" + chr(96)):
                raise ValueError("Choose a portable installation path without line breaks or backticks.")
            return "'" + s.replace("'", "''") + "'"

        command = "& {} -B {} . --json".format(quote(portable / "runtime/python.exe"),
                                                 quote(portable / "scripts/launch.py"))
    return (
        "---\nname: yanji\ndescription: Open a local research tree on request. 按需生成研迹离线研究树。\n"
        + front + "---\n\n"
        "Only when requested, run once from the requested project root"
        + (" in PowerShell" if portable else "") + ":\n\n    " + command + "\n\n"
        "Return the local HTML path and counts in the user's language. Mention warnings and git_error. "
        "If unavailable, explain the missing prerequisite. Do not install tools, read or upload reports, "
        "infer results, edit research records or start a watcher.\n"
    )


def path_state(repo, relative, expected):
    target = repo / relative
    # Refuse links, junctions and non-directory ancestors even when their targets are missing.
    current = repo
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink() or current.resolve() != current:
            return "blocked"
        if current != target and current.exists() and not current.is_dir():
            return "blocked"
    if not target.exists():
        return "missing"
    if not target.is_file() or target.stat().st_size > 16384:
        return "conflict"
    try:
        return "ready" if target.read_text(encoding="utf-8") == expected else "conflict"
    except UnicodeError:
        return "conflict"


def configure(repo, value, install=False):
    repo = Path(repo).resolve()
    if not repo.is_dir():
        raise ValueError("Please select an existing project directory")
    selected = names(value)
    portable = portable_root()
    files = {CLIENTS[n]: instructions(n == "claude", portable) for n in selected}
    states = {k: path_state(repo, k, v) for k, v in files.items()}
    conflicts = [k for k, state in states.items() if state not in ("ready", "missing")]
    if "dsh" in selected:
        for other in (".dsh/skills/yanji/SKILL.md", ".dsh/skills/yanji.md"):
            if path_state(repo, other, files[SHARED]) not in ("ready", "missing"):
                conflicts.append(other)
    # The portable variant references a machine-local executable. Ignore only this skill,
    # not the user's other skills. Preflight all destinations before creating anything.
    ignored = {}
    if portable:
        for relative in files:
            ignore = str(Path(relative).with_name(".gitignore").as_posix())
            state = path_state(repo, ignore, "/SKILL.md\n")
            if state == "missing":
                ignored[ignore] = "/SKILL.md\n"
            elif state != "ready":
                conflicts.append(ignore)

    created = []
    if install and not conflicts:
        try:
            for relative, text in {**ignored, **files}.items():
                if states.get(relative) == "ready":
                    continue
                if path_state(repo, relative, text) != "missing":
                    raise ValueError("Destination changed. Check " + relative)
                write_file(repo / relative, text, create=True)
                created.append(relative)
                if relative in states:
                    states[relative] = "created"
        except (OSError, ValueError):
            for relative in reversed(created):
                if path_state(repo, relative, (files.get(relative) or ignored[relative])) == "ready":
                    (repo / relative).unlink()
            raise
    ok = not conflicts and all(s in ("ready", "created") for s in states.values()) and (
        not ignored or install)
    return dict(ok=ok, clients={n: CLIENTS[n] for n in selected}, files=states,
                conflicts=conflicts, portable=bool(portable),
                command_available=bool(portable or shutil.which("yanji")), guards=list(ignored))


def describe(result, as_json):
    if as_json:
        print(json.dumps(result, ensure_ascii=True))
        return
    for path, state in result["files"].items():
        clients = ", ".join(k for k, v in result["clients"].items() if v == path)
        print("{} · {} · {}".format(state, path, clients))
    if result["conflicts"]:
        print("未覆盖已有配置。请先查看 " + ", ".join(result["conflicts"]))
    elif not result["ok"]:
        print("项目配置不完整。请运行 yanji . --setup all 或重新使用 Connect.cmd。")
    else:
        print("项目技能文件已就绪。请在项目根目录新开会话，按需调用 yanji。")
    if not result["command_available"]:
        print("当前 PATH 未找到 yanji。请在助手的执行环境中安装研迹命令行。")
    if result["portable"]:
        print("便携配置含本机路径，请勿提交。移动解压目录后需重新配置。")
