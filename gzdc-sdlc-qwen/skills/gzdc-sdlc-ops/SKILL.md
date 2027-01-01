---
name: gzdc-sdlc-ops
description: >-
  Lean solo multi-environment deployment (`local/dev/test/uat/cs/prd`), flat `_sdlc/deploy/infra/` management,
  and DB `full/` bootstrap or `03_Data` live data migration check (gating `prd` on `audit-sdlc.py` + user approval).
---

# 单兵环境部署与数据库存量迁移 (`gzdc-sdlc-ops`)

按照唯一事实源 `_sdlc/manifest.json` 登记的目标环境（`solo` 模式支持本机 `local` 及远端 `dev / test / uat / cs / prd`），执行数据库初始化或增量/存量迁移，并通过扁平化 `_sdlc/deploy/infra/<env>/` 完成部署。

---

## 1. 环境分级与缺凭证零盲试原则

1. **非生产环境（`local / dev / test / uat / cs`）免确认直通**：自动检查数据库并执行部署；若部署或 SQL 报错，直接在当前 `{x.y.z}` 分支定位修复代码/SQL/部署脚本并重跑闭环。
2. **生产环境（`prd`）强制前置审批**：
   - 先运行 `<50ms` **`python3 <plugin_root>/scripts/audit-sdlc.py --mode pre-release`**（Outline 模式可传 `--scrum-text-file`）确保本版待发布任务均已完成非生产验证（`✅ QA通过({env})` 或 `✅ 已验证({env})`）；
   - 只读核查生产库影响与 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/prd/` 变更清单，向用户清晰汇报（看板可置 `⏳ 待PO批准上线`），**获用户当轮明确批准后**（非交互终端可配合单次 `_sdlc/.prd-deploy-lock` 并在执行完即刻 `rm -f` 删锁）方可执行 `prd` 数据库与部署操作。
3. **缺外置凭证零盲试**：尊重项目自身的环境配置/账密入库方式（严禁擅自把项目配置文件加进 `.gitignore` 或脱敏）；全程使用非交互连接（如 `ssh -o BatchMode=yes`），若缺少外置密钥/配置或报鉴权失败，**0 重试立即停止并直接提示用户补齐**（严禁交互式卡死或猜测弱口令）。

---

## 2. 标准执行三步曲

1. **数据库核查与执行**（`manifest.json` 的 `databases` 非空时）：
   - **全新空库**：非生产环境自动按序执行 `full/full_01_DDL.sql` → `full/full_02_Seed[.sql|_{env}.sql]` → 本版 `delta/{x.y.z}/`（`prd` 空库初始化须经用户确认）；
   - **存量数据库**：对比 `delta/{x.y.z}/` 与目标库真实表结构及存量数据，按需补充幂等 `{x.y.z}_02_Seed_{env}.sql` 或 `{x.y.z}_03_Data[_{env}].sql`（`prd` 需先汇报预计影响行数等用户批准），按 `01_DDL` → `02_Seed*` → `03_Data*` 顺序执行。
2. **扁平化 `_sdlc/deploy/infra/<env>/` 部署**：
   - 切换淘汰的旧环境目录用 `git mv` 归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`；
   - 首次落新环境执行全套资源初始化；日常迭代按 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 应用变更编排资源并更新服务镜像，确认容器/进程与健康探针正常。
3. **直连验证与一步收口**：
   - 汇报目标环境 `{env}` 实际可达地址，紧接着完成变更业务链路实测（`prd` 执行无损只读 Smoke Test），验证无误后直接将任务置为 **`✅ QA通过({env})`**（或 **`✅ 已验证({env})`**，免去先置 `🔵 待QA验收({env})` 再二次切状态的空转）。
