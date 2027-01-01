---
name: gzdc-sdlc-init
description: >-
  Initialize, onboard, or reconcile a workspace into `_sdlc/` (`manifest.json` Golden Source, rendered `README.md`,
  `scrum/`, `design/`, `deploy/`, `test/`), supporting zero-prompt single-pass `agent-hub` `.role.*.md` setup and Day-2 `configRevision` sync.
---

# GZDC SDLC 初始化、单次极速存量接入与平台配置对账 (`gzdc-sdlc-init`)

将单体（`.`）或多子项目仓库接入 `_sdlc/` 四域体系（**`_sdlc/manifest.json` 唯一 Golden Source** + `render-sdlc-readme.py` 自动渲染 `_sdlc/README.md` + `scrum/ design/ deploy/ test/`），并处理 `.role.*.md` Day-2 配置对账。

---

## 模式 A：首次初始化与存量老项目接入（尚无 `_sdlc/manifest.json`）

### 第 1 步：代码自动识别与预设契约读取（以下 3 项严禁向用户提问）
1. **子项目与 UI（`subprojects` & `has_ui`）**：扫描目录与包配置自动判定单体（`path: "."`）或多子项目及 `has_ui: true/false`；**冻结目录（`inactive`）**仅以根目录 `AGENTS.md` 明确声明为准；**数据库（`databases`）**有库记 `["main"]`（多库并列），无库记 `[]`。
2. **区分托管 `.role.*.md` vs 个人模式**：
   - **存在 `.role.*.md`（`agent-hub` 团队托管）—— 100% 零询问 + 免双次冷启动**：直接读取 `.role.*.md` 的 `configRevision`、`projectName`、`projectCode`、`initialVersion`、`devBranch`、`designPreview`、`environments`（平台远端目标，**严禁在 `manifest.json` 写入 `local`**，存量本地 Compose 物理保留在 `deploy/infra/local/`）、`scrumBackend`（`outline` + `outlineRootFolder` 或 `local`）。**中小型存量老项目直接在主会话热上下文一气呵成迁入，大型多子项目老项目单次调用 `gzdc-project-onboarder (apply)` 一步盘点迁入（免去 `discover` + `apply` 双次子智能体冷启动）**！
   - **不存在 `.role.*.md`（非托管）—— 仅对未指定项集中确认 1 次**：① Git 与 `devBranch`（不启用记 `git.enabled: false`）；② 项目名与 3 字母短码 `projectCode`；③ 原型预览本机目录 `targetDir` 与域名前缀 `domainPrefix`（纯后端免问直设 `none`）；④ 起始版本（默认 `0.1.0`）与实际部署环境（如 `dev + prd` 或 `uat + prd`）；⑤ Scrum 托管方式（Outline 云端或本地 `_sdlc/scrum/`，后续可用 `/gzdc-sdlc-techlead-claude:gzdc-sdlc-migrate-outline` 迁云）。

### 第 2 步：写入 `manifest.json`、自动重绘 `README.md` 与存量迁入
1. **Git 与 Scrum 初始化**：按需 `git init` / 切入 `<devBranch>`。Outline 模式：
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
   - *(`agent-hub` 环境下 `outline` MCP 已自动注入，直接按 `outlineRootFolder` 幂等建 `<项目名>` -> `迭代管理` -> `Backlog` / `sprint{x.y.z}` / `completed`，本地仅写 `_sdlc/scrum/_ref.md`，严禁双写实体 `.md`。)*
2. **落盘 Golden Source、渲染 `README.md` 与迁移汇报**：
   - 幂等补齐 `.gitignore`（仅限 `.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`；**严禁擅自将项目自身的环境配置文件［`.env*`、`config.*`、`application-*`、`secrets*`］加入 `.gitignore` 或替换为脱敏空壳**）；
   - 按 `resources/manifest.json.tpl` 写入 `_sdlc/manifest.json`（`protectedFullPaths`: `["_sdlc/deploy/db/**/full/"]`，扁平化 `deploy/infra/`），创建默认空 `_sdlc/test/.gitkeep`（不搬迁项目原有 `tests/`、`e2e/`）；
   - 运行 `python3 "<scripts_dir>/render-sdlc-readme.py" "<project_root>"` 自动生成 `_sdlc/README.md`；
   - 老项目存量 SQL/部署/原型迁入前写 `_sdlc/.init-lock`（中小仓主会话 `git mv` 直迁，大仓单次调 `gzdc-project-onboarder` `apply`）并同步全仓引用，**提交前立即 `rm -f _sdlc/.init-lock`**，commit & `git push -u origin <devBranch>`，输出**完整迁移对照清单（`原路径 -> _sdlc 新路径`）**（若仓库自身已 `.gitignore` 外置 `.env*`/`secrets*`，不阻断初始化，仅末行附 1 句非阻断提醒 PO）。

---

## 模式 B：Day-2 平台配置变更对账（`configRevision != manifest.hubConfigRevision`）

1. **`@Developer` / `@Ops` / `@QA`**：检测到漂移立即暂停并在末尾输出 **`👉 交接：@Tech-Lead`**。
2. **`@Tech-Lead` 免询问同步与串行派单**：
   1. 按 `.role.tech-lead.md` 更新 `_sdlc/manifest.json`（写最新 `hubConfigRevision`，同步 `environments`［剔除 `local`，物理保留 `deploy/infra/local/`］、`designPreview`、`git.devBranch`）；
   2. 运行 `python3 "<scripts_dir>/render-sdlc-readme.py"` 刷新 `_sdlc/README.md`；若 `scrumBackend` 切为 `outline` 同步跑 `gzdc-sdlc-migrate-outline`；
   3. 若环境目标变更，在活跃 `sprint{x.y.z}` 建 `🔧 优化` 迁移单并 `git push origin {x.y.z}`：需改业务端配置派 **`👉 交接：@Developer`**，纯部署脚本归档/新脚本/空库 `full/` 初始化直派 **`👉 交接：@Ops`**。
