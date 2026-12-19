"""Read-only project queries, independent of CLI and rendering."""
import json
from collections import deque
from pathlib import Path

from changes import digest
from handoff import handoff_summary, reconcile
from overview import overview
from tree_data import EN_SECTIONS, SECTIONS, load, localized, node_sources, validate, withdrawal_index


def read_handoff_readonly(repo, model, briefs=None):
    rt_dir = briefs.resolve() if briefs else repo / ".research-tree"
    local_dir = rt_dir / "local"
    local_file = local_dir / (model["lang"] + ".json")
    if rt_dir.is_symlink() or local_dir.is_symlink() or local_file.is_symlink() or not local_file.is_file():
        return None
    try:
        ro_state = json.loads(local_file.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        raise ValueError("cannot read handoff state: " + str(local_file)) from exc
    if not isinstance(ro_state, dict):
        raise ValueError("invalid handoff state: " + str(local_file))
    reconcile(ro_state, model)
    return handoff_summary(ro_state, model)


def _model(repo, lang, briefs, git_limit):
    repo = Path(repo).resolve()
    model = localized(load(repo, git_limit), repo, lang, Path(briefs) if briefs else None)
    model["warnings"] = validate(model)
    return model


def inspect_project(repo, lang=None, briefs=None, git_limit=None):
    model = _model(repo, lang, briefs, git_limit)
    diff = read_handoff_readonly(Path(repo).resolve(), model, Path(briefs) if briefs else None) if git_limit is None else None
    return {"version": 1, "overview": overview(model), "model": model, "handoff": diff}


def project_changes(repo, lang=None, briefs=None, git_limit=None):
    data = inspect_project(repo, lang, briefs, git_limit)
    model, diff = data["model"], data["handoff"]
    result = diff if diff and diff["has_checkpoint"] else {
        "has_checkpoint": False, "added": [], "changed": [], "removed": [], "details": {}, "via": {},
        "project_changed": False, "project_fields": [], "acked_at": "", "receipt": None,
        "pending": diff["pending"] if diff else []}
    touched = set(result["changed"] + result["added"])
    records = {n["id"]: {k: n[k] for k in ("title", "status", "outcome")}
               for n in model["nodes"] if n["id"] in touched}
    return {"version": 1, "warnings": model["warnings"], "records": records, **result}


def check_project(repo, lang=None, briefs=None, git_limit=None, strict=False):
    model = _model(repo, lang, briefs, git_limit)
    warnings = model["warnings"]
    if strict:
        for n in model["nodes"]:
            for src in node_sources(n):
                ref = src["ref"]
                if ref.startswith(".research-tree/nodes/") or src.get("exists") is False:
                    continue
                if ref not in n["evidence_files"]:
                    warnings.append(n["id"] + " · no content digest · " + ref)
    return {"version": 1, "node_count": len(model["nodes"]),
            "landscape_count": len((model["landscape"] or {}).get("entries", [])),
            "warnings": warnings, "ok": not (strict and warnings)}


def scan_project(repo, lang=None, briefs=None, git_limit=None):
    model = _model(repo, lang, briefs, git_limit)
    return {"project": model["title"], "nodes": [
        {k: n[k] for k in ("id", "title", "origin", "stage", "status", "outcome", "revision")}
        for n in model["nodes"]], "warnings": model["warnings"]}


def _walk(nodes, edges, root, depth):
    queue = deque([(root, 0)])
    seen = {root}
    rows = {}
    truncated = False
    while queue:
        key, distance = queue.popleft()
        for target, kind in sorted(edges[key]):
            if target in seen:
                if target in rows:
                    rows[target]["relationships"].append({"via": key, "kind": kind})
                continue
            if distance == depth:
                truncated = True
                continue
            seen.add(target)
            queue.append((target, distance + 1))
            rows[target] = {"id": target, "title": nodes[target]["title"], "kind": kind,
                            "distance": distance + 1, "relationships": [{"via": key, "kind": kind}]}
    return list(rows.values()), truncated


def evidence(node, src):
    actual = node["evidence_files"].get(src["ref"])
    expected = src.get("expected_sha256")
    if src.get("external"):
        status = "external"
    elif not src["exists"]:
        status = "missing"
    elif expected:
        status = "verified_pin" if expected == actual else "mismatch"
    else:
        status = "hashed" if actual else "unhashed"
    return dict(src, exists=src.get("exists"), sha256=actual, expected_sha256=expected, status=status)


def explain_node(repo, node_id, depth=2, direction="both", lang=None, briefs=None, git_limit=None):
    if type(depth) is not int or depth < 0 or direction not in ("both", "upstream", "downstream"):
        raise ValueError("invalid traversal depth or direction")
    data = inspect_project(repo, lang, briefs, git_limit)
    model = data["model"]
    nodes = {n["id"]: n for n in model["nodes"]}
    if node_id not in nodes:
        raise ValueError("unknown node: " + node_id)
    node = nodes[node_id]
    withdrawals = withdrawal_index(model["nodes"])
    retained, withdrawn = [], []
    for claim in node.get("held", []):
        hits = withdrawals.get(node_id + "#" + claim.get("id", ""))
        if hits:
            withdrawn.append(dict(claim, withdrawals=hits))
        else:
            retained.append(claim)
    up, down = ({k: [] for k in nodes} for _ in range(2))
    for key, row in nodes.items():
        for edge in row["parents"]:
            up[key].append((edge["id"], edge["kind"]))
            down[edge["id"]].append((key, edge["kind"]))
    result = {
        "version": 1, "id": node_id, "lang": model["lang"],
        "snapshot": (data["handoff"] or {}).get("receipt") or digest(model),
        "record": {k: node[k] for k in ("id", "title", "stage", "status", "outcome", "origin",
                                         "revision", "metrics", "parents", "work_version", *SECTIONS)},
        "held": node.get("held", []), "retracted": node.get("retracted", []), "acceptance": node.get("acceptance"),
        "not_explicitly_withdrawn": retained, "withdrawn_hereafter": withdrawn,
        "evidence": [evidence(node, src) for src in node_sources(node)],
        "gates": [g for g in model["governance"].get("gates", []) if node_id in g.get("nodes", [])],
        "landscape": [e for e in (model["landscape"] or {}).get("entries", []) if node_id in e.get("related_nodes", [])],
        "warnings": [w for w in model["warnings"] if w.startswith(node_id + " · ")],
        "coverage": {"depth": depth, "direction": direction}}
    for side, edges, revision in (("upstream", up, "revises"), ("downstream", down, "revised_by")):
        result[revision] = sorted(k for k, kind in edges[node_id] if kind == "revises")
        rows, truncated = _walk(nodes, edges, node_id, depth) if direction in ("both", side) else ([], False)
        result[side] = rows
        result["coverage"]["truncated_" + side] = truncated
    return result


def format_explanation_markdown(explanation, lang="zh"):
    en = lang == "en"
    x = explanation
    n = x["record"]
    lines = ["# {} · {}".format(x["id"], n["title"]), "",
             " · ".join(filter(None, (n["status"], n["outcome"], n["revision"])))]
    for key, heading in (EN_SECTIONS if en else SECTIONS).items():
        if n[key]:
            lines.extend(["", "## " + heading, n[key]])

    def group(zh, english, rows):
        lines.extend(["", "## " + (english if en else zh)])
        lines.extend(["- " + row for row in rows] or ["—"])

    group("证据", "Evidence", ("{status} · {ref}".format(**s) for s in x["evidence"]))
    group("修订对象", "Revises", x["revises"])
    group("后续修订", "Revised by", x["revised_by"])
    for key, zh, english in (("held", "保留主张", "Held claims"), ("retracted", "撤回主张", "Retracted claims")):
        rows = x.get("not_explicitly_withdrawn", x[key]) if key == "held" else x[key]
        group(zh, english, (" · ".join(r[k] for k in ("target", "text", "scope", "reason") if r.get(k)) for r in rows))
    if x.get("withdrawn_hereafter"):
        group("已被撤回的历史主张", "Withdrawn historical claims",
              (" · ".join(filter(None, (r["id"], r["text"], hit["by"], hit["reason"])))
               for r in x["withdrawn_hereafter"] for hit in r["withdrawals"]))
    if x["acceptance"]:
        group("验收", "Acceptance", [x["acceptance"]["state"]])
    for side, zh, english in (("upstream", "上游", "Upstream"), ("downstream", "下游待复核", "Downstream review")):
        if x["coverage"]["direction"] in ("both", side):
            group(zh, english, ("{distance} · {kind} · {id} · {title}".format(**r) for r in x[side]))
            if x["coverage"]["truncated_" + side]:
                lines.append("- …")
    group("门槛", "Gates", ("{state} · {title}".format(**g) for g in x["gates"]))
    group("关联文献", "Literature", ("{verified} · {title}".format(**e) for e in x["landscape"]))
    group("待核对", "Warnings", x["warnings"])
    return "\n".join(lines) + "\n"
