"""Shared, deterministic project overview for CLI and offline reader."""
from collections import deque

from changes import ZH


def overview(model):
    nodes = {n["id"]: n for n in model["nodes"]}
    children = {key: [] for key in nodes}
    degree = {}
    for key, node in nodes.items():
        degree[key] = len(node["parents"])
        for edge in node["parents"]:
            children[edge["id"]].append(key)

    # Topology is not chronology. Only an explicit focus can designate a preferred branch.
    queue = deque(key for key in nodes if not degree[key])
    order = []
    while queue:
        key = queue.popleft()
        order.append(key)
        for child in children[key]:
            degree[child] -= 1
            if not degree[child]:
                queue.append(child)
    tips = [k for k in order if not children[k]]
    active = [k for k in order if nodes[k]["status"] in ("running", "blocked")]
    head = next((key for key in order if nodes[key]["origin"] == "git" and
                 any(ref == "HEAD" or ref.startswith("HEAD ->") for ref in nodes[key]["original"].split(", "))), None)
    focus = model["focus"] or next(iter(active), None) or head or (tips[-1] if tips else None)
    current = nodes.get(focus, {})
    en = model["lang"] == "en"
    if not nodes:
        fallback = "No milestones yet" if en else "暂无迭代记录"
    elif model["git_limit"] is not None:
        fallback = ("{} commits across {} visible tips" if en else "本地 {} 次提交，{} 个可见分支终点").format(
            len(nodes), len(tips))
    elif not any(n["parents"] for n in nodes.values()) and len(nodes) > 1 and not model["focus"]:
        fallback = ("{} independent records" if en else "{} 份独立材料，尚未建立关联").format(len(nodes))
    elif active and not model["focus"]:
        fallback = current["title"]
    elif len(tips) > 1 and not model["focus"]:
        fallback = ("{} path tips" if en else "{} 个分支终点").format(len(tips))
    else:
        fallback = current.get("observation") or current["title"]
    info = {
        "focus_source": "explicit" if model["focus"] else ("suggested" if focus else "none"),
        "focus": focus, "order": order, "tips": tips, "active": active,
        "summary": model["summary"] or fallback,
        "next": model["next"] or current.get("decision") or current.get("issue", ""),
        "completed": sum(n["status"] == "completed" for n in nodes.values()),
        "forks": [k for k in order if len(children[k]) > 1],
        "joins": [k for k in order if len(nodes[k]["parents"]) > 1],
        "revisions": [k for k in order if any(e["kind"] == "revises" for e in nodes[k]["parents"])],
        "negative": [k for k in order if nodes[k]["outcome"] == "negative"],
        "failed": [k for k in order if nodes[k]["status"] == "failed"],
        "evidence": len({f for n in nodes.values() for f in n["evidence_files"]}),
        "boundary": sum(bool(n.get("omitted_parents")) for n in nodes.values()),
    }
    # Give a reason for each stop. File order and commit recency do not imply importance.
    reasons = {key: [] for key in order}
    for key in order:
        if not nodes[key]["parents"] and children[key]:
            reasons[key].append("boundary" if nodes[key].get("omitted_parents") else "root")
        if nodes[key]["status"] in ("failed", "blocked", "running"):
            reasons[key].append(nodes[key]["status"])
    for category in ("forks", "negative", "revisions", "joins"):
        for key in info[category]:
            reasons[key].append(category)
    if focus:
        reasons[focus].append("focus")
    info["guide"] = [{"id": k, "reasons": tags} for k, tags in reasons.items() if tags]
    return info


def markdown(model, info):
    en = model["lang"] == "en"
    nodes = {n["id"]: n for n in model["nodes"]}
    lines = ["# " + model["title"], ""]
    if model["question"]:
        lines.extend([model["question"], ""])
    lines.extend([info["summary"], ""])
    label = "Milestones {} · Completed {} · Forks {} · Joins {}" if en else "节点 {} · 已完成 {} · 分流 {} · 汇合 {}"
    lines.append(label.format(len(nodes), info["completed"], len(info["forks"]), len(info["joins"])))
    if info["next"]:
        lines.extend(["", ("Next · " if en else "下一步 · ") + info["next"]])
    if info["boundary"]:
        lines.extend(["", "History truncated at the window boundary." if en else "部分父提交位于所选窗口之外。"])
    if model.get("warnings"):
        lines.extend(["", "## Review" if en else "## 待复核", *("- " + w for w in model["warnings"])])
    seen = set()
    for field, zh, english in (("focus", "当前焦点", "Focus"), ("active", "进行中或受阻", "In progress or blocked"),
                               ("negative", "负结果", "Negative results"), ("failed", "运行失败", "Failed runs"),
                               ("revisions", "修正", "Revisions"), ("tips", "其他路径终点", "Other path tips")):
        keys = [info[field]] if field == "focus" else info[field]
        keys = [key for key in keys if key and key not in seen]
        if not keys:
            continue
        lines.extend(["", "## " + (english if en else zh)])
        for key in keys[:8]:
            seen.add(key)
            n = nodes[key]
            refs = [s["ref"] for s in n["sources"] + ([n["report"]] if n["report"] else [])]
            labels = [n["status"], n["outcome"]]
            if not en:
                labels = [ZH[v] for v in labels]
            lines.append("- {} · {} · {}".format(key, n["title"], " / ".join(labels)))
            if n["observation"]:
                lines.append("  " + " ".join(n["observation"].split())[:300])
            if n["decision"] or n["issue"]:
                lines.append("  " + (n["decision"] or n["issue"]))
            if refs:
                lines.append("  " + " · ".join(refs[:3]))
        if len(keys) > 8:
            lines.append("- … +{}".format(len(keys) - 8))
    return "\n".join(lines).strip() + "\n"

