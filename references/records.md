# 节点和仓库格式

每个手工节点只有一份可编辑的 Markdown 记录。开头的 `research-node` 代码块包含标准 JSON。文件名为 `<id>.md`，后接普通 Markdown。节点关系从前驱指向当前节点。`start` 会复用现有记录。

````markdown
```research-node
{
  "id": "holdback",
  "title": "独立任务复测",
  "stage": "确认实验",
  "status": "completed",
  "outcome": "negative",
  "parents": [{"id": "pilot", "kind": "replicates"}],
  "sources": ["results/holdback/summary.json"],
  "report": "reports/holdback.md",
  "revision": "node/holdback",
  "level": "预注册复测",
  "metrics": [{"name": "主要指标差值", "value": "示例", "scope": "说明单位和比较方向"}],
  "progress": {"glob": "results/holdback/seed-*.json", "expected": 5},
  "watch_metrics": [{"name": "已汇总种子数", "file": "results/holdback/summary.json", "pointer": "/n_seeds"}]
}
```

## 研究问题

在独立任务族上检验哪些具体预测？成功标准是什么？

## 观察结果

记录实际对照、指标、单位和偏差。用来源限定结论。

## 原因与解释

区分已验证原因、可能解释、尚未知之处。

## 未解问题

哪个替代解释还没有被排除？

## 研究经验

哪些做法值得复用？写明适用条件。

## 决定与下一步

记录继续、回滚、暂停或复测的决定和理由。
````

正文也识别英文标题 `Question`、`Observation`、`Explanation`、`Open questions`、`Lessons learned` 和 `Decision`。原报告可单独链接。页面按原文呈现简报，仅对超长报告截取前 96 KiB 左右。打开源文件可读全文。仅链接的原始数据文件保持在仓库中。

| 字段 | 可用值 |
|---|---|
| 执行状态 | `planned`、`running`、`completed`、`failed`、`blocked`、`paused`、`unreviewed` |
| 科学结果 | `supported`、`negative`、`mixed`、`inconclusive`、`unassessed` |
| 关系 | `follows`、`branches`、`tests`、`replicates`、`revises` |
| 来源 | 仓库根目录相对路径或 HTTP(S) 地址。外部地址按链接显示。 |
| 修正 | 新节点使用 `revises` 连接旧节点并记录缘由。相同节点的日常进度可直接更新。 |

## 两种导入方式

兼容 LabBranch 格式的 `dashboard/research_tree.json` 自动优先导入。保留原报告、阶段、指标、引用、源状态和图中关系。“passed”表示来源的阶段完成，科学结论需要查阅节点。“failed”保留为来源裁决，执行状态需据报告明确。“negative”保留为负结果。实线和虚线都表示清单中的连接，语义修正需要显式 `revises`。同一标签可以对应多个实验节点。

一般项目从阶段报告、预注册、结果摘要、常见笔记目录、根目录说明和 Git 里程碑标签中发现候选。只有代码的 Git 项目可以从最近一次涉及当前目录的提交进入。开场用 `history --limit 0` 检查更早的本地历史。对缺失于当前检出的报告，可将历史提交与现存复盘绑定为新节点。当前目录之外的托管平台、丢失的 Git 引用或未落盘的工作需要另行取证。

自定义 `.research-tree/project.json` 可扩展发现范围。`report_globs` 和 `tag_globs` 替换默认匹配，`catalog: null` 选择常规发现，`discover: false` 只展示手工记录和指定清单。例如：

```json
{
  "version": 1,
  "title": "表征学习研究",
  "question": "不同任务上的泛化由什么决定？",
  "report_globs": ["reports/**/*.md", "runs/*/summary.json"],
  "tag_globs": ["phase/*", "node/*"]
}
```

发现的候选有稳定 ID。在 `add` 时沿用该 ID 并用 `--report` 或 `--ref` 指向同一来源，可以补全简报并保留引用关系。已登记的来源会去重。缺文件在页面和 `check` 中提示。悬空前驱、重复 ID 或环会阻止生成，上一个成功页面仍可打开。

