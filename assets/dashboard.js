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
let mobileDetail = Boolean(
  fromHash() && byId.has(fromHash()) && prior.mobileDetail !== false,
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
function link(src) {
  if (!src.external && src.exists === false)
    return create("span", src.label + "（文件缺失）", "warning");
  const a = create("a", src.label);
  a.href = src.href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
function inline(parent, text) {
  for (const part of String(text).split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g)) {
    if (part.startsWith("**") && part.endsWith("**"))
      parent.append(create("strong", part.slice(2, -2)));
    else if (part.startsWith("`") && part.endsWith("`"))
      parent.append(create("code", part.slice(1, -1)));
    else parent.append(document.createTextNode(part));
  }
}
function markdown(parent, text) {
  const lines = text.split(/\r?\n/);
  let code = null,
    list = null,
    table = null;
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
      list = table = null;
      continue;
    }
    if (code) {
      code.append(document.createTextNode(ln + "\n"));
      continue;
    }
    if (!t) {
      list = table = null;
      continue;
    }
    if (/^\|.*\|$/.test(t)) {
      list = null;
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
      if (!list) {
        list = create("ul");
        parent.append(list);
      }
      const li = create("li");
      inline(li, t.slice(2));
      list.append(li);
      continue;
    }
    list = null;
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
  b.append(create("strong", text));
  if (subtitle) b.append(create("p", subtitle, "muted"));
  b.onclick = () => choose(n.id, true);
  return b;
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
      create(
        "p",
        nodes.length
          ? "没有匹配的节点。"
          : "项目已就绪。记录第一个研究问题后，可在这里查看节点简报。",
        "empty",
      ),
    );
    return;
  }
  const meta = create("div", "", "metadata group");
  const failedGate = n.original === "failed" && n.status === "unreviewed";
  if (failedGate) meta.append(create("span", "原报告判定未通过", "badge bad"));
  meta.append(
    create(
      "span",
      failedGate ? "执行状态待核对" : statusNames[n.status],
      "badge " + (failedGate ? "" : color(n)),
    ),
    create("span", outcomes[n.outcome], "badge"),
  );
  if (n.original && !failedGate)
    meta.append(create("span", "来源标记 " + n.original, "badge"));
  wrap.append(
    create("div", [n.stage, n.id].filter(Boolean).join(" / "), "stage"),
    create("h2", n.title),
    meta,
  );
  function section(name) {
    const box = create("section", "", "note");
    box.append(create("h3", name));
    wrap.append(box);
    return box;
  }
  for (const [k, title] of Object.entries(labels))
    if (n[k]) {
      const p = create("p");
      inline(p, n[k]);
      section(title).append(p);
    }
  if (n.progress) {
    const p = n.progress,
      box = section("实验进度");
    box.append(
      create(
        "p",
        p.count +
          (p.expected === null ? "" : " / " + p.expected) +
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
  if (
    !n.observation &&
    !n.reason &&
    !n.decision &&
    ["git", "discovered"].includes(n.origin)
  )
    section("归档状态").append(
      create("p", "已发现仓库记录。实验结论和原因待核对。"),
    );
  if (n.metrics.length) {
    const box = section("关键指标");
    for (const m of n.metrics) {
      const p = create("p", "", "metric");
      p.append(create("b", m.name), document.createTextNode(String(m.value)));
      if (m.scope) p.append(create("small", " · " + m.scope, "muted"));
      box.append(p);
    }
  }
  if (n.brief_state === "review")
    wrap.prepend(
      create("p", "源记录已更新，或简报尚未绑定版本。请复核译述。", "warning"),
    );
  const children = nodes.flatMap((c) =>
    c.parents.filter((e) => e.id === n.id).map((e) => ({ n: c, kind: e.kind })),
  );
  if (n.parents.length || children.length) {
    const box = section("相关节点");
    for (const e of n.parents) {
      const p = byId.get(e.id);
      const b = create("button", "← " + kinds[e.kind] + " · " + p.title, "rel");
      b.onclick = () => choose(p.id, true);
      box.append(b);
    }
    for (const child of children) {
      const b = create(
        "button",
        "→ " + kinds[child.kind] + " · " + child.n.title,
        "rel",
      );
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
    wrap.append(d);
  }
}
function mapView(visible, reveal) {
  const map = $("map");
  map.replaceChildren();
  if (!visible.length) {
    map.style.width = "100%";
    map.style.height = "auto";
    $("minimap").replaceChildren();
    map.append(create("div", "没有匹配节点。", "empty"));
    return;
  }
  const yStep = overview ? 76 : 99,
    padding = 18,
    depths = new Map(),
    rows = new Map(),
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
  const xStep = overview
    ? Math.max(
        85,
        Math.min(141, (pane.clientWidth - 2 * padding) / cols.length),
      )
    : 214;
  const cardW = overview ? xStep - 10 : 184,
    cardH = overview ? 60 : 83,
    portY = overview ? 12 : 42;
  map.classList.toggle("overview", overview);
  for (const n of visible) {
    const c = cols.indexOf(depth(n)),
      r = rows.get(c) || 0;
    rows.set(c, r + 1);
    positions.set(n.id, { x: padding + xStep * c, y: 0, c, r });
  }
  const width = Math.ceil(xStep * cols.length + 2 * padding - 1);
  const maxRows = Math.max(...rows.values()),
    height = Math.max(pane.clientHeight, yStep * maxRows + 58);
  for (const pos of positions.values())
    pos.y = 38 + (height - 50 - rows.get(pos.c) * yStep) / 2 + pos.r * yStep;
  $("navigator").hidden =
    width <= pane.clientWidth + 1 && height <= pane.clientHeight + 1;
  map.style.width = width + "px";
  map.style.height = height + "px";
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
  svg.setAttribute("aria-hidden", "true");
  map.append(svg);
  const defs = document.createElementNS(ns, "defs"),
    marker = document.createElementNS(ns, "marker"),
    arrow = document.createElementNS(ns, "path");
  for (const [k, v] of Object.entries({
    id: "tip",
    viewBox: "0 0 10 10",
    refX: "9",
    refY: "5",
    markerWidth: "5",
    markerHeight: "5",
    orient: "auto-start-reverse",
  }))
    marker.setAttribute(k, v);
  arrow.setAttribute("d", "M0 0 L10 5 L0 10 z");
  arrow.setAttribute("fill", "var(--wire)");
  marker.append(arrow);
  defs.append(marker);
  svg.append(defs);
  for (const n of visible) {
    const end = positions.get(n.id);
    for (const edge of n.parents) {
      const start = positions.get(edge.id);
      if (!start) continue;
      const x1 = start.x + (overview ? cardW / 2 + 7 : cardW),
        y1 = start.y + portY,
        x2 = end.x + (overview ? cardW / 2 - 8 : -2),
        y2 = end.y + portY,
        m = (x1 + x2) / 2;
      const p = document.createElementNS(ns, "path");
      p.setAttribute(
        "d",
        "M" +
          x1 +
          " " +
          y1 +
          " C" +
          m +
          " " +
          y1 +
          " " +
          m +
          " " +
          y2 +
          " " +
          x2 +
          " " +
          y2,
      );
      p.setAttribute(
        "stroke",
        n.id === selected || edge.id === selected
          ? "var(--primary-rt)"
          : "var(--wire)",
      );
      p.setAttribute("stroke-width", "1.7");
      p.setAttribute("fill", "none");
      p.setAttribute("marker-end", "url(#tip)");
      if (edge.kind === "revises") p.setAttribute("stroke-dasharray", "5 4");
      svg.append(p);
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
    } else b.append(create("small", briefStatus(n)), create("strong", n.title));
    b.onclick = () => choose(n.id);
    map.append(b);
  }
  const guides = new Set();
  for (const n of visible) {
    const pos = positions.get(n.id);
    if (guides.has(pos.x)) continue;
    guides.add(pos.x);
    const names = [
      ...new Set(
        visible
          .filter((v) => positions.get(v.id).x === pos.x)
          .map((v) => v.stage)
          .filter(Boolean),
      ),
    ];
    if (names.length) {
      const caption = create("span", names.join(" / "), "axis");
      caption.title = names.join(" / ");
      caption.style.left = pos.x + "px";
      caption.style.maxWidth = cardW + "px";
      map.append(caption);
    }
  }
  makeMini(visible, positions, width, height, cardW, cardH);
  if (reveal) {
    const b = map.querySelector("[data-selected=true]");
    if (b) {
      const pane = $("mapScroll");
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
      width: cardW - 12,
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
let resizing;
window.addEventListener("resize", () => {
  clearTimeout(resizing);
  resizing = setTimeout(() => {
    if (mode === "map") mapView(nodes.filter(matches), true);
  }, 80);
});
function feedView(visible) {
  const feed = $("feed");
  feed.replaceChildren();
  const keys = new Set(visible.map((n) => n.id));
  if (mode === "list")
    for (const n of visible)
      feed.append(
        row(
          n,
          n.title,
          [n.stage, briefStatus(n), n.revision].filter(Boolean).join(" · "),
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
      create(
        "p",
        mode === "lessons"
          ? "当前筛选范围内没有已记录的问题或经验。"
          : "当前筛选范围没有记录。",
        "empty",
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
  $("scale").textContent = overview ? "展开卡片" : "查看全景";
  $("viewtitle").textContent = modeTitles[mode];
  $("count").textContent = visible.length + " / " + nodes.length + " 个节点";
  $("mapScroll").hidden = $("legend").hidden = mode !== "map";
  $("feed").hidden = mode === "map";
  for (const b of document.querySelectorAll("[data-mode]"))
    b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
  if (mode === "map") mapView(visible, reveal);
  else feedView(visible);
  detail();
  save();
}
$("title").textContent = document.title = model.title;
$("question").textContent = model.question;
for (const [num, name] of [
  [nodes.length, "节点"],
  [nodes.filter(active).length, "进行中或阻塞"],
  [nodes.filter(bad).length, "失败或负结果"],
]) {
  const s = create("span");
  s.append(create("b", String(num)), name);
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
for (const b of document.querySelectorAll("[data-mode]"))
  b.onclick = () => {
    mode = b.dataset.mode;
    render(true);
  };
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
$("back").onclick = closeDetail;
$("home").onclick = () => {
  mode = "map";
  closeDetail();
};
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && mobile.matches && mobileDetail) closeDetail();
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
