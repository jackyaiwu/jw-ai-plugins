---
name: gzdc-sdlc-init
description: >-
  Initialize or onboard a single-project or multi-subproject workspace into the ultra-lean 3-domain _sdlc/
  directory (_sdlc/README.md, minimal manifest.json, scrum/, design/, deploy/). Auto-detects subprojects,
  has_ui, database usage from code and frozen paths from AGENTS.md without prompting; uniformly migrates
  legacy DB/deploy/design scripts into _sdlc/ and reports exact source->target migration paths afterwards.
  In agent-hub role workspaces (.role.*.md), executes 100% zero-prompt initialization from pre-configured
  metadata (projectCode, initialVersion, devBranch, designPreview, environments, Outline/local Scrum);
  in personal solo mode, confirms only unconfigured host/project settings once before writing.
---

# GZDC SDLC 初始化与存量接入 (`gzdc-sdlc-init`)

用于将任意单体（源码在根目录 `.`）或多子项目（Monorepo）仓库接入极简 `_sdlc/` 体系（仅含 `README.md`、极简 `manifest.json` 及 `scrum/`、`design/`、`deploy/` 三大目录）。

---

## 第 1 步：只读代码盘点与预设契约读取（零文件写入）

先只读检查当前工作区的源码结构、根目录 `AGENTS.md`、Git 状态以及是否存在 **`agent-hub` 角色锚点 `.role.*.md`**：

1. **代码自动识别（全模式免询问，严禁就以下 3 项向用户提问）**：
   - **子项目与前端属性（`subprojects` & `has_ui`）**：直接扫描仓库目录与代码（`package.json`、`pyproject.toml`、`go.mod`、`pom.xml`、前端视图组件等）自动判定单体根项目（源码在根目录记 `path: "."`）或多子项目矩阵，以及各端是否含前端界面（`has_ui: true/false`）；若为尚无业务源码的全新空仓，默认先注册根应用（`id: "<项目名>"`, `path: "."`, `status: "active"`）。
   - **冻结/废弃目录（`inactive`）**：**仅以仓库根目录 `AGENTS.md` 明确声明的冻结/废弃目录为准**（未在 `AGENTS.md` 声明的一律设为 `active`，严禁猜测或向用户询问是否有废弃目录）。
   - **数据库实例（`db_id`）**：直接扫描代码依赖、ORM/数据库连接配置及存量 SQL 自动识别——项目使用数据库则记 `main`（多库按实际库名并列），纯无库项目记 `none`（无需询问用户）。
2. **存量资产盘点（已有老项目 Brownfield）**：
   - 若仓库已存在既有数据库脚本（`db/`、`sql/`、`migrations/`）、基础设施部署配置（`Dockerfile`、`docker-compose*`、`k8s/`、`deploy/`）或静态 HTML 原型：调用专职 Subagent **`gzdc-project-onboarder`** 的 **`discover`（只读盘点）模式**，定位所有待迁入 `_sdlc/` 的存量文件路径及引用这些旧路径的脚本/CI/文档清单。
   - **统一迁入策略（免问 `migrate vs external_ref`）**：所有存量数据库脚本、部署脚本与静态原型**一律按标准物理迁入 `_sdlc/` 对应目录**并同步更新全仓引用，不再询问用户选择迁移还是原位引用；**但凡实际发生了存量数据库部署脚本、部署脚本或原型的迁移，必须在初始化完成回复中向用户清晰列出迁移对照清单（`原路径 -> _sdlc 新路径` 及已同步更新引用的文件）**。
3. **检查是否存在 `.role.*.md`（区分 `agent-hub` 团队托管模式 vs 个人 `solo` 模式）**：
   - **存在 `.role.*.md`（如 `.role.tech-lead.md`）**：直接从 `.role.*.md` 读取由 `agent-hub` 预先配置并下发的全部元数据：`projectName`、`projectCode`（3 字母短码）、`initialVersion`（纯数字 `{x.y.z}`）、`devBranch`（`git.enabled: true`）、`designPreview`（`targetDir` + `domainPrefix` 或 `none`）、`environments`（实际启用的 `dev/test/uat/prd` 环境及对应 VM IP 或 K8s Context 标识）、`scrumBackend`（`outline` + `outlineRootFolder` 或 `local`）。

---

## 第 2 步：参数锁定（`agent-hub` 100% 免询问直通 vs 个人 `solo` 一次确认）

