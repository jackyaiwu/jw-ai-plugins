---
name: gzdc-sdlc-init
description: >-
  Initialize, onboard, or reconcile a workspace into `_sdlc/` (`manifest.json` Golden Source, rendered `README.md`,
  `scrum/`, `design/`, `deploy/`, `test/`), supporting zero-prompt `agent-hub` `.role.*.md` setup and Day-2 `configRevision` sync.
---

# GZDC SDLC 初始化、存量接入与平台配置变更对账 (`gzdc-sdlc-init`)

用于将任意单体（源码在根目录 `.`）或多子项目（Monorepo）仓库接入极简 `_sdlc/` 体系（以 **`_sdlc/manifest.json` 为唯一 Golden Source**，`_sdlc/README.md` 由脚本自动渲染，配 `scrum/`、`design/`、`deploy/`、`test/` 四大目录与按需归档旧部署脚本的 `_archived/`），并在 `agent-hub` 平台 `.role.*.md` 配置发生更新时完成 Day-2 对账与迁移派单。

---

## 模式 A：首次初始化与存量接入（尚未存在 `_sdlc/manifest.json`）

### 第 1 步：只读代码盘点与预设契约读取（零文件写入）
1. **代码自动识别（全模式免询问，严禁就以下 3 项向用户提问）**：
   - **子项目与前端属性（`subprojects` & `has_ui`）**：直接扫描仓库目录与代码自动判定单体根项目（`path: "."`）或多子项目矩阵，以及各端 `has_ui: true/false`；全新空仓默认注册根应用（`id: "<项目名>"`, `path: "."`, `status: "active"`）。
   - **冻结/废弃目录（`inactive`）**：**仅以仓库根目录 `AGENTS.md` 明确声明的冻结/废弃目录为准**（未声明一律设为 `active`）。
   - **数据库实例（`databases`）**：扫描代码依赖、连接配置及存量 SQL 自动识别——有库记 `["main"]`（多库按实际库名并列），无库记 `[]`（无需询问用户）。
2. **存量资产盘点（已有老项目 Brownfield）**：
   - 若仓库已存在既有数据库脚本、部署配置或静态 HTML 原型：调用 **`gzdc-project-onboarder`** 的 **`discover` 模式**定位待迁入路径及全仓引用文件清单，一律物理迁入 `_sdlc/` 并在完成后向用户汇报迁移对照表。
3. **检查是否存在 `.role.*.md`（区分 `agent-hub` 团队托管模式 vs 个人 `solo` 模式）**：
   - **存在 `.role.*.md`（如 `.role.tech-lead.md`）**：直接从 `.role.*.md` 头部读取 `configRevision`、`configUpdatedAt`、`projectName`、`projectCode`、`initialVersion`、`devBranch`、`designPreview`、`environments`（平台统一下发的远端 `dev/test/uat/cs/prd` 结构化目标，不含 `local`、不含域名 `url`）、`scrumBackend`（`outline` + `outlineRootFolder` 或 `local`）。

### 第 2 步：参数锁定（`agent-hub` 100% 免询问直通 vs 个人 `solo` 一次确认）
- **分支 1：`agent-hub` 团队角色环境（存在 `.role.*.md`）—— 100% 零询问直通**：
  - **严禁向人类 PO 提问确认任何初始化参数**！全部采用 `.role.*.md` 下发值 + 第 1 步代码扫描结果：
    - `hubConfigRevision`：写入 `.role.*.md` 的 `configRevision`；
    - `git`：`{"enabled": true, "devBranch": "<devBranch>", "worktreeRoot": "../.WorkTree"}`；
    - `designPreview`：纯后端项目强制记 `"none"`（`{"mode": "none"}`）；含前端 UI 子项目取 `.role.*.md` 下发的 `targetDir` 与 `domainPrefix`；
    - `environments`：严格取 `.role.*.md` 下发的远端部署环境结构化映射（**严禁在 `manifest.json` 中写入 `local` 环境**，但若存量仓库已有本地调试编排迁入 `_sdlc/deploy/infra/local/`，物理保留该目录不归档）；
    - `Scrum 托管方式`：`scrumBackend: outline` 时锁定 Outline 云端模式（根目录取 `outlineRootFolder`），否则锁定本地 `_sdlc/scrum/` 模式。
