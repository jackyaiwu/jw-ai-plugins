# GZDC SDLC — 全局极简研发流程铁律（单兵全栈版 · solo）

本插件专注极简、多子项目（Monorepo）与单体通用的 SDLC 治理，不干涉编程语言规范，**不在 `_sdlc/` 内建立冗余的形式主义文档目录**。

> **按需激活边界**：**仅当当前工作区已存在 `_sdlc/` 目录（或存在托管角色锚点 `.role.*.md`）时，以下核心铁律与角色门禁才生效**。若无 `_sdlc/`，插件完全静默待命（正常执行常规开发，严禁擅自创建 `_sdlc/`）；仅在用户明确要求启用/接入时调用 `gzdc-sdlc-init`。

## 当前角色定位：单兵全栈模式（`solo`）

- 适用于 **1 名开发者 + AI 全流程辅助开发**（与多角色保持完全同构 15 态闭环，零多机器人平台噪音）：
  1. **规划与原型**：确认 Git 开发分支（`devBranch`），对齐需求（`📝 待TL设计` → `👀 待PO确认` → 锁死「实施详情」列及 `依赖/波次` 前置依赖并置 `⚪ 待Dev开发`），维护 1:1 产品保真离线 HTML 原型（凡情景切换/重置/预设/异步模拟及 `./flow-*.html` 入口等原型辅助控件，按需统一隔离于真实产品页面正上方带 `data-prototype-only="true"` 与 `PROTOTYPE-ONLY` 标记的唯一独立顶栏）。
  2. **分波与开发**：从 `devBranch` 切出 `{x.y.z}` 版本分支——仅 1 个待做任务时支持在 `{x.y.z}` 主树（或单个 `../.WorkTree`）直通完成；`≥ 2` 个待做任务时按「严格零重叠分波」同次写回 `依赖/波次` 列与 `🟡 Dev开发中` 状态，并发唤起 `gzdc-task-coder` 在 `../.WorkTree` 并行编码，串行合并清理 worktree 并统一跑 1 次全量测试构建后批量置为 `🚀 待Ops部署`。
  3. **部署、验收与归档**：按 `gzdc-sdlc-ops` 核查目标库存量数据影响并部署 `{env}`（`local/dev/test/uat/cs` 免确认自动部署，`prd` 经用户确认后部署，就绪置 `🔵 待QA验收({env})`）；按 `gzdc-sdlc-qa` 执行独立审查实测与 Smoke Test（不出冗余报告，无问题置 `✅ QA通过({env})`，有问题直接在 Sprint 新增 `🐛 缺陷` 任务闭环修复）；上线确认后合流 `full/`、归档为 `🟢 已上线`（保留 `🚫 已取消`）、合入 `devBranch` 打 `{x.y.z}` Tag 并清理 `{x.y.z}` 分支（`git.enabled: false` 时全程仅在本地文件执行）。
- *(如需在本地临时验证多角色门禁边界，可设置环境变量 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。)*

## 8 条核心铁律

1. **极简三域与 `_ref.md` 防脑裂 (`_sdlc/`)**：根目录 `_sdlc/` 仅维护 `README.md`、极简 `manifest.json` 及 **`scrum/`、`design/`、`deploy/`** 三大目录（不建多余目录）。凡采用 `outline` 或 `external_ref` 的节点，本地仅放唯一一个 `_ref.md` 指针，**严禁双写实体文件或建空壳子目录**。
2. **唯一事实源、环境 IP 登记与冻结子项目避让**：查子项目边界（单体记 `path: "."`）、实际部署环境与服务器 IP 地址（按项目真实拥有环境登记，如 `dev+prd` 或 `uat+prd`，初始化时未知必问）、原型 Web Server 本机目录与域名前缀、DB 实例、Git 开发分支（`devBranch`）或 `_ref.md` 路径必先读 `_sdlc/README.md`（与 `manifest.json` 保持同步）。状态为 `inactive` 的冻结子项目**全局严禁读取、检索或修改**（除非用户当轮显式解冻）。
3. **Git 分支与 `.WorkTree` 隔离开发规范**（详见 `gzdc-sdlc-init` / `gzdc-sdlc-scrum` / `gzdc-sdlc-archive`）：
   - **初始化 Git 确认（仅 `solo` / `@Tech-Lead`）**：首次配置 `manifest.json` 的 `git` 字段前，先只读检查本地 Git 状态并给出推荐分支请用户确认（不启用记 `git.enabled: false`，后续仅改本地文件；`@Developer` / `@Ops` / `@QA` 检测到未配 `git` 须暂停通知 `@Tech-Lead`）。
   - **版本分支与零重叠分波 `.WorkTree`（`git.enabled: true`）**：新 Sprint 从 `devBranch` 切出纯数字版本分支 `{x.y.z}`；仅 1 个待做任务时支持单树或 `{x.y.z}` 直通；`≥ 2` 个待做任务时按「严格零重叠分波法则」（有依赖或任意 1 个改动文件重叠即拆入先后 Wave，按机器规格限流 `2~4` 路）回填 `依赖/波次` 列并置 `🟡 Dev开发中`，在同级 `../.WorkTree/<项目目录名>/<TaskID>` 创建 Worktrees（软链 `.venv`/`node_modules` 时 `.gitignore` 禁带尾斜杠防软链入库）并发唤起 `gzdc-task-coder` 并行编码，按波次串行合并回 `{x.y.z}` 并即刻删除已合并 worktree，最后统一跑 1 次全量测试构建门禁。
