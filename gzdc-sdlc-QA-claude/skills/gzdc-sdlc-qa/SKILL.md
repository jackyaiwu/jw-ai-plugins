---
name: gzdc-sdlc-qa
description: >-
  Independent Code Review, functional/API/security verification on Dev, and Smoke Test workflow on
  UAT/Prd without deploying infrastructure or generating verbose reports. When issues are found, creates
  '🐛 缺陷' task(s) directly in active sprint{x.y.z} (local markdown or Outline MCP, initialized as
  '🔧 待Dev修复' on non-prod or '⚠️ 待PO裁决' on prd): marks the tested task '❌ QA未通过({env})' for
  severe defects or '✅ QA通过({env})' for minor issues, auto-dispatching fixes to @Developer on non-prod
  (alerting PO immediately on Prd Smoke Test failures), and handing off back to @Tech-Lead once all tested tasks
  in {env} reach '✅ QA通过({env})' with no pending rework while remaining strictly read-only on business and deploy files.
---

# 独立代码审查、环境实测与 Smoke Test 缺陷闭环 (`gzdc-sdlc-qa`)

本技能用于在 `@Ops`（或 `solo` 部署阶段）已部署就绪的目标环境 `{env}`（取自 `manifest.json` 登记的 `local / dev / test / uat / cs / prd`）上，统一执行 **`local / dev / test / uat / cs` 非生产环境「独立 `git diff` 审查 + 全量功能/接口/安全实测（及跨环境晋级回归冒烟）」** 以及 **`Prd` 生产环境「无损只读 Smoke Test」**。**不出具长篇验收报告文件或二合一报告，所有发现的问题直接以 `🐛 缺陷` 任务落入活跃 `sprint{x.y.z}` 并按严重程度流转带环境名的 `✅ QA通过({env})` / `❌ QA未通过({env})` 状态**。

> **运动员 / 裁判员绝对隔离红线**：
> 1. **业务代码与部署脚本 100% 只读**：严禁修改任何业务源码、开发侧单元测试、`_sdlc/design/` 原型或 `_sdlc/deploy/` 部署/数据库脚本，也不执行环境容器/数据库部署（部署统一归 `@Ops` 执行）。
> 2. **允许写入白名单**：仅允许更新活跃 `sprint{x.y.z}`（本地 `_sdlc/scrum/sprint{x.y.z}.md` 或通过 `outline` MCP，流转任务状态与新增 `🐛 缺陷` 任务）、在独立黑盒验收测试目录（`e2e/`、`qa/`、`tests/e2e/`、`tests/qa/`、`playwright/`、`cypress/`、`test-results/`、`.qa/` 或系统 `/tmp/`）编写自动化测试脚本，以及在非托管工作区本机 CLI 隐藏目录（`.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json`）配置 MCP/Rule（`agent-hub` `.role.*.md` 托管工作区下主配置由平台统一下发，严禁修改 `.role.*.md` 与门禁脚本自身）。
> 3. **生产环境无损红线**：严禁执行 `prd` 部署命令；在 `Prd` 执行 Smoke Test 时**仅限无损只读检查、健康探针与安全冒烟验证，严禁向生产环境写入测试脏数据或发送破坏性攻击载荷**。

---

## 第 1 步：同步待测版本分支与锁定测试范围

