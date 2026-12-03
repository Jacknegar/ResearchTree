---
name: yanji
description: 研迹 · Yanji. Initialize or resume a research repository at the start of a conversation. Map experiments, successes, negative results, evidence, revisions and lessons into a searchable offline research tree. Refresh progress during an experiment and prepare handoffs. 研究树、开场接手、研究进展同步、实验复盘。
---

# 研迹 · Yanji

Use the selected project as the repository. Resolve `scripts/research_tree.py` relative to **this SKILL.md**, including when the skill is installed elsewhere. In the commands below `TREE` is that absolute script path. The runtime needs Python 3.8 or newer. Git supplies history when available.

## 开场接手与初始化

优先用中文写开场汇报、节点简报和复盘。用户明确指定语言时遵从该选择。当前对话一直用英文时可用英文。缺少这些信号时沿用项目配置，首次默认为中文。通过全局参数指定，例如 `python3 "$TREE" --repo . --lang en start`。旧报告保留原文。对与汇报语言不同的资料，读原始来源后用 `brief` 写同语言的简报；本次要求覆盖整个课题时，为每个有依据的节点补齐。详见 [多语言简报](references/records.md#多语言简报)。

按用户意图选择入口。

- **日常同步或查看页面**：运行 `python3 "$TREE" --repo . sync`。返回页面路径、更新状态和警告数即可。只有用户追问，或有需要解释的里程碑时，再读取对应节点。持续监控只启动一次 `watch --interval 60`，后续轮询由本地 Python 完成。
- **新对话接手**：运行 `python3 "$TREE" --repo . start`。它初始化新目录或复用已有记录，从上次已确认的交接点列出变化，默认最多 8 个，同时显示待办总数和少量未解问题。读取相关节点已写好的简报；需要原始证据时再打开相应文件。用 `start --offset 8` 继续翻页。交接内容已实际覆盖且需要推进团队共同基线时，运行 `ack <snapshot>`。阅读、同步和翻页本身均保留未交接的变化。
- **完整归档或历史审计**：明确需要完整梳理时，使用 `start --full`、`history --limit 0`，再逐项检查报告、标签、旧提交。首次创建可加 `--title` 和 `--question`。只读展示可以使用 `sync --out /outside/tree.html`。

## 异步记录与领取

1. 正在做实验的成员宜在结果落盘时，把观察、原因（含未知）、决定直接写进节点。写作语言与项目一致的结构化节点可直接供其他成员复用。
2. `queue` 分页列出待整理条目。尚在增长的种子数和监测指标直接更新页面。达到计划份数、记录失败、收到定稿或旧简报需要复核时，队列按节点、证据版本和语言去重。达到计划份数表示可以核对结果。
3. 需要撰写简报时先运行 `claim --id <节点>`。得到 `null` 表示没有可领工作。仅在拿到凭据后读该节点的必要原文，使用 `brief --id <节点> --claim <凭据> --from <简报.md>` 提交。相同材料可跨对话、跨客户端复用。运行中的助手退出后，默认 15 分钟的领取期限会到期；可在领取时用 `--lease <秒>` 调整。
4. 当用户特意要求翻译仍在计划或运行中的节点，可直接使用 `brief`，已有有效领取的节点由领取者提交。数据格式、检查点和运行范围见 [记录约定](references/records.md)。

## 为后续实验记录节点

一次记录对应一个可独立复述的实验、决定或审计。`add` 创建一份可编辑的 Markdown 简报，报告路径为 `.research-tree/nodes/<id>.md`。已存在的记录可以就地补充运行进度。解释有实质修正时，保留原结论，新增节点并用 `--link revises:<旧节点>` 连接。跨阶段复测可用 `replicates`，分叉可用 `branches`。

```sh
python3 "$TREE" --repo . add --id first-run --title '首轮实验' --stage '先导' \
  --status running --question '预注册的主要指标能超过基线吗？' \
  --progress-glob 'results/first/seed-*.json' --expected 5 \
  --metric '验证损失=results/first/summary.json#/validation/loss'
python3 "$TREE" --repo . sync
```

分别记录执行状态和科学结果。运行完成但未达假设预期，可写 `completed / negative`。进程崩溃可写 `failed / unassessed`。在简报中写明预期、观察值与偏差、原因的证据强度、未决问题、经验和下一步。信息不足时写“原因待验证”，并列出可以区分解释的观测。已读文献、单次实验和独立复测可用不同证据等级。字段与导入规则见 [节点格式](references/records.md)。

## 正式实验中的定时刷新

里程碑、失败或修正落盘后运行 `sync`。用户需要持续更新时，用 `python3 "$TREE" --repo . watch --interval 60`。这是一个可用 Ctrl-C 停止的前台进程。若用户要求监控具体任务，沿用该任务已有的作业或会话管理方式，并报告进程实际状态。浏览器中“页面自动重读”可选刷新周期，重读后保留所选节点和筛选。

`watch` 会重新读取节点报告、证据摘要、已登记的文件计数和 JSON 指标。将研究者发现的问题写入“未解问题”，将有来源且说明适用条件的经验写入“研究经验”。图中可以筛选失败与负结果，查看本次同步改变了哪些记录，以及哪次复测修正了早先的解释。

## 跨成员与跨客户端同步

将 `.research-tree/` 内的 `project.json`、`nodes/`、`briefs/` 和所引用的仓库报告随项目保存。每个节点单独一份文件，成员合并后运行 `sync` 即可重建页面。页面内嵌了报告节选，可离线传阅。原始证据链接依赖相应仓库结构。已有外发或 Git 流程沿用项目约定，定时刷新只更新本地 HTML。

安装同一份技能到其他客户端或仓库的方式见 [安装与移植](references/install.md)。调整页面或在宿主中呈现时，沿用 [视觉约定](references/visual.md)。
