"use strict";
const pack = JSON.parse(document.getElementById("research-data").textContent),
  model = pack.model,
  nodes = model.nodes,
  byId = new Map(nodes.map((n) => [n.id, n]));
const $ = (id) => document.getElementById(id),
  create = (tag, txt = "", cls = "") => {
    const e = document.createElement(tag);
    if (txt) e.textContent = txt;
    if (cls) e.className = cls;
    return e;
  };
const statusNames = {
  planned: "计划中",
  running: "进行中",
  completed: "已完成",
  failed: "执行失败",
  blocked: "阻塞",
  paused: "暂停",
  unreviewed: "待整理",
};
const outcomes = {
  supported: "预期获支持",
  negative: "负结果",
  mixed: "混合结果",
  inconclusive: "未能判定",
  unassessed: "尚未评估",
};
const kinds = {
  follows: "承接",
  branches: "分支自",
  tests: "检验",
  replicates: "复测",
  revises: "修正",
};
const labels = {
  question: "研究问题",
  observation: "观察结果",
  reason: "原因与解释",
  issue: "未解问题",
  lesson: "研究经验",
  decision: "决定与下一步",
};
const modeTitles = {
  map: "研究脉络",
  metrics: "跨节点指标对比",
  list: "节点列表",
  changes: "与上一次同步的变化",
  lessons: "问题与经验",
};
const bad = (n) =>
  n.status === "failed" ||
  n.outcome === "negative" ||
  ["failed", "negative"].includes(n.original);
const active = (n) => ["running", "blocked"].includes(n.status);
const color = (n) =>
  bad(n)
    ? "bad"
    : active(n)
      ? "active"
      : n.status === "completed"
        ? "normal"
        : "other";
const statusTone = (n) =>
  n.status === "completed"
    ? "good"
    : active(n)
      ? "active"
      : n.status === "failed"
        ? "bad"
        : "other";
const outcomeTone = (n) =>
  n.outcome === "supported"
    ? "good"
    : n.outcome === "negative"
      ? "bad"
      : ["mixed", "inconclusive"].includes(n.outcome)
        ? "active"
        : "other";
const briefStatus = (n) =>
  n.outcome !== "unassessed"
    ? outcomes[n.outcome]
    : n.original === "failed"
      ? "来源记录失败"
      : statusNames[n.status];
const storeKey = "research-tree:" + location.pathname;
let prior = {};
try {
  prior = JSON.parse(sessionStorage.getItem(storeKey) || "{}");
} catch (e) {}
function fromHash() {
  try {
    return new URLSearchParams(location.hash.slice(1)).get("node");
  } catch (e) {
    return null;
  }
}
let selected = byId.has(fromHash())
  ? fromHash()
  : byId.has(prior.selected)
    ? prior.selected
    : (nodes.find(active) || nodes[0] || {}).id;
let mode = modeTitles[prior.mode] ? prior.mode : "map",
  openReport = prior.selected === selected && prior.openReport,
  timer;
const mobile = matchMedia("(max-width:700px)"),
  systemDark = matchMedia("(prefers-color-scheme: dark)");
let theme = ["system", "light", "dark"].includes(prior.theme)
  ? prior.theme
  : "system";
let overview =
  typeof prior.overview === "boolean" ? prior.overview : nodes.length >= 5;
let zoom =
  typeof prior.zoom === "number" && prior.zoom >= 0.7 && prior.zoom <= 1.45
    ? prior.zoom
    : 1;
