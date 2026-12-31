---
name: gzdc-sdlc-scrum
description: >-
  Manage 9-column Wave-aware Scrum planning (local `_sdlc/scrum/` or Outline MCP), Task-First 4-type 15-state lifecycle,
  short-prefix Outline status patches, and `>= 2` concurrent wave `.WorkTree` execution.
---

# 跨子项目 Scrum 敏捷计划与按波并发执行 (`gzdc-sdlc-scrum`)

## 1. 托管后端与 Outline 高速防炸表铁律

1. **本地模式（无 `_sdlc/scrum/_ref.md`）**：直接读写 `_sdlc/scrum/{README.md, backlog.md, sprint{x.y.z}.md, completed/}`。
2. **Outline 云端模式（存在 `_sdlc/scrum/_ref.md`）**：
   - 若 `SessionStart` 已注入各页面 Document UUID，直接调用 `outline` MCP `fetch` / `update_document`（免重复先读 `_ref.md`）；新建页面标题传 `title`、正文不带 `# `、表格页传 `fullWidth: true`。
   - **Outline 写表与高速改状态 5 条硬铁律**：
     1. **严禁 `editMode: "append"` 追加表格行**：`append` 会插入空行导致新行脱表退化为纯文本！新增行必先 `fetch` 复制表格末行原文作 `findText`，用 `editMode: "patch"` 替换为 `末行原文 + \n + 新任务行`（行间严格零空行）；
     2. **短前缀无回显流转状态/波次（保留完整 4 段详情）**：仅更新 `状态` 或 `依赖/波次` 列时，`update_document(editMode: "patch")` 的 `findText` 与 `text` **严格只截取该行前 8 列**（从行首 `| <TaskID> |` 到第 8 列末尾 `| <状态> | <依赖/波次> |`），**严禁复读第 9 列 `实施详情`，且严禁传 `includeContent: true`**；
     3. **单物理行 + `<br>`**：每条任务严格处于单一物理行，单元格内分段只用 `<br>`（禁真实换行或字面 `\n`）；
     4. **裸竖线 `|` 清零**：单元格正文与代码反引号内禁未转义裸 `|`（改用 `/`、`或` 或 `｜`），确保每条 9 列 Sprint 行恒为 **10 个 `|`**（8 列 Backlog 行恒为 **9 个 `|`**）；
     5. **超 15 单温和封版提醒**：当活跃 `sprint{x.y.z}` 累计任务数 **`> 15` 单**时，`@Tech-Lead` / `solo` 在排期或阶段汇报末尾温和提醒 PO 可适时封版归档并开启下一迭代。

---

## 2. 零切分支版本同步与「当波并发 `>= 2` 才建 `.WorkTree`」规范

先确认 `_sdlc/manifest.json` 的 `git` 配置（托管工作区若 `SessionStart` 告警 `configRevision != manifest.hubConfigRevision` 或未配 `git`，非总控角色立即暂停并输出 `👉 交接：@Tech-Lead`；`git.enabled == false` 时跳过所有 Git / Worktree 操作）：

1. **Step A · 版本分支 `{x.y.z}` 准备、按 PO 动作分流派单与零切分支同步**：
   - **`solo` / `@Tech-Lead`**：新 Sprint 从 `devBranch` 切出纯数字 `{x.y.z}` 分支（`git checkout <devBranch> && git checkout -b {x.y.z}`）；经 PO 确认原型与技术方案后锁死「实施详情」列（`⚪ 待Dev开发`）并执行 `git push -u origin {x.y.z}`——在多角色模式下：**① 选择「仅登记任务」（默认）时直接收束汇报，严禁输出交接行**；**② 选择「开发当前任务」时自动核查并纳入未开发的 `⚪ 待Dev开发` 前置依赖单，输出 `👉 交接：@Developer（指定开发任务：<TaskID清单>）`**；**③ 选择「执行整个 Sprint」时通过整期全量预检后输出 `👉 交接：@Developer（执行整个 Sprint）`**（纯环境迁移单直派 `👉 交接：@Ops`；`@Tech-Lead` 严禁建 `.WorkTree` 改业务代码）。
   - **`@Developer`（跨机零切分支同步，保留编译缓存）**：
     1. 执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 直接读取真实活跃版本 `{x.y.z}`（**免切回 `<devBranch>` 刷新文件时间戳**；顺手 `git branch -d {prev}` 清理已归档旧分支）；
     2. 检出并拉取 `origin/{x.y.z}`（若远端尚无 `origin/{x.y.z}` 但云端 `sprint{x.y.z}` 已有锁定待做单，基于 `origin/<devBranch>` 执行 `git checkout -b "{x.y.z}" && git push -u origin "{x.y.z}"` 自愈建分支）。
