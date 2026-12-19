"""Compare reader-visible checkpoints without storing prior prose or report bodies."""
import hashlib
import json
from collections import Counter, deque

from tree_data import OUTCOMES, STATUSES, node_sources

LABELS = {
    "held": "保留主张", "retracted": "撤回主张", "acceptance": "验收",
    "governance": "项目治理", "landscape": "研究版图",
    "status": "执行状态", "outcome": "研究结果", "progress": "文件进度", "metrics": "指标",
    "evidence": "证据", "parents": "上游关系", "decision": "决定", "observation": "观察",
    "question": "问题", "reason": "解释", "issue": "未解问题", "lesson": "经验",
    "revision": "版本", "stage": "阶段", "title": "标题", "level": "证据等级",
    "original": "来源状态", "brief_state": "简报复核", "brief": "报告正文",
    "summary": "项目摘要", "focus": "焦点", "next": "下一步", "record": "源记录",
}
ZH = dict(zip(STATUSES + OUTCOMES, ("计划中", "进行中", "已完成", "执行失败", "受阻", "暂停", "待整理",
                                      "支持假设", "负结果", "混合结果", "证据不足", "未评估")))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def without_links(value):
    # Remove render-only fields from nested normalized sources.
    if isinstance(value, list):
        return [without_links(v) for v in value]
    if isinstance(value, dict):
        return {k: without_links(v) for k, v in value.items()
                if not ("ref" in value and k in ("href", "sha256"))}
    return value


def project_fields(model):
    result = {k: digest(model.get(k, "")) for k in ("title", "question", "summary", "focus", "next")}

    for key in ("governance", "landscape"):
        if model.get(key):
            result[key] = digest(without_links(model[key]))
    return result


def project_delta(prior, model):
    current = project_fields(model)
    keys = ("title", "question", "summary", "focus", "next", "governance", "landscape")
    return labels([k for k in keys if prior and prior.get(k) != current.get(k)], model["lang"])


def numeric_metrics(node):
    counts = Counter(m["name"] for m in node["metrics"])
    for m in node["metrics"]:
        if counts[m["name"]] == 1 and type(m["value"]) in (float, int):
            # A renamed, duplicated or re-scoped measurement is not a pair.
            yield digest({k: v for k, v in m.items() if k != "value"}), m


def fields(node):
    refs = node_sources(node)
    # Export-relative links must never enter the checkpoint.
    evidence = [[s.get(k) for k in ("ref", "fragment", "exists", "label", "expected_sha256")] for s in refs]
    claims = ("held", "retracted", "acceptance")
    result = {k: digest(node[k]) for k in LABELS if k in node and k not in ("status", "outcome", "brief", *claims)}
    result.update({k: digest(without_links(node[k])) for k in claims if node.get(k)})
    result.update(status=node["status"], outcome=node["outcome"],
                  evidence=digest([evidence, node.get("evidence_files")]),
                  files={digest(s["ref"]): digest([s.get("exists"), s.get("expected_sha256"),
                                                   node.get("evidence_files", {}).get(s["ref"])]) for s in refs},
                  brief=digest([node["brief"], node.get("report_version")]),
                  numbers={key: m["value"] for key, m in numeric_metrics(node)},
                  count=(node["progress"] or {}).get("count"))
    return result


def labels(keys, lang):
    return [key.replace("_", " ") if lang == "en" else LABELS[key] for key in keys]


def describe(old, current, node, lang):
    if not old:
        return {"fields": [], "legacy": True}
    keys = [k for k in LABELS if old.get(k) != current.get(k)]
    # A native node's report repeats the structured Markdown sections.
    if "brief" in keys and len(keys) > 1 and node["origin"] == "record" and (
            node["report"] or {}).get("ref", "").startswith(".research-tree/nodes/"):
        keys.remove("brief")
    item = {"fields": labels(keys or ["record"], lang)}
    for key in ("status", "outcome"):
        if key in keys:
            item[key] = [old[key], current[key]]
    if "progress" in keys and old.get("count") != current["count"] and None not in (old.get("count"), current["count"]):
        item["count"] = [old["count"], current["count"]]
    if "metrics" in keys:
        prior = old.get("numbers", {})
        item["measurements"] = [
            {"name": m["name"], "unit": m.get("unit", ""), "before": prior[key], "after": m["value"]}
            for key, m in numeric_metrics(node) if key in prior and prior[key] != m["value"]]
    if "evidence" in keys and "files" in old:
        # Only current references can leave the private checkpoint, never a removed path.
        previous = old["files"]
        refs = {digest(s["ref"]): s["ref"] for s in node_sources(node)}
        item["files"] = [refs[k] for k, v in current["files"].items() if previous.get(k) != v]
        item["removed_files"] = len(previous.keys() - current["files"].keys())
    return item


