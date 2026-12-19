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
| 关系 | `follows`、`branches`、`tests`、`replicates`、`revises`、`merges` |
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

默认的 `sync` 和 `watch` 只读本地结果、更新 HTML 和待办状态，无需模型。已声明的 `--metric` 是实时读数。要把数值纳入定稿依据，请同时用 `--source` 指定稳定的结果汇总，或把最终指标写入节点的静态 `metrics`。摘要文件应尽量小，内容指纹默认覆盖 16 MiB 以内的本地依据，实时指标的 JSON 读取上限为 2 MiB。达到预计文件数可以触发一次待复核；运行状态及科学裁决由实验记录决定。

同一工作目录下的 Codex、Claude Code 和 Gemini 可共用本地交接账本。记录按语言放在 `.research-tree/local/`，其中的 Git 忽略文件使临时领取凭据留在本地。锁协调同一目录内的客户端，独立克隆拥有各自的领取记录；版本化的简报仍可用 Git 共享。使用外置 `--briefs` 手动领取时，账本位于该简报目录的 `local/`。单纯 `sync --out /outside/tree.html` 可继续用于只读快照。

`queue --offset 0 --limit 8` 查看待办。领取后证据更新、原领取过期或已被别人接手时，旧凭据无法覆盖简报。同一凭据成功提交后可重试，已有相同版本的简报会被复用。简报保存后的日常同步使用已有文字。旧格式简报若仍匹配原指纹，首次常规同步自动升级其版本标记；旧指纹已不匹配时保留复核提示。

`start` 展示自上次显式 `ack` 以来的净变化。交接者读完所有相关页后，可用同一快照回执确认。期间有节点、简报或实时读数变化时要重读。普通同步不推进交接点。需要逐次复原中间实验及曾推翻的解释时，让每次实质修正拥有自己的节点和源报告。

## 只读交接差异

`changes` 单独输出 Markdown，`inspect` 在完整简报末尾附上已有确认点以来的变化。每组最多显示 16 条，`changes --json` 给出完整结果。使用外置简报时命令须使用同一个 `--briefs` 目录和语言。没有确认点时 `has_checkpoint` 为假，不能将空差异解释成项目静止。旧版基线没有保存分项数据，会标记 `legacy`，下次明确确认后开始记录分项差异。

- `added`、`changed`、`removed` 按稳定 ID 识别，改 ID 会产生一条移出和一条新增。`records` 提供新增和变更节点的当前标题、执行状态与结果。`project_fields` 指明摘要、焦点等项目字段的变化。
- `details` 包含变化字段、可用的状态和结果对、文件计数、数值对、当前仍引用的变化文件和移出引用数。配对限于同一节点、两端唯一的同名 JSON 数值，除值以外的指标定义完全一致。监控损坏时保留警告。这里展示两次原始读数，因果解释和可比性由研究者确认。
- `via` 将其余关联下游 ID 指向距离某个直接变化更近一步的前驱 ID。多条等长路径仅提供一条，沿它回溯到直接变化即可。不会自动更改结论。`pending` 是独立的简报待办。
- 确认在本地账本保存 ID、状态、结果、读数、文件计数与各字段的指纹。没有归档旧报告正文、旧决定原文或已移出文件的内容。仅反映两次读取的净变化，无法找回期间已改回原值的短暂变化。

## 个人项目设置与证据

在 `.research-tree/project.json` 中使用 `summary` 指定当前判断，`focus` 指定启动节点 ID，`next` 指定下一步。外部简报目录同样支持这些展示字段。未显式选择时按活动状态与图结构给出默认视图，拓扑次序不能用作事件日期。设置 `git_commits` 为 1 至 5000 可读取本地仓库及已有远程跟踪引用中的提交。窗口外父提交保留在 `omitted_parents`。

`sources` 支持相对路径，或带 `path`、可选 `label`、可选小写 `sha256` 的对象。命令行 `add --pin` 会为显式的本地 `--source` 和 `--report` 记录预期摘要，大文件也按块读取。SHA-256 只能验证与指定版本一致。未固定的摘要表示本次读到的内容，不代表已人工确认。外部 URL 仅链接。缺失材料、过期简报与固定摘要冲突会显示警告。严格检查会额外拦截没有指纹的外部证据。节点记录自身不作为独立证据。

