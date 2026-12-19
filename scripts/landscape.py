"""Independent literature graph and project governance schemas."""
from tree_data import ID, obj, safe_source

GATE_STATES = ("unknown", "pending", "passed", "failed", "blocked")


def items(data, key):
    values = data.get(key, [])
    if not isinstance(values, list):
        raise ValueError(key + " must be a list")
    return values


def strings(row, required, optional=()):
    if not isinstance(row, dict):
        raise ValueError("expected an object")
    for key in (*required, *optional):
        if key in required or key in row:
            if not isinstance(row.get(key), str) or (key in required and not row[key].strip()):
                raise ValueError("missing or invalid " + key)


def register(row, seen):
    key = row["id"]
    if not ID.fullmatch(key) or key in seen:
        raise ValueError("invalid or duplicate id: " + key)
    seen.add(key)


def references(row, key):
    for value in items(row, key):
        if not isinstance(value, str) or not ID.fullmatch(value):
            raise ValueError("invalid reference in " + key)


def sources(repo, row):
    return [safe_source(repo, repo, s) for s in items(row, "sources")]


def read_landscape(repo, path, proposed=None):
    if path.is_symlink():
        raise ValueError("landscape cannot be a symlink")
    if proposed is None and not path.exists():
        return None
    data = obj(path) if proposed is None else proposed
    if (not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1
            or "branches" not in data or "entries" not in data):
        raise ValueError("expected landscape version 1 with branches and entries")
    branches, entries = set(), set()
    for row in items(data, "branches"):
        strings(row, ("id", "title"), ("summary", "color"))
        register(row, branches)
    result = []
    for row in items(data, "entries"):
        strings(row, ("id", "branch", "type", "title"), ("date", "short", "details", "skeptic", "impact"))
        register(row, entries)
        if row["branch"] not in branches:
            raise ValueError("unknown landscape branch: " + row["branch"])
        verified = row.get("verified", "unknown")
        if row["type"] not in ("paper", "blog", "repo", "critique", "benchmark", "other") or (
                verified not in ("unknown", "partial", "verified", "disputed")):
            raise ValueError("invalid landscape type or verification state")
        authors = row.get("authors", [])
        if not isinstance(authors, str) and not (isinstance(authors, list) and all(isinstance(a, str) for a in authors)):
            raise ValueError("invalid authors")
        if not isinstance(row.get("is_ours", False), bool):
            raise ValueError("invalid is_ours")
        references(row, "related_nodes")
        result.append(dict(row, verified=verified, sources=sources(repo, row)))
    for link in items(data, "links"):
        strings(link, ("from", "to", "kind"), ("reason",))
        if link["from"] not in entries or link["to"] not in entries:
            raise ValueError("dangling landscape link")
    return dict(data, entries=result, links=data.get("links", []))


def governance(repo, data):
    if not isinstance(data, dict):
        raise ValueError("expected governance object")
    gates = []
    for row in items(data, "gates"):
        strings(row, ("id", "title", "criterion", "state"), ("on_fail",))
        gates.append(dict(row, sources=sources(repo, row)))
    return dict(data, gates=gates) if "gates" in data else data


def validate_layers(model, by_id, warnings):
    data = model.get("governance") or {}
    gates, scenarios = set(), set()
    en = model.get("lang") == "en"
    for gate in items(data, "gates"):
        register(gate, gates)
        if gate["state"] not in GATE_STATES:
            raise ValueError("invalid gate state: " + gate["id"])
        if gate["state"] == "passed" and not (gate.get("nodes") or gate["sources"]):
            warnings.append(gate["id"] + (" · passed gate without evidence" if en else " · 已通过的门槛缺少关联节点或证据"))
    for row in items(data, "scenarios"):
        strings(row, ("id", "title", "decision", "action"))
        register(row, scenarios)
        if not isinstance(row.get("when"), dict) or any(
                key not in gates or state not in GATE_STATES for key, state in row["when"].items()):
            raise ValueError("invalid scenario gate or state")
    for row in items(data, "ladder"):
        strings(row, ("title", "criterion"))
    for row in items(data, "phases"):
        strings(row, ("title",), ("start", "end", "deliverable", "status"))
    for group in ("gates", "ladder", "phases"):
        for row in items(data, group):
            references(row, "nodes")
            for key in items(row, "nodes"):
                if key not in by_id:
                    raise ValueError("unknown governance node: " + key)
    for entry in (model.get("landscape") or {}).get("entries", []):
        for key in entry.get("related_nodes", []):
            if key not in by_id:
                warnings.append(entry["id"] + (" · unknown related node " if en else " · 未知关联节点 ") + key)
    for row in layer_rows(model):
        for src in row["sources"]:
            if src.get("exists") is False:
                warnings.append(row["id"] + (" · Missing file " if en else " · 找不到文件 ") + src["ref"])
            elif src.get("expected_sha256") and src.get("sha256") != src["expected_sha256"]:
                warnings.append(row["id"] + " · SHA-256 mismatch " + src["ref"])


def layer_rows(model):
    yield from (model.get("governance") or {}).get("gates", [])
    yield from (model.get("landscape") or {}).get("entries", [])
