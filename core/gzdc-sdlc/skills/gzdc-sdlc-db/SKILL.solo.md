---
name: gzdc-sdlc-db
description: >-
  Manage DB `full/` baselines and `delta/{x.y.z}/` incremental SQL scripts (`01_DDL`, `02_Seed`, `03_Data`)
  under `_sdlc/deploy/db/<db_id>/` in solo mode while protecting `full/` from mid-sprint edits.
---

# 数据库脚本 Full / Delta 双轨管理 (`_sdlc/deploy/db/<db_id>/`)

> **前置检查**：读取 `_sdlc/manifest.json` 的 `databases`（为空 `[]` 或 `"none"` 时跳过本 Skill；若存在 `_sdlc/deploy/db/<db_id>/_ref.md` 则在原物理路径下维护，严禁双写）。

## 1. 目录与命名规范（仅 DB 保留 Full / Delta 双轨）

```text
_sdlc/deploy/db/
└── main/                                   # 数据库实例名（多库时并列 analytics/ 等）
    ├── full/                               # 已上线生产全量 CREATE 基线（研发期受 Hook 保护禁改！）
    │   ├── full_01_DDL.sql                 # 唯一全量建表 DDL（供全新空库初始化）
    │   ├── full_02_Seed.sql                # （可选）跨环境通用初始化 Seed
    │   └── full_02_Seed_{env}.sql          # （按需）特定环境差异化初始化 Seed
    └── delta/
        └── {x.y.z}/                        # 当前迭代增量目录（纯数字版本号，无 DB 变更仅留空目录）
            ├── {x.y.z}_01_DDL.sql          # 表结构、字段、索引、约束变更
            ├── {x.y.z}_02_Seed[.sql|_{env}.sql] # 通用或特定环境的字典/角色/配置种子变更
            └── {x.y.z}_03_Data[.sql|_{env}.sql] # 针对存量数据库的数据清洗与迁移修补脚本
```

## 2. 核心纪律

1. **研发期保护既有 `full/` 基线**：已在基准分支落盘的 `db/**/full/` 文件在日常研发期严禁直接修改（仅首次初始化尚不存在的新基线允许创建，正式上线后通过 `gzdc-sdlc-archive` 统一合流）。
2. **幂等与非空红线**：所有 SQL 脚本保持幂等（`IF NOT EXISTS` / `ON CONFLICT`），无对应层变更绝不创建空 `.sql` 文件；`03_Data` 仅针对存量数据迁移，上线归档时原地留档在 `delta/{x.y.z}/`，严禁混入 `full_02_Seed`。
3. **分级执行**：`local / dev / test / uat / cs` 空库免确认自动跑 `full/` + `delta/`；一切针对 `prd` 生产库的建库、跨库导数或 `delta/` 执行必须先向用户汇报方案与影响行数并获当轮明确批准。