- **分支 2：个人电脑 `solo` 模式（不存在 `.role.*.md`）—— 仅对未指定项集中确认一次**：
  1. Git 仓库与开发基准分支（`devBranch`；不启用记 `git.enabled: false`）；
  2. 项目名称与 3 字母大写短码（`projectCode`）；
  3. 原型预览本机 Web Server 目录（`targetDir`）与域名前缀（`domainPrefix`；纯后端免问直设 `none`）；
  4. 起始基准版本号（默认 `0.1.0`）与实际部署环境（如 `dev + prd` 或 `uat + prd`，`solo` 模式可含 `local`）；
  5. Scrum 托管方式（Outline 云端 vs 本地 `_sdlc/scrum/`，后续也可随时通过 `/gzdc-sdlc-techlead-claude:gzdc-sdlc-migrate-outline` 迁移）。

### 第 3 步：写入 Golden Source `manifest.json`、自动渲染 `README.md` 与存量迁入
1. **落实 Git 开发基准分支**：按需 `git init` / 切入 `<devBranch>`。
2. **若 Scrum 为 Outline 模式：初始化云端标准文档树**：
1. **配置项目根目录 `.mcp.json`（如尚未配置）**：
   - 将用户提供的 Outline URL 去掉末尾 `/` 并补齐 `/mcp`（如 `https://outline.example.com/mcp`），在项目根目录 `.mcp.json` 中合并写入（保留已有其他 `mcpServers`）：
     ```json
     {
       "mcpServers": {
         "outline": {
           "type": "http",
           "url": "https://<outline-domain>/mcp",
           "headers": {
             "Authorization": "Bearer <OUTLINE_API_TOKEN>"
           }
         }
       }
     }
     ```
   - **本地配置与依赖软链 `.gitignore` 隔离**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地 MCP 配置、临时锁及不带末尾斜杠的依赖目录（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`）；Outline API Token 仅存于上述 MCP 配置文件，不写入 `_sdlc/scrum/_ref.md`。
   - *(若本次是新写入 `.mcp.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户在 Claude Code 输入 `/mcp` 确认连接 `outline` 后回复“继续”，再执行下方云端建树。)*
   - *(注：`agent-hub` `.role.*.md` 环境下 `outline` MCP 已由平台自动注入，直接按 `outlineRootFolder` 定位或幂等创建 `<项目名>` -> `迭代管理` -> `Backlog` / `sprint{x.y.z}` / `completed`，本地仅写 `_sdlc/scrum/_ref.md`，严禁双写实体 `.md`。)*
