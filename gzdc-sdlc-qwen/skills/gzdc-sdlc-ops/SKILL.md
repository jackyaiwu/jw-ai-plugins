---
name: gzdc-sdlc-ops
description: >-
  Multi-environment (actual project subset among local, dev, test, uat, cs, prd) read-only deployment execution and live database
  data-impact / 03_Data migration verification workflow. Before deploying, checks delta/{x.y.z}/ DB
  changes against target environment live data: auto-deploys local, dev, test, uat, and cs without confirmation
  (marking tasks '🔧 待Dev修复' and bouncing back to @Developer without creating Sprint tasks if 03_Data
  migration/patch is needed or deployment fails, or '⚠️ 待PO裁决' after 2 failed fix attempts); sets
  '⏳ 待PO批准上线' while awaiting explicit PO confirmation before prd deployment (immediately setting
  '⚠️ 待PO裁决', aborting, and alerting PO if prd live data requires 03_Data migration or prd deployment
  fails); marks deployed tasks '🔵 待QA验收({env})' and hands off to @QA.
---

# 多环境部署执行与存量数据影响核查 (`gzdc-sdlc-ops`)

本技能用于按照 `_sdlc/deploy/`（DB 增量脚本 + Infra 环境编排）与 `_sdlc/README.md` / `manifest.json` 登记的实际环境与服务器 IP 地址，将待发布版本 `{x.y.z}` 部署至目标环境（按项目实际拥有的环境执行，如 **`local` / `dev` / `test` / `uat` / `cs` / `prd`** 中的实际组合，不一定有全套环境），并在执行前核查数据库改动对目标环境现有存量数据的影响。

> **运维角色（`@Ops`）隔离与安全红线**：
> 1. **业务代码与部署脚本 100% 只读，仅限更新活跃 Sprint 状态列**：多角色模式下，`@Ops` 对所有业务源码、开发单测、`_sdlc/design/` 原型及 `_sdlc/deploy/`（DB SQL 与 Infra 部署脚本）**全局强制只读**；在活跃 `sprint{x.y.z}`（本地 `_sdlc/scrum/sprint{x.y.z}.md` 或通过 `outline` MCP）**仅允许更新任务的第 7 列「状态」**（`🔵 待QA验收({env})` / `🔧 待Dev修复` / `⏳ 待PO批准上线` / `⚠️ 待PO裁决`），**严禁新建或删除 Sprint 任务、严禁修改第 9 列「实施详情」（兼容存量 8 列），也不直接动手改 SQL 或部署脚本**（非托管工作区可在本机 `.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json` 自助配置连接环境的 MCP/Rule；`agent-hub` `.role.*.md` 托管工作区下主配置由平台统一管理，仅允许写单次部署锁、本地 `skills/rules` 及 `/tmp/`，严禁篡改 `.role.*.md` 与门禁脚本自身）。*（注：在单兵 `solo` 模式下，发现 `local/dev/test/uat` 需补 `03_Data` 或修部署脚本时，置为 `🔧 待Dev修复` 后自行切回开发态修复合并后再继续部署。）*
> 2. **环境审批分级**：**`local`、`dev`、`test`、`uat`、`cs` 免确认自动执行部署**（跨非生产环境如从 `dev` 晋级至 `uat` / `cs` 由人类按需 `@Ops` 触发）；**`prd` 生产环境部署必须先向人类 PO 汇报变更范围并获得显式确认批准**（等待拍板期间将任务置为 `⏳ 待PO批准上线`）。
> 3. **异常分流与 2 次修改熔断**：
>    - **`local` / `dev` / `test` / `uat` / `cs`**：无论是存量数据需要补充/修补 `03_Data` 脚本，还是部署脚本 / `01_DDL` 执行报错，一律将受影响任务状态置为 **`🔧 待Dev修复`** 并通知 `@Developer` 修复后重部署；**若 `@Developer` 连续修改 2 次后仍未通过，立即将任务状态置为 `⚠️ 待PO裁决`、中断部署并通知人类 PO**；
>    - **`prd`**：无论是在部署前检查发现生产库真实存量数据仍需补 `03_Data` 迁移，还是 `prd` 部署执行报错，**一律立即将状态置为 `⚠️ 待PO裁决`、中断 `prd` 部署并通知人类 PO 决策怎样处理**（严禁绕开非生产环境直接让 `@Developer` 改完直发 `prd`，也严禁擅自改动生产现场）。

---

## 第 1 步：同步待部署版本分支与确认目标环境

