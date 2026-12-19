"""Locked, validated mutations of native research records."""
import difflib
import hashlib
import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from tree_data import (ALIASES, EN_SECTIONS, HEADER, ID, KINDS, SECTIONS, file_digest, load,
                       new_node, obj, safe_source, validate)


def encoded(value, pretty=False):
    return json.dumps(value, ensure_ascii=False, indent=2 if pretty else None,
                      separators=None if pretty else (",", ":"), sort_keys=True, allow_nan=False)


def write_file(path, text, create=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", prefix=".research-tree-", dir=str(path.parent),
                                     encoding="utf-8", newline="", delete=False) as f:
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
    if lockfile.is_symlink():
        raise ValueError("invalid lock file")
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


def pin(repo, value):
    src = safe_source(repo, repo, value)
    if not src.get("exists"):
        raise ValueError("pin requires an existing local file: " + src["ref"])
    row = value if isinstance(value, dict) else {"path": value}
    return dict(row, sha256=file_digest(repo / src["ref"]))


def add_node(repo, args):
    n = new_node(args.id, args.title)
    path = repo / ".research-tree" / "nodes" / (args.id + ".md")
    parents = [parse_link(entry) for entry in args.link]
    meta = dict(id=n["id"], title=n["title"], status=args.status, outcome=args.outcome,
                stage=args.stage, parents=parents, sources=args.source, revision=args.ref)
    if args.report:
        meta["report"] = args.report
    if args.pin:
        if not args.source and not args.report:
            raise ValueError("--pin requires --source or --report")
        meta["sources"] = [pin(repo, value) for value in args.source]
        if args.report:
            meta["report"] = pin(repo, args.report)
    if args.expected is not None and not args.progress_glob:
        raise ValueError("--expected requires --progress-glob")
    if args.progress_glob:
        meta["progress"] = {"glob": args.progress_glob, "expected": args.expected}
    if args.metric:
        meta["watch_metrics"] = [metric(item) for item in args.metric]
    for key in ("held", "retracted"):
        if getattr(args, key):
            meta[key] = [claim(v) for v in getattr(args, key)]
    model = load(repo)
    if args.command == "revise":
        if not any(row["id"] == args.target for row in model["nodes"]):
            raise ValueError("unknown revision target: " + args.target)
        parents.insert(0, {"kind": "revises", "id": args.target})
    lang = args.lang or model["lang"]
    headings = EN_SECTIONS if lang == "en" else SECTIONS
    body = "\n\n".join("## " + title + "\n\n" + getattr(args, field).strip() for field, title in headings.items())
    meta["lang"] = lang
    text = "```research-node\n" + encoded(meta, True) + "\n```\n\n" + body.rstrip() + "\n"
    validate(load(repo, proposed={path: text}))
    ensure_config(repo, lang=lang)
    write_file(path, text, create=True)
    return {"id": args.id, "path": str(path), "digest": canonical_digest(path)}


def canonical_digest(path):
    return file_digest(Path(path))


def parse_link(value):
    kind, sep, parent = value.partition(":")
    if not sep or kind not in KINDS or not ID.fullmatch(parent):
        raise ValueError("use kind:predecessor-id")
    return {"kind": kind, "id": parent}


def metric(value):
    name, sep, rest = value.partition("=")
    file, mark, pointer = rest.partition("#")
    if not (name.strip() and sep and file and mark):
        raise ValueError("use --metric 'name=results/summary.json#/field'")
    return {"name": name.strip(), "file": file, "pointer": pointer}


def claim(value):
    return json.loads(value) if value.lstrip().startswith(("{", '"')) else value


