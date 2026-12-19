# 研迹从四个开源仓库学到什么

2026-12-12 · 面向单人研究和 AI 辅助开发。以下是源码与测试用例的静态审阅，链接指向读取的提交。没有运行其他项目，也没有做用户访谈或产品排名。

## 判断

隔几天回到一个项目，最费心的往往是判断旧结论能否继续使用。一次缓存实验可以执行成功、性能下降、随后又给另一个改进提供线索。Git 合并记录、实验表和聊天记录分别覆盖了一些线索。研迹优先让读者从“哪条判断变了”追到“改动在哪里、哪些分支与它有关、原始证据还在不在”。

建议继续用相同的数据核心提供本地 CLI、Skill 和离线页面。先验证两件事。完全陌生的项目，能否找到决定路线的负结果。第二次接手，能否跳过已经读过且没有变化的节点。下面四个项目分别能替代这段工作的一部分。

## Understand Anything · 交互式导读

[变化分析](https://github.com/Egonex-AI/Understand-Anything/blob/0d4ee57b5a517e674684ed7a14e027924878b1c2/understand-anything-plugin/src/diff-analyzer.ts#L22-L90) 从文件关联节点，处理包含关系，再提取相邻节点、边、层和无法映射的文件。[测试](https://github.com/Egonex-AI/Understand-Anything/blob/0d4ee57b5a517e674684ed7a14e027924878b1c2/understand-anything-plugin/src/__tests__/diff-analyzer.test.ts#L36-L91) 覆盖空输入、找不到映射和直接变化去重。[启发式导读](https://github.com/Egonex-AI/Understand-Anything/blob/0d4ee57b5a517e674684ed7a14e027924878b1c2/understand-anything-plugin/packages/core/src/analyzer/tour-generator.ts#L135-L207) 可以利用已有结构安排阅读顺序。[界面](https://github.com/Egonex-AI/Understand-Anything/blob/0d4ee57b5a517e674684ed7a14e027924878b1c2/understand-anything-plugin/packages/dashboard/src/components/DiffToggle.tsx) 分别统计直接与关联节点。

研迹的节点是迭代决策。导读从已有拓扑序选出起点、分流、汇合、修正、负结果、运行中、受阻、失败与焦点，合并同一节点的入选理由。变化路线只停留在当前能定位的新增或变更节点。下游保留一条最短回溯路径，合并后不会重复计数。读者仍能从详情展开全部前驱。移出项保留 ID，避免把已经移出的材料带进新页面。孤立的文档不会被日期强行连接。

## Entire CLI · 会话接手

[检查点列表](https://github.com/entireio/cli/blob/590bec163a97defec4cd489cfdcdf724e3daf937/cmd/entire/cli/checkpoint_list.go#L83-L177) 对已在预览中出现的记录去重。[JSON 合约测试](https://github.com/entireio/cli/blob/590bec163a97defec4cd489cfdcdf724e3daf937/cmd/entire/cli/checkpoint_list_test.go#L221-L279) 特意区分预览和已经拥有标识的检查点。[导出逻辑](https://github.com/entireio/cli/blob/590bec163a97defec4cd489cfdcdf724e3daf937/cmd/entire/cli/explain_export.go#L63-L89) 分开处理元数据和会话原文。

研迹将“已读到哪一版”“需要补写简报”“结果是否支持假设”分开。只有显式确认才推进阅读基线。待整理与本次变化重合时，页面在同一行标记。读取 `changes --json` 无需返回全部报告，也不采集聊天原文。共享前仍需检查节点标题、指标、路径和警告是否适合公开。

## DVC · 两个版本的指标

[指标入口](https://github.com/treeverse/dvc/blob/b59add99ee667f2b352cc1be337619f965fe3fea/dvc/repo/metrics/diff.py#L19-L61) 收集两端数据，并单独保留读取错误。[差异计算](https://github.com/treeverse/dvc/blob/b59add99ee667f2b352cc1be337619f965fe3fea/dvc/utils/diff.py#L18-L87) 对齐键并选择是否保留不变项。[测试](https://github.com/treeverse/dvc/blob/b59add99ee667f2b352cc1be337619f965fe3fea/tests/func/metrics/test_diff.py#L99-L171) 涵盖损坏、增加和移除的指标。

研迹的同节点两次读数可展示原值变化。名字必须在两次记录中都唯一，单位、已登记的协议、来源范围等全部元数据必须相同。非数值、重复、条件改变和读数损坏不展示数字配对。未填写协议时，同一记录的原始读数变化只用于跟踪。跨节点的指标比较仍需显式共同条件。文件计数不能自动判定执行已完成。

## Git Graph · 保留关系和比较范围

[图实现](https://github.com/mhutchie/vscode-git-graph/blob/d7f43f429a9e024e896bac9fc65fdc530935c812/web/graph.ts#L564-L589) 可按当前提交的祖先范围弱化其他分支。[比较入口](https://github.com/mhutchie/vscode-git-graph/blob/d7f43f429a9e024e896bac9fc65fdc530935c812/src/dataSource.ts#L423-L439) 区分两次提交和含工作区的比较。[测试](https://github.com/mhutchie/vscode-git-graph/blob/d7f43f429a9e024e896bac9fc65fdc530935c812/tests/dataSource.test.ts#L3644-L3688) 检查修改、重命名与新增。

研迹沿树跳转时保留周围分支，在小地图标识当前位置和视口。用户需要排除旁支时仍可单独聚焦路径。确认点和页面更新分别显示时间或范围。Git 窗口截断的父节点只标为边界。历史提交不能自动证明实验通过，改 ID 也不会猜成重命名。

## 复用范围与下一步

逐库查阅了 [Understand Anything 的 MIT](https://github.com/Egonex-AI/Understand-Anything/blob/0d4ee57b5a517e674684ed7a14e027924878b1c2/LICENSE)、[Entire CLI 的 MIT](https://github.com/entireio/cli/blob/590bec163a97defec4cd489cfdcdf724e3daf937/LICENSE)、[DVC 的 Apache-2.0](https://github.com/treeverse/dvc/blob/b59add99ee667f2b352cc1be337619f965fe3fea/LICENSE) 和 [Git Graph 的许可文本](https://github.com/mhutchie/vscode-git-graph/blob/d7f43f429a9e024e896bac9fc65fdc530935c812/LICENSE)。本轮独立实现，没有引入上述项目的源码、图标、依赖或测试素材。研迹自身的发布许可需要由权利人确定。

下一轮可用同一个项目、同一组问题比较原始文件、交接摘要和带导读的迭代树。记录找回依据所需时间，能否正确指出负结果怎样促成修正，能否区分直接变更与关联下游，以及记录者每次补写的时间。当前工程测试无法回答这些体验问题。若多客户端需要相同查询，可以复用只读 JSON 合约做 MCP 适配。GitHub URL 阅读和论文知识图谱仍需各自的提取与出处核对方案。
