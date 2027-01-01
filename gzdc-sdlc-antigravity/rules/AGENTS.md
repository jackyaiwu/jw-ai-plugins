# GZDC SDLC — 单兵全栈极速研发铁律（单兵全栈极速版 · solo）

本插件专注个人本地开发极简 SDLC 治理，不干涉编程语言规范，**不在 `_sdlc/` 内建冗余形式主义文档**。

> **按需激活边界**：**仅当工作区存在 `_sdlc/` 目录时生效**；无 `_sdlc/` 时插件 100% 静默待命（严禁擅自建 `_sdlc/`），仅在用户明确要求接入时调用 `gzdc-sdlc-init`。

## 当前角色定位：单兵全栈极速模式（`solo`）

- 面向 **1 名开发者在本地电脑 + AI 全流程直通开发**（支持 `local` 与远端环境，零跨机角色交接、零 `.WorkTree` 拆合、零中间排队态空转）：
  1. **弹性原型与需求锁单**：以 `_sdlc/manifest.json` 为唯一 Golden Source（改动后跑 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`）；**新页面/新模块/复杂交互重构**先更新 `_sdlc/design/<subproject>/` 离线 HTML 原型并置 `👀 待PO确认` 请用户拍板，**局部微调/修 Bug/明确直接改码时免打断直通**。
  2. **热上下文直通编码与一气呵成自验**：在 `{x.y.z}` 分支直接连续完成代码、单测、`delta/{x.y.z}/` SQL 与 `deploy/infra/` 编排（免建 `.WorkTree`、免唤起编码/审计子智能体）；跑测试构建 + `<50ms` `scripts/audit-sdlc.py --mode deliverable`，非生产直连部署实测（问题当场直修免建缺陷单循环）后一步置 **`✅ QA通过({env})`**（或 **`✅ 已验证({env})`**）；上线确认后合流 `full/`、归档 `🟢 已上线`、合回 `devBranch` 打 Tag 删分支并跑 `audit-sdlc.py --mode post-archive`。
- *(本地临时验证多角色门禁可设 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。)*

## 8 条核心铁律（`solo` 极速版）

1. **极简四域与 `_ref.md` 防脑裂**：`_sdlc/` 仅维护 `manifest.json`、`README.md` 及 **`scrum/`、`design/`、`deploy/`、`test/`** 四域（`_sdlc/test/` 为验收/E2E 唯一目录；淘汰部署脚本入 `_sdlc/_archived/<YYYYMMDD>/` 并全局忽略）。云端/外置节点仅放唯一 `_ref.md`，**严禁双写实体文件**。
2. **唯一事实源与冻结避让**：`_sdlc/manifest.json` 为唯一 Golden Source，修改后跑 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`（禁手工双写，免同读两份）。`inactive` 冻结路径（`frozenPaths`）**严禁读取、检索或修改**。
3. **当前分支热上下文直通（免 `.WorkTree`）**：`git.enabled: true` 时新 Sprint 从 `devBranch` 切 `{x.y.z}` 分支，**全程在 `{x.y.z}` 热上下文直通开发提交，不建 `../.WorkTree`、不算波次、不冷启动编码子智能体**（`git.enabled: false` 直接改本地文件）。
4. **极简里程碑状态与防炸表**（详见 `gzdc-sdlc-scrum`）：
   - 统一 8 列 `sprint{x.y.z}` 与 `Backlog`（兼容存量 9 列；类型 `✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`），4 段式写明改动与验证点（超 15 单温和提醒归档）。
   - **免中间态空转**：按需 `👀 待PO确认` →（可选 `🟡 Dev开发中`）→ 验证完一步置 **`✅ QA通过({env})`** 或 **`✅ 已验证({env})`** → 归档 **`🟢 已上线`**（砍单 `🚫 已取消`）；非生产发现问题当场直修重验。
   - **写表红线**：**严禁用 `update_document(editMode="append")` 追加表格行**（必用 `fetch` 末行 + `editMode="patch"` 单换行紧贴）；仅改状态只匹配前 7 列（兼容 9 列旧表前 8 列）且禁 `includeContent: true`；单物理行、`<br>` 分段、禁裸 `|`（8 列恒 9 个 `|`）。
5. **1:1 离线 HTML 原型与分级确认**（详见 `gzdc-sdlc-design`）：`has_ui: true` 子项目在 `_sdlc/design/<subproject>/` 维护同壳可读纯 HTML/CSS/JS 原型（SPA `pages/*.js` 或多页 `shell.js` + `sessionStorage`，禁打包 bundle、孤立裸页、`<script type="module">` 与本地 `fetch()`；支持完整存量基线原型或按触达模块渐进补齐）；演示辅助与 `./flow-<topic>.html`（**默认免出**）统一置于页面正上方**唯一独立原型辅助顶栏内**（`data-prototype-only="true"` + `PROTOTYPE-ONLY` 注释，禁放业务导航），同步 `designPreview` 给统一主入口 `index.html`。**新页面/复杂改版先置 `👀 待PO确认` 等拍板；局部微调/修 Bug/明确直改代码免打断直通**。
6. **扁平化 Infra 与 DB 基线保护**（详见 `gzdc-sdlc-db/infra/ops`）：`deploy/infra/{dockerfiles,<env>}/` 扁平化；DB 增量入 `delta/{x.y.z}/`（无变更不建空 `.sql`），**研发期严禁篡改既有 `deploy/db/**/full/` 基线**。非生产免确认自动部署；`prd` 必先过 `audit-sdlc.py --mode pre-release` 并获用户当轮批准。
7. **上线五步收口**（详见 `gzdc-sdlc-archive`）：确认上线后：① `delta/`（`01_DDL` + `02_Seed*`）合流进 `full/`（`03_Data` 留档）；② 迁出延期单、置 `🟢 已上线` 归档至 `completed`；③ 建 `sprint{next}` 与空 `delta/{next}/`，更新 `manifest.json` 并重绘 `README.md`；④ 合并 `{x.y.z}` 回 `devBranch` 打 Tag 删分支；⑤ 跑 `audit-sdlc.py --mode post-archive`。
8. **高危审批、配置中立与 `<50ms` 秒级把关**：高危操作必经用户批准；`.gitignore` 仅隔离本机配置（如 `.agents/mcp_config.json`）、锁与依赖目录（对项目环境配置入库保持中立，缺凭证 0 盲试直报用户）；提测/发版/归档直接跑 `<50ms` **`scripts/audit-sdlc.py`**。