def replace_sections(body, edits, lang, newline):
    """Keep all untouched spans verbatim, including fences within edited sections."""
    lines = body.splitlines(keepends=True)
    headings, protected = [], set()
    fence = ""
    for i, line in enumerate(lines):
        if fence:
            protected.add(i)
            if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line.strip()):
                fence = ""
            continue
        mark = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if mark:
            fence = mark[1]
            protected.add(i)
        elif re.match(r"^ {0,3}#{1,6}[ \t]+", line):
            name = re.sub(r"\s+#+\s*$", "", line.lstrip(" #").strip()).casefold()
            headings.append((i, ALIASES.get(name)))
    names = EN_SECTIONS if lang == "en" else SECTIONS
    for key in edits:
        if sum(field == key for _, field in headings) > 1:
            raise ValueError("duplicate section heading: " + key)
        if not isinstance(edits[key], str):
            raise ValueError("expected section text: " + key)
    end = len(lines)
    for index, key in reversed(headings):
        if key in edits:
            code = [lines[i] for i in range(index + 1, end) if i in protected]
            value = edits.pop(key).strip().replace("\r\n", "\n").replace("\n", newline)
            lines[index + 1:end] = [newline, value, newline * 2] + code
        end = index
    result = "".join(lines)
    for key, value in edits.items():
        if fence:
            raise ValueError("cannot append section after unclosed fence")
        result += newline * 2 + "## " + names[key] + newline * 2 + value.strip() + newline
    return result


def update_record(repo, args, before, patch):
    bom = "\ufeff" if before.startswith("\ufeff") else ""
    text = before[len(bom):]
    match = HEADER.match(text)
    if not match:
        raise ValueError("missing native research-node block")
    meta = json.loads(match[1])
    if meta.get("id") != args.id or "id" in patch:
        raise ValueError("cannot change node id")
    edits = patch.pop("sections", {})
    if not isinstance(edits, dict) or edits.keys() - SECTIONS.keys():
        raise ValueError("invalid section patch")
    for key in SECTIONS:
        if key in patch:
            edits[key] = patch.pop(key)
        if getattr(args, key) is not None:
            edits[key] = getattr(args, key)
    meta.update(patch)
    for key in ("title", "stage", "status", "outcome", "ref"):
        if getattr(args, key) is not None:
            meta["revision" if key == "ref" else key] = getattr(args, key)
    for key, values in (("held", args.add_held), ("retracted", args.add_retracted)):
        if values:
            meta.setdefault(key, []).extend(claim(v) for v in values)
    if args.metric:
        meta.setdefault("watch_metrics", []).extend(metric(v) for v in args.metric)
    if args.remove_link or args.add_link:
        parents = meta.setdefault("parents", [])
        for value in args.remove_link:
            edge = parse_link(value) if ":" in value else {"id": value}
            parents[:] = [p for p in parents if not edge.items() <= p.items()]
        parents.extend(parse_link(v) for v in args.add_link)
    if args.remove_source or args.add_source or args.pin:
        values = meta.setdefault("sources", [])
        values[:] = [v for v in values if (v["path"] if isinstance(v, dict) else v) not in args.remove_source]
        values.extend(args.add_source)
        if args.pin:
            if not args.add_source and meta.get("report"):
                meta["report"] = pin(repo, meta["report"])
            if not values and not meta.get("report"):
                raise ValueError("--pin requires sources")
            start = len(values) - len(args.add_source) if args.add_source else 0
            for i in range(start, len(values)):
                values[i] = pin(repo, values[i])
    newline = "\r\n" if "\r\n" in match[0] else "\n"
    header = encoded(meta, True).replace("\n", newline)
    body = text[match.end():]
    if edits:
        lang = meta.get("lang") or ("en" if re.search(r"^## Observation\s*$", body, re.M) else "zh")
        body = replace_sections(body, edits, lang, newline)
    return bom + text[:match.start(1)] + header + text[match.end(1):match.end()] + body


def merge_landscape(data, patch):
    groups = {"branches": ("id",), "entries": ("id",), "links": ("from", "to", "kind")}
    if "from" in patch:
        patch = {"links": [patch]}
    elif "id" in patch:
        patch = {"entries" if "branch" in patch or "type" in patch else "branches": [patch]}
    elif len(patch) == 1 and next(iter(patch)) in ("branch", "entry", "link"):
        key, row = next(iter(patch.items()))
        plural = {"branch": "branches", "entry": "entries", "link": "links"}
        patch = {plural[key]: [row]}
    if patch.keys() - groups.keys() - {"version"} or not patch.keys() & groups.keys():
        raise ValueError("expected landscape patch")
    if "version" in patch:
        data["version"] = patch["version"]
    for key, keys in groups.items():
        if key not in patch:
            continue
        if not isinstance(patch[key], list):
            raise ValueError("expected list for " + key)
        rows = data.setdefault(key, [])
        existing = {tuple(r[k] for k in keys): r for r in rows}
        seen = set()
        for row in patch[key]:
            identity = tuple(row[k] for k in keys)
            if identity in seen:
                raise ValueError("duplicate landscape patch item")
            seen.add(identity)
            if identity in existing:
                existing[identity].update(row)
            else:
                rows.append(row)
    return data