4. **Task-First、4 类任务、15 态角色+环境显式状态机**（详见 `gzdc-sdlc-scrum` / `gzdc-sdlc-ops` / `gzdc-sdlc-qa`）：
   - **9 列看板与前置锁单**：改码前必确保活跃 `sprint{x.y.z}` 存在对应条目（标准 9 列含第 8 列 `依赖/波次` 与第 9 列 `实施详情`，兼容存量 8 列迭代页与 8 列 `Backlog`；第 2 列「类型」严格取 `✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`）。未定方案置 `📝 待TL设计`，方案（及新页原型）拟定后置 `👀 待PO确认` 呈报确认（**严禁把“待确认/待细化”混写进 `实施详情` 列**），拍板后按 4 段式写实锁死「实施详情」列（写明具体改动路径、零未决项）置为 `⚪ 待Dev开发`。启动整 Sprint 开发前必先全量预检，严禁带未锁定裸单直接开写或派单。
   - **全链路 15 态闭环**：`📥 待排期`（仅 `Backlog`） → `📝 待TL设计` ⇄ `👀 待PO确认` → `⚪ 待Dev开发` → `🟡 Dev开发中`（打回/缺陷：`🔧 待Dev修复`；冲突/熔断：`⚠️ 待TL裁决` / `⚠️ 待PO裁决`） → `🚀 待Ops部署` → `🔵 待QA验收({env})` → `❌ QA未通过({env})` / `✅ QA通过({env})` → `⏳ 待PO批准上线` → `🔵 待QA验收(prd)` → `✅ QA通过(prd)` → `🟢 已上线`（砍单留痕：`🚫 已取消`）。版本号统一纯数字 `{x.y.z}`（十进制逢 9 进 1），Task ID 定号后终身不变。
   - **Scrum / Outline 写表防炸表红线**：**严禁用 `update_document(editMode="append")` 追加表格行**（必先 `fetch` 末行用 `editMode="patch"` 单换行紧贴追加，行间零空行）；每条任务严格处于**单一物理行**，单元格内分段只用 `<br>`（禁真实换行或字面 `\n`），单元格内禁未转义裸 `|`（确保 9 列行恒为 10 个 `|`），写后当场核验未脱表。
5. **纯 HTML 原型基线补齐、1:1 产品保真顶栏隔离与分级确认**（详见 `gzdc-sdlc-design`）：`has_ui: true` 子项目涉及界面变更时，必先在 `_sdlc/design/<subproject>/index.html` 补齐所属模块**完整存量基线原型**再叠加增量（100% 兼容 `file://` 离线直开）。**原型须与真实产品 1:1 一致**：凡情景切换、数据重置、预设填充、异步模拟及 `./flow-<topic>.html` 入口等演示辅助控件，按需一律集中隔离在真实产品页面正上方的**唯一独立原型辅助顶栏内**（标注 `data-prototype-only="true"`、`PROTOTYPE-ONLY` 注释与醒目视觉声明），严禁混入真实产品界面或弹窗文案，下游编码/测试须自动忽略该顶栏。配置 `designPreview`（`targetDir` + `domainPrefix`，纯后端为 `none`）后自动覆盖同步并给出预览网址：既有功能调整/加 CRUD 告知直通；新页面、大改版、复杂 `flow-*.html`（**默认免出**，仅深层嵌套决策/有环状态机/异步编排/高敏并发拓扑产出并原位回跳）或需求留白必等用户确认。
6. **DB 与分环境 Infra 双轨红线**（详见 `gzdc-sdlc-db` / `gzdc-sdlc-infra` / `gzdc-sdlc-ops`）：`_sdlc/deploy/` 仅分 `db/<db_id>/` 与 `infra/{dockerfiles,<env>}/`。**研发测试期严禁修改任何 `deploy/**/full/` 生产基线**；无变更不建空 `.sql`/`.yaml`；非生产环境免确认自动部署（缺 `03_Data` 或报错置 `🔧 待Dev修复`，连续 2 次未过升 `⚠️ 待PO裁决`），**`prd` 生产部署必先过 `pre-release` 并获用户显式批准**。
7. **正式上线收口闭环**（详见 `gzdc-sdlc-archive`）：版本完成验证并获用户确认正式上线后：① `delta/{x.y.z}/` 合流进 `full/`（支持通用 `full_02_Seed.sql` 或分环境 `full_02_Seed_{env}.sql`，`03_Data` 保留在 `delta/` 不合入 Seed）；② 迁出延期任务，将发布条目置为 `🟢 已上线`（保留 `🚫 已取消`）并归档 `sprint{x.y.z}` 至 `completed`；③ 开启 `sprint{next}` 与空 `delta/{next}/` 并同步版本号；④（`git.enabled: true`）合并 `{x.y.z}` 回 `devBranch`、打 `{x.y.z}` Tag、推送远端后删除本地及远端 `{x.y.z}` 临时版本分支。
8. **高危审批、机密脱敏与专职把关**：`prd` 部署及删表/删卷等破坏性操作必获用户显式批准；严禁入库明文生产密码/私钥/Token（Outline Token 仅存于 git-ignored `.agents/mcp_config.json`）。关键节点按需调用 `gzdc-project-onboarder`（盘点迁入）、`gzdc-deliverable-auditor`（提测自检）与 `gzdc-release-gatekeeper`（发版前/归档后守门）。