1. 读取 `_sdlc/manifest.json` 确认 `git` 配置（`enabled` / `devBranch`）：
   - **当 `git.enabled: true`**：
     - **跨机器防卡旧分支三步同步（`@Ops` 必做）**：若有远端 `origin`，严禁仅按本机残留旧分支盲目 `git pull`！必须依次执行：
       1. `git fetch origin --prune --tags`；
       2. `git checkout <devBranch> && git pull origin <devBranch>`（读取最新 `manifest.json` 的真实活跃版本 `{x.y.z}`，并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史旧版本分支）；
       3. `git checkout "{x.y.z}" && git pull origin "{x.y.z}"`（首次检出用 `git checkout -b "{x.y.z}" --track "origin/{x.y.z}"`），确保本机处于最新待部署提交（严禁建 `.WorkTree` 或执行归档合并）。
     - 若 `manifest.json` 尚未配置 `git` 字段，暂停并提醒 `@Tech-Lead` 先完成 Git 基准分支初始化。
   - **当 `git.enabled: false`**（仅单机 `solo` 模式）：跳过 Git 同步，直接使用本地文件。
2. 读取 `_sdlc/README.md`（及 `manifest.json` 的 `environments`），确认项目实际登记的目标环境与对应服务器 IP 地址（如仅有 `dev + prd` 或 `uat + prd` 时按实际环境流转）、对应编排入口 `_sdlc/deploy/infra/<env>/`（或 `_ref.md` 指向路径）及数据库实例。
   - **非生产与生产唯一分界（仅 `prd` 需询问与 `pre-release` 把关）**：`local`、`dev`、`test`、`uat`、`cs` 所有非生产环境执行完全统一的免确认自动部署逻辑（允许直接部署 `🚀 待Ops部署` 任务，或按人类指令将已 `✅ QA通过({前置env})` 任务晋级部署至更高非生产环境，不卡 `pre-release`）；**唯有当目标环境为 `prd`（生产环境）时，必须在汇报 PO 前先调用只读子智能体 `gzdc-release-gatekeeper` 的 `pre-release` 模式**，确认本迭代计划任务均已完成非生产 `✅ QA通过({env})`。

---

## 第 2 步：核查数据库改动与目标环境存量数据迁移需求

当项目的数据库实例不为 `none`，且本迭代 `_sdlc/deploy/db/<db_id>/delta/{x.y.z}/`（或 `_ref.md` 外部路径）存在 SQL 改动（或版本 `git diff` 涉及表结构/数据模型变更）时，**在执行任何写库或容器发布前**先做只读存量数据评估：

1. **对比增量脚本与目标库真实存量数据**：
   - 审阅 `delta/{x.y.z}/` 下的 `{x.y.z}_01_DDL.sql`、`02_Seed[.sql|_{env}.sql]` 与 `{x.y.z}_03_Data[_{env}].sql`；
   - 只读查询目标环境数据库的受影响表结构、行数与数据分布，检查本次 DB 改动是否会触动现有存量数据并需要做 data migration / patch（例如：非空存量表的字段删除/重命名/类型收缩、新增无默认值的 `NOT NULL` 或唯一约束而存量存在空值/重复值、历史枚举/状态码语义变更、表拆分合并），以及现有的 `{x.y.z}_03_Data[_{env}].sql` 是否存在语法/幂等缺陷或漏盖了目标环境新发现的存量数据形态。
2. **判定分流**：
   - **无需额外数据迁移（或现有 `{x.y.z}_03_Data[_{env}].sql` 已安全、幂等地完整覆盖）** → 直接进入第 3 步执行部署。
   - **需要补充 data migration / patch 或现有 `03_Data` 脚本有问题**：
     - **不在 `sprint{x.y.z}` 新建任务**；
     - **若目标环境为 `local` / `dev` / `test` / `uat` / `cs`**：暂停当前部署，将对应任务状态更新为 **`🔧 待Dev修复`**（本地 Scrum 模式 commit & push `sprint{x.y.z}.md`，Outline 模式经 `outline` MCP 更新），向 `@Developer` 明确反馈目标环境发现的存量数据特征与 `03_Data` 更新要求（末尾单独输出 `👉 交接：@Developer`；`solo` 模式自行切回 `../.WorkTree` 更新 `{x.y.z}_03_Data[_{env}].sql` 并合并回 `{x.y.z}`）；待 `@Developer` 更新推送后重新回到第 1 步拉取部署。**若同一问题 `@Developer` 修改 2 次后仍未通过，立即将任务状态置为 `⚠️ 待PO裁决`、中断部署并通知人类 PO**。
     - **若目标环境为 `prd`**：**立即将状态置为 `⚠️ 待PO裁决`、中断 `prd` 部署并通知人类 PO**，详细说明生产库发现的存量数据差异与风险，由 PO 决策后续处理（不得跳过非生产环境直接让开发改完发生产）。