def checked_root(repo):
    root = repo / ".research-tree"
    if any(p.is_symlink() for p in (root, root / "nodes", root / "project.json", root / "landscape.json")):
        raise ValueError("symlinks are not supported for project metadata")
    return root


def show(repo, command):
    path = checked_root(repo) / (command + ".json")
    if command == "landscape":
        model = load(repo)
        validate(model)
        value = model["landscape"]
    else:
        value = obj(path) if path.exists() else {}
    return {command: value, "digest": canonical_digest(path) if path.exists() else None}


def read_patch(args):
    name = {"update": "patch", "project": "governance", "landscape": "input"}[args.command]
    path = getattr(args, name)
    if path is None:
        return {}
    value = json.load(sys.stdin) if path == "-" else obj(Path(path))
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def mutate(repo, args):
    root = checked_root(repo)
    create = args.command in ("add", "revise")
    patch = {} if create else read_patch(args)
    with render_lock(root / "mutate.lock"):
        checked_root(repo)
        if create:
            return add_node(repo, args)
        local = root / "local"
        ledger = local / "requests.json"
        if local.is_symlink() or ledger.is_symlink() or (local / ".gitignore").is_symlink():
            raise ValueError("invalid request ledger")
        if args.command == "update":
            if not ID.fullmatch(args.id):
                raise ValueError("invalid node id")
            path = root / "nodes" / (args.id + ".md")
            if path.is_symlink() or not path.is_file():
                raise ValueError("update requires a native editable record: " + args.id)
        else:
            path = root / (args.command + ".json")
        if args.request_id is not None:
            if not args.request_id.strip():
                raise ValueError("empty request-id")
            params = {k: v for k, v in vars(args).items() if k not in
                      ("repo", "briefs", "json", "patch", "governance", "input", "request_id")}
            params["payload"] = patch if args.command != "project" or args.governance is not None else None
            signature = hashlib.sha256(encoded(params).encode()).hexdigest()
            history = obj(ledger) if ledger.exists() else []
            if not isinstance(history, list):
                raise ValueError("invalid request ledger")
            for item in history:
                if item["id"] == args.request_id:
                    if item["signature"] != signature:
                        raise ValueError("request-id conflict")
                    return item["result"]
        current = canonical_digest(path) if path.exists() else None
        if args.if_match is not None and current != args.if_match:
            return {"conflict": True, "error": "conflict", "expected": args.if_match, "actual": current}
        before = path.read_bytes().decode("utf-8") if current else ""
        if args.command == "update":
            after = update_record(repo, args, before, patch)
            proposed = after.lstrip("\ufeff").replace("\r\n", "\n")
        else:
            proposed = json.loads(before) if current else {"version": 1}
            if args.command == "project":
                for key in ("title", "question", "summary", "next", "focus"):
                    if getattr(args, key) is not None:
                        proposed[key] = getattr(args, key)
                if args.governance is not None:
                    proposed["governance"] = patch
            else:
                if not current:
                    proposed.update(branches=[], entries=[], links=[])
                merge_landscape(proposed, patch)
            after = encoded(proposed, True) + "\n"
        model = load(repo, proposed={path: proposed})
        warnings = validate(model)
        new = hashlib.sha256(after.encode()).hexdigest()
        result = {"path": str(path), "old_digest": current, "digest": new, "new_digest": new,
                  "dry_run": args.dry_run, "warnings": warnings}
        if args.command == "update":
            result["id"] = args.id
        if args.dry_run:
            result["diff"] = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                                          fromfile=str(path), tofile=str(path)))
            return result
        if args.request_id:
            local.mkdir(parents=True, exist_ok=True)
            ignore = local / ".gitignore"
            if not ignore.exists():
                write_file(ignore, "*\n", create=True)
        actual = canonical_digest(path) if path.exists() else None
        if actual != current:
            return {"conflict": True, "error": "conflict", "expected": current, "actual": actual}
        write_file(path, after, create=current is None)
        if args.request_id:
            history.append({"id": args.request_id, "signature": signature, "result": result})
            write_file(ledger, encoded(history[-200:]))
        return result
