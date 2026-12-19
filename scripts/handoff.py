"""Local handoff checkpoints and expiring claims. Call while holding the project lock."""
import json
import time
import uuid

from changes import describe, digest, downstream, fields, project_delta, project_fields, transition


def reconcile(state, model):
    previous = state.get("nodes", {})
    rows = {}
    for node in model["nodes"]:
        key = node["id"]
        old = previous.get(key, {})
        version = node["work_version"]
        text = [node[k] for k in ("observation", "reason", "decision")]
        written = digest(text)
        native = (node.get("record_lang") == model["lang"] and bool(text[0] and (text[1] or text[2])))
        done = node["brief_state"] == "current" or (native and node["brief_state"] != "review" and
               (not old or old.get("written") != written or
                (old.get("version") == version and old.get("done"))))
        actionable = (node["status"] in ("completed", "failed", "blocked") or node["original"] == "failed"
                      or node["ready_results"] or node["brief_state"] == "review"
                      or (node["origin"] == "discovered" and any(s["ref"].endswith("summary.json") for s in node["sources"])))
        row = {"version": version, "written": written, "done": bool(done), "pending": actionable and not done,
               "presentation": digest([node["title"], node["stage"], *text, node["issue"], node["lesson"], node["brief_state"]])}
        if done and old.get("version") == version and old.get("submitted"):
            row["submitted"] = old["submitted"]
        if row["pending"] and old.get("version") == version and old.get("expires", 0) > time.time():
            row.update(token=old["token"], expires=old["expires"])
        rows[key] = row
    state["nodes"] = rows


def queue(state, model, args):
    pending = [(key, row) for key, row in state["nodes"].items() if row["pending"]]
    if args.command == "queue":
        print(json.dumps({"total": len(pending), "items": [
            {"id": key, "version": row["version"], "claimed": "token" in row}
            for key, row in pending[args.offset:args.offset + args.limit]]}))
        return
    for key, row in pending:
        if "token" in row or (args.id and key != args.id):
            continue
        row.update(token=uuid.uuid4().hex, expires=time.time() + args.lease)
        node = next(n for n in model["nodes"] if n["id"] == key)
        sources = [s["ref"] for s in node["sources"]]
        print(json.dumps({"id": key, "version": row["version"], "claim": row["token"], "expires": row["expires"],
                          "report": node["report"]["ref"] if node["report"] else None,
                          "sources": sources[:5], "source_count": len(sources)}, ensure_ascii=False))
        return
    print("null")


def snapshot_digest(model, snapshot):
    parts = [model["lang"], model["title"], model["question"], model["summary"],
                   model["focus"], model["next"], snapshot]
    if model.get("governance") or model.get("landscape"):
        parts.append(project_fields(model))
    return digest(parts)


def handoff_summary(state, model):
    rows = state.get("nodes", {})
    snapshot = {k: [v["version"], v["presentation"]] for k, v in rows.items()}
    values = {n["id"]: fields(n) for n in model["nodes"]}
    # Live measurements affect the receipt without expiring editorial claims.
    receipt = snapshot_digest(model, [snapshot, values])
    old = state.get("checkpoint", {})
    prior = state.get("checkpoint_fields", {})
    meta = state.get("checkpoint_project", {})
    added = [k for k in snapshot if k not in old]
    changed = [k for k in snapshot if k in old and (
        snapshot[k] != old[k] or (k in prior and prior[k] != values[k]))]
    index = {n["id"]: n for n in model["nodes"]}
    removed = [k for k in old if k not in snapshot]
    pending = [k for k, v in rows.items() if v.get("pending")]
    return {
        "has_checkpoint": "checkpoint" in state,
        "project_changed": "checkpoint_meta" in state and state["checkpoint_meta"] != snapshot_digest(model, {}),
        "project_fields": project_delta(meta, model),
        "details": {k: describe(prior.get(k), values[k], index[k], model["lang"]) for k in changed},
        "via": downstream(model["nodes"], added + changed) if changed or added else {},
        "acked_at": state.get("checkpoint_at", ""),
        "receipt": receipt,
        "added": added,
        "changed": changed,
        "removed": removed,
        "pending": pending,
    }


def handoff(state, model, args):
    rows = state["nodes"]
    diff = handoff_summary(state, model)
    receipt = diff["receipt"]
    if args.command == "ack":
        if args.snapshot != receipt:
            raise ValueError("handoff changed; read start again before acknowledging")
        state["checkpoint"] = {k: [v["version"], v["presentation"]] for k, v in rows.items()}
        state["checkpoint_fields"] = {n["id"]: fields(n) for n in model["nodes"]}
        state["checkpoint_project"] = project_fields(model)
        state["checkpoint_meta"] = snapshot_digest(model, {})
        state["checkpoint_at"] = time.strftime("%Y-%m-%d %H:%M")
        print("OK")
        return
    indexed = {n["id"]: n for n in model["nodes"]}
    changes = diff["changed"] + diff["added"] + diff["removed"]
    en = model["lang"] == "en"
    def short(value, size=150):
        return " ".join(value.split())[:size]
    print(short(model["title"]), short(model["question"]))
    if model["summary"]:
        print(short(model["summary"]))
    if model["next"]:
        print(short(model["next"]))
    if "checkpoint_meta" in state and state["checkpoint_meta"] != snapshot_digest(model, {}):
        print("Project brief changed" if en else "项目摘要或目标已更改")
    print(("Changed: {} · Pending briefs: {}" if en else "交接变化 {} 项 · 待整理 {} 项").format(
        len(changes), sum(r["pending"] for r in rows.values())))
    for key in changes[args.offset:args.offset + args.limit]:
        n = indexed.get(key)
        if n:
            note = n["observation"] or n["decision"] or n["issue"]
            if rows[key]["pending"]:
                note = "Evidence awaits review" if en else "本版本证据待整理"
            summary = transition(diff["details"].get(key, {}), en)
            print(key, short(n["title"], 70), n["status"], n["outcome"], short(summary), short(note))
        else:
            print(key, "removed" if en else "已移出")
    if args.offset + args.limit < len(changes):
        print("--offset", args.offset + args.limit)
    focus = [n for n in indexed.values() if n["status"] in ("running", "blocked") or n["issue"]]
    if focus:
        print(("Active / open" if en else "进行中或未解"), len(focus))
        for n in focus[:3]:
            print(n["id"], short(n["issue"] or n["title"]))
    if not changes:
        findings = [n for n in indexed.values() if not rows[n["id"]]["pending"] and (n["observation"] or n["decision"])]
        for n in findings[-2:]:
            print(n["id"], short(n["observation"] or n["decision"]))
    print("snapshot", receipt)