### 分支 A：`agent-hub` 团队角色环境（工作区根目录存在 `.role.*.md`）—— 100% 零询问直接进入第 3 步
- **严禁向人类 PO 提问确认任何初始化参数**！全部采用 `.role.*.md` 下发的配置值 + 第 1 步代码扫描结果：
  - `git`：`{"enabled": true, "devBranch": "<devBranch>", "worktreeRoot": "../.WorkTree"}`；
  - `projectName` / `projectCode`：取 `.role.*.md` 下发值；
  - `currentVersion`：新项目直接取 `.role.*.md` 的 `initialVersion`（如 `0.1.0`）；老项目若 `git tag` 已存在更高的纯数字版本号 `{x.y.z}` 则取较高版本，否则取 `initialVersion`；
  - `designPreview`：取 `.role.*.md` 下发的 `targetDir` 与 `domainPrefix`（未启用时 `targetDir: "none"`, `domainPrefix: ""`）；
  - `environments`：取 `.role.*.md` 下发的全局部署环境池映射（如 `{"uat": "192.168.101.191", "prd": "k8s:aks-temvo-prd"}`）；
  - `Scrum 托管方式`：若已挂载 `outline` MCP（或 `.role.*.md` 标注 `scrumBackend: outline`）则锁定 **Outline 云端模式**（根目录取 `outlineRootFolder`）；否则锁定**本地 `_sdlc/scrum/` 模式**。

### 分支 B：个人电脑 `solo` 模式（工作区根目录不存在 `.role.*.md`）—— 仅对未指定项集中确认一次
结合盘点结果，将用户在当前对话未明确指定的以下 5 项一次性向用户确认（附上推荐值，**不问子项目/前端/废弃目录/数据库，也不问老项目 `migrate vs external_ref`**）：
1. **Git 仓库与开发基准分支（`devBranch`）**：无 Git 时**默认强烈推荐至少执行本机 `git init`**（无需配置远端即可获得本地提交历史、按任务回滚与 diff 审查能力），并必须明确告知风险：**选择不启用 Git（`git.enabled: false`）将导致无法按任务回滚，且 `gzdc-sdlc-qa` 无法做 `git diff` 审查（只能全量扫文件，容易漏看增量变化）**；单分支或多分支时优先推荐 `dev` / `develop`（其次主干分支）请用户确认。
2. **项目名称与 3 字母大写短码（`projectCode`）**：如 `VoiceAI` -> `VAI`。
3. **原型预览本机 Web Server 目录（`targetDir`）与访问域名前缀（`domainPrefix`）**：无需问是否 `remote`，不启用填 `none`。
4. **起始基准版本号（纯数字 `{x.y.z}`，默认 `0.1.0`）与实际部署环境及对应 IP/K8s 标识**（如 `dev + prd` 或 `uat + prd`，按实际拥有环境填写，不强求全套）。
5. **Scrum 敏捷计划托管方式（Outline 云端 vs 本地 `_sdlc/scrum/`）**：选 Outline 时确认复用已挂载实例或请用户提供 Outline URL、API Token 与目标存放路径（后续也可随时通过 `/gzdc-sdlc-techlead-claude:gzdc-sdlc-migrate-outline` 迁移）。

---

## 第 3 步：落地执行、统一迁入 `_sdlc/` 与结果汇报

### 3.0 落实 Git 开发基准分支
- **不启用 Git（仅 `solo`）**：写入 `"git": { "enabled": false, "devBranch": "", "worktreeRoot": "" }`，并在初始化摘要中保留「后续补开 Git」说明。
- **后续从 `git.enabled: false` 一键补开 Git 指引**（用户后续希望恢复 `git diff` 审查与按任务回滚时执行）：
  1. 在项目根目录执行本机初始化并建立基准分支：`git init -b <devBranch>`（如 `dev`，无需配置远端也可生效）；
  2. 确认 `.gitignore` 已忽略本地敏感配置与锁文件后提交基线：`git add . && git commit -m "chore: init git baseline"`；
  3. 更新 `_sdlc/manifest.json`：`"git": { "enabled": true, "devBranch": "<devBranch>", "worktreeRoot": "../.WorkTree" }`；
  4. 同步更新 `_sdlc/README.md` 第 1 节中的 Git 工作流模式、开发基准分支与 Worktree 根目录（若当前处于活跃迭代 `{x.y.z}`，从 `<devBranch>` 切出 `{x.y.z}` 分支继续推进）。
- **启用 Git**：如尚未初始化则 `git init`；若本地及远端尚无 `<devBranch>`，从当前主干执行 `git checkout -b <devBranch>`（已有则切换到 `<devBranch>` 并 `git pull`），写入 `"git": { "enabled": true, "devBranch": "<devBranch>", "worktreeRoot": "../.WorkTree" }`。

### 3.1 若 Scrum 为 Outline 模式：初始化云端标准文档树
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
   - **机密隔离硬红线**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地敏感配置与临时锁（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`）；严禁将 Token 写入 `_sdlc/` 下任何文件！
   - *(若本次是新写入 `.mcp.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户在 Claude Code 输入 `/mcp` 确认连接 `outline` 后回复“继续”，再执行下方云端建树。)*
   - *(注：在 `agent-hub` `.role.*.md` 环境下，`outline` MCP 已由 `agent-hub` 预先自动注入，直接复用即可。)*
