---
name: gzdc-sdlc-ops
description: >-
  Multi-environment deployment, flat `_sdlc/deploy/infra/` authoring/archiving, and DB `full/`/`03_Data` migration
  workflow for `@Ops` and `solo` (blocking `local` in `agent-hub`, gating `prd` on `audit-sdlc.py` + PO approval).
---

# 基础设施编排、数据迁移与多环境部署 (`gzdc-sdlc-ops`)

本技能用于按照唯一事实源 `_sdlc/manifest.json` 登记的目标环境（`agent-hub` 托管模式下为远端 `dev / test / uat / cs / prd`，**不含 `local`**；个人 `solo` 可含 `local`），维护扁平化 `_sdlc/deploy/infra/` 部署编排、处理数据库全新 `full/` 初始化或存量 `03_Data` 数据迁移，并将版本 `{x.y.z}` 部署至 `{env}`。

> **运维角色（`@Ops`）权责边界与安全红线**：
> 1. **拥有部署编排、分环境配置文件、首次环境初始种子新建与存量迁移编写权，业务可执行代码与 `01_DDL` 严格只读**：`@Ops` 可读写并推送 `_sdlc/deploy/infra/**`、`_sdlc/_archived/<YYYYMMDD>/deploy/**`、活跃子项目下的分环境配置文件（如 `.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env`、`config/<env>.yaml` 等，完全尊重项目配置入库安排，严禁擅自加 `.gitignore` 或脱敏）、首次新建在基准分支尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 环境初始种子，以及 `delta/{x.y.z}/` 下的分环境 `{x.y.z}_02_Seed_{env}.sql` 与 `{x.y.z}_03_Data*.sql`；对业务可执行源码、单测、`_sdlc/design/`、`manifest.json`、`_sdlc/README.md`、已在基准分支落盘的既有 `db/**/full/` 基线及 `{x.y.z}_01_DDL.sql` / 通用 `02_Seed.sql` **100% 只读**。
> 2. **`agent-hub` 严禁部署 `local` 本机环境**：存在 `.role.*.md` 时 Hook 硬拦截执行 `infra/local/` 及修改 `local` 环境配置。
> 3. **缺凭证 / 鉴权失败零盲试即刻熔断（禁跨机互连与 AI 间踢皮球）**：各角色机器物理隔离互不相通——全程采用已注入的 MCP 或显式非交互参数（如 `ssh -o BatchMode=yes`、非交互 DB/镜像登录），**严禁交互式输密码/设密、严禁猜默认弱口令、严禁编造虚假密钥凑数启动、严禁尝试跨 AI 角色机器互连探测**。一旦确认 Git 与目标环境均缺少必需配置文件/密钥/SSH 免密凭证，或首次连接报 `Permission denied`/认证失败，**0 重试立即停止，将任务短前缀置为 `⚠️ 待PO裁决` 直报人类 PO 列出缺失项（严禁输出 `👉 交接` 打回其他 AI 角色空转）**。
> 4. **环境审批分级**：非生产免确认自动执行（新空库自动跑 `full/` + `delta/`，存量库直接写 `03_Data` 执行；仅代码崩溃或 `01_DDL` 缺陷置 `🔧 待Dev修复` 打回 `@Developer`，同一问题修改 2 次未闭环置 `⚠️ 待PO裁决` 通知 PO）；`prd` 未获 PO 当轮批准前只做只读预检与脚本准备，置 `⏳ 待PO批准上线` 等拍板。

---

## 第 0 步：前置平台配置预对账（`agent-hub` 托管模式）

若 `SessionStart` 告警 `.role.*.md` 的 `configRevision` 与 `_sdlc/manifest.json` 的 `hubConfigRevision` 不一致（或残留 `local` 环境），**立即停止部署动作**并在末尾输出 **`👉 交接：@Tech-Lead`**（`SessionStart` 已确认对齐时免重复读取 `.role.*.md` 与 `_ref.md`）。

---

## 第 1 步：零切分支同步版本与确认目标环境 / 脚本状态

