#!/usr/bin/env python3
"""Build and update an offline research tree. Python 3.8+."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

sys.dont_write_bytecode = True
from handoff import handoff, handoff_summary, queue, reconcile
from tree_data import (EN_SECTIONS, ID, KINDS, METRIC_LIMIT, OUTCOMES, SECTIONS, STATUSES, git, load, localized, local_url, origin_digest,
                       new_node, read_progress, safe_source, sections, validate)

SKILL = Path(__file__).resolve().parents[1]
DATA_TAG = '<script id="research-data" type="application/json">'
MARK = '<meta name="generator" content="research-tree/v1">'
FIELD_NAMES = {"question": "问题", "observation": "观察", "reason": "原因", "decision": "决定",
               "parents": "关系", "sources": "证据", "brief": "报告正文", "report": "报告来源",
               "metrics": "指标", "revision": "版本", "stage": "阶段", "title": "标题", "level": "证据等级",
               "status": "执行状态", "outcome": "科学结果", "original": "来源状态",
               "issue": "未解问题", "lesson": "研究经验", "progress": "落盘进度", "brief_state": "简报复核"}


def encoded(value, pretty=False):
    return json.dumps(value, ensure_ascii=False, indent=2 if pretty else None,
                      separators=None if pretty else (",", ":"), sort_keys=True, allow_nan=False)


def write_file(path, text, create=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", prefix=".research-tree-", dir=str(path.parent),
                                     encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(text)
            f.flush()
        except BaseException:
            tmp.unlink()
            raise
    try:
        if create:
            os.link(str(tmp), str(path))  # exclusive publish, including simultaneous creators
        else:
            os.replace(str(tmp), str(path))
    finally:
        if tmp.exists():
            tmp.unlink()


@contextmanager
def render_lock(path, shared=False):
    # Coordinate renderers outside the repository without adding lockfiles to Git.
    name = hashlib.sha256(os.fsencode(str(path))).hexdigest()
    lockfile = path if shared else Path(tempfile.gettempdir()) / ("research-tree-" + name + ".lock")
    with lockfile.open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            if not f.tell():
                f.write(b"0")
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


@contextmanager
def ledger(repo, args):
    root = args.briefs.resolve() if args.briefs else repo / ".research-tree"
    local = root / "local"
    if root.is_symlink() or local.is_symlink():
        raise ValueError("handoff state must be a local directory")
    local.mkdir(parents=True, exist_ok=True)
    lock = local / "handoff.lock"
    if lock.is_symlink():
        raise ValueError("invalid handoff lock")
    with render_lock(lock, shared=True):
        ignore = local / ".gitignore"
        if not ignore.exists():
            write_file(ignore, "*\n", create=True)
        config = repo / ".research-tree/project.json"
        lang = args.lang or (json.loads(config.read_text(encoding="utf-8")).get("lang", "zh") if config.exists() else "zh")
        if lang not in ("zh", "en"):
            raise ValueError("invalid project language")
        path = local / (lang + ".json")
        if path.is_symlink():
            raise ValueError("invalid handoff state file")
        before = path.read_text(encoding="utf-8") if path.exists() else ""
        state = json.loads(before) if before else {}
        yield state, lang
        after = encoded(state)
        if before != after:
            write_file(path, after)


def ensure_config(repo, title="", question="", lang=None):
    folder = repo / ".research-tree"
    if folder.is_symlink() or (folder / "nodes").is_symlink():
        raise ValueError("research-tree record directory cannot be a symlink")
    path = folder / "project.json"
    if not path.exists():
        try:
            write_file(path, encoded({"version": 1, "title": title, "question": question, "lang": lang or "zh"}, True) + "\n", create=True)
        except FileExistsError:
            pass
    (folder / "nodes").mkdir(exist_ok=True)
    return path


def add_node(repo, args):
    n = new_node(args.id, args.title)
    path = repo / ".research-tree" / "nodes" / (args.id + ".md")
    parents = []
    for entry in args.link:
        kind, sep, parent = entry.partition(":")
        if not sep or kind not in KINDS or not ID.fullmatch(parent):
            raise ValueError("use --link kind:predecessor-id")
        parents.append({"kind": kind, "id": parent})
    meta = dict(id=n["id"], title=n["title"], status=args.status, outcome=args.outcome,
                stage=args.stage, parents=parents, sources=args.source, revision=args.ref)
    if args.report:
        meta["report"] = args.report
    if args.expected is not None and not args.progress_glob:
        raise ValueError("--expected requires --progress-glob")
    if args.progress_glob:
        meta["progress"] = {"glob": args.progress_glob, "expected": args.expected}
    watches = []
    for item in args.metric:
        name, sep, rest = item.partition("=")
        file, hash_mark, pointer = rest.partition("#")
        if not (name.strip() and sep and file and hash_mark):
            raise ValueError("use --metric 'name=results/summary.json#/field'")
        watches.append({"name": name.strip(), "file": file, "pointer": pointer})
    if watches:
        meta["watch_metrics"] = watches
    n.update({k: v for k, v in meta.items() if k not in ("sources", "report")})
    n["sources"] = [safe_source(repo, repo, v) for v in args.source]
    if args.report:
        n["report"] = safe_source(repo, repo, args.report)
    read_progress(n, repo, meta)
    model = load(repo)
    model["nodes"] = [old for old in model["nodes"] if old["id"] != n["id"] or old["origin"] not in ("discovered", "git")]
    model["nodes"].append(n)
    validate(model)
    lang = args.lang or model["lang"]
    headings = EN_SECTIONS if lang == "en" else SECTIONS
    body = "\n\n".join("## " + title + "\n\n" + getattr(args, field).strip() for field, title in headings.items())
    meta["lang"] = lang
    ensure_config(repo, lang=lang)
    write_file(path, "```research-node\n" + encoded(meta, True) + "\n```\n\n" + body.rstrip() + "\n", create=True)
    print(path)


def save_brief(repo, args, version, body):
    model = load(repo)
    n = next((v for v in model["nodes"] if v["id"] == args.id), None)
    if n is None:
        raise ValueError("unknown node: " + args.id)
    if version != origin_digest(n):
        raise ValueError("evidence changed during submission; reclaim the current version")
    if not re.search(r"^# .+", body, re.M) or not any(sections(body).values()):
        raise ValueError("brief needs a title and at least one populated research section")
    lang = args.lang or model["lang"]
    dest = ((args.briefs or repo / ".research-tree" / "briefs") / lang / (args.id + ".md"))
    if dest.is_symlink() or (args.briefs or repo).resolve() not in dest.resolve().parents:
        raise ValueError("brief destination outside the selected directory")
    if dest.exists() and not (args.update or args.claim):
        raise ValueError("brief already exists, review it and pass --update to replace it")
    body = re.sub(r"^<!-- research-tree-origin(?:-v2)?: [0-9a-f]{64} -->\s*", "", body)
    write_file(dest, "<!-- research-tree-origin-v2: " + version + " -->\n" + body.strip() + "\n", create=not (args.update or args.claim))
    print(dest)


def change_set(old, new, lang):
    before = {n["id"]: n for n in old}
    after = {n["id"]: n for n in new}
    delta = {"added": [], "changed": [], "removed": []}
    for key in after:
        n = after[key]
        item = {"id": key, "title": n["title"]}
        if key not in before:
            delta["added"].append(item)
        elif before[key] != n:
            item["fields"] = [(name.replace("_", " ") if lang == "en" else label) for name, label in FIELD_NAMES.items()
                              if before[key].get(name) != n.get(name)]
            for field in ("status", "outcome"):
                if before[key][field] != n[field]:
                    item[field] = [before[key][field], n[field]]
            delta["changed"].append(item)
    for key in before:
        if key not in after:
            delta["removed"].append({"id": key, "title": before[key]["title"]})
    return delta


def print_history(repo, skip, limit):
    if skip < 0 or limit < 0:
        raise ValueError("history offsets must be nonnegative")
    args = ["log", "--all", "--date-order", "--format=%h %as %d %s", "--skip=" + str(skip)]
    if limit:
        args.append("-" + str(limit))
    print(git(repo, *args, "--", ".") or "没有可列出的 Git 提交。")


def orientation(repo, model):
    total = git(repo, "rev-list", "--all", "--count", "--", ".")
    en = model["lang"] == "en"
    print(model["title"] + (" · " + model["question"] if model["question"] else ""))
    if total.isdigit():
        print(("{} reachable commits. Use history --limit 0 to inspect all local refs for this directory."
               if en else "Git 历史共 {} 次提交。history --limit 0 可查看当前目录在所有本地引用上的历史。").format(total))
        refs = git(repo, "tag", "--list").splitlines()
        print(("Branch {} · {} tags" if en else "当前分支 {} · {} 个标签").format(git(repo, "branch", "--show-current") or "detached", len(refs)))
    headings = EN_SECTIONS if en else SECTIONS
    zh = dict(zip(STATUSES + OUTCOMES, ("计划中", "进行中", "已完成", "执行失败", "阻塞", "暂停", "待整理",
               "预期获支持", "负结果", "混合结果", "未能判定", "尚未评估")))
    for n in model["nodes"]:
        status, outcome = (n["status"], n["outcome"]) if en else (zh[n["status"]], zh[n["outcome"]])
        print("  [{}/{}] {}  {}  {}".format(status, outcome, n["id"], n["stage"], n["title"]))
        for field in ("issue", "lesson", "decision"):
            if n[field]:
                print("    {} · {}".format(headings[field], " ".join(n[field].split())[:240]))
    for warning in model["warnings"]:
        print("  " + warning)


def read_handoff_readonly(repo, model):
    rt_dir = repo / ".research-tree"
    local_dir = rt_dir / "local"
    local_file = local_dir / (model["lang"] + ".json")
    if rt_dir.is_symlink() or local_dir.is_symlink() or local_file.is_symlink() or not local_file.is_file():
        return None
    try:
        ro_state = json.loads(local_file.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    if not isinstance(ro_state, dict):
        return None
    reconcile(ro_state, model)
    return handoff_summary(ro_state, model)


def sync(repo, out, lang=None, briefs=None, managed=False, state=None):
    if out.is_symlink():
        raise ValueError("refusing to replace a symbolic-link output: " + str(out))
    out = out.resolve()
    with render_lock(out):
        model = localized(load(repo), repo, lang, briefs, upgrade=write_file if managed else None)
        model["warnings"] = validate(model)
        fingerprints = {}
        for node in model["nodes"]:
            for src in node["sources"] + ([node["report"]] if node["report"] else []):
                src["href"] = local_url(src, repo, out.parent)
                if src.get("exists"):
                    path = repo / src["ref"]
                    if path != out and path.suffix.lower() in (".json", ".csv", ".tsv", ".md", ".yaml", ".yml", ".txt", ".log") and path.is_file() and path.stat().st_size <= METRIC_LIMIT:
                        if path not in fingerprints:
                            fingerprints[path] = hashlib.sha256(path.read_bytes()).hexdigest()
                        src["sha256"] = fingerprints[path]
        if state is not None:
            reconcile(state, model)
            handoff_data = handoff_summary(state, model)
        else:
            handoff_data = read_handoff_readonly(repo, model)
        old = {}
        if out.exists():
            previous = out.read_text(encoding="utf-8")
            start = previous.find(DATA_TAG)
            if MARK not in previous or start < 0:
                raise ValueError("output belongs to another document: " + str(out))
            old = json.loads(previous[start + len(DATA_TAG):previous.index("</script>", start)])
            if old.get("model", {}).get("lang", "zh") != model["lang"]:
                old = {}
        assets = SKILL / "assets"
        template = (assets / "dashboard.html").read_text(encoding="utf-8")
        template = template.replace("___RESEARCH_TREE_CSS___", (assets / "theme.css").read_text(encoding="utf-8"))
        template = template.replace("___RESEARCH_TREE_JS___", (assets / "dashboard.js").read_text(encoding="utf-8"))
        if model["lang"] == "en":
            messages = json.loads((assets / "en.json").read_text(encoding="utf-8"))
            pattern = "|".join(re.escape(k) for k in sorted(messages, key=len, reverse=True))
            template = re.sub(pattern, lambda m: messages[m[0]], template).replace('lang="zh-CN"', 'lang="en"')
        digest = hashlib.sha256(template.encode()).hexdigest()
        if old.get("model") == model and old.get("template") == digest and old.get("handoff") == handoff_data:
            return False, model
        if old and old.get("model", {}).get("nodes") == model["nodes"]:
            delta = old["delta"]
        else:
            delta = change_set(old.get("model", {}).get("nodes", []), model["nodes"], model["lang"])
            delta["initial"] = not bool(old)
        payload = {"model": model, "delta": delta, "handoff": handoff_data, "template": digest, "generated_at": time.strftime("%Y-%m-%d %H:%M")}
        safe = encoded(payload).replace("<", "\\u003c").replace("&", "\\u0026")
        write_file(out, template.replace("___RESEARCH_TREE_PAYLOAD___", safe))
        return True, model


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=Path.cwd(), help="research repository or new project directory")
    ap.add_argument("--lang", choices=("zh", "en"), help="briefing language; defaults to project setting, then Chinese")
    ap.add_argument("--briefs", type=Path, help="optional separate directory of editorial briefs for read-only repositories")
    sp = ap.add_subparsers(dest="command", required=True)
    init = sp.add_parser("init", help="create a project record, preserving existing records")
    init.add_argument("--title", default="")
    init.add_argument("--question", default="")
    start = sp.add_parser("start", help="initialize or resume the project and print an opening handoff")
    start.add_argument("--title", default="")
    start.add_argument("--question", default="")
    start.add_argument("--out", type=Path)
    start.add_argument("--full", action="store_true", help="show the full index and Git orientation")
    pending = sp.add_parser("queue", help="list pending briefs without loading reports into chat")
    for sub in (pending, start):
        sub.add_argument("--offset", type=int, default=0)
        sub.add_argument("--limit", type=int, default=8)
    claim = sp.add_parser("claim", help="claim one pending node version")
    claim.add_argument("--id")
    claim.add_argument("--lease", type=int, default=900, help="lease duration in seconds")
    ack = sp.add_parser("ack", help="save a verified shared handoff checkpoint")
    ack.add_argument("snapshot")
    history = sp.add_parser("history", help="inspect reachable Git history across local refs")
    history.add_argument("--skip", type=int, default=0)
    history.add_argument("--limit", type=int, default=40, help="zero lists all reachable commits")
    brief = sp.add_parser("brief", help="attach a sourced briefing in the selected language; preserve the original report")
    brief.add_argument("--id", required=True)
    brief.add_argument("--from", dest="input", required=True, help="Markdown note or - for stdin")
    brief.add_argument("--claim", help="submit against an active claim token")
    brief.add_argument("--update", action="store_true", help="replace this node's existing translated briefing")
    add = sp.add_parser("add", help="create one editable milestone report")
    add.add_argument("--id", required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--stage", default="")
    add.add_argument("--status", choices=STATUSES, default="planned")
    add.add_argument("--outcome", choices=OUTCOMES, default="unassessed")
    for field in SECTIONS:
        add.add_argument("--" + field, default="")
    add.add_argument("--link", action="append", default=[], help="relationship:predecessor-id")
    add.add_argument("--source", action="append", default=[], help="repo-relative artifact or HTTP(S) URL")
    add.add_argument("--report", default="", help="optional existing full report, repo-relative")
    add.add_argument("--ref", default="", help="Git tag or pinned revision")
    add.add_argument("--progress-glob", help="count actual result files matching this repo-relative pattern")
    add.add_argument("--expected", type=int, help="planned number of result files")
    add.add_argument("--metric", action="append", default=[], help="name=results/summary.json#/json/pointer")
    scan = sp.add_parser("scan", help="read-only inventory")
    scan.add_argument("--json", action="store_true")
    sp.add_parser("check", help="validate the research graph and print missing evidence")
    for cmd in ("sync", "watch"):
        sub = sp.add_parser(cmd, help="build an offline HTML" if cmd == "sync" else "refresh while this foreground process runs")
        sub.add_argument("--out", type=Path, help="default .research-tree/index.html in the repository")
        if cmd == "watch":
            sub.add_argument("--interval", type=float, default=10)
    return ap.parse_args()


def main():
    args = cli()
    repo = args.repo.expanduser().resolve()
    if args.command in ("init", "start"):
        config = ensure_config(repo, args.title, args.question, args.lang)
        if args.command == "init":
            print(config)
            return
    if not repo.is_dir():
        raise ValueError("repository directory does not exist: " + str(repo))
    if args.command in ("start", "queue") and (args.offset < 0 or args.limit < 1):
        raise ValueError("offset must be nonnegative and limit positive")
    if args.command == "claim" and args.lease < 1:
        raise ValueError("lease must be positive")
    if args.command in ("queue", "claim", "ack", "brief"):
        if args.command == "brief":
            body = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        with ledger(repo, args) as (state, lang):
            model = localized(load(repo), repo, lang, args.briefs, upgrade=write_file)
            validate(model)
            reconcile(state, model)
            if args.command == "brief":
                row = state["nodes"].get(args.id)
                if row is None:
                    raise ValueError("unknown node: " + args.id)
                if args.claim and row.get("done") and row.get("submitted") == args.claim:
                    print("OK")
                    return
                if (args.claim or row.get("token")) and args.claim != row.get("token"):
                    raise ValueError("missing, expired or superseded claim; check queue")
                save_brief(repo, args, row["version"], body)
                if args.claim:
                    row["submitted"] = args.claim
                row.update(done=True, pending=False)
                row.pop("token", None)
                row.pop("expires", None)
            elif args.command == "ack":
                handoff(state, model, args)
                if args.briefs is None:
                    default_out = repo / ".research-tree" / "index.html"
                    if default_out.is_file() and not default_out.is_symlink():
                        sync(repo, default_out, lang, None, managed=True, state=state)
            else:
                queue(state, model, args)
    elif args.command == "history":
        print_history(repo, args.skip, args.limit)
    elif args.command == "add":
        add_node(repo, args)
    elif args.command in ("start", "sync", "watch"):
        out = args.out.expanduser().absolute() if args.out else repo / ".research-tree" / "index.html"
        if args.command == "watch" and args.interval < 1:
            raise ValueError("watch interval must be at least one second")
        while True:
            try:
                summary = ""
                if args.command == "start" or (args.out is None and args.briefs is None):
                    with ledger(repo, args) as (state, lang):
                        changed, model = sync(repo, out, lang, args.briefs, managed=True, state=state)
                        summary = " · {} pending briefs".format(sum(row["pending"] for row in state["nodes"].values()))
                        if args.command == "start":
                            if args.full:
                                orientation(repo, model)
                            handoff(state, model, args)
                else:
                    changed, model = sync(repo, out, args.lang, args.briefs)
                if changed or args.command != "watch":
                    print("{} · {} nodes · {} warnings{} · {}".format("updated" if changed else "unchanged",
                          len(model["nodes"]), len(model["warnings"]), summary, out), flush=True)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                if args.command != "watch":
                    raise
                print("research-tree: " + str(exc), file=sys.stderr, flush=True)
            if args.command != "watch":
                break
            time.sleep(args.interval)
    else:
        model = localized(load(repo), repo, args.lang, args.briefs)
        warnings = validate(model)
        if args.command == "scan" and args.json:
            print(encoded({"project": model["title"], "nodes": [
                {k: n[k] for k in ("id", "title", "origin", "stage", "status", "outcome", "revision")}
                for n in model["nodes"]], "warnings": warnings}, True))
        else:
            if args.command == "scan":
                for n in model["nodes"]:
                    print("{}\t{}\t{}\t{}".format(n["id"], n["origin"], n["status"], n["title"]))
            print("{} nodes, {} source/brief warnings".format(len(model["nodes"]), len(warnings)))
            for warning in warnings:
                print(warning)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, KeyError, ValueError, TypeError) as error:
        sys.exit("research-tree: " + str(error))
