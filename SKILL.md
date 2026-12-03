---
name: yanji
description: 研迹 · 接手研究项目，沿实验、分支和修正追踪进展，从原始证据整理交接简报，并按需生成可离线打开的研究树。
---

# 研迹 · Yanji

把这份文件放到 `~/.agents/skills/yanji/SKILL.md`，然后在研究项目的新 Codex 对话中输入 `$yanji 接手当前目录`。项目专用安装可放到项目的 `.agents/skills/yanji/SKILL.md`。

## 接手与复盘

- 以用户指定的项目为范围。优先查看已有研究树、交接记录、预注册和近期 Git 提交。已有交接点时，从该处核对变化。
- 从报告、结果文件和日志核对重要结论。对每个重要节点写清假设、观测、证据路径和仍缺的验证。区分实验完成但结果为负、运行失败和结果尚未确认。
- 沿前驱、分支、复测和修正组织节点。后续结果推翻早期判断时，保留旧记录并连回修正它的节点。只记录证据能够支持的关系。
- 汇报主线进展、改动了哪些判断、当前阻碍和下一步。重要数字附来源。默认沿用用户语言。

## 同步与生成研究树

- 用户要求记录或同步时，沿用项目现有节点格式，更新相关节点并保留既有报告。没有节点格式时，可用 `.research-tree/nodes/` 下的 Markdown。文件使用稳定的节点名，包含关系、结论和源文件相对路径。
- 用户要求 HTML 时，优先使用项目已有的生成入口。否则使用下方内置模板生成 `.research-tree/index.html`。遇到已有页面且来源无法确认时，另存为 `yanji.html`。
- 交付前检查页面能打开，重要节点和证据链接可达。给出页面路径和新增、修正的节点。

