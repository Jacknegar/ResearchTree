#!/usr/bin/env python3
"""Build and update an offline research tree. Python 3.8+."""
import argparse
import hashlib
import json
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.dont_write_bytecode = True
from changes import change_set, project_delta, project_fields, report
from landscape import layer_rows
from queries import (check_project, explain_node, format_explanation_markdown, inspect_project,
                     project_changes, read_handoff_readonly, scan_project)
from handoff import handoff, handoff_summary, queue, reconcile
from overview import overview, markdown
from tree_data import (EN_SECTIONS, OUTCOMES, SECTIONS, STATUSES, git, load, localized, local_url,
                       node_sources, origin_digest, sections, validate, withdrawal_index)
from mutate import encoded, ensure_config, mutate, render_lock, show, write_file

SKILL = Path(__file__).resolve().parents[1]
DATA_TAG = '<script id="research-data" type="application/json">'
MARK = '<meta name="generator" content="research-tree/v1">'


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


def sync(repo, out, lang=None, briefs=None, managed=False, state=None, git_limit=None):
    if out.is_symlink():
        raise ValueError("refusing to replace a symbolic-link output: " + str(out))
    out = out.resolve()
    with render_lock(out):
        model = localized(load(repo, git_limit), repo, lang, briefs, upgrade=write_file if managed else None)
        model["warnings"] = validate(model)
        info = overview(model)
        withdrawals = withdrawal_index(model["nodes"])
        if withdrawals:
            info["withdrawals"] = withdrawals
        for node in model["nodes"]:
            for src in node_sources(node):
                src["href"] = local_url(src, repo, out.parent)
                if src["ref"] in node["evidence_files"]:
                    src["sha256"] = node["evidence_files"][src["ref"]]
        for row in layer_rows(model):
            for src in row["sources"]:
                src["href"] = local_url(src, repo, out.parent)
        if state is not None:
            reconcile(state, model)
            handoff_data = handoff_summary(state, model)
        else:
            handoff_data = read_handoff_readonly(repo, model, briefs) if git_limit is None else None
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
        has_entries = bool((model.get("landscape") or {}).get("entries"))
        landscape = (assets / "landscape.js").read_text(encoding="utf-8") if has_entries else ""
        template = template.replace("/*___RESEARCH_TREE_LANDSCAPE_JS___*/", landscape)
        # Compact static lines before inserting translations or project content.
        static_lines = (line.strip() for line in template.split("\n"))
        template = "\n".join(line for line in static_lines if line and not line.startswith("//")
                             and not (line.startswith("/*") and line.endswith("*/")))
        messages = json.loads((assets / "messages.json").read_text(encoding="utf-8"))
        if not has_entries:
            # Keep labels used by the hidden mode controls and the stage atlas.
            for key in ("branch entries linked skeptics checked matrix sourceType paper blog repo critique "
                        "benchmark misc ours verification verified partial disputed unverified titleAuthors "
                        "date finding skeptic impact links relationship fieldSearch moreBranches prevBranches").split():
                messages.pop(key, None)
        en = model["lang"] == "en"
        template = template.replace("___MESSAGES___", encoded({k: v[int(en)] for k, v in messages.items()}))
        if en:
            template = template.replace('lang="zh-CN"', 'lang="en"')
        digest = hashlib.sha256(template.encode()).hexdigest()
        brief_text = markdown(model, info)
        if handoff_data and handoff_data["has_checkpoint"]:
            brief_text += "\n" + report(model, handoff_data)
        if (old.get("model") == model and old.get("template") == digest and old.get("handoff") == handoff_data
                and old.get("overview") == info and old.get("markdown") == brief_text):
            return False, model
        if old and old.get("model") == model:
            delta = old["delta"]
        else:
            delta = change_set(old.get("model", {}).get("nodes", []), model["nodes"], model["lang"])
            delta["initial"] = not bool(old)
            prior = project_fields(old.get("model", {}))
            delta["project_fields"] = project_delta(prior, model) if old else []
            delta["project_changed"] = bool(delta["project_fields"])
        payload = {"model": model, "delta": delta, "handoff": handoff_data, "template": digest,
                   "overview": info, "markdown": brief_text, "generated_at": time.strftime("%Y-%m-%d %H:%M"),
                   "timezone": time.strftime("%z")}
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
    revise = sp.add_parser("revise", help="create a revision without modifying the original")
    revise.add_argument("target")
    for add in (add, revise):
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
        add.add_argument("--pin", action="store_true", help="record SHA-256 expectations for local sources and report")
        add.add_argument("--ref", default="", help="Git tag or pinned revision")
        add.add_argument("--progress-glob", help="count actual result files matching this repo-relative pattern")
        add.add_argument("--expected", type=int, help="planned number of result files")
        add.add_argument("--metric", action="append", default=[], help="name=results/summary.json#/json/pointer")
        for key in ("held", "retracted"):
            add.add_argument("--" + key, action="append", default=[])
        add.add_argument("--json", action="store_true")
    update = sp.add_parser("update", help="edit a native record")
    update.add_argument("id")
    for key in ("title", "stage", "status", "outcome", "ref", *SECTIONS, "patch"):
        update.add_argument("--" + key)
    for key in ("add-link", "remove-link", "add-source", "remove-source", "add-held", "add-retracted", "metric"):
        update.add_argument("--" + key, action="append", default=[])
    update.add_argument("--pin", action="store_true")
    project = sp.add_parser("project").add_subparsers(dest="action", required=True)
    display = project.add_parser("show")
    edit = project.add_parser("set")
    for key in ("title", "question", "summary", "focus", "next", "governance"):
        edit.add_argument("--" + key)
    landscape = sp.add_parser("landscape").add_subparsers(dest="action", required=True)
    listing = landscape.add_parser("list")
    upsert = landscape.add_parser("upsert")
    upsert.add_argument("--from", dest="input", required=True)
    audit = landscape.add_parser("check")
    audit.add_argument("--strict", action="store_true")
    for sub in (update, edit, upsert):
        sub.add_argument("--if-match")
        sub.add_argument("--request-id")
        sub.add_argument("--dry-run", action="store_true")
    explain = sp.add_parser("explain", help="trace a node, evidence, and implications")
    explain.add_argument("id")
    explain.add_argument("--depth", type=int, default=2)
    explain.add_argument("--direction", choices=("both", "upstream", "downstream"), default="both")
    for sub in (update, edit, upsert, display, listing, explain, audit):
        sub.add_argument("--json", action="store_true")
    scan = sp.add_parser("scan", help="read-only inventory")
    scan.add_argument("--json", action="store_true")
    check = sp.add_parser("check", help="validate the research graph and print missing evidence")
    check.add_argument("--strict", action="store_true", help="exit 2 on warnings or unverifiable evidence")
    inspect = sp.add_parser("inspect", help="read-only handoff in Markdown or structured JSON")
    inspect.add_argument("--json", action="store_true")
    changes = sp.add_parser("changes", help="read changes since the last acknowledged handoff, without writing")
    changes.add_argument("--json", action="store_true")
    check.add_argument("--json", action="store_true")
    for sub in (scan, check, inspect, changes, explain, audit):
        sub.add_argument("--git", type=int, help="include N local Git commits instead of discovering reports")
    for cmd in ("sync", "watch"):
        sub = sp.add_parser(cmd, help="build an offline HTML" if cmd == "sync" else "refresh while this foreground process runs")
        sub.add_argument("--out", type=Path, help="default .research-tree/index.html in the repository")
        sub.add_argument("--git", type=int, help="use N commits from local and remote-tracking branches instead of discovering reports")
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
    elif getattr(args, "action", "") in ("show", "list"):
        print(encoded(show(repo, args.command), not args.json))
    elif args.command in ("add", "revise", "update", "project", "landscape") and getattr(args, "action", "") != "check":
        result = mutate(repo, args)
        if result.get("conflict"):
            print(encoded(result) if args.json else "conflict: file digest changed")
            sys.exit(3)
        print(encoded(result) if args.json else result.get("diff", result["path"]))
    elif args.command in ("start", "sync", "watch"):
        out = args.out.expanduser().absolute() if args.out else repo / ".research-tree" / "index.html"
        if args.command == "watch" and not 1 <= args.interval <= 86400:
            raise ValueError("watch interval must be between 1 and 86400 seconds")
        while True:
            try:
                summary = ""
                if args.command == "start" or (args.out is None and args.briefs is None and args.git is None):
                    with ledger(repo, args) as (state, lang):
                        changed, model = sync(repo, out, lang, args.briefs, managed=True, state=state)
                        summary = " · {} pending briefs".format(sum(row["pending"] for row in state["nodes"].values()))
                        if args.command == "start":
                            if args.full:
                                orientation(repo, model)
                            handoff(state, model, args)
                else:
                    changed, model = sync(repo, out, args.lang, args.briefs, git_limit=args.git)
                if changed or args.command != "watch":
                    print("{} · {} nodes · {} warnings{} · {}".format("updated" if changed else "unchanged",
                          len(model["nodes"]), len(model["warnings"]), summary, out), flush=True)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
                if args.command != "watch":
                    raise
                print("research-tree: " + str(exc), file=sys.stderr, flush=True)
            if args.command != "watch":
                break
            time.sleep(args.interval)
    else:
        opts = dict(lang=args.lang, briefs=args.briefs, git_limit=args.git)
        if args.command == "explain":
            result = explain_node(repo, args.id, args.depth, args.direction, **opts)
            print(encoded(result) if args.json else format_explanation_markdown(result, result["lang"]).rstrip())
        elif args.command == "changes" and args.json:
            print(encoded(project_changes(repo, **opts)))
        elif args.command in ("inspect", "changes"):
            data = inspect_project(repo, **opts)
            model, diff = data["model"], data["handoff"]
            if args.json:
                print(encoded(data))
            elif args.command == "changes":
                print(report(model, diff), end="")
                for warning in model["warnings"]:
                    print("- " + warning)
            else:
                print(markdown(model, data["overview"]), end="")
                if diff and diff["has_checkpoint"]:
                    print("\n" + report(model, diff), end="")
        else:
            scan = args.command == "scan"
            result = scan_project(repo, **opts) if scan else check_project(repo, strict=args.strict, **opts)
            if args.json:
                print(encoded(result, scan))
            else:
                if scan:
                    for n in result["nodes"]:
                        print("{id}\t{origin}\t{status}\t{title}".format(**n))
                count = len(result["nodes"]) if scan else result["node_count"]
                print("{} nodes, {} source/brief warnings".format(count, len(result["warnings"])))
                for warning in result["warnings"]:
                    print(warning)
            if not result.get("ok", True):
                sys.exit(2)


if __name__ == "__main__":
    if sys.platform == "win32":
        # Keep redirected JSON and Markdown UTF-8 even for python -E on a GBK host.
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors=stream.errors)
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError) as error:
        sys.exit("research-tree: " + str(error))