let baselineId = typeof prior.baselineId === "string" ? prior.baselineId : "";
let compareScope = prior.compareScope === "neighbors" ? "neighbors" : "all";
let sortCol = "";
let sortDir = 1;
let mobileDetail = Boolean(
  fromHash() && byId.has(fromHash()) && prior.mobileDetail !== false,
);
const handoffChangedSet = new Set(
  pack.handoff && pack.handoff.has_checkpoint
    ? [...(pack.handoff.added || []), ...(pack.handoff.changed || [])]
    : [],
);
function applyTheme() {
  const host = document.documentElement;
  const isDark =
    theme === "dark" ||
    (theme === "system" &&
      (host.classList.contains("dark") ||
        (!host.classList.contains("light") && systemDark.matches)));
  document.body.dataset.palette = isDark ? "dark" : "light";
  $("theme").textContent =
    "外观 · " + { system: "系统", light: "浅色", dark: "深色" }[theme];
}
function closeDetail() {
  mobileDetail = false;
  document.body.dataset.detail = "false";
  if (location.hash) {
    history.replaceState(null, "", location.pathname + location.search);
  }
  render(true);
  const card = $("map").querySelector("[data-selected=true]");
  if (card && !$("mapScroll").hidden) card.focus({ preventScroll: true });
  else $("home").focus();
}
function save() {
  try {
    sessionStorage.setItem(
      storeKey,
      JSON.stringify({
        mode,
        overview,
        zoom,
        baselineId,
        compareScope,
        selected,
        openReport,
        detailScroll: $("detail").scrollTop,
        theme,
        mobileDetail,
        query: $("search").value,
        stage: $("stage").value,
        facet: $("facet").value,
        refresh: $("refresh").value,
      }),
    );
  } catch (e) {}
}
function armTimer() {
  clearInterval(timer);
  const n = Number($("refresh").value);
  if (n)
    timer = setInterval(() => {
      if (!document.hidden) {
        save();
        location.reload();
      }
    }, n * 1000);
}
function hasActiveFilters() {
  return Boolean($("search").value.trim() || $("stage").value || $("facet").value);
}
function clearFilters() {
  $("search").value = $("stage").value = $("facet").value = "";
  render(true);
}
function emptyState(message) {
  const box = create("div", "", "empty-box");
  box.append(create("p", message));
  if (hasActiveFilters()) {
    const btn = create("button", "清除筛选", "clear-filters");
    btn.onclick = clearFilters;
    box.append(btn);
  }
  return box;
}
function link(src) {
  if (!src.external && src.exists === false)
    return create("span", src.label + "（文件缺失）", "warning");
  const a = create("a", src.label);
  a.href = src.href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
function safeHref(url) {
  const raw = String(url || "").trim();
  if (!raw || /[\u0000-\u001f]/.test(raw)) return "";
  if (/^https?:\/\//i.test(raw)) return raw;
  if (/^[a-z][a-z0-9+.-]*:/i.test(raw) || raw.startsWith("//")) return "";
  return raw;
}
function inline(parent, text) {
  const rx = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[^\]\n]+\]\([^)\s]+\)|\*[^*\n]+\*)/g;
  for (const part of String(text).split(rx)) {
    if (!part) continue;
    if (part.startsWith("**") && part.endsWith("**"))
      parent.append(create("strong", part.slice(2, -2)));
    else if (part.startsWith("`") && part.endsWith("`"))
      parent.append(create("code", part.slice(1, -1)));
    else if (part.startsWith("[") && part.includes("](") && part.endsWith(")")) {
      const idx = part.indexOf("](");
      const label = part.slice(1, idx);
      const href = safeHref(part.slice(idx + 2, -1));
      if (href) {
        const a = create("a", label);
        a.href = href;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        parent.append(a);
      } else {
        parent.append(document.createTextNode(part));
      }
    } else if (part.startsWith("*") && part.endsWith("*") && part.length > 2)
      parent.append(create("em", part.slice(1, -1)));
    else parent.append(document.createTextNode(part));
  }
}
function markdown(parent, text) {
  const lines = text.split(/\r?\n/);
  let code = null,
    list = null,
    listTag = "",
    table = null,
    quote = null;
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i],
      t = ln.trim();
    if (t.startsWith("```")) {
      if (code) {
        code = null;
      } else {
        code = create("pre");
        parent.append(code);
      }
      list = table = quote = null;
      listTag = "";
      continue;
    }
    if (code) {
      code.append(document.createTextNode(ln + "\n"));
      continue;
    }
    if (!t) {
      list = table = quote = null;
      listTag = "";
      continue;
    }
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(t)) {
      list = table = quote = null;
      listTag = "";
      parent.append(document.createElement("hr"));
      continue;
    }
    if (/^>\s?/.test(t)) {
      list = table = null;
      listTag = "";
      if (!quote) {
        quote = create("blockquote");
        parent.append(quote);
      }
      const p = create("p");
      inline(p, t.replace(/^>\s?/, ""));
      quote.append(p);
      continue;
    }
    quote = null;
    if (/^\|.*\|$/.test(t)) {
      list = null;
      listTag = "";
      const items = t
        .slice(1, -1)
        .split("|")
        .map((v) => v.trim());
      if (items.every((v) => /^:?-{2,}:?$/.test(v))) continue;
      const head = !table;
      if (head) {
        table = create("table");
        parent.append(table);
      }
      const tr = table.insertRow();
      for (const v of items) {
        const cell = create(head ? "th" : "td");
        inline(cell, v);
        tr.append(cell);
      }
      continue;
    }
    table = null;
    if (/^[-*]\s+/.test(t)) {
      if (!list || listTag !== "ul") {
        list = create("ul");
        listTag = "ul";
        parent.append(list);
      }
      const li = create("li");
      inline(li, t.slice(2));
      list.append(li);
      continue;
    }
    if (/^\d+\.\s+/.test(t)) {
      if (!list || listTag !== "ol") {
        list = create("ol");
        listTag = "ol";
        parent.append(list);
      }
      const li = create("li");
      inline(li, t.replace(/^\d+\.\s+/, ""));
      list.append(li);
      continue;
    }
    list = null;
    listTag = "";
    const h = t.match(/^#{1,6}\s+(.*)/);
    const block = create(h ? "h4" : "p");
    inline(block, h ? h[1] : t);
    parent.append(block);
  }
}
function matches(n) {
  const q = $("search").value.trim().toLowerCase(),
    s = $("stage").value,
    f = $("facet").value;
  if (s && n.stage !== s) return false;
  if (
    (f === "trouble" && !bad(n)) ||
    (f === "active" && !active(n)) ||
    (f === "completed" && n.status !== "completed") ||
    (f === "supported" && n.outcome !== "supported") ||
    (f === "unreviewed" && n.status !== "unreviewed")
  )
    return false;
  return (
    !q ||
    [
      n.id,
      n.title,
      n.stage,
      n.revision,
      n.question,
      n.reason,
      n.observation,
      n.issue,
      n.lesson,
      n.decision,
    ]
      .join(" ")
      .toLowerCase()
      .includes(q)
  );
}
function choose(id, reveal = false) {
  if (!byId.has(id)) return;
  if (reveal && !matches(byId.get(id))) {
    $("search").value = $("stage").value = $("facet").value = "";
  }
  openReport = false;
  mobileDetail = true;
  selected = id;
  location.hash = "node=" + encodeURIComponent(id);
  render(reveal);
  if (mobile.matches) {
    $("back").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}
function row(n, text, subtitle = "") {
  const b = create("button", "", "feed-row");
  b.dataset.selected = String(n.id === selected);
  const top = create("div", "", "node-top");
  const titleWrap = create("strong", text);
  const tag = create("small", briefStatus(n), color(n));
  top.append(titleWrap, tag);
  b.append(top);
  if (subtitle) b.append(create("p", subtitle, "muted"));
  b.onclick = () => choose(n.id, true);
  return b;
}
function copyText(text, btn, idleLabel) {
  const done = () => {
    btn.textContent = "已复制";
    setTimeout(() => {
      if (btn.isConnected) btn.textContent = idleLabel;
    }, 1600);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => {});
  } else {
    const ta = create("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.append(ta);
    ta.select();
    try {
      document.execCommand("copy");
      done();
    } catch (e) {}
    ta.remove();
  }
}
function copySummary(n, btn) {
  const lines = [
    `### ${n.title} (${n.id})`,
    `- ${statusNames[n.status]} / ${outcomes[n.outcome]}${n.stage ? " · " + n.stage : ""}`,
  ];
  for (const [k, title] of Object.entries(labels)) {
    if (n[k]) lines.push(`- **${title}**: ${String(n[k]).replace(/\s+/g, " ").trim()}`);
  }
  if (n.metrics.length) {
    lines.push(
      "- **关键指标**: " +
        n.metrics.map((m) => `${m.name}=${m.value}${m.scope ? " (" + m.scope + ")" : ""}`).join("; "),
    );
  }
  copyText(lines.join("\n"), btn, "复制摘要");
}
function buildHandoffMarkdown() {
  const h = pack.handoff;
  const lines = [`# ${model.title} · 交接汇报`];
  if (model.question) lines.push("研究问题: " + model.question);
  if (pack.generated_at) lines.push("生成时间: " + pack.generated_at);
  if (h) {
    lines.push(
      h.has_checkpoint
        ? "交接基线: 已确认 (" + (h.acked_at || "-") + ")"
        : "交接基线: 尚未确认",
    );
    const total = (h.added || []).length + (h.changed || []).length + (h.removed || []).length;
    lines.push("未交接变化 " + total + " 项 · 待整理 " + (h.pending || []).length + " 项");
  }
  const changeIds = h && h.has_checkpoint
    ? [...(h.added || []), ...(h.changed || [])]
    : nodes.slice(-5).map((n) => n.id);
  const focusNodes = changeIds.map((id) => byId.get(id)).filter(Boolean);
  if (focusNodes.length) {
    lines.push("", h && h.has_checkpoint ? "## 交接后新增与变更" : "## 最近节点状态");
    for (const n of focusNodes) {
      lines.push(`### ${n.title} (\`${n.id}\`) [${statusNames[n.status]} / ${outcomes[n.outcome]}]`);
      if (n.metrics && n.metrics.length) {
        lines.push("- 指标: " + n.metrics.map((m) => `${m.name}=${m.value}`).join(", "));
      }
      if (n.observation) lines.push("- 观察: " + String(n.observation).replace(/\s+/g, " ").trim());
      if (n.decision) lines.push("- 决定: " + String(n.decision).replace(/\s+/g, " ").trim());
    }
  }
  const openNodes = nodes.filter((n) => active(n) || n.issue);
  if (openNodes.length) {
    lines.push("", "## 进行中与未解问题");
    for (const n of openNodes.slice(0, 8)) {
      lines.push(`- **${n.title}** (\`${n.id}\`)` + (n.issue ? " - 未解问题: " + String(n.issue).replace(/\s+/g, " ").trim() : ""));
    }
  }
  const lessonNodes = nodes.filter((n) => n.lesson);
  if (lessonNodes.length) {
    lines.push("", "## 关键研究经验");
    for (const n of lessonNodes.slice(-5)) {
      lines.push(`- **${n.title}**: ${String(n.lesson).replace(/\s+/g, " ").trim()}`);
    }
  }
  if (h && h.receipt) {
    lines.push("", "## 确认交接命令", "```sh", "python3 scripts/research_tree.py --repo . ack " + h.receipt, "```");
  }
  return lines.join("\n");
}
function detail() {
  const wrap = $("detail");
  if (wrap.dataset.node !== (selected || "")) {
    wrap.dataset.node = selected || "";
    wrap.scrollTop = 0;
  }
  wrap.replaceChildren();
  const n = byId.get(selected);
  if (!n) {
    wrap.append(
      nodes.length
        ? emptyState("没有匹配的节点。")
        : create(
            "p",
            "项目已就绪。记录第一个研究问题后，可在这里查看节点简报。",
            "empty",
          ),
    );
    return;
  }
  const head = create("div", "", "detail-head");
  const top = create("div", "", "detail-head-top");
  top.append(create("div", [n.stage, n.id].filter(Boolean).join(" / "), "stage"));
  const copyBtn = create("button", "复制摘要", "copy-btn");
  copyBtn.onclick = () => copySummary(n, copyBtn);
  top.append(copyBtn);
  const meta = create("div", "", "metadata group");
  const failedGate = n.original === "failed" && n.status === "unreviewed";
  if (failedGate) meta.append(create("span", "原报告判定未通过", "badge bad"));
  meta.append(
    create(
      "span",
      failedGate ? "执行状态待核对" : statusNames[n.status],
      "badge " + (failedGate ? "other" : statusTone(n)),
    ),
    create("span", outcomes[n.outcome], "badge " + outcomeTone(n)),
  );
  if (n.original && !failedGate)
    meta.append(create("span", "来源标记 " + n.original, "badge other"));
  head.append(top, create("h2", n.title), meta);
  if (n.brief_state === "review")
    head.append(
      create(
        "p",
        "源记录已更新，或简报尚未绑定版本。请复核译述。",
        "review-alert",
      ),
    );
  wrap.append(head);

  const body = create("div", "", "detail-body");
  wrap.append(body);
  function section(name, extraCls = "") {
    const box = create("section", "", "note" + (extraCls ? " " + extraCls : ""));
    box.append(create("h3", name));
    body.append(box);
    return box;
  }
  if (n.progress) {
    const p = n.progress,
      box = section("实验进度");
    const pct = p.expected ? Math.min(100, Math.round((p.count / p.expected) * 100)) : null;
    box.append(
      create(
        "p",
        p.count +
          (p.expected === null ? "" : " / " + p.expected + " (" + pct + "%)") +
          " 份结果文件已落盘",
      ),
      create("code", p.glob),
    );
    if (p.expected) {
      const meter = create("progress");
      meter.value = p.count;
      meter.max = p.expected;
      meter.setAttribute("aria-label", "已落盘结果文件");
      box.append(document.createElement("br"), meter);
    }
  }
  if (n.metrics.length) {
    const box = section("关键指标");
    const grid = create("div", "", "kpi-grid");
    for (const m of n.metrics) {
      const card = create("div", "", "kpi-card");
      card.append(create("div", m.name, "kpi-name"), create("div", String(m.value), "kpi-val"));
      if (m.scope) card.append(create("div", m.scope, "kpi-scope"));
      grid.append(card);
    }
    box.append(grid);
  }
  for (const [k, title] of Object.entries(labels))
    if (n[k]) {
      const p = create("p");
      inline(p, n[k]);
      const cls = k === "decision" ? "note-decision" : k === "issue" ? "note-issue" : "";
      section(title, cls).append(p);
    }
  if (
    !n.observation &&
    !n.reason &&
    !n.decision &&
    ["git", "discovered"].includes(n.origin)
  )
    section("归档状态").append(
      create("p", "已发现仓库记录。实验结论和原因待核对。"),
    );
  const children = nodes.flatMap((c) =>
    c.parents.filter((e) => e.id === n.id).map((e) => ({ n: c, kind: e.kind })),
  );
  if (n.parents.length || children.length) {
    const box = section("相关节点");
    for (const e of n.parents) {
      const p = byId.get(e.id);
      if (!p) continue;
      const b = create("button", "", "rel");
      b.append(create("i", "", "dot " + color(p)), document.createTextNode("← " + kinds[e.kind] + " · " + p.title));
      b.onclick = () => choose(p.id, true);
      box.append(b);
    }
    for (const child of children) {
      const b = create("button", "", "rel");
      b.append(create("i", "", "dot " + color(child.n)), document.createTextNode("→ " + kinds[child.kind] + " · " + child.n.title));
      b.onclick = () => choose(child.n.id, true);
      box.append(b);
    }
  }
  if (n.revision || n.level || n.sources.length || n.report) {
    const box = section("证据与版本");
    if (n.revision) box.append(create("p", n.revision, "muted"));
    if (n.level) box.append(create("p", n.level, "muted"));
    const ul = create("ul");
    for (const src of n.sources.concat(
      n.report
        ? [Object.assign({}, n.report, { label: "打开报告源文件" })]
        : [],
    )) {
      const li = create("li");
      li.append(link(src));
      ul.append(li);
    }
    box.append(ul);
  }
  if (n.brief) {
    const d = create("details");
    d.open = Boolean(openReport);
    d.append(
      create(
        "summary",
        n.brief_kind === "inventory" ? "阅读归档简报" : "阅读原始报告",
      ),
    );
    const full = create("div");
    full.id = "fullReport";
    markdown(full, n.brief);
    if (n.truncated)
      full.append(create("p", "此处为报告节选，全部内容见源文件。", "muted"));
    d.append(full);
    d.ontoggle = () => {
      if (d.isConnected) {
        openReport = d.open;
        save();
      }
    };
    body.append(d);
  }
}
function mapView(visible, reveal) {
  const map = $("map");
  map.replaceChildren();
  if (!visible.length) {
    map.style.width = "100%";
    map.style.height = "auto";
    $("minimap").replaceChildren();
    map.append(emptyState("没有匹配节点。"));
    return;
  }
  const padding = 18,
    depths = new Map(),
    visibleSet = new Set(visible.map((v) => v.id)),
    orderIndex = new Map(visible.map((v, idx) => [v.id, idx])),
    positions = new Map();
  function depth(n) {
    if (depths.has(n.id)) return depths.get(n.id);
    const d = n.parents.length
      ? 1 + Math.max(...n.parents.map((e) => depth(byId.get(e.id))))
      : 0;
    depths.set(n.id, d);
    return d;
  }
  const cols = [...new Set(visible.map(depth))].sort((a, b) => a - b);
  const pane = $("mapScroll");
  const baseX = overview
    ? Math.max(85, Math.min(148, (pane.clientWidth - 2 * padding) / cols.length))
    : 238;
  const xStep = Math.round(baseX * zoom),
    yStep = Math.round((overview ? 76 : 112) * zoom),
    cardW = overview ? Math.max(68, xStep - 10) : Math.round(204 * zoom),
    cardH = overview ? 60 : Math.round(94 * zoom),
    portY = overview ? 12 : Math.round(cardH / 2);
  map.classList.toggle("overview", overview);

  const byCol = cols.map((d) => visible.filter((n) => depth(n) === d));
  const placedRow = new Map(),
    colRows = new Map();
  cols.forEach((_, c) => {
    const group = byCol[c].slice().sort((a, b) => {
      const score = (node) => {
        const rows = node.parents
          .filter((e) => visibleSet.has(e.id) && placedRow.has(e.id))
          .map((e) => placedRow.get(e.id));
        return rows.length ? rows.reduce((s, v) => s + v, 0) / rows.length : orderIndex.get(node.id);
      };
      const sa = score(a),
        sb = score(b);
      return sa !== sb ? sa - sb : orderIndex.get(a.id) - orderIndex.get(b.id);
    });
    colRows.set(c, group.length);
    group.forEach((n, r) => {
      placedRow.set(n.id, r);
      positions.set(n.id, { x: padding + xStep * c, y: 0, c, r });
    });
  });

  const width = Math.ceil(xStep * cols.length + 2 * padding - 1);
  const maxRows = Math.max(...colRows.values()),
    height = Math.max(pane.clientHeight, yStep * maxRows + 64);
  for (const pos of positions.values())
    pos.y = 42 + (height - 54 - colRows.get(pos.c) * yStep) / 2 + pos.r * yStep;
  $("navigator").hidden =
    width <= pane.clientWidth + 1 && height <= pane.clientHeight + 1;
  map.style.width = width + "px";
  map.style.height = height + "px";

  const bands = [];
  cols.forEach((_, c) => {
    const names = [
      ...new Set(byCol[c].map((v) => v.stage).filter(Boolean)),
    ].join(" / ");
    const prev = bands[bands.length - 1];
    if (prev && prev.label === names && names !== "") {
      prev.end = c;
    } else {
      bands.push({ start: c, end: c, label: names });
    }
  });
  bands.forEach((band, idx) => {
    const left = band.start === 0 ? 0 : padding + band.start * xStep - (xStep - cardW) / 2;
    const right =
      band.end === cols.length - 1
        ? width
        : padding + (band.end + 1) * xStep - (xStep - cardW) / 2;
    const bg = create("div", "", "stage-band" + (idx % 2 ? " alt" : ""));
    bg.style.left = left + "px";
    bg.style.width = Math.max(40, right - left) + "px";
    map.append(bg);
    if (band.label) {
      const spanW = (band.end - band.start) * xStep + cardW;
      const caption = create("span", band.label, "axis");
      caption.title = band.label;
      caption.style.left = padding + band.start * xStep + "px";
      caption.style.width = spanW + "px";
      map.append(caption);
    }
  });

  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
  svg.setAttribute("aria-hidden", "true");
  map.append(svg);
  const defs = document.createElementNS(ns, "defs");
  function makeMarker(id, fill) {
    const marker = document.createElementNS(ns, "marker"),
      arrow = document.createElementNS(ns, "path");
    for (const [k, v] of Object.entries({
      id,
      viewBox: "0 0 10 10",
      refX: "9",
      refY: "5",
      markerWidth: "5",
      markerHeight: "5",
      orient: "auto-start-reverse",
    }))
      marker.setAttribute(k, v);
    arrow.setAttribute("d", "M0 0 L10 5 L0 10 z");
    arrow.setAttribute("fill", fill);
    marker.append(arrow);
    return marker;
  }
  defs.append(makeMarker("tip", "var(--wire)"), makeMarker("tip-active", "var(--primary-rt)"));
  svg.append(defs);

  const edgePills = [];
  for (const n of visible) {
    const end = positions.get(n.id);
    for (const edge of n.parents) {
      const start = positions.get(edge.id);
      if (!start) continue;
      const x1 = start.x + (overview ? cardW / 2 + 7 : cardW),
        y1 = start.y + portY,
        x2 = end.x + (overview ? cardW / 2 - 8 : -2),
        y2 = end.y + portY,
        m = (x1 + x2) / 2,
        isHit = n.id === selected || edge.id === selected;
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", `M${x1} ${y1} C${m} ${y1} ${m} ${y2} ${x2} ${y2}`);
      p.setAttribute("stroke", isHit ? "var(--primary-rt)" : "var(--wire)");
      p.setAttribute("stroke-width", isHit ? "2.2" : "1.7");
      p.setAttribute("fill", "none");
      p.setAttribute("marker-end", isHit ? "url(#tip-active)" : "url(#tip)");
      if (edge.kind === "revises") p.setAttribute("stroke-dasharray", "5 4");
      svg.append(p);
      if (isHit && edge.kind !== "follows" && kinds[edge.kind]) {
        const pill = create("span", kinds[edge.kind], "edge-pill");
        pill.style.left = (x1 + x2) / 2 + "px";
        pill.style.top = (y1 + y2) / 2 + "px";
        edgePills.push(pill);
      }
    }
  }
  for (const n of visible) {
    const pos = positions.get(n.id);
    const b = create("button", "", "node " + color(n));
    b.style.width = cardW + "px";
    b.style.height = cardH + "px";
    b.style.left = pos.x + "px";
    b.style.top = pos.y + "px";
    b.dataset.selected = String(n.id === selected);
    b.dataset.id = n.id;
    b.setAttribute("aria-pressed", String(n.id === selected));
    b.title = n.title;
    b.setAttribute("aria-label", n.title + " · " + briefStatus(n));
    if (overview) {
      b.append(
        create("i", "", "knot"),
        create("strong", n.short_label || n.title),
      );
    } else {
      const top = create("div", "", "node-top");
      top.append(create("small", briefStatus(n)));
      if (n.brief_state === "review") {
        top.append(create("span", "待复核", "node-chip warn"));
      } else if (n.progress && n.progress.expected) {
        top.append(create("span", `${n.progress.count}/${n.progress.expected}`, "node-chip"));
      } else if (handoffChangedSet.has(n.id)) {
        top.append(create("span", "新变化", "node-chip changed"));
      }
      b.append(top, create("strong", n.title));
      if (n.metrics.length) {
        const m = n.metrics[0];
        b.append(create("span", `${m.name}: ${m.value}`, "card-metric"));
      }
    }
    b.onclick = () => choose(n.id);
    map.append(b);
  }
  for (const pill of edgePills) map.append(pill);
  makeMini(visible, positions, width, height, cardW, cardH);
  if (reveal) {
    const b = map.querySelector("[data-selected=true]");
    if (b) {
      pane.scrollLeft = b.offsetLeft - pane.clientWidth / 2 + cardW / 2;
      pane.scrollTop = b.offsetTop - pane.clientHeight / 2 + cardH / 2;
    }
  }
}
function svgPart(tag, attrs) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  return el;
}
let miniUpdate = () => {};
function makeMini(visible, positions, width, height, cardW, cardH) {
  const mini = $("minimap"),
    pane = $("mapScroll");
  mini.replaceChildren();
  mini.setAttribute("preserveAspectRatio", "none");
  mini.setAttribute("viewBox", "0 0 " + width + " " + height);
  const colors = {
    normal: "var(--good)",
    active: "var(--working)",
    bad: "var(--bad)",
    other: "var(--inactive)",
  };
  for (const n of visible) {
    const end = positions.get(n.id);
    for (const edge of n.parents) {
      const start = positions.get(edge.id);
      if (start)
        mini.append(
          svgPart("line", {
            x1: start.x + cardW * 0.85,
            y1: start.y + cardH / 2,
            x2: end.x + 20,
            y2: end.y + cardH / 2,
            stroke: "var(--wire)",
            "stroke-width": 5,
          }),
        );
    }
  }
  for (const n of visible) {
    const pos = positions.get(n.id);
    const r = svgPart("rect", {
      x: pos.x,
      y: pos.y + 12,
      width: Math.max(8, cardW - 12),
      height: cardH * 0.68,
      rx: 8,
      fill: colors[color(n)],
    });
    r.dataset.id = n.id;
    const title = svgPart("title", {});
    title.textContent = n.title;
    r.append(title);
    mini.append(r);
  }
  const frame = svgPart("rect", {
    rx: 7,
    fill: "none",
    stroke: "var(--primary-rt)",
    "stroke-width": 2,
    "vector-effect": "non-scaling-stroke",
    "pointer-events": "none",
  });
  mini.append(frame);
  miniUpdate = () => {
    const x = Math.min(pane.scrollLeft, width),
      y = Math.min(pane.scrollTop, height);
    frame.setAttribute("x", x + 2);
    frame.setAttribute("y", y + 2);
    frame.setAttribute(
      "width",
      Math.max(1, Math.min(width - x, pane.clientWidth) - 4),
    );
    frame.setAttribute(
      "height",
      Math.max(1, Math.min(height - y, pane.clientHeight) - 4),
    );
  };
  miniUpdate();
  mini.onclick = (e) => {
    if (e.target.dataset.id) {
      choose(e.target.dataset.id, true);
      return;
    }
    const pt = mini.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const local = pt.matrixTransform(mini.getScreenCTM().inverse());
    pane.scrollLeft = local.x - pane.clientWidth / 2;
    pane.scrollTop = local.y - pane.clientHeight / 2;
  };
}
$("mapScroll").addEventListener("scroll", () => miniUpdate(), {
  passive: true,
});
(function bindCanvasPanZoom() {
  const pane = $("mapScroll");
  let drag = null;
  pane.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.target.closest("button, a, input, select")) return;
    drag = { x: e.clientX, y: e.clientY, sl: pane.scrollLeft, st: pane.scrollTop };
    pane.classList.add("dragging");
  });
  window.addEventListener("pointermove", (e) => {
    if (!drag) return;
    pane.scrollLeft = drag.sl - (e.clientX - drag.x);
    pane.scrollTop = drag.st - (e.clientY - drag.y);
  });
  const endDrag = () => {
    if (!drag) return;
    drag = null;
    pane.classList.remove("dragging");
  };
  window.addEventListener("pointerup", endDrag);
  window.addEventListener("pointercancel", endDrag);
  pane.addEventListener(
    "wheel",
    (e) => {
      if (!(e.ctrlKey || e.metaKey) || mode !== "map") return;
      e.preventDefault();
      setZoom(zoom + (e.deltaY < 0 ? 0.15 : -0.15));
    },
    { passive: false },
  );
})();
function setZoom(next) {
  zoom = Math.round(Math.max(0.7, Math.min(1.45, next)) * 100) / 100;
  render(true);
}
let resizing;
window.addEventListener("resize", () => {
  clearTimeout(resizing);
  resizing = setTimeout(() => {
    if (mode === "map") mapView(nodes.filter(matches), true);
  }, 80);
});
function parseNum(raw) {
  if (typeof raw === "number" && Number.isFinite(raw)) return raw;
  const s = String(raw ?? "").trim();
  const m = s.match(/^([+-]?(?:\d+\.?\d*|\.\d+))(?:\s*(%|ms|s|x))?$/i);
  if (!m) return null;
  const val = Number(m[1]);
  return Number.isFinite(val) ? val : null;
}
function formatDelta(diff) {
  if (Math.abs(diff) < 1e-9) return "= 0";
  const abs = Math.abs(diff);
  const str = abs >= 100 ? abs.toFixed(1) : abs >= 1 ? abs.toFixed(2) : abs.toPrecision(3);
  const clean = str.replace(/\.0+$/, "").replace(/(\.\d*[1-9])0+$/, "$1");
  return (diff > 0 ? "▲ +" : "▼ -") + clean;
}
function metricLookup(node) {
  const map = new Map();
  for (const m of node.metrics || []) map.set(m.name, m);
  return map;
}
function metricsView(feed, visible) {
  const withMetrics = visible.filter((n) => n.metrics && n.metrics.length);
  if (!withMetrics.length) {
    const empty = emptyState("当前筛选范围内暂无可对比的数值指标。");
    empty.append(create("code", "--metric '指标名=results/summary.json#/field'"));
    feed.append(empty);
    return;
  }
  const depthMemo = new Map();
  function topoDepth(n) {
    if (depthMemo.has(n.id)) return depthMemo.get(n.id);
    const d = n.parents.length
      ? 1 + Math.max(...n.parents.map((e) => (byId.has(e.id) ? topoDepth(byId.get(e.id)) : 0)))
      : 0;
    depthMemo.set(n.id, d);
    return d;
  }
  const cur = byId.get(selected);
  let rows = withMetrics.slice();
  if (compareScope === "neighbors" && cur) {
    const relIds = new Set([
      cur.id,
      ...cur.parents.map((p) => p.id),
      ...nodes.filter((c) => c.parents.some((p) => p.id === cur.id)).map((c) => c.id),
    ]);
    const filtered = withMetrics.filter(
      (n) => relIds.has(n.id) || (cur.stage && n.stage === cur.stage) || n.id === baselineId,
    );
    if (filtered.length) rows = filtered;
  }
  if (!rows.some((n) => n.id === baselineId)) {
    const sortedBase = rows.slice().sort((a, b) => topoDepth(a) - topoDepth(b));
    baselineId = sortedBase[0].id;
  }
  const baseNode = byId.get(baselineId);
  const baseMetrics = baseNode ? metricLookup(baseNode) : new Map();

  const metricNames = [];
  for (const n of rows) {
    for (const m of n.metrics) {
      if (!metricNames.includes(m.name)) metricNames.push(m.name);
    }
  }
  const ranges = new Map();
  for (const name of metricNames) {
    const nums = rows
      .map((n) => parseNum(metricLookup(n).get(name)?.value))
      .filter((v) => v !== null);
    if (nums.length >= 2) {
      const min = Math.min(...nums),
        max = Math.max(...nums);
      if (max > min) ranges.set(name, { min, max });
    }
  }
  if (sortCol && metricNames.includes(sortCol)) {
    rows.sort((a, b) => {
      const va = parseNum(metricLookup(a).get(sortCol)?.value);
      const vb = parseNum(metricLookup(b).get(sortCol)?.value);
      if (va === null && vb === null) return topoDepth(a) - topoDepth(b);
      if (va === null) return 1;
      if (vb === null) return -1;
      return (va - vb) * sortDir;
    });
  } else {
    rows.sort((a, b) => topoDepth(a) - topoDepth(b));
  }

  const bar = create("div", "", "compare-bar");
  const baseLabel = create("label");
  baseLabel.append(document.createTextNode("基线节点"));
  const baseSel = create("select");
  baseSel.setAttribute("aria-label", "基线节点");
  for (const n of withMetrics) {
    const opt = new Option(n.title, n.id);
    opt.selected = n.id === baselineId;
    baseSel.add(opt);
  }
  baseSel.onchange = () => {
    baselineId = baseSel.value;
    render();
  };
  baseLabel.append(baseSel);
  bar.append(baseLabel);

  if (cur) {
    const scopeBtn = create(
      "button",
      compareScope === "neighbors" ? "显示全部筛选节点" : "仅看相邻与同阶段",
    );
    scopeBtn.onclick = () => {
      compareScope = compareScope === "neighbors" ? "all" : "neighbors";
      render();
    };
    bar.append(scopeBtn);
  }
  bar.append(create("span", rows.length + " / " + withMetrics.length + " 个节点", "small"));
  feed.append(bar);

  const wrap = create("div", "", "compare-wrap");
  const table = create("table", "", "compare-table");
  const thead = table.createTHead();
  const hr = thead.insertRow();
  hr.append(create("th", "节点"));
  for (const name of metricNames) {
    const th = create("th");
    const sb = create("button", "", "sort-col");
    const arrow = sortCol === name ? (sortDir > 0 ? " ↑" : " ↓") : "";
    sb.textContent = name + arrow;
    sb.onclick = () => {
      if (sortCol === name) sortDir = -sortDir;
      else {
        sortCol = name;
        sortDir = 1;
      }
      render();
    };
    th.append(sb);
    hr.append(th);
  }
  hr.append(create("th", "状态与结果"));
  const tbody = table.createTBody();
  for (const n of rows) {
    const tr = tbody.insertRow();
    tr.className = "compare-row";
    tr.dataset.selected = String(n.id === selected);
    tr.tabIndex = 0;
    tr.onclick = () => choose(n.id, false);
    tr.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        choose(n.id, false);
      }
    };
    const nameTd = tr.insertCell();
    const titleDiv = create("div", "", "compare-node-title");
    titleDiv.append(create("i", "", "dot " + color(n)), create("span", n.title));
    nameTd.append(titleDiv);
    if (n.stage || n.id) {
      nameTd.append(create("div", [n.stage, n.id].filter(Boolean).join(" / "), "compare-node-stage"));
    }

    const nMetrics = metricLookup(n);
    for (const name of metricNames) {
      const td = tr.insertCell();
      const m = nMetrics.get(name);
      if (!m) {
        td.append(create("span", "暂无数值", "muted"));
        continue;
      }
      const line = create("div");
      line.append(create("span", String(m.value), "cmp-val"));
      const curNum = parseNum(m.value);
      const baseNum = parseNum(baseMetrics.get(name)?.value);
      if (n.id === baselineId) {
        line.append(create("span", "基线", "base-pill"));
      } else if (curNum !== null && baseNum !== null) {
        line.append(create("span", formatDelta(curNum - baseNum), "delta-tag"));
      }
      td.append(line);
      const rng = ranges.get(name);
      if (rng && curNum !== null) {
        const pct = Math.max(8, Math.round(((curNum - rng.min) / (rng.max - rng.min)) * 100));
        const barWrap = create("div", "", "metric-bar");
        const fill = create("i");
        fill.style.width = pct + "%";
        barWrap.append(fill);
        td.append(barWrap);
      }
    }
    const statusTd = tr.insertCell();
    const meta = create("div", "", "group");
    meta.append(
      create("span", statusNames[n.status], "badge " + statusTone(n)),
      create("span", outcomes[n.outcome], "badge " + outcomeTone(n)),
    );
    statusTd.append(meta);
  }
  wrap.append(table);
  feed.append(wrap);
}
function feedView(visible) {
  const feed = $("feed");
  feed.replaceChildren();
  const keys = new Set(visible.map((n) => n.id));
  if (mode === "metrics") {
    metricsView(feed, visible);
    return;
  }
  if (mode === "list")
    for (const n of visible)
      feed.append(
        row(
          n,
          n.title,
          [n.stage, n.revision].filter(Boolean).join(" · "),
        ),
      );
  if (mode === "lessons") {
    for (const n of visible) {
      if (n.issue || n.lesson || bad(n) || n.status === "blocked") {
        feed.append(
          row(
            n,
            n.title,
            [
              n.issue && "未解问题 · " + n.issue,
              n.lesson && "研究经验 · " + n.lesson,
              !n.lesson &&
                !n.issue &&
                (n.reason || n.observation || briefStatus(n)),
            ]
              .filter(Boolean)
              .join("\n"),
          ),
        );
      }
    }
  }
  if (mode === "changes") {
    const h = pack.handoff;
    if (h) {
      const banner = create("div", "", "handoff-banner");
      const head = create("div", "", "handoff-head");
      const left = create("div", "", "group");
      left.append(
        create(
          "span",
          (h.has_checkpoint ? "已设交接基线" : "尚未确认交接基线") +
            (h.acked_at ? " · " + h.acked_at : ""),
          "badge " + (h.has_checkpoint ? "good" : "active"),
        ),
        create("code", h.receipt.slice(0, 10)),
      );
      const totalH =
        (h.added || []).length + (h.changed || []).length + (h.removed || []).length;
      head.append(
        left,
        create(
          "span",
          "未交接变化 " + totalH + " 项 · 待整理 " + (h.pending || []).length + " 项",
          "small",
        ),
      );
      const actions = create("div", "", "handoff-actions");
      const copyRep = create("button", "复制交接汇报");
      copyRep.onclick = () => copyText(buildHandoffMarkdown(), copyRep, "复制交接汇报");
      const copyAck = create("button", "复制 ack 命令");
      copyAck.onclick = () =>
        copyText("python3 scripts/research_tree.py --repo . ack " + h.receipt, copyAck, "复制 ack 命令");
      actions.append(copyRep, copyAck);
      banner.append(head, actions);
      feed.append(banner);

      feed.append(create("h3", "自上次交接（ack）以来的变化", "handoff-divider"));
      let ackItems = 0;
      for (const [ids, label] of [
        [h.added || [], "交接后新增"],
        [h.changed || [], "交接后更新"],
        [h.pending || [], "待整理简报"],
      ]) {
        const list = ids.filter((id) => keys.has(id)).map((id) => byId.get(id)).filter(Boolean);
        if (!list.length) continue;
        ackItems += list.length;
        feed.append(create("h3", label, "topic"));
        for (const n of list) {
          feed.append(row(n, n.title, n.observation || n.decision || n.issue || briefStatus(n)));
        }
      }
      const removedAck = (h.removed || []).filter(
        (id) => !$("stage").value && !$("facet").value && id.toLowerCase().includes($("search").value.toLowerCase()),
      );
      if (removedAck.length) {
        ackItems += removedAck.length;
        feed.append(create("h3", "交接后移出", "topic"));
        for (const id of removedAck) feed.append(create("p", id, "muted"));
      }
      if (!ackItems) {
        feed.append(
          create(
            "p",
            h.has_checkpoint ? "当前与上次交接基线一致。" : "暂无未交接的变化。",
            "muted",
          ),
        );
      }
      feed.append(create("h3", "最近一次同步（sync）的变化", "handoff-divider"));
    }
    if (pack.delta.initial)
      feed.append(create("p", "首次生成的节点清单。", "muted"));
    for (const [field, title] of [
      ["added", "新增"],
      ["changed", "更新"],
      ["removed", "移出当前索引"],
    ]) {
      const items = pack.delta[field].filter((v) =>
        field === "removed"
          ? !$("stage").value &&
            !$("facet").value &&
            v.title.toLowerCase().includes($("search").value.toLowerCase())
          : keys.has(v.id),
      );
      if (!items.length) continue;
      feed.append(create("h3", title, "topic"));
      for (const v of items) {
        const n = byId.get(v.id);
        let extra = (v.fields || []).join("、");
        for (const [k, names] of [
          ["status", statusNames],
          ["outcome", outcomes],
        ])
          if (v[k]) extra += " · " + v[k].map((x) => names[x] || x).join(" → ");
        feed.append(n ? row(n, v.title, extra) : create("p", v.title, "muted"));
      }
    }
  }
  if (!feed.childElementCount)
    feed.append(
      emptyState(
        mode === "lessons"
          ? "当前筛选范围内没有已记录的问题或经验。"
          : "当前筛选范围没有记录。",
      ),
    );
}
function render(reveal = false) {
  const visible = nodes.filter(matches);
  if (!visible.some((n) => n.id === selected)) {
    selected = visible[0]?.id;
    openReport = false;
    if (fromHash()) {
      const page = location.pathname + location.search;
      history.replaceState(
        null,
        "",
        selected ? page + "#node=" + encodeURIComponent(selected) : page,
      );
    }
  }
  document.body.dataset.detail = String(mobileDetail && Boolean(selected));
  $("navigator").hidden = mode !== "map" || !visible.length;
  $("scale").hidden = mode !== "map";
  $("zoomControls").hidden = mode !== "map";
  $("zoomReset").textContent = Math.round(zoom * 100) + "%";
  $("scale").textContent = overview ? "展开卡片" : "查看全景";
  $("viewtitle").textContent = modeTitles[mode];
  $("count").textContent = visible.length + " / " + nodes.length + " 个节点";
  $("mapScroll").hidden = $("legend").hidden = mode !== "map";
  $("feed").hidden = mode === "map";
  for (const b of document.querySelectorAll("[data-mode]")) {
    const on = b.dataset.mode === mode;
    b.setAttribute("aria-selected", String(on));
    b.setAttribute("tabindex", on ? "0" : "-1");
  }
  for (const pill of document.querySelectorAll(".stat-pill")) {
    const f = $("facet").value;
    const isPressed = pill.dataset.stat === "" ? f === "" : f === pill.dataset.stat;
    pill.setAttribute("aria-pressed", String(isPressed));
  }
  if (mode === "map") mapView(visible, reveal);
  else feedView(visible);
  detail();
  save();
}
$("title").textContent = document.title = model.title;
$("question").textContent = model.question;
if (pack.generated_at) {
  $("syncedAt").textContent = "更新于 " + pack.generated_at;
  $("syncedAt").hidden = false;
}
for (const [num, name, facetKey] of [
  [nodes.length, "节点", ""],
  [nodes.filter(active).length, "进行中或阻塞", "active"],
  [nodes.filter(bad).length, "失败或负结果", "trouble"],
]) {
  const s = create("button", "", "stat-pill");
  s.dataset.stat = facetKey;
  s.title = "点击按此类别筛选";
  s.append(create("b", String(num)), create("span", name));
  s.onclick = () => {
    $("facet").value = facetKey === "" ? "" : $("facet").value === facetKey ? "" : facetKey;
    render(true);
  };
  $("stats").append(s);
}
if (model.warnings.length) {
  const d = create("details");
  d.append(create("summary", model.warnings.length + " 条待核对记录"));
  const ul = create("ul");
  for (const w of model.warnings) ul.append(create("li", w));
  d.append(ul);
  $("notices").append(d);
}
for (const stage of [...new Set(nodes.map((n) => n.stage).filter(Boolean))])
  $("stage").add(new Option(stage, stage));
