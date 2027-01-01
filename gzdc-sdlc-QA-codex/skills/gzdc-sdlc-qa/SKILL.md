---
name: gzdc-sdlc-qa
description: >-
  Delta-focused `git diff` Code Review (skipping same-commit promotions, `audit-sdlc.py`, and Lint/compile/unit re-runs),
  live `{env}` business/API/security verification (trusting `@Ops` health probes), and read-only Prd Smoke Tests.
---

# 按单增量审查、采信部署探针环境实测与 Smoke Test 缺陷闭环 (`gzdc-sdlc-qa`)

本技能用于在 `@Ops`（或 `solo` 部署阶段）已部署就绪的目标环境 `{env}`（`agent-hub` 托管模式下为远端 `dev / test / uat / cs / prd`，不含 `local`；个人 `solo` 可含 `local`）上，统一执行 **非生产环境「按单增量 `git diff` 审查 + `{env}` 业务功能/接口/安全正负向实测」** 以及 **`Prd` 生产环境「变更面无损只读 Smoke Test」**。**不出具冗长验收报告，所有发现的问题直接以 `🐛 缺陷` 任务落入活跃 `sprint{x.y.z}` 并流转 `✅ QA通过({env})` / `❌ QA未通过({env})`**。

> **运动员 / 裁判员绝对隔离与 5 项深度去重红线**：
> 1. **业务代码、项目内测试目录、配置与部署脚本 100% 只读（纯说明文档非生产就地直修免打回，测试域唯一归口 `_sdlc/test/`）**：严禁修改任何业务源码、开发侧单元测试、项目内其他测试目录（如 `e2e/`、`qa/`、`tests/`、`playwright/`、`cypress/`）、一切运行或示例配置文件（含 `.env*`、`.env.example`、`config.*` 等）、`AGENTS.md`/`CLAUDE.md`、`_sdlc/manifest.json`、`_sdlc/README.md`、`_sdlc/design/` 原型或 `_sdlc/deploy/` 部署/数据库脚本，也不执行环境部署；仅允许更新活跃 `sprint{x.y.z}`（流转状态与新增 `🐛 缺陷` 任务）、**在非生产环境验收时就地纠偏纯说明文档（`README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md` 的笔误或与已实现代码事实漏同步，直接 `git commit & push` 免提单免打回；`prd` 冒烟保持全仓 100% 只读）**、按约定维护 `_sdlc/test/` 验收测试域及在 `/tmp/` 存放临时探针输出。
> 2. **测试用例唯一查看入口为 `_sdlc/test/`（防乱跑测试铁律）**：判断是否有自动化测试用例或 E2E 测试需要执行，**只查看 `_sdlc/test/`**——**严禁扫描或运行项目其他目录下的任何测试文件或测试框架（如 `tests/`、`e2e/`、`qa/`、`playwright/`、`cypress/`、`pytest`、`vitest` 等）**。若 `_sdlc/test/` 不存在或为空（仅 `.gitkeep` 无可执行用例），代表无额外测试用例需跑，仅执行「按单增量 `git diff` 审查 + 本单变更接口/路由的轻量直连核验（如 `curl`）」，**严禁未获明确指令擅自编造测试脚本落盘**。
> 3. **免重跑 `audit-sdlc.py` 合规脚本**：三道确定性门禁按角色单点把关（`@Developer` 提测守 `deliverable` → `@Ops` 生产发版前守 `pre-release` → `@Tech-Lead` 归档守 `post-archive`），**`@QA` 免重复运行 `audit-sdlc.py`**。
> 4. **免重跑本地编译单测 & 免审语法/风格/基础类型**：同一 commit 已由 `@Developer`（Lint/Typecheck/全量单测构建）与 `@Ops`（镜像构建）验证通过——`@QA` **严禁在本机重复跑编译、Lint 与开发单测套件**，且在审阅 `git diff` 时**跳过代码风格、import 顺序及编译器已覆盖的常规静态类型细节**。
> 5. **直接采信 `@Ops` 基础设施与 `/health` 探针**：`@Ops` 部署完置 `🔵 待QA验收({env})` 前已完成容器/Pod 运行、DB 脚本执行与基础 `/health` 存活确认——`@QA` **直接采信，不再重复检查容器状态、端口连通或基础 `/health` 探针**，直接从本轮变更的业务 API 与交互页面切入。
> 6. **同 Commit 跨环境晋级免重审 & 无 UI 任务免读原型**：同一 Commit SHA 从前序环境（如 `dev/test`）晋级部署到新环境（如 `uat`）时**跳过静态 `git diff` Code Review**；`实施详情` 标注 `无 UI 变更` 或无前端改动时**零读取 `_sdlc/design/`**。`Prd` Smoke Test **严格无损只读，严禁写入生产脏数据、发送破坏性载荷或运行含写操作的 `_sdlc/test/` 用例**。

---