2. **定位或幂等创建目标项目文档与插件标准 Scrum 页面树**（`title` 独立传参、正文不以 `# ` 开头、表格页 `fullWidth: true`）：
   - **若存在 `.role.*.md`（按 `outlineRootFolder` 自动建树）**：按 `/` 或 `›` 拆分 `outlineRootFolder`（如 `Personal/项目` 或 `项目`）——首段忽略大小写为 `personal` 时用 `collectionId: "personal"`，否则 `list_collections` 匹配同名 Collection（不存在则 `create_collection` 自动创建共享 Collection）；后续子路径段依次 `list_documents` / `create_document` 定位父目录文档；最后在其下按 `<项目名>` 查找或 `create_document` 创建项目主页文档。
   - 在目标项目文档下依次创建 **`迭代管理`**（`icon: "🗂️"`, `fullWidth: true`）及其子页面 **`Backlog`**（`icon: "📋"`, `fullWidth: true`）、活跃 **`sprint{x.y.z}`**（`icon: "🚀"`, `fullWidth: true`）与 **`completed`**（`icon: "🏁"`）（老项目含旧本地计划文档时直接迁入对应页面；**绿地项目或大改版迭代初始化时，`sprint{x.y.z}` 默认只放 1 条「原型与架构确认」任务，严禁在原型与接口边界定稿前预填大批粗粒度实现任务**）。
3. **本地仅写 `_sdlc/scrum/_ref.md`**：严禁在本地 `_sdlc/scrum/` 双写 `README.md`、`backlog.md` 或 `sprint*.md`。

### 3.2 生成 `_sdlc/` 三域目录并统一迁入存量资产
- **`.gitignore` 四端机密与锁文件保护（必做）**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地敏感配置与临时锁规则：`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`。
- **全新项目**：按 `resources/` 模板一次性生成极简三域目录树（`_sdlc/README.md`、`manifest.json`、`scrum/`、`design/<ui-subproject>/`、`deploy/db/<db_id>/{full,delta/{x.y.z}}/`［`db_id=none` 不建］、`deploy/infra/<env>/`［仅建实际拥有的环境目录，不生成空 `.sql`/`.yaml`；**仅启用容器部署时才按需创建 `deploy/infra/dockerfiles/`，纯本地或非容器项目不建空的 `dockerfiles/` 目录**］）。绿地项目或大改版迭代初始化时，`sprint{x.y.z}` 默认只放 1 条「原型与架构确认」任务，待原型和接口边界确认后再一次性按“单测可独立验证”的粒度拆出开发任务。
- **已有老项目（通过 `_sdlc/.init-lock` 一次性解锁迁移门禁）**：
  1. 在开始创建 `_sdlc/` 或调用 **`gzdc-project-onboarder`** 的 **`apply` 模式**前，先创建临时初始化锁 **`_sdlc/.init-lock`**（该锁仅在首次接入、Git 尚无 `_sdlc/manifest.json` 历史提交时有效，用于在迁移窗口内允许 `@Tech-Lead` 移动存量文件、合并初始 `full/` 基线并批量修正 `Makefile` / CI / 脚本中的路径引用）；
  2. 将存量数据库脚本、Dockerfile / Compose / K8s 部署脚本及静态原型统一物理迁移收敛至 `_sdlc/` 标准目录（优先 `git mv` 保留历史），并全仓检索同步更新所有构建脚本、Compose、CI 与文档中的路径引用；
  3. **提交前清理锁文件**：迁移与路径核验全部完成后，**立即删除 `_sdlc/.init-lock`**（`rm -f _sdlc/.init-lock`，严禁将锁文件提交入库）。
- **Git 提交推送（当 `git.enabled: true` 且存在 `origin` 时，尤其 `agent-hub` `@Tech-Lead` 必做）**：确认 `_sdlc/.init-lock` 已删除后，在 `<devBranch>` 提交本次 `_sdlc/` 初始化与迁移变更并执行 `git push -u origin <devBranch>`，确保下游 `@Developer` / `@Ops` / `@QA` 机器拉取同步。

### 3.3 向用户输出初始化完成摘要（含存量迁移必报清单）
1. 简要汇总已生效的项目短码、基准版本、`devBranch`、部署环境、Scrum 入口（Outline 直达链接或本地路径）及原型预览地址前缀。
2. **【硬性要求】若本次将任何存量数据库部署脚本、部署脚本（Dockerfile / Compose / K8s / Shell）或原型文件迁入了 `_sdlc/`**：**必须在回复消息中显式列出完整的迁移对照清单（`原路径 -> _sdlc 新路径`）以及已同步更新路径引用的文件列表**，确保用户对仓库目录变化一目了然。
