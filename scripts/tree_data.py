"""Read versioned research records and build a repository-relative graph."""
import hashlib
import json
import math
import operator
import os
import re
import subprocess
from collections import deque
from pathlib import Path
from urllib.parse import quote, urlsplit

STATUSES = ("planned", "running", "completed", "failed", "blocked", "paused", "unreviewed")
OUTCOMES = ("supported", "negative", "mixed", "inconclusive", "unassessed")
KINDS = ("follows", "branches", "tests", "replicates", "revises", "merges")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,109}\Z")
SECTIONS = {"question": "研究问题", "observation": "观察结果", "reason": "原因与解释",
            "issue": "未解问题", "lesson": "研究经验", "decision": "决定与下一步"}
EN_SECTIONS = dict(zip(SECTIONS, ("Question", "Observation", "Explanation", "Open questions", "Lessons learned", "Decision")))
ALIASES = {
    "研究问题": "question", "问题": "question", "question": "question",
    "观察结果": "observation", "观察": "observation", "observation": "observation",
    "原因与解释": "reason", "原因": "reason", "explanation": "reason", "diagnosis": "reason",
    "决定与下一步": "decision", "决定": "decision", "decision": "decision", "next step": "decision",
    "未解问题": "issue", "open questions": "issue", "open issues": "issue",
    "研究经验": "lesson", "lessons": "lesson", "lessons learned": "lesson",
}
DEFAULT_GLOBS = ["reports/nodes/*.md", "reports/*.md", "prereg/*.md", "protocols/*.md",
                 "experiments/*/[Rr][Ee][Pp][Oo][Rr][Tt].[Mm][Dd]", "results/*/summary.json", "runs/*/summary.json"]
BACKFILL_GLOBS = ["*.md", "*.rst", "*.ipynb", "notes/**/*.md", "docs/**/*.md", "research/**/*.md",
                  "experiments/*/*.ipynb", "paper/main.tex", "paper/*.pdf"]
REPORT_LIMIT = 96 * 1024
METRIC_LIMIT = 2 * 1024 * 1024
HEADER = re.compile(r"\A```research-node\s*\n(.*?)\n```[ \t]*\r?\n?", re.S)


def obj(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError("{}: {}".format(path, exc)) from exc


def text_preview(path):
    with path.open("rb") as stream:
        data = stream.read(REPORT_LIMIT + 1)
    return data[:REPORT_LIMIT].decode("utf-8-sig", errors="replace"), len(data) > REPORT_LIMIT


def git(repo, *args):
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, check=False)
    except FileNotFoundError:
        return ""
    return result.stdout.decode("utf-8", errors="replace").strip() if result.returncode == 0 else ""


