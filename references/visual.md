# 研究图的视觉契约（ResearchTree Design System）

主视图是一份可离线独立打开的交互式 HTML。读者在“全局脉络 → 单一实验 → 原始证据”三种尺度间切换；设计风格采用 **Editorial / Swiss + Data-Dense Research Dashboard**，让主线脉络、负结果证据和关键指标优先于装饰。

## 1. 核心原则与约束
- **离线零依赖**：完整页面不得依赖外部网络字体、CDN 脚本或外链图标；本地字体回退保持中英混排可读（正文 14–15px，最小标签 12px）。
- **主题继承与双色板**：优先继承宿主 CSS 变量（`--background`、`--card`、`--foreground`、`--primary`、`--success`、`--warning`），独立打开支持 `system` / `light` / `dark`。明暗两套主题正文对比度 ≥ 4.5:1，图形/连线 ≥ 3:1。
- **反模式禁止**：禁止在结构性 UI 控件中使用 Emoji；禁止无意义的炫彩渐变；禁止悬停/选中态引起卡片或按钮尺寸抖动。

## 2. 双轴语义着色规范（Status × Outcome）
执行状态与科学结果必须独立着色，严禁让 `outcome` 覆盖 `status` 徽章语义：
- **节点全局强调色（图谱节点/列表高亮）**：失败或负结果用警示色（`--bad`），进行中/阻塞用运行色（`--working`），已完成且非负结果用正常色（`--good`），其余用中性色（`--inactive`）。
- **详情页双徽章**：
  - 执行状态徽章：`completed` → `--good`，`running` / `blocked` → `--working`，`failed` → `--bad`，`planned` / `paused` / `unreviewed` → `--inactive`。
  - 科学结果徽章：`supported` → `--good`，`negative` → `--bad`，`mixed` / `inconclusive` → `--working`，`unassessed` → `--inactive`。
- **多通道冗余**：通过“文字标签 + 颜色 + 形状（圆点 vs 菱形）”共同区分，确保色盲读者和打印场景可辨。

## 3. 关系图画布与交互规范
- **阶段泳道与列标题**：连续相同 `stage` 的相邻深度列合并展示阶段区段标题，并与该阶段列组居中对齐；避免相邻列重复出现相同阶段标题。
- **连线与箭头同步**：SVG `<marker>` 箭头填充色必须与对应连线同步（默认态 `--wire`，选中态 `--primary-rt`）；`revises` 修正边使用虚线，选中节点相邻的非 `follows` 边展示关系标签。
- **跨层排布与画布操作**：按父节点平均行序进行轻量交叉最小化；支持缩略导航定位、全景/卡片切换、拖拽平移与缩放控制；空筛选结果必须提供一键“清除筛选”恢复入口。

## 4. 布局、触控与响应式断点
- **首屏工作区优先**：压缩 Hero 垂直留白，让研究脉络画布与详情面板在 1440×900 桌面视口首屏完整可用；支持点击统计指标卡联动筛选；右栏详情启用吸顶标题栏，进度条与关键指标置于长文本之前。
- **触控与热区**：桌面工具栏控件高度 ≥ 34px，移动端主要点击区 ≥ 44px；相邻按钮间距 ≥ 8px；全部可点击元素显式设置 `cursor: pointer`。
- **响应式与零溢出**：在 `360px`（窄屏）、`768px`、`1024px`、`1440px` 下不得出现整页横向滚动条；宽表与长代码块在容器内局部滚动；窄屏详情页保留明确的返回入口与 `Escape` 快捷键。

## 5. 交付前核对（Pre-Delivery）
修改 `assets/dashboard.html`、`assets/theme.css`、`assets/dashboard.js` 或 `assets/en.json` 后，必须用带分支、负结果、修正边与长报告的样例验证：
1. 双轴徽章语义正确（已完成 + 负结果不误红“已完成”）；
2. 选中连线与箭头同色、合并阶段列标题对齐；
3. 深浅主题对比度、键盘 `:focus-visible` 焦点、`prefers-reduced-motion` 与 `360px` 返回路径正常；
4. `assets/en.json` 覆盖所有新增中文 UI 字符串，且 `python3 -B -m unittest discover -s tests` 全部通过。