需要定时刷新或多人领取待办时，可使用[原脚本版](https://github.com/Jacknegar/ResearchTree/tree/scripted-v1)。

## 内置网页模板

沿用项目字段。新节点参考[脚本版节点格式](https://github.com/Jacknegar/ResearchTree/blob/scripted-v1/references/records.md)，用 `status` 表示执行状态，用 `outcome` 表示科学结果。模板接收 `{ "title": "...", "question": "...", "nodes": [...] }`。节点需要唯一的 `id` 和 `title`，可带 `stage`、`status`、`outcome`、`question`、`observation`、`explanation`、`issue`、`decision`、`metrics`、`parents`、`report`、`sources`。指标沿用 `name`、`value` 和可选的 `scope`。关系用 `{"id":"上游节点","kind":"revises"}` 这样的对象，ID 使用小写字母、数字、连接号或下划线。来源可用路径字符串，或用 `{"label":"报告","path":"../reports/a.md"}` 指定名称。将节点记录里以仓库为基准的路径换算成以生成页面为基准的相对路径。

提取下方 HTML 代码块，用项目数据替换其中的 `__YANJI_DATA__`。用 JSON 序列化数据，再把其中每个 `<` 替换为字面量 `\u003c` 后插入。生成前检查本地证据存在，确认证据链接指向项目内已核对的文件。模板打开时会检查 ID、空标题、悬空关系和循环关系。HTML、样式和交互全部内嵌，保留页面与本地证据的相对目录结构即可离线查看。

视觉参考 [Awesome DESIGN.md](https://github.com/VoltAgent/awesome-design-md) 的设计规范写法。研迹采用浅色画布、细分隔线和单一蓝色强调。关系、执行状态和科学结果都有文字标签。

```html
<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>研究树</title>
<style>
  :root { font: 16px/1.6 "Inter", system-ui, sans-serif; color: #192a35; background: #f3f6f7;
    --paper: #fff; --line: #d7e1e7; --muted: #465e6c; --blue: #174e7c; --wash: #e5f0f8; }
  * { box-sizing: border-box; }
  body { margin: 0; }
  header, main { width: min(1150px, calc(100% - 2rem)); margin-inline: auto; }
  header { padding: 2.4rem 0 1rem; }
  h1 { font-size: clamp(1.75rem, 4vw, 2.75rem); line-height: 1.2; }
  h1, h2, h3, p { margin: 0; }
  header p, #meta, #count { color: var(--muted); }
  header p, #meta { margin-top: .45rem; }
  main { display: grid; grid-template-columns: minmax(15rem, 1fr) minmax(0, 2.3fr);
    align-items: start; gap: 1rem; padding-bottom: 2rem; }
  main[hidden] { display: none; }
  nav, article, #error { border: 1px solid var(--line); border-radius: 12px; background: var(--paper); }
  nav { padding: 1rem; }
  article { min-height: 10rem; padding: clamp(1rem, 3vw, 2rem); }
  article section { border-top: 1px solid var(--line); margin-top: 1rem; padding-top: .8rem; }
  article section p { white-space: pre-wrap; overflow-wrap: anywhere; }
  h3 { font-size: 1rem; }
  label { display: block; margin-top: .5rem; }
  input, select, button { font: inherit; color: inherit; }
  input, select { width: 100%; border: 1px solid #8297a5; border-radius: 6px; padding: .3rem .5rem; background: var(--paper); }
  #count { margin: .6rem 0 .25rem; }
  #index { padding: 0; margin: 0; list-style: none; }
  #index button { width: 100%; border: 0; background: transparent; border-radius: 6px; text-align: left; }
  #index button:hover, #index button[aria-current] { background: var(--wash); color: var(--blue); }
  button { cursor: pointer; padding: .35rem .55rem; overflow-wrap: anywhere; }
  .related { margin: .25rem; border: 1px solid var(--line); border-radius: 6px; color: var(--blue); background: var(--paper); }
  a { color: var(--blue); overflow-wrap: anywhere; }
  :focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
  #error { width: min(1150px, calc(100% - 2rem)); margin: 0 auto 1rem; padding: 1rem; color: #882828; }
  @media (max-width: 690px) { main { grid-template-columns: 1fr; } header { padding-top: 1rem; } }
</style>
<header><h1 id="title">研究树</h1><p id="question"></p></header>
<p id="error" role="alert" hidden></p>
<main>
  <nav aria-label="研究节点">
    <label for="search">查找节点</label><input id="search" type="search">
    <label for="outcome">科学结果</label>
    <select id="outcome"><option value="">全部结果</option></select>
    <p id="count" role="status"></p><ul id="index"></ul>
  </nav>
  <article id="detail" aria-label="节点详情"></article>
</main>
<noscript>启用浏览器 JavaScript 后即可离线查看节点。</noscript>
<script type="application/json" id="yanji-data">__YANJI_DATA__</script>
<script>
  "use strict";
  const by = id => document.getElementById(id);
  function element(tag, text) {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    return el;
  }
  const states = { planned: "计划中", running: "运行中", completed: "已完成", failed: "运行失败",
    blocked: "受阻", paused: "暂停", unreviewed: "待审核" };
  const outcomes = { supported: "支持假设", negative: "负结果", mixed: "结果混合",
    inconclusive: "证据不足", unassessed: "尚未评估" };
  const relations = { follows: "延续", branches: "分支", tests: "检验", replicates: "复测", revises: "修正" };
  function label(labels, value) {
    return Object.hasOwn(labels, value) ? labels[value] : value;
  }
  function sourceLink(source) {
    const raw = typeof source === "string" ? source : source?.path;
    if (typeof raw !== "string" || !raw.trim() || raw.includes("\\")) return null;
    const path = raw.trim();
    const external = /^https?:\/\//i.test(path);
    if (!external && /^(?:\/|[a-z][a-z0-9+.-]*:)/i.test(path)) return null;
    let url;
    try {
      url = new URL(path, document.baseURI);
    } catch {
      return null;
    }
    if (external) {
      if (!["https:", "http:"].includes(url.protocol)) return null;
    } else if (url.protocol !== location.protocol || url.origin !== location.origin) {
      return null;
    }
    const a = element("a", source.label || path);
    a.href = url.href;
    a.rel = "noreferrer";
    return a;
  }
  function run() {
    const { title, question, nodes } = JSON.parse(by("yanji-data").textContent);
    if (!Array.isArray(nodes)) throw new Error("缺少节点数组");
    const records = new Map();
    for (const node of nodes) {
      if (!node || typeof node.id !== "string" || !/^[a-z0-9_-]+$/.test(node.id) || typeof node.title !== "string" || !node.title.trim())
        throw new Error("节点需要合法 ID 和非空标题");
      if (records.has(node.id)) throw new Error("节点 ID 重复 · " + node.id);
      records.set(node.id, node);
    }
    const levels = new Map();
    function depth(node, active = new Set()) {
      if (levels.has(node.id)) return levels.get(node.id);
      if (active.has(node.id)) throw new Error("关系存在循环 · " + node.id);
      active.add(node.id);
      const upstream = (node.parents || []).map(edge => {
        if (!edge || !records.has(edge.id)) throw new Error("关系缺少上游节点 · " + node.id);
        return depth(records.get(edge.id), active);
      });
      active.delete(node.id);
      const level = (upstream[0] ?? -1) + 1;
      levels.set(node.id, level);
      return level;
    }
    nodes.forEach(node => depth(node));
    document.title = by("title").textContent = title || "研究树";
    by("question").textContent = question || "";
    for (const value of new Set(nodes.map(node => node.outcome || "unassessed"))) {
      by("outcome").append(new Option(label(outcomes, value), value));
    }

    let selected;
    function show(node) {
      const detail = by("detail");
      detail.replaceChildren();
      if (!node) {
        detail.append(element("p", nodes.length ? "没有符合条件的节点。" : "暂无研究节点。"));
        return;
      }
      detail.append(element("h2", node.title));
      const meta = element("p", [node.stage, label(states, node.status), label(outcomes, node.outcome || "unassessed")].filter(Boolean).join(" · "));
      meta.id = "meta";
      detail.append(meta);
      function section(heading, children) {
        if (!children.length) return;
        const block = element("section");
        block.append(element("h3", heading), ...children);
        detail.append(block);
      }
      for (const [key, heading] of Object.entries({ question: "研究问题", observation: "观察结果",
        explanation: "解释", issue: "未解问题", decision: "决定与下一步" })) {
        if (node[key]) section(heading, [element("p", node[key])]);
      }
      section("指标", (node.metrics || []).map(metric =>
        element("p", [metric.name, metric.value, metric.scope].filter(value => value != null && value !== "").join(" · "))));
      function related(id, kind) {
        const target = records.get(id);
        const button = element("button", label(relations, kind || "follows") + " · " + target.title);
        button.type = "button";
        button.className = "related";
        button.onclick = () => {
          by("search").value = "";
          by("outcome").value = "";
          selected = target;
          render();
          by("index").querySelector("[aria-current]")?.focus();
        };
        return button;
      }
      section("上游节点", (node.parents || []).map(edge => related(edge.id, edge.kind)));
      const downstream = nodes.flatMap(other => (other.parents || []).filter(edge => edge.id === node.id)
        .map(edge => related(other.id, edge.kind)));
      section("后续节点", downstream);
      const links = [node.report, ...(node.sources || [])].filter(Boolean).map(sourceLink).filter(Boolean);
      section("证据", links.map(a => {
        const p = element("p");
        p.append(a);
        return p;
      }));
    }

    function render() {
      const search = by("search").value.toLowerCase().trim();
      const outcome = by("outcome").value;
      const visible = nodes.filter(node => (!outcome || (node.outcome || "unassessed") === outcome)
        && [node.title, node.stage, node.id, node.observation].some(text => String(text || "").toLowerCase().includes(search)));
      if (!visible.includes(selected)) selected = visible[0];
      const index = by("index");
      index.replaceChildren();
      by("count").textContent = visible.length + " / " + nodes.length + " 个节点";
      for (const node of visible) {
        const row = element("li");
        const button = element("button", node.title);
        button.type = "button";
        row.style.paddingInlineStart = Math.min(levels.get(node.id), 4) * .45 + "rem";
        if (node === selected) button.setAttribute("aria-current", "true");
        button.onclick = () => {
          selected = node;
          render();
          index.querySelector("[aria-current]").focus();
        };
        row.append(button);
        index.append(row);
      }
      show(selected);
    }
    by("search").addEventListener("input", render);
    by("outcome").addEventListener("change", render);
    render();
  }
  try {
    run();
  } catch (error) {
    by("error").textContent = "研究树无法打开 · " + error.message;
    by("error").hidden = false;
    document.querySelector("main").hidden = true;
  }
</script>
```
