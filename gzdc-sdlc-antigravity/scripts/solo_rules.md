# GZDC SDLC — 单兵全栈极速研发铁律（单兵全栈极速版 · solo）

专注个人本地极简 SDLC 治理，**不在 `_sdlc/` 内建冗余形式主义文档**。

> **按需激活**：仅当工作区存在 `_sdlc/` 时生效；无 `_sdlc/` 时静默待命（禁擅自建 `_sdlc/`），仅在明确要求接入时调 `gzdc-sdlc-init`。

## 当前角色定位：单兵全栈极速模式（`solo`）

- 面向 **1 人本地电脑 + AI 全流程直通**（支持 `local` 与远端环境，零跨机交接、零 `.WorkTree`、零排队中间态）：新页面先出 HTML 原型确认，局部微调/修 Bug 免打断直通；在 `{x.y.z}` 一气呵成完成代码、单测、增量 SQL 与部署实测（问题当场直修），`<50ms` `scripts/audit-sdlc.py` 秒级把关。（临时测团队门禁设 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。）

## 8 条核心铁律（`solo` 极速版）

1. **极简四域与 `_ref.md` 防脑裂**：`_sdlc/` 仅维护 `manifest.json`、`README.md` 及 **`scrum/`、`design/`、`deploy/`、`test/`** 四域（`_sdlc/test/` 为验收/E2E 唯一目录；淘汰部署脚本 `git mv` 入 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/` 并忽略）。外置/云端节点仅放唯一 `_ref.md`，**严禁双写实体文件**。
2. **唯一事实源与冻结避让**：`_sdlc/manifest.json` 为 Golden Source，修改后跑 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`（禁手工双写）。`inactive` 冻结路径（`frozenPaths`）**严禁读取、检索或修改**。
3. **当前分支热上下文直通（免 `.WorkTree`）**：纯数字版本 `{x.y.z}`（默认 `0.1.0`，逢 9 进 1）；`git.enabled: true` 从 `devBranch` 切 `{x.y.z}` 热上下文直通开发提交，**不建 `../.WorkTree`、不算波次、不冷启动编码/审计子智能体**（`git.enabled: false` 直改本地文件）。
4. **Scrum 统一 8 列与防炸表**（本地 `_sdlc/scrum/` 或 Outline MCP，可用 `gzdc-sdlc-migrate-outline` 迁云）：
   - **结构**：统一 **8 列** `任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`（兼容 9 列；ID `{短码}-BL-{4位}` / `{短码}-S{x.y.z}-{3位}` 终身不变；类型 `✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`；优先级 `🔥 紧急` / `🔷 正常` / `🔽 较低`；超 15 单温和提醒归档）。
   - **4 段 `<br>` 详情**：需求/优化 `1.原型/流程（无 UI 免出，或 _sdlc/design/<subproject>/index.html + 路径，标免出 flow 或 flow-*.html）<br>2.数据契约<br>3.改动落点<br>4.验证点`；缺陷 `1.复现<br>2.根因<br>3.修复<br>4.回归`；安全 `1.威胁面<br>2.触发路径（脱敏）<br>3.加固<br>4.正向+负向验证`。
   - **里程碑与写表**：按需 `👀 待PO确认` →（可选 `🟡 Dev开发中`）→ **`✅ QA通过({env})`** / **`✅ 已验证({env})`** → `⏳ 待PO批准上线` → **`🟢 已上线`**（砍单 `🚫 已取消`）。Outline 建页禁 `# ` 且 `fullWidth: true`；**严禁 `update_document(editMode="append")`**（必 `fetch` 末行 + `editMode="patch"` 单 `\n` 紧贴）；仅改状态只匹配前 7 列（9 列旧表前 8 列）且禁 `includeContent: true`；单物理行、`<br>` 分段、禁裸 `|`（8 列恒 9 个 `|`）。
5. **1:1 离线 HTML 原型与分级确认**（详见 `gzdc-sdlc-design`）：`has_ui: true` 在 `_sdlc/design/<subproject>/` 维护同壳可读纯 HTML/CSS/JS 原型（SPA `pages/*.js` 或多页 `shell.js` + `sessionStorage`，禁 bundle、孤立裸页、`<script type="module">` 与本地 `fetch()`；支持完整存量基线原型或按触达模块渐进补齐）；演示辅助与 `./flow-<topic>.html`（**默认免出**）统一置于正上方**唯一独立原型辅助顶栏内**（`data-prototype-only="true"` + `PROTOTYPE-ONLY` 注释，禁放业务导航），同步 `designPreview` 发 `index.html`。**新页面/复杂改版先置 `👀 待PO确认` 等拍板；局部微调/修 Bug/明确直改代码免打断直通**。
6. **DB 双轨保护与扁平化 Infra 部署**：`deploy/db/<db_id>/` 分 `full/`（`full_01_DDL.sql`、`full_02_Seed[.sql|_{env}.sql]`）与 `delta/{x.y.z}/`（`01_DDL`、`02_Seed*`、`03_Data*`，幂等非空），**研发期禁改已提交的 `db/**/full/` 基线**（首次未入基线前可自由编辑）；`deploy/infra/{dockerfiles,<env>}/` 扁平化（禁设 `full/delta`）。非生产（`local/dev/test/uat/cs`）免确认自动跑空库 `full/`+`delta/` 或增量部署；**`prd` 必先过 `audit-sdlc.py --mode pre-release` 并汇报影响获用户当轮批准**。
7. **去重自验、就地直修与 `Prd` 只读冒烟**：免重跑已过本地单测/编译与探针，同 Commit 跨环境免重审 `git diff`，无 UI 免读原型（审 UI 忽略 `data-prototype-only="true"` 顶栏）；自动化/E2E 用例**仅看 `_sdlc/test/`**（空则直连实测变更接口/路由，免扫其他测试目录）。非生产审契约/安全/边界（安全单必测正向+负向），**发现问题当场改码修好重验（免建缺陷单循环）**；`prd` 严格执行无损只读 Smoke Test（零写操作，异常停机置 `⚠️ 待PO裁决` 告警用户）。
8. **上线收口（详见 `gzdc-sdlc-archive`）、配置中立与秒级把关**：上线后合流 `01_DDL`+`02_Seed*` 入 `full/`（`03_Data` 留档 `delta/`）、迁延期单归档 `🟢 已上线`、开 `sprint{next}` 更新 `manifest.json` 重绘 `README.md`、合回 `devBranch` 打 Tag 删分支、跑 `audit-sdlc.py --mode post-archive`；`.gitignore` 仅隔离本机配置（如 `.agents/mcp_config.json`）与 `.venv`/`node_modules`（尊重项目环境配置入库，缺凭证 `BatchMode=yes` 0 盲试直报用户）；合规把关直跑 `<50ms` **`scripts/audit-sdlc.py`**。