## 刷新与统计

`--progress-glob` 只统计匹配的普通文件。为每个实验选定唯一的终态产物，例如每个种子一份 `seed-*.json`。`--expected` 是计划份数。超过计划时仍展示实际数量。`--metric` 从不超过 2 MiB 的本地 JSON 汇总中读取标量，支持 RFC 6901 JSON Pointer。缺失、写到一半或指针错误会显示“暂无可读取数值”。小型文本文据随内容变化重新识别，大文件建议提供轻量汇总。

页面“同步变化”比较最近两次有内容差异的快照，展示新增、变更、移出索引的节点。重复同步保留原有变化记录。长期追溯使用版本化的节点文件、报告和标签。定时刷新在本机读取已落盘材料，无需模型调用或网络服务。打开页面后设置自动重读间隔，即可跟随文件更新。

## 多语言简报

用户明确指定的语言优先。中文或混合语境优先中文，连续英文讨论可选择英文。首次使用 `--lang en start` 会把英文写入新项目配置；之后的单次 `--lang zh` 或 `--lang en` 只改变本次视图。永久偏好存放在 `.research-tree/project.json` 的 `lang` 字段。命令行本身不会读取聊天记录，调用技能的助手据上下文选择。

旧报告可以保持原文，另写带版本标记的中文或英文简报。笔记的首行用 `# 标题`，正文用前述两种语言任一组标题。以下命令将一份已核对的简报登记到同一节点。

```sh
python3 "$TREE" --repo . --lang zh brief --id pilot --from /path/to/brief.md
python3 "$TREE" --repo . --lang zh sync
```

简报写入 `.research-tree/briefs/<lang>/<id>.md`，可在 Git 中共享。核对来源后用 `--update` 更新已有简报。源报告、指标或解释变化时，旧简报显示复核提示。点击“阅读原始报告”仍能核对原文。对只读仓库，可在 `brief` 和 `sync` 前加 `--briefs /outside/briefs`，同时给 `sync` 指定 `--out /outside/tree.html`。可选的 `briefs/<lang>/project.json` 提供 `title`、`question` 和 `stages` 的显示译名。生成器只排版已记录的文字，翻译和科学解释由阅读过材料的助手或研究者撰写。

## 异步交接与成本

默认的 `sync` 和 `watch` 只读本地结果、更新 HTML 和待办状态，无需模型。已声明的 `--metric` 是实时读数。要把数值纳入定稿依据，请同时用 `--source` 指定稳定的结果汇总，或把最终指标写入节点的静态 `metrics`。摘要文件应尽量小，内容指纹覆盖 2 MiB 以内的常见文本和数据格式。达到预计文件数可以触发一次待复核；运行状态及科学裁决由实验记录决定。

同一工作目录下的 Codex、Claude Code 和 Gemini 可共用本地交接账本。记录按语言放在 `.research-tree/local/`，其中的 Git 忽略文件使临时领取凭据留在本地。锁协调同一目录内的客户端，独立克隆拥有各自的领取记录；版本化的简报仍可用 Git 共享。使用外置 `--briefs` 手动领取时，账本位于该简报目录的 `local/`。单纯 `sync --out /outside/tree.html` 可继续用于只读快照。

`queue --offset 0 --limit 8` 查看待办。领取后证据更新、原领取过期或已被别人接手时，旧凭据无法覆盖简报。同一凭据成功提交后可重试，已有相同版本的简报会被复用。简报保存后的日常同步使用已有文字。旧格式简报若仍匹配原指纹，首次常规同步自动升级其版本标记；旧指纹已不匹配时保留复核提示。

`start` 展示自上次显式 `ack` 以来的净变化。交接者读完所有相关页后，可用同一快照回执确认；期间有节点或简报变化时要重读。普通同步不推进交接点。需要逐次复原中间实验及曾推翻的解释时，让每次实质修正拥有自己的节点和源报告。
