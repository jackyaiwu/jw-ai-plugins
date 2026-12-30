---
name: gzdc-sdlc-db
description: >-
  Manage DB `full/` and `delta/{x.y.z}/` SQL scripts under `_sdlc/deploy/db/<db_id>/` with Dev/Ops separation
  (`@Developer` owns `01_DDL`/`02_Seed`; `@Ops` owns `02_Seed_{env}`/`03_Data*` and non-prod empty-DB `full/` init).
---

# 数据脚本 Full / Delta 双轨管理与 Dev/Ops 协同 (`_sdlc/deploy/db/<db_id>/`)

> **前置检查**：先读取唯一事实源 `_sdlc/manifest.json`：
> 1. 查看 `databases`（默认 `["main"]`；若为空 `[]` 或 `"none"` 则跳过本 Skill）；
> 2. 若存在 `_sdlc/deploy/db/<db_id>/_ref.md`，直接在 `_ref.md` 指向的原物理路径下维护，严禁双写；
> 3. 查看已登记 `environments`（`agent-hub` 托管模式下不含 `local`）。

---

## 1. 目录与命名规范（仅 DB 保留 Full / Delta 双轨）

```text
_sdlc/deploy/db/
└── main/                                   # 数据库实例名（多库时并列 analytics/ 等）
    ├── full/                               # 已上线生产全量 CREATE 基线（研发测试期严禁修改，受 Hook 保护！）
    │   ├── full_01_DDL.sql                 # 唯一全量建表 DDL 脚本（供全新空库初始化）
    │   ├── full_02_Seed.sql                # （可选）跨环境通用初始化 Seed
    │   └── full_02_Seed_{env}.sql          # 各环境差异或全量初始化 Seed（如 uat / prd）
    └── delta/
        └── {x.y.z}/                        # 迭代增量目录（纯数字版本号，如 delta/1.2.3/）
            ├── {x.y.z}_01_DDL.sql          # 【@Developer 编写】随业务代码模型变更的表结构/索引/约束变更
            ├── {x.y.z}_02_Seed.sql         # 【@Developer 编写】跨环境完全一致的字典/角色/基础配置种子
            ├── {x.y.z}_02_Seed_{env}.sql   # 【@Ops 编写】特定环境差异化的初始化配置变更
            └── {x.y.z}_03_Data[_{env}].sql # 【@Ops 编写】针对目标环境真实存量数据的清洗与迁移脚本
```

---

## 2. 研发与部署期严格纪律（Dev / Ops 精准分工）

1. **严禁研发期篡改既有 `full/` 基线（允许新项目/新环境首次新建）**：已在 `<devBranch>` 落盘的 `db/**/full/` 基线文件在研发测试期严禁修改（`full/` 合流仅在上线确认后由 `@Tech-Lead` 或 `solo` 执行 `gzdc-sdlc-archive` 完成）；仅当新项目或首次接入新环境尚不存在对应 `full/full_02_Seed_{env}.sql` 时，允许 `@Ops` 首次创建（落入 `<devBranch>` 后即锁定只读）。
2. **`@Developer` 与 `@Ops` 明确分权（Hook 硬门禁保障）**：
   - **`@Developer` 负责（代码模型强耦合层）**：
     - `{x.y.z}_01_DDL.sql`：与业务 ORM / 代码查询对应的表、字段、索引、约束定义变更（上线后合流至 `full_01_DDL.sql`）；
     - `{x.y.z}_02_Seed.sql`：所有环境通用一致的系统基础字典/菜单/角色种子（上线后合流至 `full_02_Seed.sql`）。
   - **`@Ops` 负责（目标环境与真实存量数据强耦合层）**：
     - `full/full_02_Seed_{env}.sql`（仅限基准分支尚不存在时的**首次新建**）与 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql`：依赖特定环境连接地址/网关/非交互初始或测试账号的分环境种子（推荐通过 `02_Seed*.sql` 或环境配置固化确定性测试账密供 `@QA` 跨机验收直用，禁依赖交互式 CLI 设密或仅打印在部署机日志的随机初始口令；增量上线后合流至对应 `full_02_Seed_{env}.sql`）；
     - `{x.y.z}_03_Data[.sql | _{env}.sql]`：存量环境升级的数据迁移/修补脚本——`@Ops` 直接只读连接目标环境数据库探查真实表结构与数据分布，按需编写 `03_Data` 脚本并在 `{x.y.z}` 分支提交推送（上线后原地保留在 `delta/{x.y.z}/` 留档，**严禁合流**进 `full_02_Seed`）。
3. **换环境新空库 `full/` 初始化 vs 跨库迁移分级审批**：
   - **非生产环境（`dev/test/uat/cs`，`solo` 含 `local`）**：`@Ops` 探测目标库为全新空库时，**免确认自动先执行 `full/full_01_DDL.sql` + `full/full_02_Seed*` 完成全量建库，再叠加本版 `delta/{x.y.z}/`**（仅当人类 PO 显式要求从旧库搬运历史业务数据时才执行跨库导入）；
   - **`prd` 生产环境**：无论生产库是新空库需跑 `full/`、需跨库搬数据，还是存量生产库需新增执行 `03_Data_prd.sql`，`@Ops` 仅完成只读核查与脚本提交（置为 `⏳ 待PO批准上线`），**必须向人类 PO 汇报完整执行方案与影响行数并获当轮明确批准后才执行**。
4. **无变更不建空 `.sql` 与幂等规范**：无 DB 变更的迭代仅保留空目录 `delta/{x.y.z}/`；所有脚本保持幂等（`IF NOT EXISTS` / `ON CONFLICT`）。