2. **Step B · 严格零重叠分波与按当波并发数执行（仅 `solo` / `@Developer`）**：
   - **Step B1 · 按派单范围领单与严格零重叠法则分波**：若上游指定了目标 `<TaskID>` 清单，仅提取该清单（及任何尚未开发的 `⚪ 待Dev开发` 前置依赖单），保持 Sprint 内其他无关 `⚪ 待Dev开发` 任务原状不动；仅在执行整个 Sprint 时提取全表待做单（`🔧 待Dev修复`、`🛡️ 安全`、`🔥 紧急` 优先于常规 `⚪ 待Dev开发`）。解析本次待做单的 `依赖/波次` 与 `实施详情` 改动路径（含 `db.py`、路由聚合入口、依赖清单等隐式公共文件）——**凡存在契约依赖或改动文件集合有任意 1 个相同文件，一律拆入先后波次（`Wave 1`、`Wave 2`…）**；单次短前缀 `patch` 回填 `依赖/波次` 列并将当波置为 `🟡 Dev开发中`。
   - **Step B2 · 按当波任务数分流（砍除 1 单波次 Worktree 冷启动）**：
     - **当波仅 1 单（`len(wave_tasks) == 1`，含全迭代仅 1 单，或重叠任务拆成 `Wave 1 (1单) → Wave 2 (1单)`）**：跳过 `.WorkTree` 与子智能体，**直接在当前 `{x.y.z}` 分支热上下文直通完成编码、定向验证与本地 `git commit`**！
     - **当波实际并发零重叠任务 `>= 2` 单（`len(wave_tasks) >= 2`）**：按同目录 [`references/worktree-wave-execution.md`](./references/worktree-wave-execution.md) 执行——主控串行创建 Worktree（`git worktree add -b "task/<TaskID>" "../.WorkTree/<repo-name>/<TaskID>" "{x.y.z}"`，按需软链 `.venv`/`node_modules`），在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `agent_type="gzdc-task-coder"` 与 `fork_turns="none"`；若当前 CLI 仅支持内置类型可回退 `agent_type="worker"` 并在 `message` 中附带任务围栏）为本波（`Wave k`）的所有 Tasks 并行创建子智能体，**随后必须调用 `wait_agent`（旧版 CLI 为 `wait`）阻塞等待本波所有已派发子智能体全部返回**后再进入串行合流（同样调用只读审计子智能体后也必须 `wait_agent` 并在主会话继续完成 `git push`、看板同步与末尾 `👉 交接` 后方可结束本轮）。；本波返回后在 `{x.y.z}` 串行 `git merge --no-ff` 并即刻 `git worktree remove "../.WorkTree/<repo-name>/<TaskID>" && git branch -d "task/<TaskID>"`（契约冲突单置 `⚠️ 待TL裁决` 并清理其 worktree）。
3. **Step C · 单次全量测试构建 + 秒级 `audit-sdlc.py` 门禁 + 同轮提测推送**：
   - 全部波次完成后，在 `{x.y.z}` 主仓统一跑 **1 次**受影响子项目全量测试与构建门禁；
   - 运行 `<50ms` 确定性门禁 **`python3 <plugin_root>/scripts/audit-sdlc.py --mode deliverable`**（无需默认冷启动 `gzdc-deliverable-auditor` 子智能体；若用户显式点名调用审计子智能体，**严禁将审计 `PASS` 文本当作主会话最终回复提前结束退出**）；
   - 用短前缀 `patch` 批量将已合流任务（含严重缺陷关联的原 `❌ QA未通过({env})` 单）置为不带环境名的 **`🚀 待Ops部署`**，执行 `git push origin {x.y.z}` 并在末尾输出 **`👉 交接：@Ops`**。

---

## 3. 前置锁单预检与 `TL → Dev → Ops → QA` 全自动接力 SOP