$("search").value = prior.query || "";
$("stage").value = prior.stage || "";
$("facet").value = prior.facet || "";
$("refresh").value = prior.refresh || "0";
for (const id of ["search", "stage", "facet"])
  $(id).addEventListener(id === "search" ? "input" : "change", () => render());
$("refresh").onchange = () => {
  save();
  armTimer();
};
const tabs = [...document.querySelectorAll("[data-mode]")];
for (const b of tabs) {
  b.onclick = () => {
    mode = b.dataset.mode;
    render(true);
  };
  b.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const next = tabs[(tabs.indexOf(b) + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    mode = next.dataset.mode;
    next.focus();
    render(true);
  });
}
$("theme").onclick = () => {
  theme = { system: "dark", dark: "light", light: "system" }[theme];
  applyTheme();
  save();
};
systemDark.addEventListener("change", applyTheme);
window.addEventListener("themechange", applyTheme);
new MutationObserver(applyTheme).observe(document.documentElement, {
  attributes: true,
  attributeFilter: ["class"],
});
applyTheme();
$("filterToggle").onclick = () => {
  const on = $("filters").classList.toggle("expanded");
  $("filterToggle").setAttribute("aria-expanded", String(on));
};
$("scale").onclick = () => {
  overview = !overview;
  render(true);
};
$("zoomOut").onclick = () => setZoom(zoom - 0.15);
$("zoomIn").onclick = () => setZoom(zoom + 0.15);
$("zoomReset").onclick = () => setZoom(1);
$("copyHandoff").onclick = () =>
  copyText(buildHandoffMarkdown(), $("copyHandoff"), "复制交接");
