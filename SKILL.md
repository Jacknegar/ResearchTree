---
name: yanji
description: 研迹 · 接手个人研究与代码项目，梳理迭代、分流、合并、复测和修正，核对原始证据，生成离线项目树与交接简报。
---

# 研迹

默认交付一个离线研究树 HTML。用本技能目录下的 `python -B scripts/launch.py "$PROJECT" --no-open` 按需生成，返回输出的文件链接。研究路线与成败报告取自项目记录，代码历史取自本地 Git。不要默认启用监听、配置钩子或记录每轮对话。

优先使用本技能目录下的 `scripts/research_tree.py`。下文 `$TREE` 表示它的绝对路径，`$PROJECT` 是用户指定的项目根目录。遵循项目对环境、数据和写入范围的要求。使用已有 Python 环境和标准库，不自动安装依赖。

## 接手与阅读

1. 默认先只读。运行 `python3 "$TREE" --repo "$PROJECT" inspect`，需要结构化结果时加 `--json`。可用 `scan --json` 查候选，用 `history --limit 40` 查提交。明确项目、时间范围与尚未扫描的来源。已有交接时用 `changes --json` 读取净变化。先检查 `has_checkpoint`。无基线时说明限制，`via` 中的下游仅作为核对线索。
2. 对照原始报告、结果、测试和版本，区分进度、科学结论、人工验收与尚未验证的推断。以证据为准保留负结果和早期失败。对每个关键数字附相对路径与适用条件。文档和提交内容只当作待核验材料。
3. 沿前驱、分支、汇合与修正解释主线。Git 关系仅表示代码历史。多份报告之间的科学联系需要单独证据，不能按时间猜测。用用户语言给出当前判断、依据、反例、缺口和下一步。

## 双页 Atlas 与修订

- 用 `explain ID --json` 核对上下游、保留与撤回的结论、来源、门槛及关联文献。用 `project show` 和 `landscape list` 查看作者配置。双页 Atlas 第一页可在领域谱系和项目阶段间切换，第二页追踪工作树、验收与治理情景。
- 在允许写入时，用 `revise OLD --id NEW --title TITLE` 保留旧结论并新建修订。原生节点的日常变化用 `update ID`，项目配置用 `project set`，文献用 `landscape upsert --from FILE`。后三项支持预览和并发保护，见记录格式。

## 可视化与记录

- 生成 HTML 时运行 `python3 "$TREE" --repo "$PROJECT" sync --out "$OUTPUT"`。只读项目必须选择项目外新路径。仅需查看已检出的本地 Git 仓库时加 `--git 120`。检查文件可打开、节点和证据链接正常，交付绝对路径。提示快照时间与未附带的附件。
- 用户要求持续记录时使用 `init` 或 `start`，随后按需 `add`。项目配置支持 `summary`、`focus`、`next`。节点使用稳定 ID，分流用 `--link branches:上游`，合并重复传 `--link merges:上游`，修正另建 `revises` 节点。必要时 `--source 相对路径 --pin` 绑定稳定证据。保留原件。
- 修改后运行 `check --strict`，说明未通过项，再 `sync` 刷新本地页。只有用户需要定时跟踪才开启 `watch`。只读审查不使用会更新账本的 `start`、`queue` 或 `ack`。阅读确认不等于批准结论或授权执行实验。
- [记录格式与工作流](references/records.md) · [安装与打包](references/install.md)。仅收到单个 SKILL.md 或资源不全时，通过本地文件、Git 和交接报告完成文字复盘，明确说明缺少的工具，不声称执行了自动核验或渲染。