### 关卡 A：新增任务、群聊采集与方案锁死
1. **Task-First 与职责归属**：改码/改脚本前必确保活跃 `sprint{x.y.z}` 已有对应条目（定性为 **`✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`**）：
   - `@Ops` 直接维护扁平化 `deploy/infra/**`（淘汰旧脚本归档至 `_archived/`）与 `02_Seed_{env}.sql`、`03_Data*.sql`（非生产空库自动跑 `full/` + `delta/`，仅业务代码或 `01_DDL` 缺陷置 `🔧 待Dev修复` 打回 `@Developer`，连续 2 次未闭环置 `⚠️ 待PO裁决`）；
   - `@QA` 实测发现问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 单（非生产初始置 `🔧 待Dev修复` 免等 PO 确认直派修复，`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重缺陷置原单 `❌ QA未通过({env})`，小问题置原单 `✅ QA通过({env})`）；
   - 飞书群触发 **`@Tech-Lead /collect [补充说明]`** 时，按 [`references/feishu-collect.md`](./references/feishu-collect.md) 执行 5 分流并强制止步于人工 PO 门禁。
2. **显式状态流转、原型全量前置确认与 PO 3 动作派单分流**：
   - 未定方案置 **`📝 待TL设计`** → 方案（及原型）拟定后**无论改动大小一律置 `👀 待PO确认` 呈报确认**（严禁把待确认标签写进 `实施详情` 列；砍单置 `🚫 已取消`）→ PO 拍板后锁死完整 4 段式 `实施详情`（含具体改动路径）与 `依赖/波次` 前置依赖，置为 **`⚪ 待Dev开发`**；
   - `has_ui: true` 界面变更（含局部微调与加 CRUD）必先更新 `_sdlc/design/<子项目>/` 原型并整目录同步至 `<targetDir>/<子项目>/` 给出 `<domainPrefix>/<子项目>/index.html` 预览网址，**100% 停在 `👀 待PO确认` 等待 PO/用户确认，严禁小改免确认直通写代码**；
   - 多角色模式下 PO 确认方案后按所选动作分流：**仅登记任务**（默认，锁 `⚪ 待Dev开发` 不派单） / **开发当前任务**（精准派单目标 TaskID 清单并自动带上未开发的 `⚪ 待Dev开发` 前置依赖单，其他已登记单不动） / **执行整个 Sprint**（走下方关卡 B 全量预检后整期派单）。

### 关卡 B：整 Sprint 开工前全量预检与全自动接力
1. **第 1 步：全量 Tasks 预检（必查他人补录单）**：`fetch` 最新 `sprint{x.y.z}`，逐条核查全部活跃 Tasks（排除 `🟢 已上线` 与 `🚫 已取消`）是否存在 `📝 待TL设计` / `👀 待PO确认`、未锁定 4 段式详情，或**后面由其他人直接添加进 Sprint、还没有 `实施详情` 的 Task**。
2. **第 2 步：未锁单严禁开写/派单**：凡存在任何未锁定 Task，立即暂停派单（`@Developer` 领单发现亦须暂停请 `@Tech-Lead` 介入），由 `@Tech-Lead` 先补齐原型与技术方案置为 `👀 待PO确认` 并**集中向人类 PO 确认原型与技术细节**，全部锁死为 `⚪ 待Dev开发` 后再 `git push` 派单。
3. **第 3 步：全链路自动连续流转**：锁单后按第 2 节完成编码提测（`🚀 待Ops部署` → `👉 交接：@Ops`）→ `@Ops` 部署就绪汇报可达地址（`🔵 待QA验收({env})` → `👉 交接：@QA`；仅 `prd` 需先过 `audit-sdlc.py --mode pre-release` 置 `⏳ 待PO批准上线` 获 PO 当轮批准）→ `@QA` 免重跑 `audit-sdlc.py`/同 commit 本地构建单测并直接采信 `@Ops` `/health` 探针，执行按单增量 `git diff` 审查（同 commit 跨环境晋级免重审、无 UI 变更免读原型）与 `{env}` 变更业务实测（全部 `✅ QA通过({env})` 且无在途待修单时统一输出 `👉 交接：@Tech-Lead` 由总控汇总汇报 PO；`prd` 冒烟通过经 PO 确认后执行 `gzdc-sdlc-archive` 置为 `🟢 已上线`）。

---

## 4. 纯数字版本号 (`{x.y.z}`) 与 9 列看板规范

- **十进制纯数字版本号**：统一 `{x.y.z}`（默认 `0.1.0`），下一版本按十进制逢 9 进 1（如 `1.3.9` -> `1.4.0`）。
- **列结构（向下兼容存量 8 列迭代页）**：
  - **`sprint{x.y.z}` 标准 9 列**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情`
  - **`Backlog` 固定 8 列**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`
  - **任务ID**：`Backlog` 为 `{短码}-BL-{4位流水}`；排入 Sprint 定号 `{短码}-S{x.y.z}-{3位流水}` 后**终身锁定不变**。
  - **类型（4 态）**：`✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`；**优先级**：`🔥 紧急` / `🔷 正常` / `🔽 较低`。
  - **状态（15 态）**：`📥 待排期`（仅 Backlog） / `📝 待TL设计` / `👀 待PO确认` / `⚪ 待Dev开发` / `🟡 Dev开发中` / `🔧 待Dev修复` / `⚠️ 待TL裁决` / `⚠️ 待PO裁决` / `🚀 待Ops部署` / `🔵 待QA验收({env})` / `❌ QA未通过({env})` / `✅ QA通过({env})` / `⏳ 待PO批准上线` / `🟢 已上线` / `🚫 已取消`。
  - **完整 4 段式 `实施详情`（100% 完整保留信息量，不截断、不限字数；用 `<br>` 分隔，禁 `\n` 与裸 `|`，明确写出改动文件相对路径）**：
    - **`✨ 需求` / `🔧 优化`**：`1. 原型/流程引用`（`无 UI 变更免出原型`，或指向已完成「子项目全功能同壳 · 存量功能基线补齐 + 1:1 产品保真增量叠加」同步的统一主入口 `_sdlc/design/<子项目>/index.html` 并注明产品内真实点击路径，注明 `免出 flow` 或 `需产出 flow-<topic>.html`）`<br>2. 数据与契约变更<br>3. 核心改动落点与规则<br>4. 验证标准`；
    - **`🐛 缺陷`**：`1. 复现步骤与现象<br>2. 根因定位`（精确到模块/文件）`<br>3. 修复方案与影响面<br>4. 回归验证点`；
    - **`🛡️ 安全`**：`1. 风险类型与威胁面<br>2. 触发条件与利用路径`（脱敏）`<br>3. 加固方案与权限边界<br>4. 安全验证与回归标准`（正向验证 + 负向验证）。