$("back").onclick = closeDetail;
$("home").onclick = () => {
  mode = "map";
  closeDetail();
};
document.addEventListener("keydown", (e) => {
  const tag = (e.target && e.target.tagName) || "";
  const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(tag);
  if (e.key === "Escape") {
    if (e.target === $("search") && $("search").value) {
      $("search").value = "";
      render(true);
    } else if (mobile.matches && mobileDetail) {
      closeDetail();
    }
    return;
  }
  if (typing) return;
  if (e.key === "/") {
    e.preventDefault();
    $("search").focus();
    return;
  }
  if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && selected) {
    const visible = nodes.filter(matches);
    const cur = byId.get(selected);
    if (!cur || !visible.length) return;
    if (e.key === "ArrowRight") {
      const child = visible.find((v) => v.parents.some((p) => p.id === cur.id));
      const idx = visible.findIndex((v) => v.id === cur.id);
      const next = child || visible[(idx + 1) % visible.length];
      if (next) choose(next.id, true);
    } else {
      const parent = cur.parents.map((p) => visible.find((v) => v.id === p.id)).find(Boolean);
      const idx = visible.findIndex((v) => v.id === cur.id);
      const prev = parent || visible[(idx - 1 + visible.length) % visible.length];
      if (prev) choose(prev.id, true);
    }
  }
});
window.addEventListener("hashchange", () => {
  const id = fromHash();
  if (id !== selected && byId.has(id)) choose(id, true);
  else if (!id && mobileDetail) {
    mobileDetail = false;
    render();
  }
});
window.addEventListener("pagehide", save);
if (fromHash() && byId.has(fromHash()) && !matches(byId.get(fromHash()))) {
  $("search").value = $("stage").value = $("facet").value = "";
}
armTimer();
render(true);
if (prior.selected === selected && Number.isFinite(prior.detailScroll))
  $("detail").scrollTop = prior.detailScroll;
