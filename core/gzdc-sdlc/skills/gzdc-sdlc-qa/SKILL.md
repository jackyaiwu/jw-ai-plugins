---
name: gzdc-sdlc-qa
description: >-
  Independent `git diff` Code Review, live `{env}` functional/API/security verification (skipping duplicate local compile/unit tests),
  read-only Prd Smoke Tests, and direct `🐛 缺陷` task logging in `sprint{x.y.z}`.
---

# 独立代码审查、免重跑本地单测环境实测与 Smoke Test 缺陷闭环 (`gzdc-sdlc-qa`)

本技能用于在 `@Ops`（或 `solo` 部署阶段）已部署就绪的目标环境 `{env}`（`agent-hub` 托管模式下为远端 `dev / test / uat / cs / prd`，不含 `local`；个人 `solo` 可含 `local`）上，统一执行 **非生产环境「`<50ms` `audit-sdlc.py` 合规核验 + 独立 `git diff` 审查 + `{env}` 真实环境功能/接口/安全正负向实测」** 以及 **`Prd` 生产环境「无损只读 Smoke Test」**。**不出具冗长验收报告，所有发现的问题直接以 `🐛 缺陷` 任务落入活跃 `sprint{x.y.z}` 并流转 `✅ QA通过({env})` / `❌ QA未通过({env})`**。

> **运动员 / 裁判员绝对隔离与去重红线**：
> 1. **业务代码与部署脚本 100% 只读**：严禁修改任何业务源码、开发侧单元测试、`_sdlc/design/` 原型或 `_sdlc/deploy/` 部署/数据库脚本，也不执行环境部署。
> 2. **砍除同 commit 重复本地编译与开发单测**：同一 commit 已经由 `@Developer`（全量测试构建门禁）与 `@Ops`（镜像构建发布）验证通过——`@QA`（及 `solo` 同 commit 验收时）**严禁在本机再次重复运行全量本地编译、Lint 与开发单元测试套件**，把全部算力与时间集中在独立语义 `git diff` 挑刺与已部署 `{env}` 真实服务的黑盒/接口/UI 实测上！
> 3. **允许写入白名单**：仅允许更新活跃 `sprint{x.y.z}`（流转状态与新增 `🐛 缺陷` 任务）、在独立黑盒验收测试目录（`e2e/`、`qa/`、`tests/e2e/`、`tests/qa/`、`playwright/`、`cypress/`、`test-results/`、`.qa/` 或 `/tmp/`）编写自动化验收脚本。
> 4. **生产环境无损红线**：严禁执行 `prd` 部署命令；`Prd` Smoke Test **仅限无损只读检查、健康探针与安全冒烟验证，严禁写入生产测试脏数据或发送破坏性攻击载荷**。

---

## 第 1 步：前置预对账、零切分支同步与锁定测试范围

0. **前置平台配置对账**：若 `SessionStart` 告警 `.role.*.md` 的 `configRevision` 与 `manifest.hubConfigRevision` 漂移，立即暂停并在末尾输出 **`👉 交接：@Tech-Lead`**（已提示对齐时免重复读取 `.role.*.md` 与 `_ref.md`）。
1. **零切分支同步待测提交**（`git.enabled: true` 且有 `origin` 时）：
   - 执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 确认真实活跃版本 `{x.y.z}`（免切换 `<devBranch>`），直接检出并拉取最新 `origin/{x.y.z}`（`git checkout "{x.y.z}" && git pull origin "{x.y.z}"`；首次检出加 `-b "{x.y.z}" --track`）。
2. 读取活跃 `sprint{x.y.z}`（本地文件或用 `SessionStart` 已注入 UUID 直接 `outline` MCP `fetch`），锁定 `🔵 待QA验收({env})` 待测任务集合、4 段式「实施详情」及 `_sdlc/design/<subproject>/` 原型。

---

## 第 2 步：秒级门禁、独立 `git diff` 审查与 `{env}` 真实环境实测

### 场景 A：`local` / `dev` / `test` / `uat` / `cs` 非生产环境审查与实测
1. **秒级确定性合规核验（`<50ms`）**：直接运行 `python3 <plugin_root>/scripts/audit-sdlc.py --mode deliverable`（免默认冷启动 `gzdc-deliverable-auditor` 子智能体），秒级核查 `manifest.json`/`README.md` 同步、冻结端零触碰、`db/**/full/` 只读、原型相对链接完整性与机密脱敏。
2. **独立挑刺 Code Review**（直接对比 `git diff <devBranch>...{x.y.z}`）：
   - **契约与原型 1:1 一致性**：表结构/增量 SQL、API 字段、状态机及 UI 交互是否与「实施详情」列和 HTML 原型中的**真实产品界面区** 100% 一致（**审阅原型时自动忽略页面正上方 `data-prototype-only="true"` / `PROTOTYPE-ONLY` 原型演示辅助栏；同时核查真实前端代码是否误把演示切换/重置/预设按钮写进了真实产品界面，若有按缺陷建单**）；
   - **健壮性、安全性与单测质量审阅**：审查 diff 中的空值/越界/并发/幂等异常边界、鉴权越权、SQL 注入/XSS/敏感日志脱敏，以及开发在 diff 中新增的单测是否覆盖真实异常分支。
