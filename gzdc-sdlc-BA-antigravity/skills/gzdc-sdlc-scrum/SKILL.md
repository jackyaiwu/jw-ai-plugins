---
name: gzdc-sdlc-scrum
description: >-
  Manage cross-subproject Agile Scrum planning in either local _sdlc/scrum/ markdown files or remote
  Outline documents (https://github.com/outline/outline via Outline MCP when _sdlc/scrum/_ref.md exists).
  Enforces Task-First verification, 4-state item classification ('✨ 需求', '🐛 缺陷', '🔧 优化', '🛡️ 安全'),
  upfront clarification to lock type-specific '实施详情' (Implementation Details) with graded HTML prototype
  confirmation before coding, pre-flight auditing of all items for uninterrupted whole-sprint batch execution,
  pure numeric {x.y.z} base-10 versioning, fixed 8-column tables, 15-state role & env-explicit lifecycle
  ('📥 待排期', '📝 待TL设计', '👀 待PO确认', '⚪ 待Dev开发', '🟡 Dev开发中', '🔧 待Dev修复',
  '⚠️ 待TL裁决', '⚠️ 待PO裁决', '🚀 待Ops部署', '🔵 待QA验收({env})', '❌ QA未通过({env})',
  '✅ QA通过({env})', '⏳ 待PO批准上线', '🟢 已上线', '🚫 已取消'), and permanently locked task IDs.
  Use whenever adding tasks/bugs/optimizations/security items, starting single-item or whole-sprint coding,
  updating task status, or planning sprints.
---

# 跨子项目 Scrum 敏捷计划与整迭代连续执行 (`gzdc-sdlc-scrum`)

## 1. 先判定托管后端（本地 `_sdlc/scrum/` vs Outline MCP）

操作前先检查 **`_sdlc/scrum/_ref.md`** 是否存在：
1. **本地模式（`native` — 无 `_ref.md`）**：直接读写本地 `_sdlc/scrum/{README.md, backlog.md, sprint{x.y.z}.md, completed/}`。
2. **Outline 云端模式（`outline` — 存在 `_sdlc/scrum/_ref.md`）**：
   - 读取 `_sdlc/scrum/_ref.md` 获取 `迭代管理`、`Backlog`、当前活跃 `sprint{x.y.z}` 与 `completed` 的 **Document ID**，全程通过 **`outline` MCP 工具**读写（更新已有页面优先用 `update_document` 的 `editMode: "patch"` 局部替换；新建页面标题走 `title` 参数、正文不以 `# ` 开头、表格页传 `fullWidth: true`）；
   - *(多机/多服务器提醒：因 MCP 凭证存于各机 git-ignored 的 `.agents/mcp_config.json` 不随 Git 推送，若当前角色所在机器尚未挂载 `outline` MCP，先提醒用户在本机配好 MCP 凭证，**严禁因连不上 Outline 而在本地 `_sdlc/scrum/` 新建任何实体 `.md` 文件**；新建下一活跃迭代时同步更新 `_sdlc/scrum/_ref.md`。)*

---

## 2. Git 版本分支与 `.WorkTree` 任务隔离开发规范（按角色分权）

开始任何 Sprint 规划或 Task 编码前，先读取 `_sdlc/manifest.json` 中的 `git` 配置：

1. **未配置 `git` 字段时（首次启动/升级补配）**：
   - **`solo` 或 `@Tech-Lead`**：只读检查本地 Git 状态（无 Git / 仅 1 个分支 / 多个分支），按 `gzdc-sdlc-init` 规则**给出自动推断的推荐开发基准分支（优先已有 `dev`/`develop`，其次当前主干分支）并向用户确认**是否启用 Git 及选定 `devBranch`，确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。
   - **`@Developer` / `@BA`**：因受角色门禁保护无权修改 `manifest.json` / `_sdlc/README.md`，**必须先暂停并通知 `@Tech-Lead` 完成 Git 基准分支配置**后再执行后续动作。
2. **当 `git.enabled == false`（不启用 Git）**：
   - 跳过所有 Git 分支、`git pull/push` 与 worktree 操作，直接在本地文件完成修改、验证与状态更新即可。
3. **当 `git.enabled == true`（启用 Git 分支与 `.WorkTree` 工作流，按角色严格分工）**：
   - **Step A · Sprint 版本分支 `{x.y.z}` 准备（`solo` / `@Tech-Lead` 切分支；`@Developer` 拉取同步）**：
     - **`solo` / `@Tech-Lead`**：每次开始新 Sprint（版本 `{x.y.z}`，如 `1.0.3`）前，检查本地（及远端）是否已存在纯数字版本号分支 `{x.y.z}`；若不存在，从已确认的开发基准分支 `devBranch`（有远端时先 `git pull`）切出：
       ```bash
       git checkout <devBranch>
       git checkout -b {x.y.z}
       ```
       在 `{x.y.z}` 分支完成 `_sdlc/design/` 原型同步与 `sprint{x.y.z}` 第 8 列「实施详情」锁死后：若有本地文件变更须先在 `{x.y.z}` 执行 `git add` + `git commit`（保持主工作区干净；若为 Outline 模式且本轮无 UI 原型等本地文件改动，工作区本就干净则无需 commit），**无论本地是否有新 commit，`@Tech-Lead` 都必须执行 `git push -u origin {x.y.z}` 确保远端存在该版本分支**，并在回复末尾独立成行写出 **`👉 交接：@Developer`** 派单（**`@Tech-Lead` 到此止步，严禁执行 Step B/C 创建 `.WorkTree` 编写业务源码**）。
     - **`@Developer`（运行在独立电脑/服务器）**：**严禁仅凭本机旧分支上的 `manifest.json` 盲目 `git pull`**（防止 `@Tech-Lead` 在另一台机器已完成上版归档并切入新版本 `{next}` 后，本机仍停留在旧版本分支）！开工前必按以下三步同步远端最新迭代：
       1. `git fetch origin --prune --tags`；
       2. `git checkout <devBranch> && git pull origin <devBranch>`，重新读取最新 `_sdlc/manifest.json` 的 `currentVersion`（确认真实活跃版本 `{x.y.z}`），若本机仍留有已合入 `<devBranch>` 的历史版本分支（如上一版 `{prev}`），顺手执行 `git branch -d {prev}` 清理本机旧分支；
       3. 切换到活跃版本分支：若 `origin/{x.y.z}` 已存在，执行 `git checkout "{x.y.z}" && git pull origin "{x.y.z}"`（首次检出用 `git checkout -b "{x.y.z}" --track "origin/{x.y.z}"`）；**若远端尚不存在 `origin/{x.y.z}` 但 `sprint{x.y.z}`（如 Outline 云端纯后端/缺陷迭代）已存在锁死好的待做任务，直接基于最新 `origin/<devBranch>` 执行 `git checkout -b "{x.y.z}" && git push -u origin "{x.y.z}"` 自愈建好远端版本分支**，确认主工作区干净后进入 Step B。
   - **Step B · 本机项目同级 `.WorkTree` 隔离开发各 Task（仅 `solo` / `@Developer` 在本机执行，主会话驻留主仓）**：
     - 始终保持当前 AI CLI 主会话驻留在主项目根目录（确保未入库的 `.role.developer.md`、角色插件 Hooks 与 `outline` MCP 持续生效），在本机项目根目录同级创建 `.WorkTree` 目录（`../.WorkTree/<项目目录名>/`），每个 Task 基于干净的本地 `{x.y.z}` 版本分支创建独立 worktree 与临时任务分支 `task/<TaskID>`（若主仓存在 `.role.*.md`，可顺手软链至 worktree 防止子进程迷失角色）：
       ```bash
       mkdir -p "../.WorkTree/<repo-name>"
       git worktree add -b "task/<TaskID>" "../.WorkTree/<repo-name>/<TaskID>" "{x.y.z}"
       ```
     - 将该 Task 置为 `🟡 Dev开发中`（Outline 模式立即经 MCP 更新；本地模式在 worktree 内更新；编码期若遇原型/契约冲突无法自决则暂停置为 `⚠️ 待TL裁决` 通知 `@Tech-Lead`），在 worktree 目录内完成业务代码、单元测试、`delta/{x.y.z}/` 增量脚本开发与本地编译/Lint/单测验证，将该 Task（若为修复严重缺陷的 `🐛 缺陷` 单，同步将其关联的原 `❌ QA未通过({env})` 任务）更新为不带具体环境名的 **`🚀 待Ops部署`**，并将变更提交到该 worktree 分支（`git -C "../.WorkTree/<repo-name>/<TaskID>" add -A && git -C "../.WorkTree/<repo-name>/<TaskID>" commit ...`）。
   - **Step C · Task 完成后合并回本机版本分支、删除本机 Worktree、执行交付物自检并推送（仅 `solo` / `@Developer` 执行）**：
     - 切回本机主工作区的版本分支 `{x.y.z}`（多角色/有远端时**先执行 `git pull origin "{x.y.z}"`** 同步期间 `@QA` 或 `@Tech-Lead` 在其他机器推送的状态/新增缺陷单更新，避免后续 push non-fast-forward 冲突），再将 Task 的 worktree 分支合并进来：
       ```bash
       git checkout "{x.y.z}"
       # 若已配置远端 origin（多角色跨机必做）：git pull origin "{x.y.z}"
       git merge --no-ff "task/<TaskID>" -m "feat(<TaskID>): merge task into {x.y.z}"
       ```
     - 若多 Task 并行或远端同步出现合并冲突，须先在 `{x.y.z}` 解决冲突并复跑测试确认全绿；**确认 merge 成功后**，立即删除本机对应的 worktree 并清理临时任务分支（严禁在 merge 失败或冲突未解时删除）：
       ```bash
       git worktree remove "../.WorkTree/<repo-name>/<TaskID>"
       git branch -d "task/<TaskID>"
       ```
     - **合并清理后交付物自检与链式交接（防漏合 Worktree）**：**在 worktree 已合并回本地 `{x.y.z}` 且已删除清理之后、`git push origin {x.y.z}` 之前**，调用只读子智能体 **`gzdc-deliverable-auditor`**（同时核验 `git worktree list` 无残留未合并 worktree 且 `_sdlc/` 三域契约全部 `PASS`）；随后执行 `git push origin {x.y.z}`，并在回复末尾独立成行写出 **`👉 交接：@Ops`**（或群上下文声明的真实 `@机器人名称`）触发部署。

---

## 3. 「技术/实施方案经 PO 确认锁死」与「Dev → Ops → QA 全自动接力」SOP

设计第 8 列 **`实施详情`** 的核心分工是：**`@Tech-Lead`（及 `solo` 规划期）在动工写代码前与用户/PO 深度确认产品细节、技术方案与实施方案（防止方案不被认可导致整条流水线返工）；一旦方案锁死入表，后续 `@Developer` 编码、`@Ops` 检查 DB 存量影响并部署环境、`@QA` 审查实测及 `🐛 缺陷` 建单返修全程自动连续流转，零无谓停顿**。严格执行以下两大关卡：

### 关卡 A：添加单个条目、规划方案或直接请求修改代码时
1. **Task-First 与类型定性**：
   - 若用户直接请求修改业务代码/SQL/部署脚本，先核查活跃 `sprint{x.y.z}` 是否已有对应条目；若无，必须先按实际性质定性为 **`✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`** 补录条目，严禁无单暗改。
   - **`@Ops` 部署回退 vs `@QA` 缺陷建单边界**：
     - **`@Ops` 部署期异常不新建任务，直接改状态打回**：`local / dev / test / uat` 部署前若发现因 DB 改动需补充/修补 `03_Data` 存量迁移脚本或遇到部署脚本报错，`@Ops` 不新建 Sprint 任务，直接将原任务状态置为 **`🔧 待Dev修复`** 并通知 `@Developer` 更新 `03_Data` 或修复部署脚本（连续修改 2 次仍未通过则置为 **`⚠️ 待PO裁决`** 中断部署并通知 PO；`prd` 发现需补迁移或报错则直接置为 **`⚠️ 待PO裁决`** 立即中断通知 PO）。
     - **`@QA` 实测发现问题直接新增 `🐛 缺陷` 单（不出报告）**：`@QA` 在目标环境 `{env}` 发现任何问题时直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重缺陷将原被测任务置为 `❌ QA未通过({env})`，小问题将原被测任务置为 `✅ QA通过({env})`）；由 `@QA` 在非生产环境新建的 `🐛 缺陷` 任务已锁定 4 段式根因与修复要求，**免于停下等待 PO 确认方案**，初始状态统一置为 **`🔧 待Dev修复`** 并自动派给 `@Developer`（或 `solo`）在本迭代优先修复；`Prd` Smoke Test 发现问题新建的 `🐛 缺陷` 单初始状态置为 **`⚠️ 待PO裁决`** 并立即通知 PO 决策回滚或热修。
     - **可选 `@BA`（业务需求分析师）群聊静默巡检与主动需求采集边界**：当团队选配了 `@BA` 角色时，`@BA` 仅对业务代码库只读、对 `sprint{x.y.z}` 与 `Backlog` 可写——① 群内达成共识的本迭代新需求写入活跃 `sprint{x.y.z}` 并置为 **`📝 待TL设计`**（第 8 列结合只读代码库写出业务规则、验收口径与初步技术改动落点参考，**严禁写等待状态标签**），未拍板或有分歧的发散探讨写入 `Backlog`（**`📥 待排期`**，仅发无 `@` 简短回执）；② 命中规划期未开工任务（`📝 待TL设计` / `👀 待PO确认` / `⚪ 待Dev开发`）发生需求补充或变更时，原地更新第 8 列并统一归位回 **`📝 待TL设计`**，若原任务已进入编码及后续阶段（`🟡`/`🔧`/`⚠️`/`🚀`/`🔵`/`❌`/`✅`/`⏳`/`🟢`/`🚫`）则不改原单状态、新建关联原单 ID 的 `📝 待TL设计` 增量单；③ 若群聊是对 `👀 待PO确认` 现成方案的纯拍板认可（零需求改动）或决定砍掉某未开工任务，`@BA` 不越权直改 `⚪` / `🚫`，而是总结结论并输出 **`👉 交接：@Tech-Lead`**；④ 凡涉及当前活跃 `sprint{x.y.z}` 变更或确认（或新项目尚未初始化 `_sdlc/`），`@BA` 末尾输出 **`👉 交接：@Tech-Lead`**，由 `@Tech-Lead` 接棒补齐 HTML 原型与 4 段式正式方案置为 `👀 待PO确认`（或将已确认的现成方案锁为 `⚪ 待Dev开发` / 砍单置为 `🚫 已取消`）后**强制停在 PO 拍板闸门**，未经人类显式下令绝不自动派单 `@Developer`；后台静默扫描若判定纯属闲聊无需求，仅输出 `[BA_NO_REQUIREMENT]` 供平台静默消费游标零打扰。
2. **技术方案/实施方案呈请 PO 确认（状态显式流转，严禁塞入实施详情）& 原型分级确认**：
   - **状态归位铁律**：尚未拟定方案/原型的裸单置为 **`📝 待TL设计`**；结合代码库现状拟定清晰的技术方案与实施方案（含表结构设计、接口契约、核心架构选型与实现落点，附上推荐方案）后，**必须将状态置为 `👀 待PO确认` 呈报给用户/PO 确认**（**严禁把 `[方案待 PO 确认]`、`[待 TL 细化]` 等等待状态写在 `实施详情` 列内**）；若 PO 提出修改意见则回退 `📝 待TL设计` 调整再提 `👀 待PO确认`，若中途砍单则标为 **`🚫 已取消`** 留痕；待 PO 认可拍板后，将 100% 确定、无悬空问号的具体方案锁入第 8 列 `实施详情` 并将状态置为 **`⚪ 待Dev开发`**。
   - **涉及 `has_ui: true` 界面变更时按 `gzdc-sdlc-design` 分级处理**：先检查是否已配置原型预览本机 Web Server（`designPreview`：`targetDir` 本地目录 + `domainPrefix` 域名前缀，未配置时直接询问本地目录与域名前缀，无需询问是否 `remote`），同步更新 `_sdlc/design/<子项目>/index.html`（缺基线先补齐）、自动覆盖拷贝至 `<targetDir>/<子项目>/` 并拼接 `<domainPrefix>/<子项目>/index.html` 网站预览地址发给用户/PO：
     - 若属**原功能的调整改变，或在原功能模块上增加常规增删改查（CRUD）及配套弹窗/抽屉/筛选**且需求明确，做完原型**告知用户预览地址后直接继续往下推进**；
     - 若属**新增独立页面（新 Page）、既有页面颠覆性大改版、需产出/修改 `flow-<topic>.html` 复杂流程图、或交互细节存在留白**，必须**先等用户预览确认原型**后再锁定派单或进入开发。

### 关卡 B：PO 指令“开始开发 Sprint”时的全量 Tasks 预检与整 Sprint 连续自动化执行
当人类 PO 发出“开始开发当前 Sprint”指令时，**绝不允许跳过预检直接把含有空白/半成品任务的 Sprint 派给 `@Developer`（或直接动手写代码）**；必须先由 `@Tech-Lead`（或 `solo`）执行全量 Tasks 预检，待全部 Tasks 锁死后再零停顿连续执行：
1. **第 1 步：`@Tech-Lead` 全量 Tasks「实施详情」完整性预检（Sprint Pre-flight · 必查他人后续补录单）**
   - 先获取最新活跃 `sprint{x.y.z}`（本地模式先 `git pull`；Outline 云端模式通过 `outline` MCP 重新 `fetch` 最新文档，确保读取到 PO 或其他成员后来直接添加的任务行）；
   - **逐条检查该 `sprint{x.y.z}` 内的全部活跃 Tasks（排除 `🟢 已上线` 与 `🚫 已取消`）**，核查每一条的第 2 列 **`类型`**、第 7 列 **`状态`** 与第 8 列 **`实施详情`**：
     - 是否仍存在处于 **`📝 待TL设计`** 或 **`👀 待PO确认`** 的条目，或虽误标 `⚪ 待Dev开发` 却尚未填写对应类型 4 段式具体 `实施详情`（空泛口号、含“待确认 / 待定 / TBD / 二选一”未决项）的条目？
     - 是否存在**后面由其他人直接添加进 Sprint、还没有 `实施详情`（或尚未经过原型与技术方案确认）的 Task**？（注：仅 `@QA` 在非生产验收期新建且已按 4 段式锁定复现、精确代码根因与修复要求的 `🔧 待Dev修复` 缺陷单免于重复向 PO 确认方案。）
     - 涉及界面变更的 Task 是否均已同步更新完整基线 `index.html` 并拷贝至本机 Web Server（且新增独立页面 / 大改版 / 必出 `flow-*.html` 已获 PO 预览确认）？
2. **第 2 步：对 `📝 待TL设计` / `👀 待PO确认` 或缺失「实施详情」的补录 Task 先与 PO 确认原型和技术细节（严禁带空缺派单）**
   - **只要发现任何一个待开发 Task 仍处于 `📝 待TL设计` / `👀 待PO确认`，或还没有完整 `实施详情`（缺少 UI 原型 / 残留未决技术细节）**：
     1. **`@Tech-Lead` 严禁此时派单给 `@Developer`**（`solo` 模式严禁此时开写业务代码；若 `@Developer` 被直接召唤领单时发现此类 `📝 待TL设计` / `👀 待PO确认` 或无 `实施详情` 的补录 Task，也必须立即暂停并请 `@Tech-Lead` 先介入补齐）；
     2. `@Tech-Lead` 必须先针对所有未锁定的 Task：涉及界面的先产出/更新离线 HTML 原型、覆盖拷贝至本机 Web Server `<targetDir>/<子项目>/` 并将 `<domainPrefix>/<子项目>/index.html` 网站预览地址发给 PO（按分级规则告知或等待预览确认），同时结合代码库拟定清晰的技术方案（表结构、接口契约、改动落点），将状态更新为 **`👀 待PO确认`** 并**集中向人类 PO 确认原型与技术细节**；
     3. 拿到 PO 确认答复后，将 100% 确定的方案回填锁死至对应 Task 的第 8 列 `实施详情`，状态置为 **`⚪ 待Dev开发`**。**唯有确认当前 `sprint{x.y.z}` 全部待开发 Tasks 均已处于 `⚪ 待Dev开发`（或返修 `🔧 待Dev修复`）且具备完整锁定的 `实施详情` 后**，才提交并在 `{x.y.z}` 分支 `git push` 派单进入下一步！
3. **第 3 步：`Developer → Ops → QA` 整 Sprint 全自动连续执行（`solo` 与多角色完全同构）**
   - 一旦本 Sprint 待办条目的 `实施详情` 已确认锁定，按**「`🔧 待Dev修复` 优先于 `⚪ 待Dev开发`」**及优先级与架构依赖顺序（高危 `🛡️ 安全` / `🔥 紧急` 优先，DB 增量脚本 → 后端契约与服务 → 各前端/客户端 → 部署脚本 → 单测与构建校验）**全自动连续完成**：
   - 每推进一个条目实时同步其状态：
     - **单兵全栈模式（`solo` · 桌面 IDE 交互）**：与多角色保持完全同构闭环——在 `{x.y.z}` 分支提交锁定契约（`⚪ 待Dev开发`）后，每个条目按第 2 节在 `../.WorkTree` 独立开发（`🟡 Dev开发中`）合并并删除 worktree（`git.enabled: false` 时直接改本地文件），置为 **`🚀 待Ops部署`** → 按 `gzdc-sdlc-ops` 检查目标环境 `{env}` 真实存量数据（需补 `03_Data` 则置 `🔧 待Dev修复` 回 `.WorkTree` 补齐）并部署 `{env}`，置为 **`🔵 待QA验收({env})`** → 按 `gzdc-sdlc-qa` 执行审查实测（无问题置为 **`✅ QA通过({env})`**；发现问题在 `sprint{x.y.z}` 新增 `🐛 缺陷` 单置 `🔧 待Dev修复`，严重缺陷将原任务置 `❌ QA未通过({env})`、小问题置 `✅ QA通过({env})`，随后继续在 `.WorkTree` 修复新增 `🔧 待Dev修复` 单直至本迭代全量条目均为 **`✅ QA通过({env})`**）；
     - **多角色飞书群自动接力模式（`TechLead` / `Developer` / `Ops` / `QA`）**：`@Tech-Lead` 与 PO 确认完技术/实施方案（及新页面原型）后在 `{x.y.z}` 锁死第 8 列「实施详情」置为 `⚪ 待Dev开发`，执行 **`git push -u origin {x.y.z}`** 并在末尾输出 **`👉 交接：@Developer`** 派单；**`@Developer` 全自动接单**（优先做 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`，开工置 `🟡 Dev开发中`，契约冲突置 `⚠️ 待TL裁决`），在 `../.WorkTree` 按 Task 独立完成业务源码、单元测试、`deploy/db/**/delta/`（`01_DDL` / `02_Seed` / `03_Data`）与 **`deploy/infra/` 部署脚本**，合并回本地 `{x.y.z}` 并删除 worktree 后调 `gzdc-deliverable-auditor` 通过、置为不带具体环境名的 **`🚀 待Ops部署`**，执行 **`git push origin {x.y.z}`** 并在末尾输出 **`👉 交接：@Ops`**；**`@Ops` 全自动接单**，核查 DB 改动对目标环境 `{env}` 存量数据的影响——**`local / dev / test / uat` 所有非生产环境统一免确认自动部署**（若需补 `03_Data` 或部署报错则将状态置为 `🔧 待Dev修复` 并输出 `👉 交接：@Developer` 打回，连续 2 次未过置为 `⚠️ 待PO裁决` 中断通知 PO），部署 `{env}` 就绪后将状态置为 **`🔵 待QA验收({env})`** 并输出 **`👉 交接：@QA`**；**`@QA` 全自动接单**，在非生产环境 `{env}` 对 `🔵 待QA验收({env})` 任务执行独立 `git diff` 审查与全量实测（无问题置 **`✅ QA通过({env})`**；有问题在 `sprint{x.y.z}` 新增初始为 `🔧 待Dev修复` 的 `🐛 缺陷` 单并标原任务 `❌ QA未通过({env})` 或 `✅ QA通过({env})`，在末尾输出 `👉 交接：@Developer` 派回本迭代立即修复，严重缺陷修复重提时连同原 `❌ QA未通过({env})` 任务一并置为 `🚀 待Ops部署`）；当某个非生产环境（如 `dev`）全部达成 `✅ QA通过(dev)` 后，人类可按需 `@Ops` 触发更高非生产环境（如 `uat`）部署流转至 `🔵 待QA验收(uat)` → `✅ QA通过(uat)`；仅在部署 **`Prd`** 前由 `@Ops` 调 `gzdc-release-gatekeeper (pre-release)` + 核查生产存量数据，未获 PO 当轮确认前将任务置为 **`⏳ 待PO批准上线`** 向 PO 汇报请求确认（若 `prd` 预检/部署异常立即置为 `⚠️ 待PO裁决` 告警 PO），获 PO 确认后（无头模式用单次 `.agents/.prd-deploy-lock` 放行并立即清理）部署 `Prd` 置为 **`🔵 待QA验收(prd)`** 再交 `@QA` 执行无损只读 Smoke Test（通过置为 **`✅ QA通过(prd)`**，异常则新增 `⚠️ 待PO裁决` 缺陷单告警 PO），经 PO 确认结项后交 `@Tech-Lead` 执行 `gzdc-sdlc-archive` 统一归档为 **`🟢 已上线`**。
   - **开发、测试环境部署与 QA 执行全过程严禁因常规实现细节停下打断用户**（仅当触发 `prd` 生产部署确认、`prd` 异常/`local-dev-uat` 2 次失败熔断、删表/删数据卷高危红线，或发现上游契约冲突时通知 PO / `@Tech-Lead`）。
   - *(注：若用户明确指定“只做某一个 `Task ID`”，则仅对该指定条目执行预检确认与编码。)*

---

## 4. 纯数字版本号 (`{x.y.z}`) 与十进制进位规则

- **纯数字规范化**：全流程版本号只使用纯数字 `{x.y.z}`（默认起始 `0.1.0`），不管用户输入 `v`、`version` 还是其他前缀表达，均自动提取为纯数字 `{x.y.z}`。
- 创建下一迭代且用户未指定版本号时，按**十进制逐位逢 9 进 1** 计算（从 `z` 加 1，逢 `9` 归 `0` 向左进 1，如 `0.1.0` -> `0.1.1`、`1.3.9` -> `1.4.0`、`1.9.9` -> `2.0.0`）。

---

## 5. `sprint{x.y.z}` 与 `Backlog` 固定 8 列规范（本地与 Outline 完全同构）

1. **顶部**：
   - 本地 `sprint{x.y.z}.md`：`# Sprint {x.y.z}：<迭代主题>` + `> **迭代目标**：...`（2~3 句话）；
   - Outline `sprint{x.y.z}` 页面：`title` 设为 `sprint{x.y.z}`，正文直接从 `> **迭代目标**：...`（2~3 句话）开始，不写冗余头部属性表或底部重复 DoD。
2. **固定 8 列表格**（列名与顺序严禁增删）：
   `任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`
   - **任务ID**：入 `Backlog` 分配 `{短码}-BL-{4位流水}`；首次排入 `sprint{x.y.z}` 定号为 `{短码}-S{x.y.z}-{3位流水}` 并**终身锁定不变**（后续顺延、退回 Backlog 或调整类型均不改号）。
   - **类型**（固定 4 态）：
     - `✨ 需求`：新功能开发、业务需求变更、产品交互迭代；
     - `🐛 缺陷`：功能异常、逻辑错误、兼容性故障、历史已上线功能的回归 Bug；
     - `🔧 优化`：架构重构、技术债清理、性能调优、工程/运维基建完善；
     - `🛡️ 安全`：网络安全与业务安全（鉴权/越权缺陷、SQL 注入/XSS/SSRF、敏感数据脱敏、接口防刷与业务风控绕过、依赖漏洞 CVE 加固、配置/密钥安全）。
   - **任务名称**：一句话清晰概括任务目标。
   - **子项目**：取自 `_sdlc/README.md` 注册的活跃子项目 ID（单体根项目填其注册 ID 如 `app`；跨端用 `+` 连接如 `server+admin`；全局填 `_global`）；严禁排入 `inactive` 冻结子项目。
   - **优先级**：`🔥 紧急` / `🔷 正常` / `🔽 较低`。
   - **状态（全链路 15 态，短角色名 `PO/TL/Dev/Ops/QA` 显式指明责任方，`{env}` 取 `manifest.json` 登记的 `local/dev/test/uat/prd`）**：
     - **未排期池**：`📥 待排期`（仅 `Backlog` 未排期任务使用）
     - **规划锁单期**：`📝 待TL设计`（待 TL 设计/调整原型与方案） / `👀 待PO确认`（方案与原型已出，待 PO 拍板） / `⚪ 待Dev开发`（PO 已确认锁死第 8 列，待 Dev 开工）
     - **编码与异常期**：`🟡 Dev开发中`（Worktree 编码自测中） / `🔧 待Dev修复`（高优返修：Ops 非生产打回原单，或 QA 非生产新建的 `🐛 缺陷` 单） / `⚠️ 待TL裁决`（原型/契约冲突待 TL 对齐） / `⚠️ 待PO裁决`（2 次失败熔断、`prd` 预检/部署异常、`prd` 冒烟缺陷单或高危审批待 PO 拍板）
     - **部署与验收期**：`🚀 待Ops部署`（Dev 提测态，不带具体环境名） / `🔵 待QA验收({env})`（Ops 已部署 `{env}`，待 QA 验收或 `prd` 只读冒烟） / `❌ QA未通过({env})`（QA 在 `{env}` 检出严重缺陷标于原任务） / `✅ QA通过({env})`（QA 在 `{env}` 验收通过，人类可按需 `@Ops` 部署更高环境）
     - **发布与终态**：`⏳ 待PO批准上线`（Ops 完成 `pre-release` 与 `prd` 预检后等 PO 批准发 `prd`） / `🟢 已上线`（`✅ QA通过(prd)` 经确认归档终态） / `🚫 已取消`（排入 Sprint 定号后砍单留痕终态，归档时保留防断号）
   - **实施详情**（严禁把“待 PO 确认 / 待 TL 设计”等状态标签混写进本列；进入 `⚪ 待Dev开发` 及后续阶段前必须 100% 具体且零未决项，严禁一句空泛口号，按**「类型」**采用对应 4 段式结构）：
     - **`✨ 需求` / `🔧 优化`**：
       1. **原型/流程引用**：无 UI 变更显式标注 `无 UI 变更免出原型`；涉及 UI 变更时指向已完成「存量功能基线补齐 + 1:1 产品保真增量叠加（原型辅助控件一律隔离于页面正上方 `data-prototype-only="true"` 顶栏）」同步更新并覆盖拷贝至 Web Server 的 `_sdlc/design/<子项目>/index.html`（原功能改动或原功能内增加 CRUD 做完原型告知用户后直接往下；**新增独立页面**/大幅改版/交互留白须等用户预览确认），并按 `gzdc-sdlc-design` 拓扑复杂度准则显式标注 `免出 flow` 或 `需产出 flow-<topic>.html`（入口统一挂于上方原型辅助顶栏按视图联动展示并原位回跳）；
       2. **数据与契约变更**：具体 DB 表/字段、`delta/{x.y.z}/` 脚本及跨端 API 请求/响应字段变更；
       3. **核心改动落点与规则**：涉及的子项目模块/文件、核心业务逻辑与异常边界；
       4. **验证标准**：单测、构建或联调验收点。
     - **`🐛 缺陷`** *(默认免出原型与流程图；若修复涉及页面结构/交互变更则同步更新 `index.html`)*：
       1. **复现步骤与现象**：前置条件、触发路径与当前错误表现 vs 期望表现；
       2. **根因定位**：精确到子项目具体模块/文件与问题成因；
       3. **修复方案与影响面**：具体代码/数据修复逻辑及潜在关联模块影响评估；
       4. **回归验证点**：复现用例转单测/接口测试及周边回归检查项。
     - **`🛡️ 安全`** *(默认免出原型与流程图；遵循机密脱敏铁律，严禁写入明文生产密钥、Token 或可被直接利用的生产敏感样本)*：
       1. **风险类型与威胁面**：明确属网络安全或业务安全、受影响子项目/接口/资产与风险危害；
       2. **触发条件与利用路径**：脱敏后的漏洞触发条件、越权路径或风控绕过场景；
       3. **加固方案与权限边界**：鉴权/校验/脱敏/限流风控具体落点，及是否涉及配置加固、密钥轮换或 `delta/{x.y.z}/` 脚本；
       4. **安全验证与回归标准**：**正向验证**（合法业务请求正常可用）+ **负向验证**（原越权/异常载荷/绕过路径已被有效拦截且无敏感日志泄露）。
