---
name: gzdc-sdlc-db
description: >-
  On-demand reference playbook for DB `full/` and `delta/{x.y.z}/` SQL conventions under `_sdlc/deploy/db/<db_id>/`
  (routine Dev/Ops DB split rules are already pre-loaded via SessionStart).
---

# 数据脚本 Full / Delta 双轨管理与 Dev/Ops 协同 (`_sdlc/deploy/db/<db_id>/`)

> **前置检查**：读 `_sdlc/manifest.json` 的 `databases`（空 `[]` 或 `"none"` 则跳过）；若存在 `_sdlc/deploy/db/<db_id>/_ref.md` 在原路径维护禁双写。

## 1. 目录与命名规范（仅 DB 设 Full / Delta 双轨）

- `full/`（已上线生产全量 CREATE 基线，研发期受 Hook 保护禁篡改）：`full_01_DDL.sql`、`full_02_Seed.sql`（可选）、`full_02_Seed_{env}.sql`。
- `delta/{x.y.z}/`（纯数字版本增量目录，无变更仅保留空目录、禁建空 `.sql`，语句须 `IF NOT EXISTS` / `ON CONFLICT` 幂等）：
  - `{x.y.z}_01_DDL.sql` & `{x.y.z}_02_Seed.sql`：**`@Developer` 编写**（与代码 ORM 模型绑定的表结构/通用字典种子，上线归档合流至 `full/`）；
  - `{x.y.z}_02_Seed_{env}.sql` & `{x.y.z}_03_Data[_{env}].sql`：**`@Ops` 编写**（分环境配置/非交互测试账密种子及存量数据迁移；基准分支尚不存在 `full_02_Seed_{env}.sql` 时允许 `@Ops` 首次新建；上线归档时 `02_Seed_{env}` 合流进 `full/`，**`03_Data*` 原地留档 `delta/` 严禁合流**）。

## 2. 环境执行分级

- **非生产（`dev/test/uat/cs`，`solo` 含 `local`）**：全新空库免确认自动按序跑 `full_01_DDL.sql` + `full_02_Seed*` + `delta/{x.y.z}/`；存量库按序跑增量脚本。
- **`prd` 生产**：无论空库初始化或存量 `03_Data_prd.sql`，`@Ops` 仅完成只读探查与脚本提交（置 `⏳ 待PO批准上线`），必获人类 PO 当轮明确批准后执行。