`metrics` 和 `watch_metrics` 支持 `unit` 与 `protocol` 字符串。后者应标识样本、预算、预处理、聚合和评价定义等需固定的条件。两项都提供同一非空协议时，还要核对文字 `scope` 是否一致。都未提供协议时，须有相同且明确的文字范围才能算差。JSON 指针本身不算对照协议。支持 ms 与 s 换算，百分比差用 pp；其他单位必须一致。无法读取或不可比时不猜值。对照条件由作者登记，工具未独立复现实验。

## 分项结论、验收和治理

在原生节点的元数据中，`held` 和 `retracted` 是数组，可写字符串或含 `text`、`sources` 的对象。可引用的保留项需要本节点内唯一的 `id`，可加 `scope`。撤回项可加 `reason` 与 `target`，例如 `packed#launch`。严格检查会报告不存在或不唯一的分项。只写节点 ID 不自动撤回任何分项。用 `revise packed --id limit --title "Restrict scope"` 新建修订，原节点保留。

`explain packed --json` 保留历史字段 `held`，同时提供 `not_explicitly_withdrawn` 和 `withdrawn_hereafter`。后者列出明确指向该条目的撤回节点与原因。文本输出和阅读器单独标出这些历史主张。它记录的是撤回行为，不判断其正确性。新证据重新支持同一判断时，给新版本另建主张 ID。相互冲突的修订仍需人工裁决。

`acceptance` 对象以 `state` 记录工程验收，可选 `unknown`、`pending`、`accepted`、`rejected`、`stale`，可加 `revision`、`scope`、`sources`。已通过时，节点和验收版本须同时存在且一致，否则检查警告。来源可用 `{"path":"reports/audit.md","sha256":"…"}`，将省略号换成文件的 64 位小写十六进制摘要。

### 固定读数的可选检查

在原生节点的静态数值指标中增加 `"binding":{"file":"results/replay.json","pointer":"/cold_ms"}`。同一文件必须在节点的 `sources` 中声明并固定 SHA-256。检查器按 JSON Pointer 读取最多 2 MiB 的 UTF-8 JSON，要求数值完全相同。先在汇总文件里统一精度和单位。无绑定的旧指标仍按原逻辑处理。

若某门槛仅依赖这一项读数，可在该门槛中添加以下对象作为 `test` 字段。示例见 examples/atlas。指向的节点须在该门槛的 nodes 中，名称、协议、范围和单位共同定位唯一读数。

```json
{"node":"cold","name":"P95","unit":"ms","protocol":"trace-A","scope":"cold","op":"<=","threshold":150}
```

比较符支持 <、<=、>、>= 和 ==。记录为 passed 或 failed 而实测判断相反时发出警告。无法核验读数、节点有监控告警或匹配不唯一时同样提示复核。`check --strict` 在这些警告下退出 2。检查器不改写裁决，也没有检查未声明的文字、复合条件、统计等效性或单位换算。跨 Windows 盘符生成页面时，附件仅显示仓库相对路径。放在同一盘可以直接点击。

`.research-tree/project.json` 中的 `governance` 可包含四组数组。

- `gates` 每项写 `id/title/criterion/state`，状态为 `unknown/pending/passed/failed/blocked`。用 `nodes` 或 `sources` 给出通过依据，可加 `on_fail`。
- `scenarios` 每项写 `id/title/when/decision/action`。例如 `"when":{"restart":"failed"}`，所有条件同时成立时标为匹配。
- `ladder` 每项写 `title/criterion`。`phases` 每项写 `title`，可加 `start/end/deliverable/status`。两者均可用 `nodes` 关联工作。

`.research-tree/landscape.json` 使用 `version: 1`。在 `branches` 登记 `id/title`，在 `entries` 登记 `id/title/branch/type`。类型为 `paper/blog/repo/critique/benchmark/other`。核验字段 `verified` 为 `verified/partial/disputed/unknown`。可加 `authors/date/short/details/skeptic/impact/sources`、布尔值 `is_ours` 和节点 ID 数组 `related_nodes`。跨条目关系放入 `links`，每项写 `from/to/kind` 和可选的 `reason`。用 `landscape check --strict` 检查。

## 安全更新

`update ID --patch FILE`、`project set --governance FILE` 和 `landscape upsert --from FILE` 都支持以下选项。文件参数用 `-` 可从标准输入读取 JSON。治理配置按整个对象替换。

- `--dry-run --json` 返回差异与 `old_digest`，不写入记录。
- `--if-match DIGEST` 只在目标文件仍匹配旧摘要时写入。冲突时重读并合并改动。
- `--request-id ID` 用于重放相同写入。保留最近 200 个请求，复用同一 ID 提交不同内容会报冲突。
