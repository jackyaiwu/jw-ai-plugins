---
name: gzdc-sdlc-init
description: >-
  Initialize or onboard a local solo workspace into `_sdlc/` (`manifest.json` Golden Source, rendered `README.md`,
  `scrum/`, `design/`, `deploy/`, `test/`), migrating legacy SQL/Infra/Design assets cleanly.
---

# GZDC SDLC 项目初始化与老项目无感接入 (`gzdc-sdlc-init`)

用于将任意单体（源码在根目录 `.`）或多子项目（Monorepo）仓库接入极简 `_sdlc/` 四域体系（以 **`_sdlc/manifest.json` 为唯一 Golden Source**，`_sdlc/README.md` 由脚本自动渲染，配 `scrum/`、`design/`、`deploy/`、`test/` 四大活跃目录）。

---

## 第 1 步：代码自动扫描与存量盘点（零文件写入 · 免冗余追问）

1. **代码自动识别（以下 3 项严禁向用户提问）**：
   - **子项目与前端属性（`subprojects` & `has_ui`）**：自动扫描目录与包配置识别单体（`path: "."`）或多子项目矩阵及各端 `has_ui: true/false`（空仓库默认注册根应用 `path: "."`, `status: "active"`）。
   - **冻结目录（`inactive`）**：仅以仓库根目录 `AGENTS.md` 明确声明的冻结/废弃目录为准（未声明一律设为 `active`）。
   - **数据库实例（`databases`）**：自动扫描依赖、连接配置及 SQL——有库记 `["main"]`（多库并列），无库记 `[]`。
2. **存量老项目分级盘点（Brownfield · 小项目热上下文直通）**：
   - **常规中小型存量仓库**：直接在主会话热上下文只读盘点散落的 SQL 脚本、部署编排（`Dockerfile` / `docker-compose*` / `k8s/`）与静态 HTML 原型及引用文件，**免去双次冷启动子智能体开销**；
   - **大型复杂多子项目仓库**（存量脚本与跨文件引用众多时）：可按需委派 **`gzdc-project-onboarder`**（`discover` 模式）盘点，避免污染主会话上下文。

---

## 第 2 步：未指定基础设施参数一次集中确认

仅对用户在当前对话中尚未说明的项集中确认一次（优先调用 `AskUserQuestion` 工具或输出清晰编号清单）：
1. **Git 工作流与开发基准分支**（`devBranch`，如 `dev` 或 `main`；不启用记 `git.enabled: false`）；
2. **项目名称与 3 字母大写短码**（`projectCode`）；
3. **原型预览本机 Web Server 目录（`targetDir`）与域名前缀（`domainPrefix`）**（**纯后端无 `has_ui: true` 子项目时免询问，强制直设 `{"mode": "none"}`**；前端项目仅本地双击看原型亦可设 `none`）；
4. **起始基准版本号**（默认 `0.1.0`）与**实际部署环境及地址**（如 `local`、`dev`、`uat`、`prd`，按实际拥有环境登记）；
5. **Scrum 托管方式**（本地 `_sdlc/scrum/` Markdown 或 Outline 云端 MCP，本地起步后续随时可通过 `/gzdc-sdlc-claude:gzdc-sdlc-migrate-outline` 迁移）。

---

## 第 3 步：生成 `manifest.json`、渲染 `_sdlc/README.md` 与存量资产迁入

1. **落实 Git 基准分支**：启用 Git 时按需 `git init` / 切入 `<devBranch>`。
2. **初始化 Scrum 计划**：
   - **本地模式**：按 `resources/{scrum_readme,backlog,sprint}.md.tpl` 在 `_sdlc/scrum/` 创建 `README.md`、`backlog.md`、`sprint{x.y.z}.md` 与 `completed/`。
   - **Outline 云端模式**：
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
   - **本地配置与依赖软链 `.gitignore` 隔离**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地 MCP 配置及不带末尾斜杠的依赖目录（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.venv`、`node_modules`）；Outline API Token 仅存于上述 MCP 配置文件，不写入 `_sdlc/scrum/_ref.md`。
   - *(若本次是新写入 `.mcp.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户在 Claude Code 输入 `/mcp` 确认连接 `outline` 后回复“继续”，再执行下方云端建树。)*
     - 在 Outline 幂等建立 `<项目名>` -> `迭代管理` -> `Backlog` / `sprint{x.y.z}` / `completed` 标准文档树（正文剥离首行 `# `，任务表页传 `fullWidth: true`），本地仅写唯一 `_sdlc/scrum/_ref.md`（严禁双写本地实体 `.md`）。
3. **写入 Golden Source、自动重绘 `README.md` 与无锁顺滑迁入**：
   - 幂等补齐 `.gitignore`（**仅隔离本机 CLI/MCP 配置及不带尾斜杠的依赖目录**：`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.venv`、`node_modules`；**严禁擅自将项目自身的 `.env*`、`config.*`、`secrets*` 等环境配置文件加入 `.gitignore` 或改成脱敏空壳**）；
   - 按 `resources/manifest.json.tpl` 写入 `_sdlc/manifest.json`（`protectedFullPaths` 设为 `["_sdlc/deploy/db/**/full/"]`），创建默认 `_sdlc/test/.gitkeep`（不搬迁项目原有的 `tests/`、`e2e/` 目录）；
   - 运行 **`python3 <plugin_root>/scripts/render-sdlc-readme.py <project_root>`** 自动渲染 `_sdlc/README.md`；
   - **存量资产迁入**（未提交入 Git 基线前的初始 `full/*.sql` 可直接自由创建与多次编辑，无需任何临时锁文件）：常规项目直接在当前热上下文用 `git mv` 迁入 `_sdlc/{design,deploy/db,deploy/infra}/` 并同步全仓引用（大型复杂仓库可调用 `gzdc-project-onboarder` `apply` 模式），按需 commit 并在回复中清晰列出 **`原路径 -> _sdlc 新路径` 迁移对照表**。