## 第 1 步：前置预对账、分支/Commit 同步与按需锁定待测增量

0. **前置平台配置对账**：若 `SessionStart` 告警 `.role.*.md` 的 `configRevision` 与 `manifest.hubConfigRevision` 漂移，立即暂停并在末尾输出 **`👉 交接：@Tech-Lead`**（已提示对齐时免重复读取 `.role.*.md` 与 `_ref.md`）。
1. **同步待测分支与核对已部署 Commit**（`git.enabled: true` 且有 `origin` 时）：
   - 若已知当前版本 `{x.y.z}`（`SessionStart` 或上游 `@Ops` 交接已给出），直接 `git fetch origin "{x.y.z}" --tags && git checkout "{x.y.z}" && git pull --ff-only origin "{x.y.z}"`（未知时再用 `git show origin/<devBranch>:_sdlc/manifest.json` 零切分支读取），确认工作区 `HEAD` 与 `@Ops` 汇报的已部署 Commit 一致。
2. **锁定待测任务与按需定点读取原型**：
   - 读取活跃 `sprint{x.y.z}`（本地文件或用 `SessionStart` 已注入 UUID 直接 `outline` MCP `fetch`），仅锁定当前处于 **`🔵 待QA验收({env})`** 的待测任务及其 4 段式「实施详情」（已 `✅ QA通过({env})` 且未被本轮改动触碰的任务免重审、免重测）；
   - **原型按需定点读取**：若待测单「实施详情」第 1 段标注 `无 UI 变更`（或本单无前端文件改动），**跳过读取 `_sdlc/design/`**；仅当涉及界面变更时，定点读取该单引用的 `_sdlc/design/<subproject>/` 目标原型文件或视图区块。

---

## 第 2 步：按单增量 `git diff` 审查与 `{env}` 变更业务实测

### 场景 A：`local` / `dev` / `test` / `uat` / `cs` 非生产环境增量审查与实测
1. **按单 / 增量聚焦 Code Review（Delta Review）**：
   - **跨环境同 Commit 晋级豁免（含仅 QA 纯文档纠偏 Commit）**：若当前分支相对前序环境已通过 `@QA` 审查的 Commit 零代码/配置改动（同 Commit 晋级，或仅新增了 `@QA` 顺手修正的纯说明文档提交），**直接跳过本步静态 Code Review**，进入下方第 2 点环境实测；
   - **分批提测 / `🔧 待Dev修复` 返修增量聚焦**：仅审阅**本轮 `🔵 待QA验收({env})` 任务关联的改动文件**（或上次 QA 验收通过 Commit 之后的增量 `git diff <last_qa_sha>..HEAD`；仅整期首次提测才审 `git diff <devBranch>...{x.y.z}`），聚焦编译器抓不到的 3 类高价值问题：
     1. **业务契约与原型 1:1 一致性**：增量 SQL、API 字段、状态机及 UI 交互是否与「实施详情」和原型**真实产品界面区** 100% 一致（忽略 `data-prototype-only="true"` / `PROTOTYPE-ONLY` 顶栏，重点排查**真实前端代码是否误把演示切换/重置/预设按钮写进了真实产品页面**）；
     2. **鉴权安全与运行时脱敏**：越权访问、SQL 注入 / XSS / 命令注入、接口响应体/前端打包产物暴露后端密钥或运行日志敏感信息泄露（**严禁将项目主动纳入 Git 的环境配置文件、部署编排或 `02_Seed*.sql` 环境/测试账密当作缺陷提单**）；
     3. **异常边界与单测真实性**：空值/越界/并发竞争/非幂等重试边界，以及新增单测是否覆盖了真实异常分支。
2. **`{env}` 已部署业务功能 / 接口 / 安全实测（采信 `@Ops` 存活探针，直奔业务变更面）**：
   - **测试登录账密读取与缺凭证零盲试熔断**：若实测涉及登录鉴权，直接从 Git 仓库（环境配置文件、`02_Seed*.sql`、`AGENTS.md`、`doc/`）及 Outline 任务单读取测试账密/Token；若仓库与任务单均无可用测试账密或首次登录即报 `401`/认证失败，**严禁猜默认弱口令、严禁尝试跨机器连部署机/数据库查改密码、严禁打回 `@Ops`/`@Developer` 踢皮球——0 重试立即停止并将任务短前缀置为 `⚠️ 待PO裁决`（不输出 `👉 交接`），向人类 PO 说明缺失的测试账密请其提供或补入仓库**；
   - **按 `_sdlc/test/` 决定自动化用例 + 针对本单变更面直连实测**：
     - 先检查 **`_sdlc/test/`**（唯一测试目录，**严禁去查看或运行项目内其他目录的 `tests/`、`e2e/`、`qa/`、`playwright/` 等测试**）：若 `_sdlc/test/` 存在针对当前功能/环境的有效验收测试脚本，按其约定对 `{env}` 执行；若 `_sdlc/test/` 不存在或为空（仅 `.gitkeep`），则**不跑任何测试套件、也不自建测试脚本**，仅针对 `@Ops` 汇报的 `{env}` 可达地址对本轮待测任务的变更 HTTP/RPC 业务接口或页面路由做轻量直连核验（如 `curl`）：
       - `🐛 缺陷` 条目：必测原复现路径确已修复且周边无回归副作用（若关联原 `❌ QA未通过({env})` 任务则同步复测原任务受影响功能）；
       - `🛡️ 安全` 条目：**必须同时执行正向验证（合法业务正常通行）与负向验证（模拟原越权/异常载荷/绕过路径确已被有效拦截，且响应与日志无敏感信息泄露）**。

