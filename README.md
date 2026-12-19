# 研迹 · Yanji

在换人、换会话或准备汇报时，从一个项目中找回当前进度、分支为什么出现、哪些尝试汇合过，以及哪条证据改变了决定。

本地 Python 工具 + Agent Skill + 单文件离线阅读器。运行核心只用 Python 3.8+ 标准库。没有常驻服务、浏览器依赖包或模型 API。Git 可选。支持中文和英文界面。

## 一分钟体验

在源码根目录运行下面的命令，再打开生成的 `yanji-demo.html`。示例是虚构的离线搜索优化项目，能用来查看合并、修正和负结果。

```sh
python3 scripts/research_tree.py --repo examples/search sync --out yanji-demo.html
```

同一份 HTML 包含两页，按 `1`、`2` 切换。按 `/` 搜索，按 `T` 切换明暗主题。

- **01 项目全谱系与研究记录分类**。点“缓存”阶段，展开“缓存热门查询”，核对它如何执行完成却得到负结果。可以按阶段和结果筛选、查看指标矩阵或对照交接变化。
- **02 项目工作树与迭代路线**。从“缓存热门查询”沿修正关系找到“只缓存分词结果”，再看它如何与增量索引汇合。打开“视图工具”可以聚焦路径、切换方向、缩放或开启缩略导航。下方可读关键转折、证据和各阶段的下一步。

第一页的彩色分组来自记录的阶段。第二页的箭头只使用已有的上游关系。选中节点后可展开原始材料，按 Esc 关闭弹窗或回到树图。[阅读器操作说明](references/visual.md)

### 第四轮功能演示 · 文献与工作双页图谱

```sh
python3 scripts/research_tree.py --repo examples/atlas sync --out yanji-atlas.html
python3 scripts/research_tree.py --repo examples/atlas explain limit --json
```

打开 `yanji-atlas.html`，筛选“我方工作”，选择 **Warm-only correction**，从关联工作进入修订节点。对照保留的预热结果和撤回的冷启动结论，再点门槛下的情景预览。文献、人物和读数均为合成示例。可在 `sync` 前加 `--lang en`。

第四轮支持文献矩阵与跨分支关系、双向工作链接、分项撤回、版本验收和治理情景。可用 `project show` 和 `landscape list` 查阅配置，编辑前用 `--dry-run` 核对差异。详见[记录格式](references/records.md)。

## 体验第二次接手

```sh
python3 examples/review.py /path/to/new-demo
python3 scripts/research_tree.py --repo /path/to/new-demo changes
```

脚本只在新目录中模拟两次阅读和一次确认。打开其中的 `review.html`，点击“变化”里的“沿树查看变化”，核对冷启动复测为什么导致暂停发布。这个虚构案例里执行已完成，P95 从 910 ms 变为 1240 ms，结果为负，关联下游的低内存验证仍在计划中。单独点击“关键节点导读”可以从起点依次查看分流、负结果、修正和汇合。大图可用缩略导航拖动视口。

## 读取自己的项目

```sh
TREE=/path/to/ResearchTree/scripts/research_tree.py
PROJECT=/path/to/project
python3 "$TREE" --repo "$PROJECT" inspect
python3 "$TREE" --repo "$PROJECT" changes --json
python3 "$TREE" --repo "$PROJECT" scan --json
python3 "$TREE" --repo "$PROJECT" sync --out /path/outside/project.html
```

`inspect` 输出 Markdown 交接简报。加 `--json` 可取回节点、全部关系、摘要与告警。`changes` 单独读取确认后的净变化，没有确认基线时会说明。以上命令不在来源项目中创建记录。页面会嵌入节点、报告预览和相关数值变化，证据文件通过相对路径打开。页面可以离线阅读，单独转发 HTML 不会带走所有附件。分享前检查私有内容与文件路径。

