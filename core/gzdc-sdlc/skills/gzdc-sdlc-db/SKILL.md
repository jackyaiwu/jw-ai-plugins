---
name: gzdc-sdlc-db
description: >-
  Manage database SQL scripts under _sdlc/deploy/db/<db_id>/ (or _ref.md external target paths)
  using the Full Set (full/) and Delta Set (delta/{x.y.z}/ pure numeric version) dual-track convention.
  Supports 01_DDL, environment-agnostic 02_Seed.sql or per-env 02_Seed_{env}.sql, and 03_Data scripts.
  Use whenever modifying database tables, indexes, seed configurations, or data migrations.
---

# 数据脚本 Full / Delta 双轨管理 (`_sdlc/deploy/db/<db_id>/`)

> **前置检查**：先读取 `_sdlc/README.md`：
> 1. 查看「数据库实例」（默认 `main`；若为 `none` 则跳过本 Skill）；
> 2. 若存在 `_sdlc/deploy/db/<db_id>/_ref.md`，**直接在 `_ref.md` 指向的原物理路径下维护**（若 `_ref.md` 注明了存量脚本特有的版本前缀惯例则遵照兼容），严禁在 `_sdlc/` 内双写；
> 3. 查看项目「环境列表」（默认 `local`）。

---

## 1. 目录与命名规范（支持跨环境通用 Seed 免重复复制）

```text
_sdlc/deploy/db/
└── main/                                   # 数据库实例名（多库时并列 analytics/ 等）
    ├── full/                               # 已上线生产全量基线（研发测试期严禁修改，受 Hook 保护！）
    │   ├── full_01_DDL.sql                 # 唯一全量 DDL 脚本
    │   ├── full_02_Seed.sql                # （可选）跨环境通用初始化 Seed
    │   └── full_02_Seed_{env}.sql          # 各环境差异或全量初始化 Seed（如 local / uat / prd）
    └── delta/
        └── {x.y.z}/                        # 迭代增量目录（纯数字版本号，如 delta/1.2.3/）
            ├── {x.y.z}_01_DDL.sql          # （按需）本迭代所有表结构/索引/约束/函数变更合并于此
            ├── {x.y.z}_02_Seed.sql         # （按需·跨环境通用）所有环境一致的字典/角色/基础配置变更
            ├── {x.y.z}_02_Seed_{env}.sql   # （按需·分环境差异）仅特定环境不同的初始化配置变更
            └── {x.y.z}_03_Data[_{env}].sql # （按需）存量环境业务数据清洗与迁移脚本（通用或分环境）
```

---

## 2. 研发期严格纪律

1. **严禁触碰 `full/`**：版本未正式上线前，严禁修改内部或外部引用路径下的 `full/` 文件。
2. **三类脚本职责分明**：
   - `01_DDL.sql`：表结构、索引、约束、函数定义变更（上线后合流至 `full_01_DDL.sql`）。
   - `02_Seed[.sql | _{env}.sql]`：全新建库所需的最小初始化数据。跨环境完全一致的条目写一份 `{x.y.z}_02_Seed.sql`（上线时可合流进通用 `full/full_02_Seed.sql`，或同步合流进已有的 `full_02_Seed_{env}.sql`）；环境差异项写 `{x.y.z}_02_Seed_{env}.sql`（上线时合入对应环境）。
   - `03_Data[.sql | _{env}.sql]`：存量环境升级的数据迁移/修补（Migration / Patch）脚本，统一由 `solo` 或 `@Developer` 编写维护；`@Ops` 部署目标环境前若核查发现 DB 改动影响目标环境存量数据或现有 `03_Data` 脚本有问题，会通知 `@Developer` 更新本脚本（`local/dev/uat` 最多修改 2 次，未过中断通知 PO；`prd` 发现缺失或报错立即中断通知 PO）。上线后保留在 `delta/{x.y.z}/` 留档，**严禁合流**进 `full_02_Seed`。
3. **无变更不建空 `.sql` 文件**：无 DB 变更的迭代仅保留空目录 `delta/{x.y.z}/`。
4. **幂等、本地同步与脱敏**：脚本尽量幂等（`IF NOT EXISTS` / `ON CONFLICT`）；本地开发库可达时立即执行校验；严禁写入明文生产密码或 API Key。