1. **零切分支同步**（`git.enabled: true` 且有 `origin` 时）：执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 确认最新活跃版本 `{x.y.z}`（免切换 `<devBranch>`），直接检出并拉取 `origin/{x.y.z}`。
2. **核查目标环境 `{env}` 与扁平化部署脚本**：
   - 读取 `manifest.json` 的 `environments.<env>`（`docker` / `vm` / `k8s`）；
   - **换环境归档**：切换新环境或部署形态时，用 `mkdir -p _sdlc/_archived/<YYYYMMDD>/deploy/infra && git mv _sdlc/deploy/infra/<旧环境> _sdlc/_archived/<YYYYMMDD>/deploy/infra/<旧环境>` 归档淘汰脚本，直连新环境探测并编写 `_sdlc/deploy/infra/<env>/` 新脚本；
   - **生产 `prd` 秒级前置守门**：目标为 `prd` 时，运行 `<50ms` **`python3 <plugin_root>/scripts/audit-sdlc.py --mode pre-release`**（可将已 `fetch` 的 Outline Sprint 文本写入 `/tmp` 传 `--scrum-text-file` 一并核验全部非取消任务已达成非生产 `✅ QA通过({env})`）。

---

## 第 2 步：核查目标环境数据库状态（空库 `full/` 初始化 vs 存量 `03_Data` 迁移）

当 `databases` 非空时，先只读连接 `{env}` 数据库探查：
1. **情形 A：全新空库**：
   - **非生产**：若该环境的 `full/full_02_Seed_{env}.sql` 初始种子尚不存在，可由 `@Ops` 按需首次新建；免确认自动按序跑存在的 `full/full_01_DDL.sql` → `full/full_02_Seed[.sql|_{env}.sql]` → 本版 `delta/{x.y.z}/`（仅 PO 显式要求时才跨库搬历史数据）；
   - **`prd` 生产**：严禁擅自建库导数，先置 `⏳ 待PO批准上线` 向 PO 汇报执行计划等拍板。
2. **情形 B：已有存量表与数据**：
   - 需分环境种子或存量清洗迁移时，由 `@Ops` 直接编写 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql` 或 `{x.y.z}_03_Data[_{env}].sql`；
   - 若 `@Developer` 编写的 `{x.y.z}_01_DDL.sql` 自身有语法/模型错误：不越权改 `01_DDL.sql`，短前缀置 **`🔧 待Dev修复`** 并输出 `👉 交接：@Developer` 打回（`prd` 预检发现则置 `⚠️ 待PO裁决` 通知 PO）；
   - 目标为 `prd` 时，提交准备好的 `03_Data_prd.sql` 后停在第 3 步 `⏳ 待PO批准上线` 汇报预计影响行数等 PO 批准。

---

## 第 3 步：执行 DB 脚本与扁平化 Infra 部署

1. **`prd` 生产审批锁门禁**：未获 PO 当轮确认前短前缀置 `⏳ 待PO批准上线`，汇总 `audit-sdlc.py --mode pre-release` 结论、Commit SHA、DB 计划及 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/prd/` 资源变更清单请示 PO；获批后建单次锁 `_sdlc/.prd-deploy-lock`（或 `.agents/.prd-deploy-lock`）执行并在完成后**立即 `rm -f` 删锁**。
2. **按序执行 DB 脚本** *(有变更或新空库时)*：空库先跑 `full/`，增量按序跑 `01_DDL` → `02_Seed*` → `03_Data*`。
3. **执行扁平化 `_sdlc/deploy/infra/<env>/` 部署**：首次落新环境跑全套基线资源；既有环境按 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 自动识别变更资源一并 apply + 滚动更新镜像（无文件变更仅跑常规 `deploy`），核验容器/Pod 与健康探针正常。
4. **提交同步与异常熔断**：有部署脚本或分环境配置文件变更时在 `{x.y.z}` commit & `git push origin {x.y.z}`；若遇外置配置/密钥/SSH 免密缺失或鉴权失败，0 重试即刻置 `⚠️ 待PO裁决` 直报人类 PO（不输出 `👉 交接`）；非生产因业务代码或 `01_DDL` 报错置 `🔧 待Dev修复` 交接 `@Developer`（修改 2 次未闭环置 `⚠️ 待PO裁决`）；`prd` 报错确保删锁、置 `⚠️ 待PO裁决` 立即通知 PO。

---

## 第 4 步：汇报实际可达地址、短前缀置 `🔵 待QA验收({env})` 并交接 `@QA`

1. 将覆盖任务更新为 **`🔵 待QA验收({env})`**（Outline 模式用 `editMode="patch"` **仅匹配替换前 7 列**［兼容存量 9 列旧表前 8 列］，不碰最后一列 `实施详情`、禁传 `includeContent: true`、禁 `append`）；
2. 简明汇报目标环境 `{env}`、Commit SHA、已执行 DB/Infra 变更及**实际可达访问地址**（如 `http://<宿主机IP>:<端口>` 或已映射域名）；
3. 在回复末尾独立成行写出 **`👉 交接：@QA`**（非生产交 `@QA` 审查实测，`prd` 交 `@QA` 执行无损只读 Smoke Test）。