def downstream(nodes, touched):
    """One shortest route per unchanged descendant, even across joins and deep chains."""
    edges = {n["id"]: [] for n in nodes}
    for n in nodes:
        for p in n["parents"]:
            edges[p["id"]].append(n["id"])
    visited = set(touched)
    queue = deque(k for k in edges if k in visited)
    via = {}
    while queue:
        key = queue.popleft()
        for child in edges[key]:
            if child not in visited:
                visited.add(child)
                via[child] = key
                queue.append(child)
    return via


def change_set(old, new, lang):
    before = {n["id"]: n for n in old}
    after = {n["id"]: n for n in new}
    delta = {"added": [], "changed": [], "removed": []}
    for key, n in after.items():
        item = {"id": key, "title": n["title"]}
        if key not in before:
            delta["added"].append(item)
        elif before[key] != n:
            previous, current = fields(before[key]), fields(n)
            if previous != current or before[key].get("work_version") != n.get("work_version"):
                item.update(describe(previous, current, n, lang))
                delta["changed"].append(item)
    for key in before:
        if key not in after:
            delta["removed"].append({"id": key})
    delta["via"] = downstream(new, [row["id"] for k in ("added", "changed") for row in delta[k]])
    return delta


def transition(item, en):
    notes = []
    for key in ("status", "outcome", "count"):
        if key in item:
            values = [str(v) if en else ZH.get(v, str(v)) for v in item[key]]
            notes.append((("Files " if en else "文件数 ") if key == "count" else "") + " → ".join(values))
    for m in item.get("measurements", []):
        notes.append("{name} {before} → {after} {unit}".format(**m).strip())
    if item.get("legacy"):
        notes.append("Earlier values unavailable" if en else "旧版基线没有分项记录")
    notes.extend(item.get("files", [])[:3])
    if item.get("removed_files"):
        notes.append(("References removed " if en else "移出引用 ") + str(item["removed_files"]))
    ignored = labels([k for k in ("status", "outcome") if k in item], "en" if en else "zh")
    return " · ".join(notes + [field for field in item.get("fields", []) if field not in ignored])


def report(model, diff):
    en = model["lang"] == "en"
    if not diff or not diff["has_checkpoint"]:
        return ("No acknowledged baseline. Run start and review before ack.\n" if en else
                "尚无已确认的交接基线。运行 start，阅读后用 ack 确认。\n")
    index = {n["id"]: n for n in model["nodes"]}
    lines = [("## Since acknowledgement · " if en else "## 自上次确认以来 · ") + diff["acked_at"]]
    if diff["project_changed"]:
        lines.append(" · ".join(["Project updated" if en else "项目已更新"] + diff["project_fields"]))
    if len(lines) == 1 and not any(diff[k] for k in ("added", "changed", "removed")):
        lines.append("No changes." if en else "未发现变化。")
    pending = set(diff["pending"])
    listed = set(diff["changed"]) | set(diff["added"]) | set(diff["via"])
    for kind, zh in (("changed", "变更"), ("added", "新增"), ("removed", "移出"), ("via", "关联下游"), ("pending", "待整理简报")):
        keys = [k for k in diff[kind] if kind != "pending" or k not in listed]
        if not keys:
            continue
        title = ("Downstream" if kind == "via" else kind.capitalize()) if en else zh
        lines.extend(["", "### {} · {}".format(title, len(keys))])
        for key in keys[:16]:
            n = index.get(key)
            parts = [key]
            if n:
                parts.append(" ".join(n["title"].split()))
            if kind == "changed":
                parts.append(transition(diff["details"][key], en))
            if kind == "via":
                parts.append("← " + diff["via"][key])
            if kind == "added":
                parts.append(n["status"] if en else ZH[n["status"]])
                if n["outcome"] != "unassessed":
                    parts.append(n["outcome"] if en else ZH[n["outcome"]])
            if key in pending and kind != "pending":
                parts.append("Brief pending" if en else "待整理简报")
            lines.append("- " + " · ".join(parts))
        if len(keys) > 16:
            lines.append("- … +{}".format(len(keys) - 16))
    if diff["via"]:
        lines.append("\n" + ("Downstream links show context only." if en else "下游仅表示图中的关联，结论需要单独核对。"))
    return "\n".join(lines) + "\n"