---

## 第 3 步：执行 DB 增量脚本与目标环境部署

1. **检查环境审批门槛（仅 `prd` 需询问人类 PO 并用单次锁放行）**：
   - **`local` / `dev` / `test` / `uat` / `cs`**：免询问自动执行；
   - **`prd`**：
     - **未获人类 PO 当轮确认前**：严禁创建 `.agents/.prd-deploy-lock` 或执行生产部署命令；必须先将本版待上线任务状态更新为 **`⏳ 待PO批准上线`**，向人类 PO 列出 `gzdc-release-gatekeeper (pre-release)` 结论、待执行的 `{x.y.z}` Commit SHA、DB 增量脚本清单、生产库存量核查结论与服务影响面，停下等待 PO 确认；
     - **人类 PO 在对话中明确回复确认部署 `prd` 后**：在无头模式（如飞书/企微 `agent-hub`）下先创建单次短效审批锁 `_sdlc/.prd-deploy-lock`（或 `.agents/.prd-deploy-lock`，有效期 ≤ 15 分钟）以通过 Hook 生产门禁，完成下方 DB 与 Infra 部署后**立即执行 `rm -f _sdlc/.prd-deploy-lock .agents/.prd-deploy-lock` 清理锁文件**。
2. **按序执行 DB 增量脚本** *(存在对应非空增量文件时)*：
   - 在目标环境数据库按严格顺序执行：`{x.y.z}_01_DDL.sql` → `{x.y.z}_02_Seed.sql` / `{x.y.z}_02_Seed_{env}.sql` → `{x.y.z}_03_Data.sql` / `{x.y.z}_03_Data_{env}.sql`，校验执行返回码与受影响行数。
3. **只读执行 Infra 部署脚本**：
   - 按 `_sdlc/deploy/infra/<env>/`（及共享 `dockerfiles/`，或 `_ref.md` 原路径）执行镜像构建与容器/K8s 更新，核验进程存活、端口监听与启动日志无异常。
4. **部署执行报错处置**：
   - **`local` / `dev` / `test` / `uat` / `cs` 报错**：严禁自行修改部署脚本或 SQL，将任务状态置为 **`🔧 待Dev修复`**（本地模式同步 commit & push `sprint{x.y.z}.md`，Outline 模式经 MCP 更新），附上完整报错定位并在回复末尾单独输出 **`👉 交接：@Developer`** 打回修复后重部署；**若 `@Developer` 连续修改 2 次后仍未部署通过，立即将状态置为 `⚠️ 待PO裁决`、中断部署并通知人类 PO**；
   - **`prd` 报错**：确保已清理 `.agents/.prd-deploy-lock`，**立即将状态置为 `⚠️ 待PO裁决`、中断后续动作并通知人类 PO**，附上报错现场与当前库/服务状态，交由 PO 决定回滚或排障方案。

---

## 第 4 步：更新 `🔵 待QA验收({env})` 并链式交接 `@QA`

目标环境 `{env}`（如 `dev`、`uat`、`prd`）部署与健康探针确认就绪（`prd` 部署已确认删除 `.agents/.prd-deploy-lock`）后，**将本次部署覆盖的任务状态统一更新为 `🔵 待QA验收({env})`**（本地 Scrum 模式保存 `_sdlc/scrum/sprint{x.y.z}.md` 并在 `{x.y.z}` 分支 `git add` + `git commit` + `git push origin {x.y.z}`；Outline 云端模式先 `fetch` 取原行文本再通过 `outline` MCP `update_document(editMode="patch")` 仅原地替换状态列，严禁用 `editMode="append"`、严禁引入表内空行或把 `<br>` 改成 `\n`），输出简明部署结果（目标环境 `{env}`、分支与 Commit SHA、已执行的 DB 增量脚本、服务访问入口），并在回复末尾独立成行写出 **`👉 交接：@QA`**（或群上下文声明的真实 `@机器人名称`）：
- **`local` / `dev` / `test` / `uat` / `cs` 非生产环境部署完成** → 状态置为 `🔵 待QA验收({env})`，交接 **`@QA`** 执行独立 `git diff` Code Review 与全量功能/接口/安全实测（或跨非生产环境晋级回归冒烟）；
- **`prd` 生产环境部署完成** → 状态置为 `🔵 待QA验收(prd)`，交接 **`@QA`** 在已部署的 `Prd` 环境执行无损只读 **Smoke Test**。
