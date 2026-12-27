---
name: gzdc-sdlc-scrum
description: >-
  Manage cross-subproject Agile Scrum planning in either local _sdlc/scrum/ markdown files or remote
  Outline documents (https://github.com/outline/outline via Outline MCP when _sdlc/scrum/_ref.md exists).
  Enforces Task-First verification, 4-state item classification ('✨ 需求', '🐛 缺陷', '🔧 优化', '🛡️ 安全'),
  upfront clarification to lock type-specific '实施详情' (Implementation Details) with graded HTML prototype
  confirmation before coding, pre-flight auditing of all items for uninterrupted whole-sprint batch execution,
  strict zero-overlap Wave partitioning & parallel gzdc-task-coder subagent execution across isolated .WorkTrees,
  pure numeric {x.y.z} base-10 versioning, 9-column Wave-aware Sprint tables (backward-compatible with 8-column pages & 8-column Backlog), 15-state role & env-explicit lifecycle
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
   - 读取 `_sdlc/scrum/_ref.md` 获取 `迭代管理`、`Backlog`、当前活跃 `sprint{x.y.z}` 与 `completed` 的 **Document ID**，全程通过 **`outline` MCP 工具**读写（更新已有页面统一用 `update_document` 的 `editMode: "patch"` 局部替换；新建页面标题走 `title` 参数、正文不以 `# ` 开头、表格页传 `fullWidth: true`）；
   - **Outline / Markdown 表格防炸表 4 条铁律（写表必守）**：
     1. **严禁 `editMode: "append"` 追加表格行**：Outline 的 `append` 会在文档末尾自动插入空行（`\n\n`）另起新块，导致缺少表头的单行 `| ... |` 直接退化为普通纯文本段落！向 `sprint{x.y.z}`、`Backlog` 或 `迭代管理` 新增行时，**必须先 `fetch` 复制表格当前最后一行原文作为 `findText`，用 `editMode: "patch"` 替换为 `最后一行原文 + 单换行(\n) + 新任务行`**（表格行之间严格零空行）；
     2. **单物理行 + `<br>` 铁律**：每条任务行必须严格位于**同一个物理行**内，单元格内分段（如 4 段式 `1. / 2. / 3. / 4.`）**只准使用 `<br>` 连接**，严禁在单元格内输出真实换行符或字面 `\n`；
     3. **单元格裸竖线 `|` 清零**：单元格正文与反引号代码（如类型联合、正则、Shell 管道）内**禁止出现未转义的裸 `|`**（统一改写为 `/`、`或` 或全角 `｜`），写前校验每条 9 列 Sprint 行恒为 **10 个 `|`**（8 列 Backlog 行恒为 **9 个 `|**）；
     4. **写后回执即时自检自愈**：调用 `update_document` 后立即检查返回的最新 Markdown——确认新行紧贴上一行无空行且已被解析进表格（如 Outline 会自动对齐 `| \-    |` 列宽）；一旦发现行前出现空行或脱表，必须在同轮立即再调一次 `editMode: "patch"` 修正，严禁留着破损表格结束本轮。
   - *(多机/多服务器提醒：因 MCP 凭证存于各机 git-ignored 的 `.codex/config.toml` 不随 Git 推送，若当前角色所在机器尚未挂载 `outline` MCP，先提醒用户在本机配好 MCP 凭证，**严禁因连不上 Outline 而在本地 `_sdlc/scrum/` 新建任何实体 `.md` 文件**；新建下一活跃迭代时同步更新 `_sdlc/scrum/_ref.md`。)*

---

## 2. Git 版本分支与 `.WorkTree` 任务隔离开发规范（按角色分权）

开始任何 Sprint 规划或 Task 编码前，先读取 `_sdlc/manifest.json` 中的 `git` 配置：

1. **未配置 `git` 字段时（首次启动/升级补配）**：
   - **`solo` 或 `@Tech-Lead`**：只读检查本地 Git 状态（无 Git / 仅 1 个分支 / 多个分支），按 `gzdc-sdlc-init` 规则**给出自动推断的推荐开发基准分支（优先已有 `dev`/`develop`，其次当前主干分支）并向用户确认**是否启用 Git 及选定 `devBranch`，确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。
   - **`@Developer`**：因受角色门禁保护无权修改 `manifest.json` / `_sdlc/README.md`，**必须先暂停并通知 `@Tech-Lead` 完成 Git 基准分支配置**后再执行后续动作。
2. **当 `git.enabled == false`（不启用 Git）**：
   - 跳过所有 Git 分支、`git pull/push` 与 worktree 操作，直接在本地文件完成修改、验证与状态更新即可。
3. **当 `git.enabled == true`（启用 Git 分支与 `.WorkTree` 工作流，按角色严格分工）**：
   - **Step A · Sprint 版本分支 `{x.y.z}` 准备（`solo` / `@Tech-Lead` 切分支；`@Developer` 拉取同步）**：
     - **`solo` / `@Tech-Lead`**：每次开始新 Sprint（版本 `{x.y.z}`，如 `1.0.3`）前，检查本地（及远端）是否已存在纯数字版本号分支 `{x.y.z}`；若不存在，从已确认的开发基准分支 `devBranch`（有远端时先 `git pull`）切出：
       ```bash
       git checkout <devBranch>
       git checkout -b {x.y.z}
       ```
       在 `{x.y.z}` 分支完成 `_sdlc/design/` 原型同步与 `sprint{x.y.z}`「实施详情」列（及 `依赖/波次` 列前置依赖）锁死后：若有本地文件变更须先在 `{x.y.z}` 执行 `git add` + `git commit`（保持主工作区干净；若为 Outline 模式且本轮无 UI 原型等本地文件改动，工作区本就干净则无需 commit），**无论本地是否有新 commit，`@Tech-Lead` 都必须执行 `git push -u origin {x.y.z}` 确保远端存在该版本分支**，并在回复末尾独立成行写出 **`👉 交接：@Developer`** 派单（**`@Tech-Lead` 到此止步，严禁执行 Step B/C 创建 `.WorkTree` 编写业务源码**）。
     - **`@Developer`（运行在独立电脑/服务器）**：**严禁仅凭本机旧分支上的 `manifest.json` 盲目 `git pull`**（防止 `@Tech-Lead` 在另一台机器已完成上版归档并切入新版本 `{next}` 后，本机仍停留在旧版本分支）！开工前必按以下三步同步远端最新迭代：
       1. `git fetch origin --prune --tags`；
       2. `git checkout <devBranch> && git pull origin <devBranch>`，重新读取最新 `_sdlc/manifest.json` 的 `currentVersion`（确认真实活跃版本 `{x.y.z}`），若本机仍留有已合入 `<devBranch>` 的历史版本分支（如上一版 `{prev}`），顺手执行 `git branch -d {prev}` 清理本机旧分支；
       3. 切换到活跃版本分支：若 `origin/{x.y.z}` 已存在，执行 `git checkout "{x.y.z}" && git pull origin "{x.y.z}"`（首次检出用 `git checkout -b "{x.y.z}" --track "origin/{x.y.z}"`）；**若远端尚不存在 `origin/{x.y.z}` 但 `sprint{x.y.z}`（如 Outline 云端纯后端/缺陷迭代）已存在锁死好的待做任务，直接基于最新 `origin/<devBranch>` 执行 `git checkout -b "{x.y.z}" && git push -u origin "{x.y.z}"` 自愈建好远端版本分支**，确认主工作区干净后进入 Step B。
   - **Step B · 零额外轮次极速分波规划与本机 `.WorkTree` 并行/单树隔离开发（仅 `solo` / `@Developer` 执行，主会话始终驻留主仓）**：
     - **分流短路准则（单任务 `0s` 直通 vs 多任务极速零重叠并行）**：
       - **当待办条目数 `== 1`（单任务快速直通）**：跳过分波与 Subagent，可直接在当前 `{x.y.z}` 版本分支（或创建单个 `../.WorkTree/<repo-name>/<TaskID>`）完成代码、单测与提交（状态置 `🟡 Dev开发中`，`依赖/波次` 填 `Wave 1` 或保留 `-`），随后直接进入全量自检与提测推送。
       - **当待办条目数 `≥ 2`（DAG 严格零重叠分波 + `gzdc-task-coder` 并行编码）**：
         1. **Step B1 · 同轮极速严格零重叠分波（耗时 `~3~6s`，严禁慢速全仓重扫）**：
            - **禁止为了分波把代码库重读一遍**：直接提取各待办条目（`🔧 待Dev修复`、`🛡️ 安全`、`🔥 紧急` 优先于常规 `⚪ 待Dev开发`）已锁定的 `依赖/波次` 前置声明与 `实施详情` 中的改动文件路径，并补入必经隐式公共入口（如涉及 DB 表改动必含 `db.py` 与同一 `delta/{x.y.z}/*.sql`；新增路由/页面必含对应聚合挂载入口如 `app.py`/`router.py`/`App.tsx`；增改依赖必含 `pyproject.toml`/`package*.json`；仅当某单未写明具体文件名时，最多执行 1 条毫秒级 `rg`/`ls` 核实路径）。
            - **严格零重叠法则（100% 零合并冲突）**：凡存在上下游契约依赖，或两个任务预计触碰的**文件集合存在任意 1 个相同文件**，一律拆入先后波次（`Wave 1`、`Wave 2`……后一波在 `Wave 1` 已 `git merge` 入 `{x.y.z}` 后再建 Worktree）；同波内仅保留文件集合 100% 无交集的任务。
            - **硬件自适应单波并发宽度**：探测本机可用规格（`nproc` / 内存）——**`≤ 2 CPU` 或 `≤ 4 GiB RAM`**（如容器 Worker）单波上限 **`2` 路（含前端 TS）~ `3` 路（纯后端/脚本）**；**`≥ 4 CPU` 且 `≥ 8 GiB RAM`** 单波上限 **`3 ~ 4` 路**（超出部分顺延至下一 Wave）。
         2. **Step B2 · 单次原子写表 + 主控串行建 Worktrees（零竞态准备）**：
            - **看板更新二合一（0 次额外请求）**：在同 1 次 Outline `update_document`（或本地 `sprint{x.y.z}.md` 编辑）中，一次性将所有待办行的 `依赖/波次` 列回填为计算好的波次（如 `Wave 1`、`Wave 2 (依赖 001)`、`Wave 2 (避让 db.py)`；若存量表仍为旧版 8 列则顺手补齐 `依赖/波次` 列升级为 9 列），**同时将当前待启动 `Wave k` 的全部任务状态更新为 `🟡 Dev开发中`**。
            - **主控串行创建本波全部 Worktrees + 零拷贝软链复用依赖**（`.git` 写操作仅限主控串行执行）：
              ```bash
              mkdir -p "../.WorkTree/<repo-name>"
              git worktree add -b "task/<TaskID>" "../.WorkTree/<repo-name>/<TaskID>" "{x.y.z}"
              ```
              若主仓对应子项目已存在 git-ignored 的 `.venv` 或 `node_modules` 且该 Task 不修改依赖清单（`pyproject.toml`/`package*.json`），主控顺手将其软链（`ln -s`）至对应 Worktree（有 `.role.*.md` 时亦可软链；注意确认 `.gitignore` 中 `.venv` 与 `node_modules` 不带末尾斜杠 `/`，防止 Git 将软链当作普通文件提交入库），省去多份重复安装依赖的 CPU/内存与磁盘开销。
         3. **Step B3 · 单轮并发唤起 `gzdc-task-coder` 子智能体（含同波禁改文件围栏）**：
            - 在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `agent_type="gzdc-task-coder"` 与 `fork_turns="none"`；若当前 CLI 仅支持内置类型可回退 `agent_type="worker"` 并在 `message` 中附带任务围栏）为本波（`Wave k`）的所有 Tasks 并行创建子智能体，**随后必须调用 `wait_agent`（旧版 CLI 为 `wait`）阻塞等待本波所有已派发子智能体全部返回**后再进入串行合流（同样调用只读审计子智能体后也必须 `wait_agent` 并在主会话继续完成 `git push`、看板同步与末尾 `👉 交接` 后方可结束本轮）。
            - 派发给每个 `gzdc-task-coder` 的 Prompt 必须显式包含：① `TaskID` 与 `类型`；② 专属 `WorktreePath` 绝对路径与分支 `task/<TaskID>`；③ 该单完整 4 段式 `实施详情`（及原型路径，提醒忽略 `data-prototype-only="true"` 顶栏）；④ **`SiblingReservedFiles`（本波其他并行任务已锁定的禁改文件清单）**；⑤ **轻量定向验证命令**（仅跑单文件 Lint/类型检查/本任务定向单测，不跑多份重复全量 `vite build`，不占固定端口）。
            - 每个 `gzdc-task-coder` 仅在自身 `WorktreePath` 完成编码、定向自测与本地 `git commit`（严禁改主仓、严禁 `git merge/push`、严禁调 `outline` MCP），并返回结构化结果（`DONE` / `BLOCKED_CONTRACT_CONFLICT` / `FAILED`）。
   - **Step C · 波次串行合流、Worktree 即刻清理、单次全量构建门禁与推送（仅 `solo` / `@Developer` 主控执行）**：
     - 当 `Wave k` 全部子智能体返回（或单任务完成）后，主控在主工作区 `{x.y.z}` 分支串行处理：
       - 若某子智能体返回 `BLOCKED_CONTRACT_CONFLICT`，主控将该单记为 `⚠️ 待TL裁决` 并直接移除其未合并的 Worktree 与临时分支（`git worktree remove --force "../.WorkTree/<repo-name>/<TaskID>" && git branch -D "task/<TaskID>"`），**不阻塞同波其他已完成独立任务的合流**；
       - 对已完成提交的任务，主控先拉取一次远端最新 `{x.y.z}`（有 `origin` 时 `git pull origin "{x.y.z}"`），再**串行合并**本波各任务分支，并在每单确认 merge 成功后**立即删除对应 worktree 与临时分支**（若子智能体标记了 `NEEDS_SERIAL_FOLLOWUP` 公共入口单行挂载，由主控在此刻串行补齐提交）：
         ```bash
         git checkout "{x.y.z}"
         # 若已配置远端 origin（多角色跨机必做）：git pull origin "{x.y.z}"
         git merge --no-ff "task/<TaskID>" -m "feat(<TaskID>): merge task into {x.y.z}"
         git worktree remove "../.WorkTree/<repo-name>/<TaskID>"
         git branch -d "task/<TaskID>"
         ```
       - **跨波次递进**：若仍有下一波 `Wave k+1`，此时 `{x.y.z}` 已包含 `Wave k` 全部最新代码，回到 Step B2 基于最新 `{x.y.z}` 创建 `Wave k+1` 的 Worktrees 并行执行！
     - **全波次合流后统一 1 次全量测试构建 + 交付物自检 + 批量提测推送**：
       - 全部波次合并清理完毕后，主控在 `{x.y.z}` 主仓**统一执行 1 次受影响子项目的全量测试与构建门禁**（如全量 `pytest -q` + `npm run lint && npm run build`，既大幅降低并行内存峰值，又验证多任务合流后的真实集成兼容性）；
       - 调用只读子智能体 **`gzdc-deliverable-auditor`**（核验 `git worktree list` 零残留未合并 worktree 且 `_sdlc/` 三域契约全部 `PASS`；**注意：只读审计 `PASS` 仅是提测前置自检步骤，严禁将审计 `PASS` 文本当作主会话最终回复提前结束退出！Codex 端调用 `spawn_agent` 后必须调用 `wait_agent` 等待返回并由主控继续执行下方看板同步、`git push` 与交接**）；
       - 一次性批量将所有已合流任务（含严重 `🐛 缺陷` 单关联的原 `❌ QA未通过({env})` 任务）状态更新为不带环境名的 **`🚀 待Ops部署`**（有 `⚠️ 待TL裁决` 单一并同步状态），执行 `git push origin {x.y.z}`，并在回复末尾独立成行写出 **`👉 交接：@Ops`**（若同时存在局部 `⚠️ 待TL裁决` 阻塞单，可同时点名 `@Ops @Tech-Lead` 分别跟进已提测单部署与阻塞单裁决）。

---

## 3. 「技术/实施方案经 PO 确认锁死」与「Dev（分波并行）→ Ops → QA 全自动接力」SOP

设计 **`实施详情`**（及 `sprint{x.y.z}` 的 **`依赖/波次`** 列）的核心分工是：**`@Tech-Lead`（及 `solo` 规划期）在动工写代码前与用户/PO 深度确认产品细节、技术方案与实施方案（防止方案不被认可导致整条流水线返工）；一旦方案锁死入表，后续 `@Developer` 极速分波并行编码、`@Ops` 检查 DB 存量影响并部署环境、`@QA` 审查实测及 `🐛 缺陷` 建单返修全程自动连续流转，零无谓停顿**。严格执行以下两大关卡：

### 关卡 A：添加单个条目、规划方案或直接请求修改代码时
1. **Task-First 与类型定性**：
   - 若用户直接请求修改业务代码/SQL/部署脚本，先核查活跃 `sprint{x.y.z}` 是否已有对应条目；若无，必须先按实际性质定性为 **`✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`** 补录条目，严禁无单暗改。
   - **`@Ops` 部署回退 vs `@QA` 缺陷建单边界**：
     - **`@Ops` 部署期异常不新建任务，直接改状态打回**：`local / dev / test / uat / cs` 部署前若发现因 DB 改动需补充/修补 `03_Data` 存量迁移脚本或遇到部署脚本报错，`@Ops` 不新建 Sprint 任务，直接将原任务状态置为 **`🔧 待Dev修复`** 并通知 `@Developer` 更新 `03_Data` 或修复部署脚本（连续修改 2 次仍未通过则置为 **`⚠️ 待PO裁决`** 中断部署并通知 PO；`prd` 发现需补迁移或报错则直接置为 **`⚠️ 待PO裁决`** 立即中断通知 PO）。
     - **`@QA` 实测发现问题直接新增 `🐛 缺陷` 单（不出报告）**：`@QA` 在目标环境 `{env}` 发现任何问题时直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重缺陷将原被测任务置为 `❌ QA未通过({env})`，小问题将原被测任务置为 `✅ QA通过({env})`）；由 `@QA` 在非生产环境新建的 `🐛 缺陷` 任务已锁定 4 段式根因与修复要求，**免于停下等待 PO 确认方案**，初始状态统一置为 **`🔧 待Dev修复`** 并自动派给 `@Developer`（或 `solo`）在本迭代优先修复；`Prd` Smoke Test 发现问题新建的 `🐛 缺陷` 单初始状态置为 **`⚠️ 待PO裁决`** 并立即通知 PO 决策回滚或热修。
     - **`@Tech-Lead /collect` 按需群聊纯人类讨论整理与 5 分流门禁**：当飞书项目群内人类显式触发 `@Tech-Lead /collect [补充说明]`（读取上次整理游标后、24 小时及最新 200 条以内的纯人类讨论实录）时，`@Tech-Lead` 必先实时核对活跃 `sprint{x.y.z}` 与 `Backlog` 防重，再严格按 5 类情形处理——① **与需求完全无关（闲聊/日常通知/排障）**：严禁修改任何看板或代码库文档，直接发消息明确告知人类「本次没有添加或更新任何需求」；② **存在单个或多个需求点，但不确定是否对应当前既有需求**：暂不擅自改表或建单，按编号列出提炼出的需求点及疑似关联任务，请人类确认归属；③ **发现需求但与当前 `sprint{x.y.z}` 迭代无关**：严禁直接自动写入 `Backlog`，先列出并请人类确认是否写入 `Backlog`（`📥 待排期`）；④ **明确归属当前 `sprint{x.y.z}` 的共识新需求或既有需求变更**：边界清晰的直接补齐 4 段式技术方案（涉及 `has_ui` 同步更新 HTML 原型）写入/更新活跃 `sprint{x.y.z}` 置为 **`👀 待PO确认`**（规划期 `📝/👀/⚪` 未开工任务原地更新，已进入编码及后续阶段 `🟡/🔧/⚠️/🚀/🔵/❌/✅/⏳/🟢/🚫` 的任务不改原单状态、新建关联增量单；若关键细节仍有留白则置为 **`📝 待TL设计`** 并向 PO 追问）；⑤ **群聊明确拍板同意既有 `👀 待PO确认` 方案（零需求改动）或决定取消未开工任务**：锁死为 **`⚪ 待Dev开发`**（或 **`🚫 已取消`**）；**`/collect` 轮次强制停在人工 PO 门禁，严禁自动输出 `👉 交接：@Developer`**。
2. **技术方案/实施方案呈请 PO 确认（状态显式流转，严禁塞入实施详情）& 原型分级确认**：
   - **状态归位铁律**：尚未拟定方案/原型的裸单置为 **`📝 待TL设计`**；结合代码库现状拟定清晰的技术方案与实施方案（含表结构设计、接口契约、核心架构选型与具体改动文件路径，附上推荐方案）后，**必须将状态置为 `👀 待PO确认` 呈报给用户/PO 确认**（**严禁把 `[方案待 PO 确认]`、`[待 TL 细化]` 等等待状态写在 `实施详情` 列内**）；若 PO 提出修改意见则回退 `📝 待TL设计` 调整再提 `👀 待PO确认`，若中途砍单则标为 **`🚫 已取消`** 留痕；待 PO 认可拍板后，将 100% 确定、无悬空问号的具体方案（含具体改动文件路径）锁入 `实施详情` 列、顺手在 `依赖/波次` 列标明前置依赖（无依赖填 `-`，有依赖填 `依赖 <Task尾号>`，耗时 `+0s`）并将状态置为 **`⚪ 待Dev开发`**。
   - **涉及 `has_ui: true` 界面变更时按 `gzdc-sdlc-design` 分级处理**：先检查是否已配置原型预览本机 Web Server（`designPreview`：`targetDir` 本地目录 + `domainPrefix` 域名前缀，未配置时直接询问本地目录与域名前缀，无需询问是否 `remote`），同步更新 `_sdlc/design/<子项目>/index.html`（缺基线先补齐）、自动覆盖拷贝至 `<targetDir>/<子项目>/` 并拼接 `<domainPrefix>/<子项目>/index.html` 网站预览地址发给用户/PO：
     - 若属**原功能的调整改变，或在原功能模块上增加常规增删改查（CRUD）及配套弹窗/抽屉/筛选**且需求明确，做完原型**告知用户预览地址后直接继续往下推进**；
     - 若属**新增独立页面（新 Page）、既有页面颠覆性大改版、需产出/修改 `flow-<topic>.html` 复杂流程图、或交互细节存在留白**，必须**先等用户预览确认原型**后再锁定派单或进入开发。

### 关卡 B：PO 指令“开始开发 Sprint”时的全量 Tasks 预检与整 Sprint 连续自动化执行
当人类 PO 发出“开始开发当前 Sprint”指令时，**绝不允许跳过预检直接把含有空白/半成品任务的 Sprint 派给 `@Developer`（或直接动手写代码）**；必须先由 `@Tech-Lead`（或 `solo`）执行全量 Tasks 预检，待全部 Tasks 锁死后再零停顿连续执行：
1. **第 1 步：`@Tech-Lead` 全量 Tasks「实施详情」完整性预检（Sprint Pre-flight · 必查他人后续补录单）**
   - 先获取最新活跃 `sprint{x.y.z}`（本地模式先 `git pull`；Outline 云端模式通过 `outline` MCP 重新 `fetch` 最新文档，确保读取到 PO 或其他成员后来直接添加的任务行）；
   - **逐条检查该 `sprint{x.y.z}` 内的全部活跃 Tasks（排除 `🟢 已上线` 与 `🚫 已取消`）**，核查每一条的 **`类型`**、**`状态`** 与 **`实施详情`** 列：
     - 是否仍存在处于 **`📝 待TL设计`** 或 **`👀 待PO确认`** 的条目，或虽误标 `⚪ 待Dev开发` 却尚未填写对应类型 4 段式具体 `实施详情`（空泛口号、含“待确认 / 待定 / TBD / 二选一”未决项）的条目？
     - 是否存在**后面由其他人直接添加进 Sprint、还没有 `实施详情`（或尚未经过原型与技术方案确认）的 Task**？（注：仅 `@QA` 在非生产验收期新建且已按 4 段式锁定复现、精确代码根因与修复要求的 `🔧 待Dev修复` 缺陷单免于重复向 PO 确认方案。）
     - 涉及界面变更的 Task 是否均已同步更新完整基线 `index.html` 并拷贝至本机 Web Server（且新增独立页面 / 大改版 / 必出 `flow-*.html` 已获 PO 预览确认）？
2. **第 2 步：对 `📝 待TL设计` / `👀 待PO确认` 或缺失「实施详情」的补录 Task 先与 PO 确认原型和技术细节（严禁带空缺派单）**
   - **只要发现任何一个待开发 Task 仍处于 `📝 待TL设计` / `👀 待PO确认`，或还没有完整 `实施详情`（缺少 UI 原型 / 残留未决技术细节）**：
     1. **`@Tech-Lead` 严禁此时派单给 `@Developer`**（`solo` 模式严禁此时开写业务代码；若 `@Developer` 被直接召唤领单时发现此类 `📝 待TL设计` / `👀 待PO确认` 或无 `实施详情` 的补录 Task，也必须立即暂停并请 `@Tech-Lead` 先介入补齐）；
     2. `@Tech-Lead` 必须先针对所有未锁定的 Task：涉及界面的先产出/更新离线 HTML 原型、覆盖拷贝至本机 Web Server `<targetDir>/<子项目>/` 并将 `<domainPrefix>/<子项目>/index.html` 网站预览地址发给 PO（按分级规则告知或等待预览确认），同时结合代码库拟定清晰的技术方案（表结构、接口契约、改动落点），将状态更新为 **`👀 待PO确认`** 并**集中向人类 PO 确认原型与技术细节**；
     3. 拿到 PO 确认答复后，将 100% 确定的方案回填锁死至对应 Task 的 `实施详情` 列（顺手在 `依赖/波次` 列标注前置依赖或 `-`），状态置为 **`⚪ 待Dev开发`**。**唯有确认当前 `sprint{x.y.z}` 全部待开发 Tasks 均已处于 `⚪ 待Dev开发`（或返修 `🔧 待Dev修复`）且具备完整锁定的 `实施详情` 后**，才提交并在 `{x.y.z}` 分支 `git push` 派单进入下一步！
3. **第 3 步：`Developer（零重叠分波并行）→ Ops → QA` 整 Sprint 全自动连续执行（`solo` 与多角色完全同构）**
   - 一旦本 Sprint 待办条目的 `实施详情` 已确认锁定，按**「`🔧 待Dev修复` 优先于 `⚪ 待Dev开发`」**及严格零重叠分波规则（单任务 `0s` 直通；≥ 2 个任务在单轮内算出 `Wave 1..K` 写入 `依赖/波次` 列并同波并发唤起 `gzdc-task-coder` 子智能体）**全自动连续完成**：
   - 各波次与下游流转实时同步状态：
     - **单兵全栈模式（`solo` · 桌面 IDE 交互）**：与多角色保持完全同构闭环——在 `{x.y.z}` 分支提交锁定契约（`⚪ 待Dev开发`）后，按第 2 节执行分波并行或单树 `../.WorkTree` 独立开发（`🟡 Dev开发中`），串行合并回 `{x.y.z}` 并删除 worktree、跑通单次全量测试构建门禁（`git.enabled: false` 时按波次在本地文件完成），批量置为 **`🚀 待Ops部署`** → 按 `gzdc-sdlc-ops` 检查目标环境 `{env}` 真实存量数据（需补 `03_Data` 则置 `🔧 待Dev修复` 回 `.WorkTree` 补齐）并部署 `{env}`，置为 **`🔵 待QA验收({env})`** → 按 `gzdc-sdlc-qa` 执行审查实测（无问题置为 **`✅ QA通过({env})`**；发现问题在 `sprint{x.y.z}` 新增 `🐛 缺陷` 单置 `🔧 待Dev修复`，严重缺陷将原任务置 `❌ QA未通过({env})`、小问题置 `✅ QA通过({env})`，随后继续在 `.WorkTree` 修复新增 `🔧 待Dev修复` 单直至本迭代全量条目均为 **`✅ QA通过({env})`**）；
     - **多角色飞书群自动接力模式（`TechLead → Developer → Ops → QA → TechLead`）**：`@Tech-Lead` 与 PO 确认完技术/实施方案（及新页面原型）后在 `{x.y.z}` 锁死「实施详情」列（顺手填 `依赖/波次` 前置依赖）置为 `⚪ 待Dev开发`，执行 **`git push -u origin {x.y.z}`** 并在末尾输出 **`👉 交接：@Developer`** 派单；**`@Developer` 全自动接单**（优先做 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`：单任务单树直通；多任务在单轮内完成严格零重叠分波、同次原子回填 `依赖/波次` 列并将 `Wave 1` 置为 `🟡 Dev开发中`，主控串行建好本波 `../.WorkTree` 并并发唤起 `gzdc-task-coder` 子智能体在各自 Worktree 独立完成业务源码、定向单测、`deploy/db/**/delta/` 与 `deploy/infra/` 部署脚本，遇契约冲突仅将局部阻塞单置 `⚠️ 待TL裁决`），按波次串行合并回本地 `{x.y.z}` 并删除 worktree、统一执行 1 次全量测试构建与 `gzdc-deliverable-auditor` 通过后（严禁停在自审结论提前退出），批量置为不带具体环境名的 **`🚀 待Ops部署`**，执行 **`git push origin {x.y.z}`** 并在末尾输出 **`👉 交接：@Ops`**；**`@Ops` 全自动接单**，核查 DB 改动对目标环境 `{env}` 存量数据的影响——**`local / dev / test / uat / cs` 所有非生产环境统一免确认自动部署**（若需补 `03_Data` 或部署报错则将状态置为 `🔧 待Dev修复` 并输出 `👉 交接：@Developer` 打回，连续 2 次未过置为 `⚠️ 待PO裁决` 中断通知 PO），部署 `{env}` 就绪后将状态置为 **`🔵 待QA验收({env})`** 并输出 **`👉 交接：@QA`**；**`@QA` 全自动接单**，在非生产环境 `{env}` 对 `🔵 待QA验收({env})` 任务执行独立 `git diff` 审查与全量实测（无问题置 **`✅ QA通过({env})`**；有问题在 `sprint{x.y.z}` 新增初始为 `🔧 待Dev修复` 的 `🐛 缺陷` 单并标原任务 `❌ QA未通过({env})` 或 `✅ QA通过({env})`，在末尾输出 `👉 交接：@Developer` 派回本迭代立即修复，严重缺陷修复重提时连同原 `❌ QA未通过({env})` 任务一并置为 `🚀 待Ops部署`）；**当任一非生产环境（如 `dev` / `uat`）本轮待测任务全部达成 `✅ QA通过({env})` 且无在途待修 `🔧 待Dev修复` 缺陷单时，`@QA` 统一在末尾输出 `👉 交接：@Tech-Lead` 回传总控，由 `@Tech-Lead` 同步最新进展并向人类 PO 汇总汇报交付验收成果后止步等待指令（不输出交接、不自动触发下一环境部署，由人类验收后按需下令部署更高非生产环境如 `uat` 或发起 `Prd` 上线）**；仅在部署 **`Prd`** 前由 `@Ops` 调 `gzdc-release-gatekeeper (pre-release)` + 核查生产存量数据，未获 PO 当轮确认前将任务置为 **`⏳ 待PO批准上线`** 向 PO 汇报请求确认（若 `prd` 预检/部署异常立即置为 `⚠️ 待PO裁决` 告警 PO），获 PO 确认后（无头模式用单次 `.agents/.prd-deploy-lock` 放行并立即清理）部署 `Prd` 置为 **`🔵 待QA验收(prd)`** 再交 `@QA` 执行无损只读 Smoke Test——**若异常则新增 `⚠️ 待PO裁决` 缺陷单立即告警人类 PO；若全部通过置为 `✅ QA通过(prd)` 则统一在末尾输出 `👉 交接：@Tech-Lead`，由 `@Tech-Lead` 先向人类 PO 汇报生产冒烟通过并请 PO 确认结项（获 PO 确认或 PO 已事先明确授权上线即归档后，再执行 `gzdc-sdlc-archive` 统一归档为 `🟢 已上线`）**。
   - **开发、测试环境部署与 QA 执行全过程严禁因常规实现细节停下打断用户**（仅当触发 `prd` 生产部署确认、`prd` 异常/`local-dev-uat` 2 次失败熔断、删表/删数据卷高危红线，或发现上游契约冲突时通知 PO / `@Tech-Lead`）。
   - *(注：若用户明确指定“只做某一个 `Task ID`”，则仅对该指定条目执行预检确认与编码。)*

---

## 4. 纯数字版本号 (`{x.y.z}`) 与十进制进位规则

- **纯数字规范化**：全流程版本号只使用纯数字 `{x.y.z}`（默认起始 `0.1.0`），不管用户输入 `v`、`version` 还是其他前缀表达，均自动提取为纯数字 `{x.y.z}`。
- 创建下一迭代且用户未指定版本号时，按**十进制逐位逢 9 进 1** 计算（从 `z` 加 1，逢 `9` 归 `0` 向左进 1，如 `0.1.0` -> `0.1.1`、`1.3.9` -> `1.4.0`、`1.9.9` -> `2.0.0`）。

---

## 5. `sprint{x.y.z}` 9 列波次看板与 `Backlog` 8 列规范（本地与 Outline 完全同构，向下兼容存量 8 列页）

1. **顶部**：
   - 本地 `sprint{x.y.z}.md`：`# Sprint {x.y.z}：<迭代主题>` + `> **迭代目标**：...`（2~3 句话）；
   - Outline `sprint{x.y.z}` 页面：`title` 设为 `sprint{x.y.z}`，正文直接从 `> **迭代目标**：...`（2~3 句话）开始，不写冗余头部属性表或底部重复 DoD。
2. **列结构规范（`sprint{x.y.z}` 标准 9 列；`Backlog` 未排期池保持 8 列；存量 8 列活跃迭代页平滑兼容）**：
   - **`sprint{x.y.z}` 标准 9 列**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 依赖/波次 | 实施详情`（若读取到的存量活跃 `sprint{x.y.z}` 仍为旧版 8 列，无需报错阻断，在 `@Tech-Lead` 锁单或 `@Developer` 多任务排波写表时顺手补入 `依赖/波次` 列升级为 9 列即可）；
   - **`Backlog` 固定 8 列**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`（尚未进入迭代排波，无需 `依赖/波次` 列）；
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
     - **规划锁单期**：`📝 待TL设计`（待 TL 设计/调整原型与方案） / `👀 待PO确认`（方案与原型已出，待 PO 拍板） / `⚪ 待Dev开发`（PO 已确认锁死「实施详情」列，待 Dev 开工）
     - **编码与异常期**：`🟡 Dev开发中`（Worktree 编码自测中） / `🔧 待Dev修复`（高优返修：Ops 非生产打回原单，或 QA 非生产新建的 `🐛 缺陷` 单） / `⚠️ 待TL裁决`（原型/契约冲突待 TL 对齐） / `⚠️ 待PO裁决`（2 次失败熔断、`prd` 预检/部署异常、`prd` 冒烟缺陷单或高危审批待 PO 拍板）
     - **部署与验收期**：`🚀 待Ops部署`（Dev 提测态，不带具体环境名） / `🔵 待QA验收({env})`（Ops 已部署 `{env}`，待 QA 验收或 `prd` 只读冒烟） / `❌ QA未通过({env})`（QA 在 `{env}` 检出严重缺陷标于原任务） / `✅ QA通过({env})`（QA 在 `{env}` 验收通过，人类可按需 `@Ops` 部署更高环境）
     - **发布与终态**：`⏳ 待PO批准上线`（Ops 完成 `pre-release` 与 `prd` 预检后等 PO 批准发 `prd`） / `🟢 已上线`（`✅ QA通过(prd)` 经确认归档终态） / `🚫 已取消`（排入 Sprint 定号后砍单留痕终态，归档时保留防断号）
   - **依赖/波次（仅 `sprint{x.y.z}` 第 8 列，极简短标记）**：
     - 新建未排波需求或 `@QA` 新建缺陷单时填 `-`；
     - `@Tech-Lead` 锁单时：无前置契约依赖填 `-`，有先后依赖填 `依赖 <Task尾号或ID>`（如 `依赖 001`）；
     - `@Developer` 多任务开工预检时：按「严格零重叠分波法则」同次更新为具体执行波次，如 `Wave 1`、`Wave 2 (依赖 001)`、`Wave 2 (避让 db.py)`。
   - **实施详情**（`sprint{x.y.z}` 第 9 列 / `Backlog` 第 8 列；单行内各段统一用 `<br>` 分隔、严禁单元格内含换行 `\n` 或裸 `|`；严禁把“待 PO 确认 / 待 TL 设计”等状态标签混写进本列；进入 `⚪ 待Dev开发` 及后续阶段前必须 100% 具体且零未决项，明确写出具体改动/新增的相对文件路径以支撑极速零重叠分波，按**「类型」**采用对应 4 段式结构）：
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