3. **`{env}` 已部署真实服务功能 / 接口 / 安全实测（免重跑本地编译与开发单测）**：
   - 直接针对 `@Ops` 已部署就绪并汇报可达地址的 `{env}` 环境执行真实 HTTP/RPC 接口调用、浏览器/E2E 页面交互及跨环境晋级回归冒烟：
     - `🐛 缺陷` 条目：必测原复现路径确已修复且周边无回归副作用（若关联原 `❌ QA未通过({env})` 任务则同步复测原任务完整功能）；
     - `🛡️ 安全` 条目：**必须同时执行正向验证（合法业务正常通行）与负向验证（模拟原越权/异常载荷/风控绕过路径确已被有效拦截，且响应与日志无敏感信息泄露）**。

### 场景 B：`prd` 生产环境无损只读 Smoke Test
1. 运行 `python3 <plugin_root>/scripts/audit-sdlc.py --mode pre-release` 秒级复核版本基线无违规。
2. **`Prd` Smoke Test（严格无损只读）**：在 `Prd` 生产环境执行健康探针、前端静态资源与路由加载、只读核心查询链路及生产配置可用性冒烟（**严禁在 `Prd` 创建/修改/删除真实业务数据或发送破坏性载荷**）。

---

## 第 3 步：短前缀改状态、录入 `🐛 缺陷` 任务并精准交接

1. **三类验收判定**：
   - **① 完全无问题**：将被测任务由 `🔵 待QA验收({env})` 更新为 **`✅ QA通过({env})`**；
   - **② 发现小问题（不影响主流程、数据准确性或安全的轻微边角问题）**：在活跃 `sprint{x.y.z}` 末尾新增 **`🐛 缺陷`** 任务（ID `{短码}-S{x.y.z}-{下一3位流水}`，**非生产初始置 `🔧 待Dev修复`、`prd` 初始置 `⚠️ 待PO裁决`**，优先级 `🔽 较低` 或 `🔷 正常`，`依赖/波次` 填 `-`，完整 4 段式写死复现、精确 `文件:行号` 根因、修复要求与回归点），并将**原被测任务**置为 **`✅ QA通过({env})`**；
   - **③ 发现严重缺陷（影响功能可用性、核心流程、数据正确性或安全漏洞）**：在活跃 `sprint{x.y.z}` 末尾新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），并将**原被测任务**改为 **`❌ QA未通过({env})`**。
2. **Outline 短前缀无回显更新与防炸表持久化**：
   - 本地模式：保存 `_sdlc/scrum/sprint{x.y.z}.md`（启用 Git 时 commit & `git push origin {x.y.z}`）；
   - Outline 模式：流转既有任务状态时，`update_document(editMode="patch")` 的 `findText`/`text` **仅匹配替换前 8 列（不复读第 9 列 `实施详情`，不传 `includeContent: true`）**；新增 `🐛 缺陷` 行时**严禁使用 `editMode="append"`**，必先 `fetch` 末行用 `editMode="patch"` 单换行紧贴追加（行间零空行、单物理行 `<br>` 分段、禁裸 `|`，确保 9 列行恒为 10 个 `|`）。
3. **精准下一跳交接**：
   - **非生产发现问题**：新增 `🔧 待Dev修复` 单属业务代码/接口/UI/`01_DDL` 问题在末尾输出 **`👉 交接：@Developer`**；属环境部署编排/端口配置/`02_Seed_{env}`/`03_Data` 问题输出 **`👉 交接：@Ops`**（连续 ≥ 2 轮未收敛升 `⚠️ 待TL裁决`）；
   - **非生产或 `prd` 本轮待测任务全部 `✅ QA通过({env})` 且无在途待修单**：统一在回复末尾单独写 **`👉 交接：@Tech-Lead`** 回传总控向 PO 汇总汇报；
   - **`Prd` Smoke Test 发现异常**：录入 `⚠️ 待PO裁决` 缺陷单（严重则将原单置 `❌ QA未通过(prd)`）后立即告警人类 PO 决策，严禁擅自派给下游。
