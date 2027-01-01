---
name: gzdc-sdlc-scrum
description: >-
  Lean solo Scrum workflow (local `_sdlc/scrum/` or Outline MCP): Task-First 9-column Sprint & 8-column Backlog,
  direct hot-context `{x.y.z}` coding without `.WorkTree`, milestone states, and short-prefix Outline patches.
---

# 单兵极速 Scrum 计划与当前分支直通执行 (`gzdc-sdlc-scrum`)

## 1. 托管后端与防炸表硬规范

1. **本地模式（无 `_sdlc/scrum/_ref.md`）**：直接读写 `_sdlc/scrum/{README.md, backlog.md, sprint{x.y.z}.md, completed/}`。
2. **Outline 云端模式（存在 `_sdlc/scrum/_ref.md`）**：
   - `SessionStart` 已注入各页面 Document UUID 时直接调用 `outline` MCP `fetch` / `update_document`（免先读 `_ref.md`；建页正文不带 `# `，表格页传 `fullWidth: true`）。
   - **高速写表 4 条红线**：
     1. **严禁 `editMode: "append"` 追加表格行**（必先 `fetch` 表格末行原文，用 `editMode: "patch"` 替换为 `末行原文 + \n + 新任务行`，行间零空行）；
     2. **短前缀改状态**：仅更新 `状态` 列时，`patch` 的 `findText` / `text` 仅截取替换前 8 列（`| <TaskID> | ... | <状态> | <依赖/波次> |`），不复读第 9 列 `实施详情`、禁传 `includeContent: true`；
     3. **单物理行 + `<br>` + 禁裸 `|`**：每条任务严格单物理行、分段只用 `<br>`、反引号内外禁未转义裸 `|`（9 列 Sprint 行恒为 **10 个 `|`**，8 列 Backlog 行恒为 **9 个 `|`**）；
     4. **超 15 单温和提醒**：活跃 `sprint{x.y.z}` 累计 `> 15` 单时，顺手温和提醒用户可适时封版归档开新迭代。

---

## 2. 极简里程碑流转与热上下文直通开发（零 `.WorkTree` · 免中间态空转）

`solo` 单人本机模式下，**不建 `../.WorkTree`、不计算并发波次、不冷启动编码或审计子智能体**，并跳过多角色跨机排队的冗余中间态（`⚪ 待Dev开发` / `🚀 待Ops部署` / `🔵 待QA验收`）：

1. **Step 1 · 确认分支与任务登记**：
   - 若 `git.enabled: true` 且当前不在 `{x.y.z}` 分支，从 `<devBranch>` 切出 `{x.y.z}` 分支（`git checkout <devBranch> && git checkout -b {x.y.z}`）；`git.enabled: false` 时跳过一切 Git 操作。
   - **新页面 / 新模块 / 复杂交互或架构变更**：先输出方案（及 `_sdlc/design/<subproject>/` 原型预览链接），在 `sprint{x.y.z}` 登记任务置为 **`👀 待PO确认`** 请用户拍板。
   - **局部微调 / 常规小需求 / `🐛 缺陷` 修复 / 用户明确要求直接写代码**：**免打断直通**！直接在 `sprint{x.y.z}` 锁好 4 段式 `实施详情`（若任务耗时长可置 `🟡 Dev开发中`，短平快任务可直接开发完一步置完成态，省去重复改表 I/O）。
2. **Step 2 · `{x.y.z}` 热上下文连续开发与自测**：
   - 直接在当前工作区 `{x.y.z}` 分支连续完成业务源码、单元测试、`delta/{x.y.z}/` 增量 SQL（如有）及 `deploy/infra/` 配置（如有）（批量跑整个 Sprint 时，若发现尚无 `实施详情` 的未明确裸单先集中向用户确认一次再写）；
   - 运行受影响子项目的测试/构建校验，以及 `<50ms` 合规脚本 **`python3 <plugin_root>/scripts/audit-sdlc.py --mode deliverable`**。
3. **Step 3 · 部署验证一步收口（问题当场直修，免建缺陷单内耗）**：
   - 按需在目标非生产环境（如 `local` / `dev` / `uat`）完成部署与功能验证（发现 Bug **当场直接改码修好重验**，无需在看板新建 `🐛 缺陷` / `🔧 待Dev修复` 单自己派自己）；
   - 验证通过后**一次性**将看板任务状态更新为 **`✅ QA通过({env})`**（或 **`✅ 已验证({env})`**，如无特定部署环境验证可标 `✅ QA通过(local)`），按需 `git commit` / `git push`。

---

## 3. 版本号与 9 列看板字段速查

- **纯数字版本号**：`{x.y.z}`（默认 `0.1.0`，十进制逢 9 进 1，如 `0.1.9` -> `0.2.0`）。
- **列结构（兼容存量 8 列迭代页）**：
  - **`sprint{x.y.z}`（9 列）**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情`（`依赖/波次` 默认填 `-` 或前置依赖说明）
  - **`Backlog`（8 列）**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`（状态固定 `📥 待排期`）
  - **任务ID**：`Backlog` 为 `{短码}-BL-{4位流水}`；Sprint 为 `{短码}-S{x.y.z}-{3位流水}`（定号后终身不变）。
  - **类型（4 态）**：`✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`；**优先级**：`🔥 紧急` / `🔷 正常` / `🔽 较低`。
  - **`solo` 常用里程碑状态**：`👀 待PO确认` → `🟡 Dev开发中`（可选） → `✅ QA通过({env})` / `✅ 已验证({env})` → `⏳ 待PO批准上线`（`prd` 发布前） → `🟢 已上线`（砍单：`🚫 已取消`；同时完全向下兼容团队 15 态全部状态值）。
  - **4 段式 `实施详情`（用 `<br>` 分隔，禁 `\n`、裸 `|` 及 `[待PO确认]` 等混写标签）**：
    - **`✨ 需求` / `🔧 优化`**：`1. 原型/流程引用`（`无 UI 变更免出原型`，或指向 `_sdlc/design/<子项目>/index.html` + 产品内点击路径，注明 `免出 flow` 或 `flow-<topic>.html`）`<br>2. 数据与契约变更<br>3. 核心改动落点与规则<br>4. 验证标准`；
    - **`🐛 缺陷`**：`1. 复现步骤与现象<br>2. 根因定位`（精确到模块/文件）`<br>3. 修复方案与影响面<br>4. 回归验证点`；
    - **`🛡️ 安全`**：`1. 风险类型与威胁面<br>2. 触发条件与利用路径`（脱敏）`<br>3. 加固方案与权限边界<br>4. 安全验证与回归标准`（正向验证 + 负向验证）。
