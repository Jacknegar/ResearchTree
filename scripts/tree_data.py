"""Read versioned research records and build a repository-relative graph."""
import hashlib
import json
import os
import re
import subprocess
from collections import deque
from pathlib import Path
from urllib.parse import quote, urlsplit

STATUSES = ("planned", "running", "completed", "failed", "blocked", "paused", "unreviewed")
OUTCOMES = ("supported", "negative", "mixed", "inconclusive", "unassessed")
KINDS = ("follows", "branches", "tests", "replicates", "revises")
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
                 "experiments/*/REPORT.md", "results/*/summary.json", "runs/*/summary.json"]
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
    return {"ref": name, "label": label or name, "fragment": fragment, "exists": path.exists()}


def local_url(source, root, output_dir):
    if source.get("external"):
        return source["ref"]
    path = root / source["ref"]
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


def read_native(repo, path):
    if path.is_symlink() or repo not in path.resolve().parents:
        raise ValueError("node file must be inside the repository: " + str(path))
    text = path.read_text(encoding="utf-8-sig")
    match = HEADER.match(text)
    if not match:
        raise ValueError(str(path) + ": missing research-node metadata block")
    meta = json.loads(match.group(1))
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
    read_progress(node, repo, meta)
    return node


def glob_inside(repo, pattern):
    if not isinstance(pattern, str) or not pattern or Path(pattern).is_absolute() or ".." in Path(pattern).parts or "\\" in pattern:
        raise ValueError("invalid repository glob: " + str(pattern))
    for path in repo.glob(pattern):
        if path.is_file() and not path.is_symlink() and repo in path.resolve().parents:
            yield path


def read_progress(node, repo, meta):
    if meta.get("progress"):
        spec = meta["progress"]
        total = spec.get("expected")
        if total is not None and (type(total) is not int or total < 1):
            raise ValueError("expected file count must be positive")
        count = sum(1 for _ in glob_inside(repo, spec["glob"]))
        node["progress"] = {"glob": spec["glob"], "expected": total, "count": count}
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
            value = obj(path)
            for part in pointer.split("/")[1:]:
                key = part.replace("~1", "/").replace("~0", "~")
                if isinstance(value, list):
                    if not re.fullmatch(r"0|[1-9]\d*", key):
                        raise ValueError("invalid JSON array index")
                    value = value[int(key)]
                else:
                    value = value[key]
            if isinstance(value, (list, dict)):
                raise ValueError("指标须指向一个标量")
            json.dumps(value, allow_nan=False)
        except (OSError, ValueError, IndexError, KeyError, TypeError):
            value = "暂无可读取数值"
            node["monitor_warnings"].append("指标暂不可读取 " + src["ref"] + "#" + pointer)
        node["metrics"].append({"name": watch["name"], "value": value, "scope": src["ref"] + "#" + pointer})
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


def load(repo):
    location = repo / ".research-tree"
    cp = location / "project.json"
    config = obj(cp) if cp.is_file() else {}
    if not isinstance(config, dict) or config.get("version", 1) != 1:
        raise ValueError("unsupported research-tree project format")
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
    native = sorted((location / "nodes").glob("*.md"))
    nodes.extend(read_native(repo, path) for path in native)
    covered = {s["ref"] for n in nodes for s in n["sources"] + ([n["report"]] if n["report"] else [])}
    covered.update(n["revision"].split(" · ")[0] for n in nodes if n["revision"])
    if config.get("discover", True):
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
    hashes = {}
    for n in nodes:
        progress = n["progress"] or {}
        n["ready_results"] = bool(progress.get("expected") and progress["count"] >= progress["expected"])
        # Confirmed evidence uses file content. Live metrics stay outside the editorial version.
        n["evidence_files"] = {}
        final = n["ready_results"] or n["status"] in ("completed", "failed", "blocked", "unreviewed")
        for src in n["sources"]:
            ref = src["ref"]
            if (src.get("external") or not src.get("exists") or (ref in n.get("live_sources", []) and
                    not (final and ref in n.get("declared_sources", [])))
                    or (ref.startswith(".research-tree/nodes/") and n["origin"] == "record")):
                continue
            path = repo / ref
            if not final and path.suffix.lower() in (".csv", ".tsv", ".json"):
                continue
            if path.suffix.lower() in (".csv", ".tsv", ".json", ".md", ".txt", ".yaml", ".yml") and path.is_file() and path.stat().st_size <= METRIC_LIMIT:
                if ref not in hashes:
                    hashes[ref] = hashlib.sha256(path.read_bytes()).hexdigest()
                n["evidence_files"][ref] = hashes[ref]
        if not n["brief"]:
            lines = ["## 已归档材料", n["title"]]
            lines.extend(v for v in (n["revision"], n["observation"]) if v)
            lines.extend(s["ref"] for s in n["sources"])
            lines.extend(["## 待核对", "尚无可嵌入的原始报告。可根据上述材料补充观察、解释和决定。"])
            n["brief"] = "\n\n".join(lines)
            n["brief_kind"] = "inventory"
    return {"title": config.get("title") or project.get("title") or repo.name, "lang": config.get("lang", "zh"),
            "question": config.get("question") or project.get("subtitle", ""), "nodes": nodes}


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
    model["title"] = display.get("title", model["title"])
    model["question"] = display.get("question", model["question"])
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


def validate(model):
    nodes = model["nodes"]
    en = model.get("lang") == "en"
    by_id = {n["id"]: n for n in nodes}
    if len(by_id) != len(nodes):
        raise ValueError("duplicate node id across records and catalog")
    warnings, children, degrees = [], {k: [] for k in by_id}, {}
    for n in nodes:
        i = n["id"]
        warnings.extend(i + " · " + w for w in n["monitor_warnings"])
        if n.get("brief_state") == "review":
            warnings.append(i + (" · Review the briefing against the current source" if en else " · 源记录与简报版本待复核"))
        if n["status"] not in STATUSES or n["outcome"] not in OUTCOMES:
            raise ValueError(i + ": unknown status or outcome")
        if not all(isinstance(n[k], str) for k in (*SECTIONS, "stage", "revision", "level")):
            raise ValueError(i + ": brief fields must be strings")
        if not isinstance(n["metrics"], list) or any(not isinstance(m, dict) or not isinstance(m.get("name"), str)
                                                    or "value" not in m for m in n["metrics"]):
            raise ValueError(i + ": metric needs name and value")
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
        for src in n["sources"] + ([n["report"]] if n["report"] else []):
            if src.get("exists") is False:
                warnings.append(i + (" · Missing file " if en else " · 找不到文件 ") + src["ref"])
        if n["origin"] == "record" and (n["status"] == "failed" or n["outcome"] == "negative"):
            if not n["observation"] or not n["reason"]:
                warnings.append(i + (" · Record the observed deviation and evidence or uncertainty about its cause" if en
                                     else " · 请记录观察到的偏差及原因的证据或未知之处"))
        if n["origin"] == "record" and n["outcome"] in ("supported", "negative", "mixed") and not n["sources"]:
            warnings.append(i + (" · This finding currently cites only its own record. Add independent evidence when available" if en
                                 else " · 当前结论依据为节点自述，可补充独立证据文件"))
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