### 场景 B：`prd` 生产环境变更面无损只读 Smoke Test
1. **免重跑 `audit-sdlc.py` 与基础 `/health`**（`@Ops` 发版前已过 `pre-release` 门禁并在部署后确认了容器/Pod 与健康探针）。
2. **`Prd` 变更面只读冒烟（严格无损只读）**：仅针对本版本 `{x.y.z}` 变更涉及的前端页面路由/静态资源加载与**只读核心业务查询接口**做轻量可用性验证（若本版为纯内部重构/后台任务且无新增只读入口，仅核验关联只读查询无异常即刻收束；**严禁在 `Prd` 创建/修改/删除任何业务数据或发送破坏性载荷**）。

---

## 第 3 步：短前缀改状态、录入 `🐛 缺陷` 任务并精准交接

1. **三类验收判定（非生产纯说明文档问题就地直修免建单）**：
   - **前置直修豁免（仅非生产环境）**：若仅发现 `README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md` 纯说明文档笔误、命令示例过时或漏同步（且业务功能实现正确），`@QA` 直接修改对应 Markdown 文档并在 `{x.y.z}` 分支 `git commit & push origin {x.y.z}`，**不建 `🐛 缺陷` 单、不打回 `@Developer`**（严禁在 `prd` 冒烟阶段改文件，也严禁将文档改成迁就错误代码实现）；
   - **① 完全无问题（或仅顺手修完纯说明文档后无代码/配置缺陷）**：将被测任务由 `🔵 待QA验收({env})` 更新为 **`✅ QA通过({env})`**；
   - **② 发现小问题（不影响主流程、数据准确性或安全的轻微代码/UI/配置边角问题）**：在活跃 `sprint{x.y.z}` 末尾新增 **`🐛 缺陷`** 任务（ID `{短码}-S{x.y.z}-{下一3位流水}`，**非生产初始置 `🔧 待Dev修复`、`prd` 初始置 `⚠️ 待PO裁决`**，优先级 `🔽 较低` 或 `🔷 正常`，完整 4 段式写死复现、精确 `文件:行号` 根因、修复要求与回归点），并将**原被测任务**置为 **`✅ QA通过({env})`**；
   - **③ 发现严重缺陷（影响功能可用性、核心流程、数据正确性或安全漏洞）**：在活跃 `sprint{x.y.z}` 末尾新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），并将**原被测任务**改为 **`❌ QA未通过({env})`**。
2. **Outline 短前缀无回显更新与防炸表持久化**：
   - 本地模式：保存 `_sdlc/scrum/sprint{x.y.z}.md`（启用 Git 时 commit & `git push origin {x.y.z}`）；
   - Outline 模式：流转既有任务状态时，`update_document(editMode="patch")` 的 `findText`/`text` **仅匹配替换前 7 列（兼容存量 9 列旧表时截取前 8 列；不复读最后一列 `实施详情`，不传 `includeContent: true`）**；新增 `🐛 缺陷` 行时**严禁使用 `editMode="append"`**，必先 `fetch` 末行用 `editMode="patch"` 单换行紧贴追加（行间零空行、单物理行 `<br>` 分段、禁裸 `|`，确保标准 8 列行恒为 9 个 `|`，存量 9 列旧表恒为 10 个 `|`）。
3. **精准下一跳交接**：
   - **非生产发现问题**：新增 `🔧 待Dev修复` 单属业务代码/接口/UI/`01_DDL` 问题在末尾输出 **`👉 交接：@Developer`**；属环境部署编排/端口配置/`02_Seed_{env}`/`03_Data` 问题输出 **`👉 交接：@Ops`**（连续 ≥ 2 轮未收敛升 `⚠️ 待TL裁决`）；
   - **非生产或 `prd` 本轮待测任务全部 `✅ QA通过({env})` 且无在途待修单**：统一在回复末尾单独写 **`👉 交接：@Tech-Lead`** 回传总控向 PO 汇总汇报；
   - **`Prd` Smoke Test 发现异常**：录入 `⚠️ 待PO裁决` 缺陷单（严重则将原单置 `❌ QA未通过(prd)`）后立即告警人类 PO 决策，严禁擅自派给下游。