已有本地 Git 仓库可以直接查看真实提交树。取最近的 120 次可达提交，读取 HEAD、本地分支和已存在的远程跟踪引用，不执行网络同步。

```sh
python3 "$TREE" --repo "$PROJECT" sync --git 120 --out /path/outside/commits.html
```

Git 模式需指定仓库顶层，窗口范围 1 至 5000。窗口以外的父提交会标记。Git 模式保留手工节点和指定清单，替代通用文档发现。提交按真实父关系连接，均标为待整理。合并提交只能说明代码历史。研究判断需要实验记录或验收依据。

## 持续跟踪

以下操作写入项目的 `.research-tree/`。先建立里程碑，发生重要变化时追加记录。

```sh
python3 "$TREE" --repo "$PROJECT" init --title "搜索时延" --question "能否降低冷启动开销？"
python3 "$TREE" --repo "$PROJECT" add --id base --title "固定对照" --status completed
python3 "$TREE" --repo "$PROJECT" add --id index --title "增量索引" --link branches:base --status running
python3 "$TREE" --repo "$PROJECT" add --id cache --title "分词缓存" --link branches:base --status planned
python3 "$TREE" --repo "$PROJECT" add --id combined --title "组合验证" --link merges:index --link merges:cache
python3 "$TREE" --repo "$PROJECT" start
```

打开 `.research-tree/index.html`。直接编辑 `.research-tree/nodes/*.md` 中的进度和观察，再执行 `sync`。当前判断变了就新增带 `--link revises:旧ID` 的节点，保留原记录。用 `--source results/summary.json --pin` 绑定本地文件 SHA-256。输出变化需要人工解释，研迹不能据此判断因果。

- 项目摘要可在 [project.json 示例](examples/search/.research-tree/project.json) 中查看。`summary`、`focus`、`next` 分别指定摘要、打开的节点和下一步。未指定时从执行状态、图结构和记录提取。已完成数只统计执行状态。
- `check` 检查结构并显示警告。`check --strict` 在缺文件、摘要不符、无内容指纹等情形下返回 2。结构、参数或读取错误返回非零。对照差值仅在单位兼容、对照条件明确且一致时计算。工具不会证明实验有效。
- `start` 显示交接变化。读完后可用 `ack <snapshot>` 设置共享阅读基线。之后用 `changes` 查看新增、移出、状态和结果变化、同一记录的原始数值对照、已变更证据和关联下游。只有显式确认才推进基线。页面的“交接摘要”支持复制或保存 Markdown。
- `watch --interval 60` 在前台定时更新文件，Ctrl+C 停止。页面独立选择是否自动重读。关闭终端后网页保留最后生成的快照。
- `--lang en` 放在子命令之前，只切换读者界面和已有简报，不翻译原始材料。

## 在 Agent 中使用

完整安装请保留 `SKILL.md`、`scripts/`、`assets/` 等文件。直接用 CLI 无须安装 Skill。

```sh
python3 scripts/install.py --package dist/yanji.zip
```

解压后将 `yanji/` 放到客户端技能目录。在新对话中输入 `$yanji 接手当前目录，先只读查看进度和未解问题`。已有旧版单文件技能可以继续做文字接手，使用完整界面需要这份新版安装包。安装脚本保护已有不同版本。[安装说明](references/install.md) · [节点与证据](references/records.md) · [界面与交互](references/visual.md)

## 工程检查

```sh
python3 -B -m unittest discover -s tests -v
node tests/browser.cjs
```

第二条为可选的开发检查，需要现有 Playwright 和 Chromium，可通过 `CHROMIUM_PATH` 指定可执行文件。浏览器用例检查离线运行、路径聚焦、搜索、指标换算、对照限制、主题和窄屏交互。安装包不会携带测试依赖。

当前版本面向个人本地项目。论文解析、远程 URL 抓取和云端 Agent 服务尚未接入。[四个相关开源项目的源码审阅与产品取舍](docs/source-review.md)