3. **生成 `_sdlc/` 目录、写入唯一事实源 `manifest.json` 并由脚本生成 `_sdlc/README.md`**：
   - 幂等补齐 `.gitignore`（**仅限本机 AI CLI/MCP 配置、角色锚点、临时锁及不带末尾 `/` 的依赖目录**：`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`；**严禁擅自将项目自身的环境配置文件［如 `.env*`、`config.*`、`application-*`、`secrets*`］加入 `.gitignore` 或替换为脱敏空壳**，完全尊重项目自身的配置入库安排）；
   - 按 `resources/manifest.json.tpl` 写入结构化 `_sdlc/manifest.json`（`protectedFullPaths` 设为 `["_sdlc/deploy/db/**/full/"]`，`deploy/infra/` 采用扁平化 `dockerfiles/` + 各 `<env>/` 目录，不设 `infra/**/full`），并默认创建空 **`_sdlc/test/.gitkeep`** 以便 Git 入库追踪（不自动搬迁项目内原有的 `tests/`、`e2e/` 等测试目录）；
   - **运行插件内置渲染器 `python3 <plugin_root>/scripts/render-sdlc-readme.py <project_root>` 自动生成 `_sdlc/README.md`**（严禁手工双写 `README.md`）；
   - 老项目迁移前先建 `_sdlc/.init-lock`、调用 `gzdc-project-onboarder (apply)` 迁入并同步全仓引用，**提交前立即执行 `rm -f _sdlc/.init-lock`**，随后在 `<devBranch>` commit & `git push -u origin <devBranch>`，并向用户输出生效配置及**完整存量文件迁移对照清单（`原路径 -> _sdlc 新路径`）**；*(若扫描发现项目自身已对 `.env*` / `secrets*` 启用 `.gitignore` 外置配置［仓库仅存 `.example` 模板］，**绝不阻断零询问初始化**，仅在完成汇报末行附 1 句提醒 PO：确认各目标环境已预置对应外置配置与免密/MCP 通道，或按需将内网环境配置纳入 Git，避免后续部署/验收缺凭证触发 `⚠️ 待PO裁决` 停机。)*

---

## 模式 B：Day-2 平台配置变更对账与环境迁移编排（已存在 `_sdlc/` 且 `.role.*.md` 发生更新）

当项目从开发者个人电脑或另一 AI 团队迁入当前 `agent-hub` 团队，或平台更新了环境套件 / 原型预览 / Outline（导致 `.role.*.md` 的 `configRevision` 与 `_sdlc/manifest.json` 的 `hubConfigRevision` 不一致，或 `manifest.json` 仍残留 `local` 环境）时：

1. **非总控角色（`@Developer` / `@Ops` / `@QA`）前置拦截**：
   - 开工前一旦发现 `configRevision != manifest.hubConfigRevision`，立即停止当前常规任务，向群内说明检测到 `.role.*.md` 平台配置更新并在末尾输出 **`👉 交接：@Tech-Lead`**。
2. **`@Tech-Lead` 免询问对账与串行迁移派单**：
   - 视 `.role.tech-lead.md` 最新配置为平台已授权事实，读取其最新配置及底部的 `## 配置变更归档` 了解变更前后差异：
     1. **对齐唯一 Golden Source**：更新 `_sdlc/manifest.json`（写入最新 `"hubConfigRevision": "<configRevision>"`，同步 `environments`［移除 `local`，保留已有 `_sdlc/deploy/infra/local/` 物理文件不动］、`designPreview`、`git.devBranch`）；
     2. **自动重绘总指引**：运行 `python3 <plugin_root>/scripts/render-sdlc-readme.py` 刷新 `_sdlc/README.md`；
     3. **按需迁移 Scrum**：若平台 `scrumBackend` 由 `local` 切换为 `outline` 而本地尚未切换 `_sdlc/scrum/_ref.md`，直接调用 `gzdc-sdlc-migrate-outline` 迁上 Outline；
     4. **环境变更级联建单与防冲突串行派单**：若部署环境或数据库目标发生变化，先全仓检索旧环境 IP/配置引用，在活跃 `sprint{x.y.z}` 新建/更新 `🔧 优化` 环境迁移任务并 `git push origin {x.y.z}`：
        - **若多端业务代码配置（如 `config.{env}.yaml`、前端环境列表）需联动修改**：串行派单 **`👉 交接：@Developer`**（改完业务配置提测后自动转交 `@Ops` → `@QA`）；
        - **若业务代码无需修改，仅涉及旧部署脚本归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`、编写新环境部署脚本及新环境空库 `full/` 全量部署**：直接跳过开发派单 **`👉 交接：@Ops`**（完成后转交 `@QA`；仅涉及 `prd` 生产实操时由 `@Ops` 预检准备脚本并停在 `⏳ 待PO批准上线` 等 PO 批准）。
