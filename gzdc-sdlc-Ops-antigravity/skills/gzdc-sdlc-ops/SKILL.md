---
name: gzdc-sdlc-ops
description: >-
  On-demand reference & slash playbook for `@Ops` multi-env deployment, flat `_sdlc/deploy/infra/`, and DB `full/`/`03_Data`
  migrations (routine `@Ops` workflow is pre-loaded via SessionStart; read only on explicit slash command or complex DB/Prd setup).
---

# 基础设施编排、数据迁移与多环境部署 (`gzdc-sdlc-ops`)

按 `_sdlc/manifest.json` 登记的目标环境（`agent-hub` 托管模式下为远端 `dev / test / uat / cs / prd`，**严禁 `local`**）维护扁平化 `_sdlc/deploy/infra/`、分环境配置与 DB 初始化/`03_Data` 迁移并部署 `{x.y.z}`。

> **权责与零盲试红线**：
> 1. **可写范围**：`_sdlc/deploy/infra/**`、`_sdlc/_archived/<YYYYMMDD>/deploy/**`、活跃子项目分环境配置文件（`.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等，禁擅自加 `.gitignore` 或脱敏）、基准分支尚不存在的首次 `db/<db_id>/full/full_02_Seed_{env}.sql`，以及 `delta/{x.y.z}/` 的 `{x.y.z}_02_Seed_{env}.sql` 与 `{x.y.z}_03_Data*.sql`；对业务可执行源码、单测、`_sdlc/test/`、`design/`、`manifest.json`、`_sdlc/README.md`、既有 `db/**/full/` 与 `01_DDL.sql`/通用 `02_Seed.sql` **100% 只读**。
> 2. **缺凭证零盲试即刻熔断**：全程用 MCP 或非交互参数（如 `ssh -o BatchMode=yes`），严禁交互输密码、猜口令、造假密钥或跨角色机器互连；缺配置/密钥或首次鉴权失败，**0 重试立即置 `⚠️ 待PO裁决` 直报人类 PO（禁输出 `👉 交接`）**。

---

## 执行 4 步闭环

1. **前置对账与单轮分支同步**：
   - 若 `SessionStart` 告警 `configRevision` 漂移，立即停止并输出 **`👉 交接：@Tech-Lead`**；
   - 单条复合命令同步版本分支：`git fetch origin --prune --tags && VER=$(git show origin/<devBranch>:_sdlc/manifest.json | python3 -c "import sys,json;print(json.load(sys.stdin)['currentVersion'].strip())") && git checkout "$VER" && git pull --ff-only origin "$VER"`；
   - 换环境淘汰旧脚本用 `git mv` 归档入 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`；目标为 `prd` 时直跑 `<50ms` `python3 "<scripts_dir>/audit-sdlc.py" --mode pre-release`（Outline 模式可用 `--scrum-stdin` 直接管道传入 Sprint 文本免写 `/tmp`）。
2. **数据库空库 `full/` vs 存量 `03_Data` 分级处理** *(有库时)*：
   - **全新空库**：非生产按需首次建 `full_02_Seed_{env}.sql` 并免确认自动按序跑 `full_01_DDL.sql` → `full_02_Seed*` → `delta/{x.y.z}/`；`prd` 空库先置 `⏳ 待PO批准上线` 等拍板；
   - **存量库**：按需写 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql` / `{x.y.z}_03_Data[_{env}].sql`；若 `{x.y.z}_01_DDL.sql` 自身错误不越权修改，非生产置 `🔧 待Dev修复` 交接 `@Developer`（`prd` 预检异常置 `⚠️ 待PO裁决`）。
3. **执行部署与异常熔断**：
   - **`prd` 审批锁门禁**：未获 PO 当轮批准前置 `⏳ 待PO批准上线` 汇报 `pre-release` 结论、DB 计划与 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/prd/` 清单；获批后建单次 `_sdlc/.prd-deploy-lock` 执行并**立即 `rm -f` 删锁**；
   - 按序执行 DB 脚本与 `deploy/infra/<env>/`（按 `git diff` apply 变更资源 + 滚动更新镜像）并核验 `/health` 探针，脚本/配置改动 commit & `git push origin {x.y.z}`；非生产因业务代码或 `01_DDL` 报错置 `🔧 待Dev修复` 打回 `@Developer`（同一问题修改 2 次未闭环置 `⚠️ 待PO裁决` 通知 PO）。
4. **汇报可达地址并交接 `@QA`**：短前缀（8 列前 7 列，禁 `includeContent: true`、禁 `append`）更新为 **`🔵 待QA验收({env})`**，汇报 `{env}`、Commit SHA 与实际可达地址，末尾输出 **`👉 交接：@QA`**（非生产审查实测，`prd` 无损只读 Smoke Test）。