def safe_source(repo, base, value, label=""):
    if isinstance(value, dict):
        if not isinstance(value.get("path"), str) or not isinstance(value.get("label", ""), str):
            raise ValueError("source needs a path and optional label")
        source = safe_source(repo, base, value["path"], value.get("label", label))
        if "sha256" in value:
            if source.get("external") or not isinstance(value["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", value["sha256"]):
                raise ValueError("expected lowercase SHA-256 for local source")
            source["expected_sha256"] = value["sha256"]
        return source
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError("empty or invalid source reference")
    ref = value.strip()
    uri = urlsplit(ref)
    if uri.scheme in ("http", "https") and uri.hostname and not uri.username and not uri.password:
        return {"ref": ref, "label": label or ref, "external": True}
    if uri.scheme or uri.netloc or "\\" in ref or Path(ref).is_absolute():
        raise ValueError("use a repository-relative path or HTTP(S) source: " + ref)
    file_part, _, fragment = ref.partition("#")
    path = (base / file_part).resolve()
    try:
        name = path.relative_to(repo).as_posix()
    except ValueError:
        raise ValueError("source outside the research repository: " + ref)
    return {"ref": name, "label": label or name, "fragment": fragment, "exists": path.is_file()}


def local_url(source, root, output_dir):
    if source.get("external"):
        return source["ref"]
    path = root / source["ref"]
    if path.drive.casefold() != output_dir.drive.casefold():
        # A link between Windows volumes would embed the absolute private path.
        return None
    url = quote(Path(os.path.relpath(path, output_dir)).as_posix(), safe="/")
    if source.get("fragment"):
        url += "#" + quote(source["fragment"], safe="-_.")
    return url


def sections(body):
    fields = {}
    key = None
    in_code = False
    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and re.match(r"^#{1,6} ", line):
            key = ALIASES.get(line.lstrip("# ").strip().casefold())
        elif key:
            fields.setdefault(key, []).append(line)
    return {k: "\n".join(lines).strip() for k, lines in fields.items()}


def new_node(node_id, title):
    if not isinstance(node_id, str) or not ID.fullmatch(node_id):
        raise ValueError("invalid node id: " + str(node_id))
    if not isinstance(title, str) or not title.strip():
        raise ValueError(node_id + ": missing title")
    return dict(id=node_id, title=title.strip(), stage="", status="unreviewed", outcome="unassessed",
                question="", observation="", reason="", issue="", lesson="", decision="", parents=[], sources=[], metrics=[],
                revision="", report=None, brief="", truncated=False, original="", level="", origin="",
                progress=None, monitor_warnings=[], short_label="", brief_kind="report")


def attach_report(node, repo, src):
    node["report"] = src
    if src.get("external") or not src.get("exists"):
        return
    path = repo / src["ref"]
    if path.is_file() and path.suffix.lower() in (".md", ".markdown", ".txt", ".rst"):
        node["brief"], node["truncated"] = text_preview(path)
        if node["truncated"]:
            stat = path.stat()
            node["report_version"] = (hashlib.sha256(path.read_bytes()).hexdigest() if stat.st_size <= METRIC_LIMIT
                                      else "{}:{}".format(stat.st_size, stat.st_mtime_ns))


def read_claims(repo, node, meta):
    from landscape import items, sources, strings
    for key, optional in (("held", ("id", "scope")), ("retracted", ("target", "reason"))):
        rows = []
        for value in items(meta, key):
            row = {"text": value} if isinstance(value, str) else value
            strings(row, ("text",), optional)
            rows.append(dict(row, sources=sources(repo, row)))
        if rows:
            node[key] = rows
    if "acceptance" in meta:
        row = meta["acceptance"]
        strings(row, ("state",), ("revision", "scope"))
        if row["state"] not in ("pending", "accepted", "rejected", "stale", "unknown"):
            raise ValueError("invalid acceptance state")
        node["acceptance"] = dict(row, sources=sources(repo, row))


def claim_sources(node):
    for row in (*node.get("held", []), *node.get("retracted", []), node.get("acceptance") or {}):
        yield from row.get("sources", [])


def node_sources(node):
    return node["sources"] + ([node["report"]] if node["report"] else []) + list(claim_sources(node))


def read_native(repo, path, text=None):
    if path.is_symlink() or repo not in path.resolve().parents:
        raise ValueError("node file must be inside the repository: " + str(path))
    if text is None:
        text = path.read_text(encoding="utf-8-sig")
    match = HEADER.match(text)
    if not match:
        raise ValueError(str(path) + ": missing research-node metadata block")
    meta = json.loads(match.group(1))
    if not isinstance(meta, dict) or not isinstance(meta.get("sources", []), list) or not isinstance(meta.get("parents", []), list):
        raise ValueError(str(path) + ": expected a node object with source and parent lists")
    node = new_node(meta["id"], meta["title"])
    if path.stem != node["id"]:
        raise ValueError(str(path) + ": filename must match node id")
    for key in ("stage", "status", "outcome", "parents", "revision", "metrics", "level"):
        if key in meta:
            node[key] = meta[key]
    body = text[match.end():]
    node["record_lang"] = meta.get("lang") or ("en" if re.search(r"^## Observation\s*$", body, re.M) else "zh")
    node.update(sections(body))
    node["origin"] = "record"
    node["sources"] = [safe_source(repo, repo, s) for s in meta.get("sources", [])]
    node["declared_sources"] = [s["ref"] for s in node["sources"]]
    if meta.get("report"):
        attach_report(node, repo, safe_source(repo, repo, meta["report"]))
        node["sources"].insert(0, safe_source(repo, repo, path.relative_to(repo).as_posix(), "节点记录"))
    else:
        node["report"] = safe_source(repo, repo, path.relative_to(repo).as_posix())
        body = text[match.end():].strip()
        node["brief"], node["truncated"] = body[:REPORT_LIMIT], len(body) > REPORT_LIMIT
    read_claims(repo, node, meta)
    read_progress(node, repo, meta)
    return node


def glob_inside(repo, pattern):
    if not isinstance(pattern, str) or not pattern or Path(pattern).is_absolute() or ".." in Path(pattern).parts or "\\" in pattern:
        raise ValueError("invalid repository glob: " + str(pattern))
    for path in repo.glob(pattern):
        if path.is_file() and not path.is_symlink() and repo in path.resolve().parents:
            yield path


def json_scalar(value, pointer):
    if not isinstance(pointer, str) or (pointer and not pointer.startswith("/")) or re.search("~(?![01])", pointer):
        raise ValueError("invalid JSON pointer")
    for part in pointer.split("/")[1:]:
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not re.fullmatch(r"0|[1-9]\d*", key):
                raise ValueError("invalid JSON array index")
            value = value[int(key)]
        else:
            value = value[key]
    if isinstance(value, (list, dict)):
        raise ValueError("metric must be scalar")
    json.dumps(value, allow_nan=False)
    return value


def numeric(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def verify_bound_metrics(node, repo):
    """Use only explicitly pinned sources. Hash and read the same bytes."""
    for metric in node.get("static_metrics", node["metrics"]):
        if not isinstance(metric, dict) or "binding" not in metric:
            continue
        binding = metric["binding"]
        if not isinstance(binding, dict) or not isinstance(binding.get("file"), str):
            raise ValueError("metric binding needs file and pointer")
        ref = binding["file"]
        expected = {s["expected_sha256"] for s in node["sources"]
                    if s["ref"] == ref and s.get("expected_sha256")}
        label = str(metric.get("name")) + " · " + ref + "#" + str(binding.get("pointer", ""))
        try:
            if len(expected) != 1 or ref.startswith(".research-tree/nodes/"):
                raise ValueError("expected exactly one pinned source")
            path = (repo / ref).resolve()
            path.relative_to(repo)
            with path.open("rb") as f:
                raw = f.read(METRIC_LIMIT + 1)
            if len(raw) > METRIC_LIMIT or hashlib.sha256(raw).hexdigest() not in expected:
                raise ValueError("oversized or changed source")
            actual = json_scalar(json.loads(raw.decode("utf-8-sig")), binding["pointer"])
            if not numeric(actual) or not numeric(metric["value"]) or actual != metric["value"]:
                node["monitor_warnings"].append("metric mismatch · " + label)
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            node["monitor_warnings"].append("unverified metric binding · " + label)


def verify_gate_rules(model, by_id, warnings):
    ops = {"<=": operator.le, "<": operator.lt, ">=": operator.ge, ">": operator.gt, "==": operator.eq}
    for gate in model["governance"].get("gates", []):
        if "test" not in gate:
            continue
        rule = gate["test"]
        if (not isinstance(rule, dict) or not numeric(rule.get("threshold"))
                or rule.get("op") not in ops or rule.get("node") not in gate.get("nodes", [])
                or not all(isinstance(rule.get(k), str) and rule[k].strip() for k in ("name", "unit", "protocol", "scope"))):
            raise ValueError("invalid numeric gate test: " + gate["id"])
        node = by_id[rule["node"]]
        matches = [m for m in node["metrics"] if all(m.get(k) == rule[k] for k in ("name", "unit", "protocol", "scope"))]
        if len(matches) != 1 or not matches[0].get("binding") or not numeric(matches[0]["value"]) or node["monitor_warnings"]:
            warnings.append(node["id"] + " · unverified gate · " + gate["id"])
            continue
        value = matches[0]["value"]
        passed = ops[rule["op"]](value, rule["threshold"])
        if gate["state"] in ("passed", "failed") and passed != (gate["state"] == "passed"):
            warnings.append(node["id"] + " · gate mismatch · " + gate["id"] + " · " +
                            "{} {} {} {}".format(value, rule["op"], rule["threshold"], rule["unit"]))


def read_progress(node, repo, meta):
    if meta.get("progress"):
        spec = meta["progress"]
        total = spec.get("expected")
        if total is not None and (type(total) is not int or total < 1):
            raise ValueError("expected file count must be positive")
        count = sum(1 for _ in glob_inside(repo, spec["glob"]))
        node["progress"] = {"glob": spec["glob"], "expected": total, "count": count}
    if not isinstance(meta.get("watch_metrics", []), list):
        raise ValueError("watch_metrics must be a list")
    if meta.get("watch_metrics"):
        node["static_metrics"] = list(node["metrics"])
        node["live_sources"] = []
    for watch in meta.get("watch_metrics", []):
        src = safe_source(repo, repo, watch["file"])
        pointer = watch["pointer"]
        if src.get("external") or not isinstance(pointer, str) or (pointer and not pointer.startswith("/")):
            raise ValueError("metric requires a local JSON file and a JSON pointer")
        try:
            path = repo / src["ref"]
            if path.stat().st_size > METRIC_LIMIT:
                raise ValueError("请指向小于 2 MiB 的指标汇总")
            value = json_scalar(obj(path), pointer)
        except (OSError, ValueError, IndexError, KeyError, TypeError):
            value = "暂无可读取数值"
            node["monitor_warnings"].append("指标暂不可读取 " + src["ref"] + "#" + pointer)
        node["metrics"].append({"name": watch["name"], "value": value, "scope": src["ref"] + "#" + pointer,
                                **{k: watch[k] for k in ("unit", "protocol") if k in watch}})
        node["live_sources"].append(src["ref"])
        if not any(s["ref"] == src["ref"] for s in node["sources"]):
            node["sources"].append(src)


def read_catalog(repo, path):
    data = obj(path)
    stages = {s["id"]: s.get("label", s["id"]) for s in data.get("stages", [])}
    nodes = {}
    states = {"passed": "completed", "negative": "completed", "diagnostic": "completed",
              "in_progress": "running", "running": "running", "paused": "paused", "candidate": "planned"}
    for row in data["nodes"]:
        n = new_node(row["id"], row["title"])
        if n["id"] in nodes:
            raise ValueError("duplicate catalog id: " + n["id"])
        original = row.get("status", "")
        n.update(stage=stages.get(row.get("stage_id"), row.get("stage_id", "")), short_label=row.get("short_label", ""),
                 original=original, status=states.get(original, "unreviewed"), origin="catalog",
                 outcome="negative" if original == "negative" else "unassessed",
                 question=row.get("competing_hypotheses", ""), reason=row.get("diagnosis", ""),
                 level=row.get("evidence_level", ""), metrics=row.get("metrics", []),
                 revision=" · ".join(filter(None, [row.get("git_tag"), row.get("local_sha")])))
        for entry in row.get("artifacts", []):
            n["sources"].append(safe_source(repo, path.parent, entry["path"], entry.get("label", "")))
        if row.get("github_url"):
            n["sources"].append(safe_source(repo, path.parent, row["github_url"], "Git 快照"))
        if row.get("report_path"):
            attach_report(n, repo, safe_source(repo, path.parent, row["report_path"]))
            for key, value in sections(n["brief"]).items():
                if not n[key]:
                    n[key] = value
        nodes[n["id"]] = n
    for edge in data.get("edges", []):
        if edge["to"] not in nodes:
            raise ValueError("unknown catalog edge destination: " + edge["to"])
        nodes[edge["to"]]["parents"].append({"id": edge["from"], "kind": "follows"})
    return data.get("project", {}), list(nodes.values())


def candidate_id(key):
    return "auto-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:14]


def file_candidate(repo, path):
    ref = path.relative_to(repo).as_posix()
    n = new_node(candidate_id(ref), ref)
    n.update(origin="discovered", stage="待整理")
    src = safe_source(repo, repo, ref)
    if path.suffix.lower() in (".md", ".markdown", ".txt", ".rst"):
        attach_report(n, repo, src)
        head = re.search(r"^#\s+(.+)$", n["brief"], re.M)
        n["title"] = head.group(1).strip() if head else path.stem
        entry = re.search(r"^[-*]\s+\*\*(?:Node ID|节点 ID)\*\*\s*[:：]\s*`([^`\s]+)`\s*$", n["brief"], re.I | re.M)
        if entry and ID.fullmatch(entry[1]):
            n["id"] = entry[1]
        commit = re.search(r"^[-*]\s+\*\*(?:Source Commit at Run|运行时提交)\*\*\s*[:：]\s*`([0-9a-f]{7,64})`\s*$", n["brief"], re.I | re.M)
        if commit:
            n["revision"] = commit[1]
        n.update(sections(n["brief"]))
    else:
        n["sources"].append(src)
    return n


def repo_candidates(repo, config, covered, curated):
    nodes = []
    defaults = ["reports/nodes/*.md"] if curated else DEFAULT_GLOBS + BACKFILL_GLOBS
    patterns = config.get("report_globs", defaults)
    paths = set()
    for pattern in patterns:
        paths.update(glob_inside(repo, pattern))
    for path in sorted(paths):
        rel = path.relative_to(repo)
        if "report_globs" not in config and (path.name.upper() in (
                "AGENTS.MD", "CLAUDE.MD", "GEMINI.MD", "SKILL.MD", "CONTRIBUTING.MD", "CODE_OF_CONDUCT.MD",
                "LICENSE.MD", "SECURITY.MD") or (path.name.upper() == "README.MD" and path.parent != repo)):
            continue
        if not any(part.startswith(".") for part in rel.parts) and rel.as_posix() not in covered:
            nodes.append(file_candidate(repo, path))
    tag_patterns = config.get("tag_globs", [] if curated else ["node/*", "milestone/*", "exp/*"])
    if tag_patterns:
        nested = bool(git(repo, "rev-parse", "--show-prefix"))
        for tag in git(repo, "tag", "--list", *tag_patterns).splitlines():
            if tag in covered:
                continue
            if nested and not git(repo, "diff-tree", "--root", "-r", "-m", "--name-only", "--no-commit-id",
                                  "refs/tags/" + tag + "^{commit}", "--", "."):
                continue
            n = new_node(candidate_id("tag:" + tag), tag)
            n.update(revision=tag, origin="git", stage="待整理", observation=git(repo, "log", "-1", "--format=%s", "refs/tags/" + tag))
            nodes.append(n)
    return nodes


def git_nodes(repo, limit):
    """Only real parent IDs within the visible window. Never infer merges from dates."""
    if type(limit) is not int or not 1 <= limit <= 5000:
        raise ValueError("git_commits must be between 1 and 5000")
    if git(repo, "rev-parse", "--show-prefix") or not git(repo, "rev-parse", "--show-toplevel"):
        raise ValueError("Git history needs the top level of a local checkout")
    rows = git(repo, "log", "--branches", "--remotes", "HEAD", "--topo-order", "--no-show-signature", "-n", str(limit),
               "--format=%H%x09%P%x09%as%x09%D%x09%s").splitlines()
    if not rows:
        raise ValueError("no commits reachable from local branches and HEAD")
    records = [row.split("\t", 4) for row in reversed(rows)]
    if len(records[0]) < 5:
        records[0].extend([""] * (5 - len(records[0])))
    included = {row[0] for row in records}
    for revision, parents, date, refs, subject in records:
        node = new_node("git-" + revision, subject.strip() or revision[:12])
        upstream = parents.split()
        node.update(revision=revision, stage=date, origin="git", original=refs,
                    omitted_parents=[p for p in upstream if p not in included],
                    parents=[dict(id="git-" + p, kind="merges" if len(upstream) > 1 else "follows")
                             for p in upstream if p in included])
        yield node


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load(repo, git_limit=None, proposed=None):
    """Overlay one proposed metadata edit in memory for pre-publication validation."""
    from landscape import governance, layer_rows, read_landscape
    proposed = proposed or {}
    location = repo / ".research-tree"
    cp = location / "project.json"
    if any(p.is_symlink() for p in (location, cp, location / "nodes", location / "briefs")):
        raise ValueError("symlinks are not supported for project metadata")
    config = proposed[cp] if cp in proposed else (obj(cp) if cp.is_file() else {})
    if not isinstance(config, dict) or config.get("version", 1) != 1:
        raise ValueError("unsupported research-tree project format")
    git_limit = config.get("git_commits") if git_limit is None else git_limit
    catalog_name = config.get("catalog", "dashboard/research_tree.json")
    catalog = None
    if catalog_name:
        src = safe_source(repo, repo, catalog_name)
        if src.get("external"):
            raise ValueError("catalog must be inside the repository")
        path = repo / src["ref"]
        if path.is_file():
            catalog = path
        elif "catalog" in config:
            raise ValueError("configured catalog is missing: " + catalog_name)
    project, nodes = read_catalog(repo, catalog) if catalog else ({}, [])
    folder = location / "nodes"
    native = set(folder.glob("*.md"))
    native.update(path for path in proposed if path.parent == folder)
    nodes.extend(read_native(repo, path, proposed.get(path)) for path in sorted(native))
    if git_limit is not None:
        nodes.extend(git_nodes(repo, git_limit))
    covered = {s["ref"] for n in nodes for s in n["sources"] + ([n["report"]] if n["report"] else [])}
    covered.update(n["revision"].split(" · ")[0] for n in nodes if n["revision"])
    if config.get("discover", True) and git_limit is None:
        additions = repo_candidates(repo, config, covered, bool(catalog))
        known = {n["id"] for n in nodes}
        nodes.extend(n for n in additions if n["id"] not in known)
        if not nodes:
            last = git(repo, "log", "-1", "--format=%H", "--", ".")
            refs = {"git-" + last} if last else set()
        else:
            present = {n["id"] for n in nodes}
            refs = {edge["id"] for n in nodes for edge in n["parents"] if isinstance(edge, dict)
                    and isinstance(edge.get("id"), str) and edge["id"] not in present
                    and re.fullmatch(r"git-(?:[0-9a-f]{40}|[0-9a-f]{64})", edge["id"])}
        for node_id in sorted(refs):
            revision = node_id[4:]
            title = git(repo, "show", "-s", "--format=%s", revision)
            if title:
                n = new_node(node_id, title)
                n.update(revision=revision, stage="待整理", origin="git")
                nodes.append(n)
    landscape = location / "landscape.json"
    layers = {"landscape": read_landscape(repo, landscape, proposed.get(landscape)),
              "governance": governance(repo, config.get("governance", {}))}
    hashes = {}
    for row in layer_rows(layers):
        for src in row["sources"]:
            ref = src["ref"]
            if src.get("exists") and src.get("expected_sha256"):
                if ref not in hashes:
                    hashes[ref] = file_digest(repo / ref)
                src["sha256"] = hashes[ref]
    for n in nodes:
        progress = n["progress"] or {}
        n["ready_results"] = bool(progress.get("expected") and progress["count"] >= progress["expected"])
        # Confirmed evidence uses file content. Live metrics stay outside the editorial version.
        n["evidence_files"] = {}
        if n["origin"] == "record" and isinstance(n["metrics"], list):
            verify_bound_metrics(n, repo)
        claims = {s["ref"] for s in claim_sources(n)}
        final = n["ready_results"] or n["status"] in ("completed", "failed", "blocked", "unreviewed")
        for src in node_sources(n):
            ref = src["ref"]
            if src.get("external") or not src.get("exists"):
                continue
            if not src.get("expected_sha256") and ref not in claims:
                if ref in n.get("live_sources", []) and not (final and ref in n.get("declared_sources", [])):
                    continue
                if ref.startswith(".research-tree/nodes/") and n["origin"] == "record":
                    continue
            if ref in claims and not src.get("expected_sha256") and ref == ".research-tree/nodes/" + n["id"] + ".md":
                continue
            path = repo / ref
            if path.stat().st_size <= 16 * 1024 * 1024 or src.get("expected_sha256"):
                if ref not in hashes:
                    hashes[ref] = file_digest(path)
                n["evidence_files"][ref] = hashes[ref]
        if not n["brief"]:
            lines = ["## 已归档材料", n["title"]]
            lines.extend(v for v in (n["revision"], n["observation"]) if v)
            lines.extend(s["ref"] for s in n["sources"])
            lines.extend(["## 待核对", "尚无可嵌入的原始报告。可根据上述材料补充观察、解释和决定。"])
            n["brief"] = "\n\n".join(lines)
            n["brief_kind"] = "inventory"
    return {"title": config.get("title") or project.get("title") or repo.name, "lang": config.get("lang", "zh"),
            "question": config.get("question") or project.get("subtitle", ""), "nodes": nodes,
            "focus": config.get("focus", ""), "summary": config.get("summary", ""), "next": config.get("next", ""),
            "git_limit": git_limit, **layers}


def origin_digest(node, legacy=False):
    fields = ("title", "revision", "brief", "report_version", "metrics", "status", "outcome", "original",
              "level", "parents", "sources", "report", *SECTIONS)
    parts = {k: node.get(k) for k in fields}
    if not legacy:
        parts["metrics"] = node.get("static_metrics", parts["metrics"])
        parts["sources"] = [s for s in parts["sources"] if s["ref"] not in node.get("live_sources", [])]
    values = [parts[k] for k in fields]
    if not legacy and (node.get("evidence_files") or node.get("ready_results")):
        values.extend((node.get("evidence_files"), node.get("ready_results")))
    if not legacy and (node.get("held") or node.get("retracted") or node.get("acceptance")):
        values.extend(node.get(k) for k in ("held", "retracted", "acceptance"))
    data = json.dumps(values, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def localized(model, repo, lang=None, briefs=None, upgrade=None):
    lang = lang or model["lang"]
    if lang not in ("zh", "en"):
        raise ValueError("project language must be zh or en")
    model["lang"] = lang
    base = briefs if briefs is not None else repo / ".research-tree" / "briefs"
    project_brief = base / lang / "project.json"
    if project_brief.exists() and (project_brief.is_symlink() or base.resolve() not in project_brief.resolve().parents):
        raise ValueError("project briefing must stay inside the selected directory")
    display = obj(project_brief) if project_brief.is_file() else {}
    for key in ("title", "question", "summary", "next", "focus"):
        model[key] = display.get(key, model[key])
    for n in model["nodes"]:
        stamp = n["work_version"] = origin_digest(n)
        old_stamp = origin_digest(n, legacy=True)
        stage = n["stage"]
        n["stage"] = display.get("stages", {}).get(stage, "Unreviewed" if lang == "en" and stage == "待整理" else stage)
        if lang == "en":
            if n["brief_kind"] == "inventory":
                lines = ["## Archived material", n["title"]]
                lines.extend(v for v in (n["revision"], n["observation"]) if v)
                lines.extend(s["ref"] for s in n["sources"])
                lines.extend(["## Pending review", "An original report is still needed to verify observations, explanations and decisions."])
                n["brief"] = "\n\n".join(lines)
            for s in n["sources"]:
                s["label"] = {"节点记录": "Node record", "Git 快照": "Git snapshot"}.get(s["label"], s["label"])
            missing = {w[len("指标暂不可读取 "):] for w in n["monitor_warnings"] if w.startswith("指标暂不可读取 ")}
            for m in n["metrics"]:
                if m.get("scope") in missing and m["value"] == "暂无可读取数值":
                    m["value"] = "No value available"
            n["monitor_warnings"] = ["Metric temporarily unavailable " + w[len("指标暂不可读取 "):]
                                     if w.startswith("指标暂不可读取 ") else w for w in n["monitor_warnings"]]
        n["brief_state"] = ""
        path = base / lang / (n["id"] + ".md")
        if not path.exists():
            continue
        if path.is_symlink() or base.resolve() not in path.resolve().parents:
            raise ValueError("brief must stay within its directory: " + str(path))
        body = path.read_text(encoding="utf-8-sig")
        saved = re.search(r"^<!-- research-tree-origin(-v2)?: ([0-9a-f]{64}) -->$", body, re.M)
        n["brief_state"] = "current" if saved and saved[2] == (stamp if saved[1] else old_stamp) else "review"
        if upgrade and saved and not saved[1] and n["brief_state"] == "current":
            upgrade(path, body[:saved.start()] + "<!-- research-tree-origin-v2: " + stamp + " -->" + body[saved.end():])
        heading = re.search(r"^# (.+)$", body, re.M)
        if heading:
            n["title"] = heading[1].strip()
            n["short_label"] = n["title"]
        for k, v in sections(body).items():
            if v:
                n[k] = v
    return model


def withdrawal_index(nodes, warnings=None, en=False):
    """Index exact, unique claim references. Never infer a withdrawal from chronology."""
    counts, result = {}, {}
    for n in nodes:
        for row in n.get("held", []):
            key = row.get("id")
            if key is None:
                continue
            ref = n["id"] + "#" + key
            counts[ref] = counts.get(ref, 0) + 1
            if warnings is not None and (not ID.fullmatch(key) or counts[ref] == 2):
                warnings.append(n["id"] + (" · Invalid or duplicate claim ID " if en else
                                           " · 无效或重复的主张 ID ") + ref)
    for n in nodes:
        for row in n.get("retracted", []):
            ref = row.get("target", "")
            if "#" not in ref:
                continue  # Old records can cite a node, without selecting an individual claim.
            if counts.get(ref) != 1 or not ID.fullmatch(ref.partition("#")[2]):
                if warnings is not None:
                    warnings.append(n["id"] + (" · Unknown or ambiguous claim " if en else
                                               " · 撤回目标不存在或不唯一 ") + ref)
                continue
            result.setdefault(ref, []).append({"by": n["id"], "reason": row.get("reason", "")})
    return result


def validate(model):
    nodes = model["nodes"]
    en = model.get("lang") == "en"
    by_id = {n["id"]: n for n in nodes}
    if not all(isinstance(model.get(k, ""), str) for k in ("title", "question", "focus", "summary", "next")):
        raise ValueError("project text fields must be strings")
    if model.get("focus") and model["focus"] not in by_id:
        raise ValueError("unknown focus node: " + model["focus"])
    if len(by_id) != len(nodes):
        raise ValueError("duplicate node id across records and catalog")
    from landscape import validate_layers
    warnings, children, degrees = [], {k: [] for k in by_id}, {}
    validate_layers(model, by_id, warnings)
    withdrawal_index(nodes, warnings, en)
    for n in nodes:
        i = n["id"]
        for row in n.get("retracted", []):
            target = row.get("target")
            if target and target.partition("#")[0] not in by_id:
                warnings.append(i + (" · Unknown retraction target " if en else " · 未知撤回目标 ") + target)
        acceptance = n.get("acceptance", {})
        if acceptance.get("state") == "accepted" and (not n["revision"].strip() or not acceptance.get("revision", "").strip()):
            warnings.append(i + (" · Accepted without a version pair" if en else " · 已验收但节点或验收记录缺少版本"))
        if (acceptance.get("state") == "accepted" and n["revision"] and "revision" in acceptance
                and acceptance["revision"] != n["revision"]):
            warnings.append(i + (" · Acceptance revision does not match current revision" if en else " · 验收版本与当前版本不一致"))
        warnings.extend(i + " · " + w for w in n["monitor_warnings"])
        if n.get("brief_state") == "review":
            warnings.append(i + (" · Review the briefing against the current source" if en else " · 源记录与简报版本待复核"))
        if n["status"] not in STATUSES or n["outcome"] not in OUTCOMES:
            raise ValueError(i + ": unknown status or outcome")
        if not all(isinstance(n[k], str) for k in (*SECTIONS, "stage", "revision", "level", "short_label")):
            raise ValueError(i + ": brief fields must be strings")
        if not isinstance(n["metrics"], list) or any(not isinstance(m, dict) or not isinstance(m.get("name"), str)
                                                    or "value" not in m for m in n["metrics"]):
            raise ValueError(i + ": metric needs name and value")
        for m in n["metrics"]:
            if not m["name"].strip() or not all(isinstance(m.get(k, ""), str) for k in ("protocol", "unit")):
                raise ValueError(i + ": invalid metric name, unit or protocol")
        if not isinstance(n["parents"], list):
            raise ValueError(i + ": parents must be a list")
        parents = set()
        for edge in n["parents"]:
            p = edge.get("id") if isinstance(edge, dict) else None
            if p not in by_id or edge.get("kind") not in KINDS or p in parents:
                raise ValueError("{}: invalid, missing or repeated predecessor {}".format(i, p))
            parents.add(p)
            children[p].append(i)
        degrees[i] = len(parents)
        for src in node_sources(n):
            if src.get("exists") is False:
                warnings.append(i + (" · Missing file " if en else " · 找不到文件 ") + src["ref"])
            elif src.get("expected_sha256") and n.get("evidence_files", {}).get(src["ref"]) != src["expected_sha256"]:
                warnings.append(i + (" · SHA-256 mismatch " if en else " · 证据摘要不符 ") + src["ref"])
        if n["origin"] == "record" and (n["status"] == "failed" or n["outcome"] == "negative"):
            if not n["observation"] or not n["reason"]:
                warnings.append(i + (" · Record the observed deviation and evidence or uncertainty about its cause" if en
                                     else " · 请记录观察到的偏差及原因的证据或未知之处"))
        if n["origin"] == "record" and n["outcome"] in ("supported", "negative", "mixed") and not any(
                not s["ref"].startswith(".research-tree/nodes/") for s in node_sources(n)):
            warnings.append(i + (" · This finding currently cites only its own record. Add independent evidence when available" if en
                                 else " · 当前结论依据为节点自述，可补充独立证据文件"))
    verify_gate_rules(model, by_id, warnings)
    ready = deque(k for k in by_id if degrees[k] == 0)
    visited = 0
    while ready:
        key = ready.popleft()
        visited += 1
        for child in children[key]:
            degrees[child] -= 1
            if degrees[child] == 0:
                ready.append(child)
    if visited != len(nodes):
        raise ValueError("cycle in research graph: " + ", ".join(k for k, d in degrees.items() if d))
    return warnings