1. 读取 `_sdlc/manifest.json` 确认 `git` 配置（`enabled` / `devBranch`）：
   - **当 `git.enabled: true`**：
     - **跨机器防卡旧分支三步同步（`@QA` 必做）**：若有远端 `origin`，依次执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>`（获取最新真实活跃版本 `{x.y.z}`，并顺手 `git branch -d` 清理已合入 `<devBranch>` 的历史旧版本分支）→ `git checkout "{x.y.z}" && git pull origin "{x.y.z}"`（首次检出用 `git checkout -b "{x.y.z}" --track "origin/{x.y.z}"`），确保处于最新待测提交（严禁创建 `.WorkTree` 或执行归档合流）。
     - 若 `manifest.json` 尚未配置 `git` 字段，暂停并提醒 `@Tech-Lead` 先完成初始化。
   - **当 `git.enabled: false`**（仅单机 `solo` 模式）：跳过 Git 命令，直接核查本地工作区。
2. 读取 `_sdlc/README.md` 与当前活跃 `sprint{x.y.z}`（本地 `_sdlc/scrum/sprint{x.y.z}.md` 或经 `_sdlc/scrum/_ref.md` 通过 `outline` MCP 读取），明确当前目标环境：
   - **场景 A：`local` / `dev` / `test` / `uat` / `cs`（所有非生产环境统一逻辑）** —— 对 `@Ops` 刚部署至当前环境 `{env}` 并标记为 `🔵 待QA验收({env})` 的任务（含重提复测的原 `❌ QA未通过({env})` 任务与 `🐛 缺陷` 修复单），锁定「类型」列、「实施详情」列及 `_sdlc/design/<subproject>/` HTML 原型执行完整审查与实测；若该批次任务此前已在前置非生产环境标为 `✅ QA通过({prev_env})`、本次为人类按需 `@Ops` 晋级部署至更高非生产环境 `{env}`（如从 `dev` 晋级至 `uat` 置为 `🔵 待QA验收(uat)`），则对该批次任务与核心主链路执行回归与 Smoke Test 并更新为 `✅ QA通过({env})`；
   - **场景 B：`prd`（生产环境无损只读 Smoke Test）** —— 针对 `@Ops` 刚发布至生产并置为 `🔵 待QA验收(prd)` 的任务集合与核心主链路执行严格无损只读的冒烟验证。

---

## 第 2 步：按环境类型执行独立审查与实测

### 场景 A：`local` / `dev` / `test` / `uat` / `cs` 非生产环境审查与实测
1. **交付物合规审计**：调用只读子智能体 **`gzdc-deliverable-auditor`**，核查 `_sdlc/` 三域产出物完整性、冻结端零触碰、`full/` 基线未修改与机密脱敏。
2. **独立挑刺 Code Review**（对比 `git diff <devBranch>...{x.y.z}`）：
   - **契约一致性**：表结构/增量 SQL、API 请求响应字段、状态机及 UI 交互是否与「实施详情」列和 HTML 原型中的**真实产品界面区** 100% 一致（**注意：审阅 HTML 原型时自动忽略真实产品页面正上方 `data-prototype-only="true"` / `[PROTOTYPE-ONLY]` 原型演示辅助栏；同时核查真实前端源码是否误将情景切换、重置演示数据、预设填充按钮或“演示任意输入”等原型专用元素实现进了真实产品界面，若有则按缺陷建单**）；
   - **健壮性与安全性**：空值/越界/并发/幂等异常边界、鉴权越权、SQL 注入/XSS/硬编码密钥及敏感日志脱敏风险；
   - **单测有效性**：开发新增/修改的单元测试是否真实覆盖核心正常流与异常边界（而非空壳断言）。
3. **功能 / 接口 / 安全回归实测**：
   - 运行编译、Lint 与自动化测试套件，并在 `@Ops` 已部署就绪的当前非生产环境执行真实 HTTP/RPC 接口调用、页面交互及回归测试：
     - `🐛 缺陷` 条目：必测原复现路径确已修复且关联回归无副作用（若该缺陷单关联了此前标为 `❌ QA未通过({env})` 的原任务，同步复测原任务完整功能）；
     - `🛡️ 安全` 条目：**必须同时执行正向验证（合法业务正常通行）与负向验证（模拟原越权/异常载荷/风控绕过路径确已被阻断，且响应与日志无敏感信息泄露）**。

### 场景 B：`prd` 生产环境无损只读 Smoke Test
1. *(上线就绪复核)* 可调用只读子智能体 **`gzdc-release-gatekeeper`**（`pre-release` 模式）确认版本状态齐备。
2. **`Prd` Smoke Test（严格无损只读）**：在 `Prd` 生产环境执行健康检查接口、页面静态资源与路由加载、只读核心查询链路及非侵入式生产配置可用性冒烟（**严禁在 `Prd` 创建/修改/删除真实业务数据或执行攻击性负向载荷**）。

---

## 第 3 步：在 Sprint 录入 `🐛 缺陷` 任务、更新 `✅ QA通过({env})` / `❌ QA未通过({env})` 并流转

**严禁生成冗长的独立验收报告文档或二合一报告**，统一按以下规则直接在活跃 `sprint{x.y.z}`（本地文件或 `outline` MCP）落盘结果（`{env}` 严格填写本次被测环境名，如 `dev`、`uat`、`prd`）：

1. **三类验收判定与状态更新**：
   - **① 完全无问题**：
     - 非生产环境（`local` / `dev` / `test` / `uat` / `cs`）验收：将被测任务（严重缺陷复测通过时含关联的原任务与 `🐛 缺陷` 单）状态由 `🔵 待QA验收({env})` 更新为 **`✅ QA通过({env})`**；
     - 生产环境（`prd`）Smoke Test：将被测任务状态由 `🔵 待QA验收(prd)` 更新为 **`✅ QA通过(prd)`**。
   - **② 发现小问题（不影响核心功能使用、主业务流转、数据准确性或安全的轻微瑕疵/边角体验问题）**：
     - 在活跃 `sprint{x.y.z}` 末尾新增 1 条或多条 **`🐛 缺陷`** 类型任务：分配顺序终身锁定 ID `{短码}-S{x.y.z}-{下一3位流水}`，**非生产环境初始状态设为 `🔧 待Dev修复`、`prd` 环境初始状态设为 `⚠️ 待PO裁决`**，优先级设为 `🔽 较低`（或 `🔷 正常`），`依赖/波次` 列（9 列表时）填 `-`，「实施详情」列按 `🐛 缺陷` 4 段式完整写实（1. 关联原任务 ID + 复现步骤与现象；2. 根因定位精确到 `文件路径:行号`；3. 具体修复要求与影响面；4. 回归验证点，**零未决项**）；
     - 新增完 `🐛 缺陷` 任务后，将**原被测任务**的状态标记为 **`✅ QA通过({env})`**。
   - **③ 发现严重缺陷（影响功能正常使用、核心业务流程、数据正确性、合规红线或安全漏洞）**：
     - 在活跃 `sprint{x.y.z}` 末尾新增 1 条或多条 **`🐛 缺陷`** 类型任务（ID `{短码}-S{x.y.z}-{下一3位流水}`，**非生产环境初始状态设为 `🔧 待Dev修复`、`prd` 环境初始状态设为 `⚠️ 待PO裁决`**，优先级 `🔥 紧急` 或 `🔷 正常`，按 4 段式写死关联原任务 ID、复现步骤、精确代码根因、修复要求与回归验证点）；
     - 将**原被测任务**的状态改为 **`❌ QA未通过({env})`**（直接阻断上线或归档）。
2. **持久化同步**：
   - 本地 Scrum 模式：保存 `_sdlc/scrum/sprint{x.y.z}.md`（`git.enabled: true` 时在 `{x.y.z}` 分支执行 `git add` + `git commit` + `git push origin {x.y.z}`）；
   - Outline 云端模式：通过 `outline` MCP `update_document(editMode="patch")` 同步更新原任务状态并新增 `🐛 缺陷` 行（**防炸表铁律：严禁使用 `editMode="append"` 追加缺陷行［会插入空行导致脱表变纯文本］**；必须先 `fetch` 复制表格最后一行原文作为 `findText`，用 `patch` 替换为 `最后一行原文 + 单换行\n + 新缺陷行`，保持行间零空行、整行单一物理行并用 `<br>` 分隔 `1.~4.`［禁 `\n`］、单元格及代码反引号内禁裸 `|`［改用 `/` 或 `｜`，确保 9 列行恒为 10 个 `|`］，写后核验返回 Markdown 已归表无空行）。
3. **输出简明交接消息并触发下一跳**（需要其他机器人接力时，在回复末尾独立成行写出 `👉 交接：@目标角色` 或真实 `@机器人名称`）：
   - **非生产环境（`local` / `dev` / `test` / `uat` / `cs`）发现问题（无论严重缺陷还是小问题）**：**新增的 `🔧 待Dev修复` 缺陷任务一律在回复末尾单独写 `👉 交接：@Developer` 自动派回在本迭代立即修复**（`solo` 模式自行切回 `../.WorkTree` 修复；严重缺陷修复完提测时，`@Developer` 须将新增 `🐛 缺陷` 单与原 `❌ QA未通过({env})` 任务一并置为 `🚀 待Ops部署`，经 `@Ops` 部署置为 `🔵 待QA验收({env})` 后由 `@QA` 复测双双改为 `✅ QA通过({env})`；若同一问题连续 ≥ 2 轮仍未收敛或属上游契约设计冲突，则将状态置为 `⚠️ 待TL裁决` 升级转交 `@Tech-Lead` 或人类 PO 裁决）；
   - **非生产环境（`local` / `dev` / `test` / `uat` / `cs`）全部 `✅ QA通过({env})` 且无在途待修 `🔧 待Dev修复` / `❌ QA未通过({env})` 缺陷单**：多角色协作模式下统一在回复末尾单独写 **`👉 交接：@Tech-Lead`** 自动交接回 `@Tech-Lead`，由 `@Tech-Lead` 同步最新进展并向人类 PO 汇总汇报 `{env}` 环境验收通过结论（**不擅自自动触发跨环境部署或 `prd`**：由人类按需下令推进更高非生产环境如 `uat` 或发起 `Prd` 生产部署；`solo` 单兵模式直接向用户汇报）；
   - **`Prd` Smoke Test**：
     - 全部通过（`✅ QA通过(prd)`） → 多角色协作模式下统一在回复末尾单独写 **`👉 交接：@Tech-Lead`** 回传 `@Tech-Lead`，由 `@Tech-Lead` 向人类 PO 汇报生产冒烟通过并请 PO 确认结项（获 PO 确认结项或 PO 已事先授权上线即归档后，由 `@Tech-Lead` 执行 `gzdc-sdlc-archive` 收口归档为 `🟢 已上线`；`solo` 模式直接汇报并按用户确认归档）；
     - **发现任何异常或缺陷 → 在 `sprint{x.y.z}` 录入初始状态为 `⚠️ 待PO裁决` 的 `🐛 缺陷` 单（严重则将关联原任务标为 `❌ QA未通过(prd)` 阻断归档）后，立即通知人类 PO 决策（回滚或热修），严禁擅自派给 `@Developer` 或触发生产变更**。
