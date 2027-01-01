# Changelog

All notable changes to this repository will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.14.0] - 2027-01-01

### Changed
- **全链路端到端极速优化（`P0` 砍轮次与子智能体冷启动 + `P1` 团队常驻 Prompt 减半与非 `_sdlc/` 零污染 + `P2` Python Hook / `audit-sdlc.py` 毫秒级加速，全 20 目标同步）**：
  - **`SessionStart` 直注插件 `scripts/` 真实绝对路径 + 首轮免预读 `SKILL.md` + 单条复合 Git 同步命令（`P0`）**：`_session_ctx_core.py` 直接注入已解析的 `scripts` 绝对目录，省去 AI 每次跑 `audit-sdlc.py` / `render-sdlc-readme.py` 前搜索插件路径的额外探测轮次；团队角色章程内建常规热路径与单条零切分支 Git 同步命令（1 次调用完成 `fetch` + 读版本 + `checkout/pull`），消除开局强制先调 `read_file(SKILL.md)` 的空转轮次；`.role.tech-lead.md` 零询问老项目接入支持中小仓热上下文直迁与大仓 `gzdc-project-onboarder (apply)` 单次一气呵成迁入（免 `discover` + `apply` 双次冷启动）。
  - **全 20 目标全面退役旧版只读审计子智能体（`P0`）**：从团队 `TechLead / Developer / Ops / QA` 目标包移除 `gzdc-deliverable-auditor` 与 `gzdc-release-gatekeeper`（`@Ops` 与 `@QA` 实现零子智能体包开销，`@Developer` 仅保留 `gzdc-task-coder`，`@Tech-Lead` 仅保留 `gzdc-project-onboarder`），彻底统一至 `<50ms` 确定性 `scripts/audit-sdlc.py`。
  - **团队 16 个目标包常驻 Context 瘦身 `~50%` & Antigravity 全角色非 `_sdlc/` 零污染（`P1`）**：将 `<300B` 磁盘激活边界指针（`rules/AGENTS.md`）+ `SessionStart` 按需动态加载（`scripts/bundled_rules.md`）扩展至 Antigravity 全部 5 个角色；消除 `ROLE_BANNERS`、`roles/*.md`、`rules/AGENTS.md` 与 `SKILL.md` 间的多层重复表述，团队每轮常驻 Prompt 由 `~11,300~12,450` 字降至 `<6,400` 字。
  - **Python Hook 子进程启动与快路径提速 + `audit-sdlc.py` 增量加速（`P2`）**：四端 `hooks.json` 全面启用 `python3 -S` 跳过 `site.py`/`.pth` 扫描；`SessionStart` 首轮自动静默预热 `__pycache__/*.pyc`；移除顶层 `typing` / `functools` / `shlex` 重导入并将 68+ 个正则改为按需惰性编译（`_LazyRegex`）；新增团队角色安全命令 `O(1)` 白名单快路径（`_is_team_safe_fast_cmd`）并消除 `_guard_cmd_core.py` 双倍写目标提取；`_sdlc_utils.py` 增加基于 `(mtime_ns, size)` 的 `manifest.json` 缓存与单轮锚点缓存；`audit-sdlc.py` 新增 `--scrum-stdin` 免临时文件管道校验、静态资源 `stat` 去重缓存及活跃 Sprint 分支无原型改动时的重复扫描跳过。

## [2.13.1] - 2027-01-01

### Fixed
- **加固 `solo` 写门禁软链防逃逸、Codex 无锁报错文案与嵌套子目录预基线 `full/*.sql` 判定（全 20 目标同步）**：
  - `guard-sdlc-paths.py` & `_sdlc_utils.py`：修复相对路径软链或父目录软链指向 `.role.*.md`、`db/**/full/` 或 `frozenPaths` 时的 `realpath` 规范化绕过，以及工作区含 `.role.<role>.md` 但通过 `--role solo` 唤起时对工作区外全局门禁文件（如 `~/.codex/hooks.json`）的防自篡改校验。
  - `_sdlc_utils.py`（`build_pre_tool_decision`）：在 `host == "codex"` 且 `role == "solo"` 触发受保护基线或冻结目录提示时移除团队专属 `_sdlc/.archive-lock` / `_sdlc/.prd-deploy-lock` 锁文件指引，保持 `solo` 全链路零锁文件。
  - `_sdlc_utils.py`（`is_uncommitted_or_pre_baseline_full_file`）：支持 `_sdlc/` 位于父级 Git 仓库子目录内的相对树路径解析（`HEAD:./...`），并在 `_sdlc/manifest.json` 已入库后将未提交多轮编辑放行严格收敛至合法基线文件名（`full_01_DDL.sql` / `full_02_Seed[_{env}].sql`），与 `audit-sdlc.py` 1:1 对齐；修正 `docs/commands-and-architecture.md` 中 `gzdc-sdlc-claude` 示例命令。

## [2.13.0] - 2027-01-01

### Changed
- **个人单兵全栈版（`solo`：`gzdc-sdlc-{antigravity,claude,codex,qwen}`）桌面 AI 零摩擦深度减负（16 个 4 角色团队版保持全套命令门禁与协同机制不变）**：
  - **移除 `solo` 模式的 `guard-dangerous-cmd` Shell PreToolUse Hook**：`solo` 四端配置不再挂载 `guard-dangerous-cmd` 也不再打包 `guard-dangerous-cmd.py` / `_guard_cmd_core.py`，将 Shell 命令安全交回本地桌面 AI 工具（Antigravity / Claude Code / Codex / Qwen Code）原生沙箱与交互审批，彻底消除每次执行测试/构建/Git 命令的额外 Python Hook 进程开销；保留 `guard-sdlc-paths.py --mode write`（保护已提交 `full/` 基线、`frozenPaths` 与 `_ref.md` 防双写）及 `<50ms` `audit-sdlc.py`（16 个团队角色包 `TechLead / Developer / Ops / QA` 完整保留 `guard-dangerous-cmd`）。
  - **去除 `solo` 临时锁文件仪式与未提交 `full/*.sql` 无锁多次编辑支持**：从 `solo` 规则、技能与接入管家中全面移除 `.init-lock`、`.archive-lock`、`.prd-deploy-lock`、`.parallel-lock` 锁文件操作；升级 `_guard_paths_core.py`（`is_uncommitted_or_pre_baseline_full_file`），允许 Git 仓库首次初始化或存量迁入期间尚未提交入 `HEAD` / `<devBranch>` 基线的 `full/*.sql` 直接创建与多次编辑（提交落定基线后自动恢复保护）；`solo` 无 `GZDC_SDLC_ROLE` 时跳过向上级父目录扫描 `.role.*.md` 锚点并短路 `--mode write` 路径提取。
  - **`solo` 暴露技能由 9 个整合收敛为 4 个高频核心命令**：保留 `gzdc-sdlc-init`、`gzdc-sdlc-design`、`gzdc-sdlc-migrate-outline`、`gzdc-sdlc-archive`，将 `scrum / db / infra / ops / qa` 的单人极简规范完整折叠内建至 `solo` 8 条核心铁律（团队角色包的技能分配保持不变）。
  - **非 `_sdlc/` 普通工作区 100% 零上下文污染**：工作区不存在 `_sdlc/` 时，`session-context.py`（`--role solo`）直接返回 `{}` 零注入；`gzdc-sdlc-antigravity` 磁盘常驻 `rules/AGENTS.md` 缩减为 `<300B` 的极简激活边界指针，仅当工作区存在 `_sdlc/` 时由 `SessionStart` 动态按需注入完整 `solo` 8 条核心铁律。
  - **新增纯粹 `solo` 初始化模板与轻量老项目热上下文直通迁入**：新增 `manifest.json.solo.tpl`、`sprint.md.solo.tpl`、`scrum_readme.md.solo.tpl`、`backlog.md.solo.tpl` 与 `gzdc-project-onboarder.solo.md`（彻底剔除 `hubConfigRevision`、`.role.*.md`、`📝 待TL设计` 与小改强制停顿文案），常规中小型老项目支持直接在主会话热上下文 `git mv` 迁入并同步引用，免去双次冷启动子智能体。

## [2.12.1] - 2027-01-01

### Fixed
- **加固 `_sdlc/.parallel-lock` Shell/工具门禁防绕过与防误杀（全 20 目标同步）**：
  - `guard-dangerous-cmd.py`：统一剥离子 Shell `(...)`、花括号组 `{ ...; }` 及命令前缀包装器（`command`［豁免只读 `command -v/-V`］、`env`、`timeout`、`nice`、`nohup`、`time`、`stdbuf`），递归拆解本机 `sh`/`bash`/`zsh -c <script>` 与 `eval` 内层脚本，彻底堵死 `(git commit ...)`、`{ git push --force ...; }`、`bash -c "rm -f _sdlc/.parallel-lock && git commit"` 等嵌套绕过；补齐 `rsync`、`patch`（含拦截并发窗口期无单文件目标的 `patch -p1 < ...`）、`find ... -delete/-exec rm`、`cp/mv/rsync <src> <dest_dir>/` 同名覆盖推导，以及内联脚本 `open(..., mode="w")` 与局部变量间接赋值（`p = Path("..."); p.write_text(...)`）写路径提取；同时为 `mkdir -p <parent_dir>` 豁免祖先目录反查，消除在受保护文件同级子目录建目录时的误拦截。
  - `guard-sdlc-paths.py`：补齐 Claude Code `NotebookEdit`（`notebook_path`）参数提取及 `solo` 模式下未落盘新文件父级软链目录 `realpath` 解析。

## [2.12.0] - 2027-01-01

### Changed
- **团队 `@Developer` 彻底下线 `.WorkTree` + `Wave` 分波拆合机制，升级为「免 `.WorkTree` 同目录同文件聚类（Cluster）+ 智能阈值 `AllowedFiles` 并发 + `_sdlc/.parallel-lock` Python Hook 物理硬锁」（全 20 目标同步）**：
  - **同文件聚类打包（Cluster）与零交集 `AllowedFiles`**：将重度修改同一核心业务文件/模块的多个 Tasks 合并为同一独立执行组（同一上下文按依赖连续写完），并将公共契约/聚合入口文件（如 `app.py`、`core/db.py`、`App.tsx`、公共路由总表、依赖清单或多组共用的 `delta/{x.y.z}/*.sql`）抽离为主控独占收尾的 `SharedProtectedFiles`，确保各并发组 `AllowedFiles` 100% 严格零交集；局部组失败或契约冲突时仅按该组 `AllowedFiles` 定点回滚（`git checkout -- <AllowedFiles>` + 清理该组新建未追踪文件），零误伤同轮其他组。
  - **智能并发触发阈值（砍除 `1~2` 单冷启动与多波次串行 `git merge` 开销）**：`1~2` 个常规轻量任务组直接由主会话在 `{x.y.z}` 主工作区热上下文一气呵成写完；仅当聚类后 `>= 3` 个独立执行组（或 `2` 个跨前后端子项目的重型模块组）时启用同目录并发 `gzdc-task-coder` 子智能体（子智能体直接在主工作区 `AllowedFiles` 内读写并复用现成 `.venv`/`node_modules`，不建 `.WorkTree`、不跑重复全量构建、不执行 `git add/commit`，由主控删锁收尾后统一跑 1 次全量测试构建 + `audit-sdlc.py` + 统一 `git commit & push`）。
  - **新增 `_sdlc/.parallel-lock` Python Hook 物理硬锁 + `audit-sdlc.py` 残留锁门禁**：主控并发派发前写入临时 `_sdlc/.parallel-lock`（支持 JSON `protectedFiles` 或纯文本路径/Glob 列表）；并发窗口期内 `guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 物理硬拦截（`hard_deny=True`）一切针对 `protectedFiles` 的文件/Shell 写入删除、对活跃 `.parallel-lock` 的覆写篡改或复合绕过命令、以及所有修改 Git 索引/工作树/分支状态的命令（`git add`、`git commit`、`git checkout`、`git switch`、`git restore`、`git reset`、`git merge`、`git push`、`git stash`、`git worktree` 等）；子智能体全部返回后主控单独执行 `rm -f _sdlc/.parallel-lock` 零弹窗解锁，`audit-sdlc.py` 同步校验零残留 `_sdlc/.parallel-lock`。
- **移除 Scrum 看板 `依赖/波次` 列，回归 `sprint{x.y.z}` 与 `Backlog` 统一标准 8 列（向下兼容存量 9 列历史迭代页）**：
  - `sprint.md.tpl`、`gzdc-sdlc-{init,scrum,ops,qa,archive}` 与 `rules/AGENTS*.md` 统一采用标准 **8 列**（`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`，每行恒为 9 个 `|`，前置依赖按需写在 `实施详情` 第 2 段）；Outline 短前缀改状态仅匹配替换前 **7 列**（存量 9 列旧表兼容前 8 列），`@Developer` 保持「开工打卡置 `🟡 Dev开发中` + 自测通过置 `🚀 待Ops部署`」2 次精简看板调用；`audit-sdlc.py` 对新 8 列与存量 9 列迭代页、以及旧版含 `Worktree 根目录` 的 `_sdlc/README.md` 均保持 100% 无损向下兼容。

## [2.11.0] - 2027-01-01

### Changed
- **个人单兵全栈版（`solo`：`gzdc-sdlc-{antigravity,claude,codex,qwen}`）深度极速瘦身（保留 16 个 4 角色团队版严格协同机制不变）**：
  - **移除 `solo` 模式的 `.WorkTree` 分波与 3 个非必需子智能体冷启动**：`solo` 下线 `gzdc-task-coder`、`gzdc-deliverable-auditor`、`gzdc-release-gatekeeper` 子智能体（仅保留老项目迁移管家 `gzdc-project-onboarder`，日常合规与发版把关统一走 `<50ms` `scripts/audit-sdlc.py`），并移除 `worktree-wave-execution.md` / `feishu-collect.md` 引用，所有任务直接在当前 `{x.y.z}` 分支热上下文连续开发提交。
  - **精简 `solo` 里程碑状态流转与非生产就地直修（减少 `70%` 看板 / Outline I/O）**：跳过 `⚪ 待Dev开发` / `🚀 待Ops部署` / `🔵 待QA验收` 等跨角色排队中间态，收敛为 `👀 待PO确认`（按需）→ `🟡 Dev开发中`（可选）→ `✅ QA通过({env})` / `✅ 已验证({env})` → `🟢 已上线`（`audit-sdlc.py` 原生兼容单人 `✅ 已验证({env})` 并在 `agent-hub` 托管模式下保持标准 15 态约束）；非生产验证发现问题直接当场改码修好重验，免建 `🐛 缺陷` / `🔧 待Dev修复` 单自我循环。
  - **专属 `AGENTS.solo.md` 与 `SKILL.solo.md` 模板剥离团队平台噪音**：物理剥离 `solo` 规则与技能中的 `agent-hub`、`.role.*.md` `configRevision` 对账、飞书 `/collect`、跨角色 `👉 交接` 及 Dev/Ops/QA 只读分权条文，常驻 `rules/AGENTS.md` 体积直降 **68%**、全套技能体积削减 **58%**。
  - **恢复 `solo` 原型分级弹性确认与渐进式基线**：新页面、新业务模块与复杂交互改版保持 1:1 离线 HTML 原型先行与 `👀 待PO确认`；既有页面局部微调、Bug 修复或用户明确要求直接写代码时恢复免打断直通，老项目支持在统一全局导航外壳下按触达模块渐进补齐页面（4 角色团队版 `@Tech-Lead` 继续保持 100% 全量前置 PO 确认）。
  - **Hook `--role solo` 极速短路快路径**：`guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 为 `solo` 增加 O(1) 零解析快路径与角色锚点快速探测，常规测试/构建/Lint/Git 命令直接毫秒级短路放行，同时 100% 保留 `frozenPaths`、既有 `db/**/full/` 基线保护、`_ref.md` 防双写、`prd` 生产部署审批与毁灭性命令拦截。

## [2.10.7] - 2026-12-31

### Changed
- **强化 `_sdlc/design/<subproject>/` 全功能同壳一体原型、可读纯源码与统一主入口交付规范（全 20 目标同步）**：
  - **按真实产品架构对齐多文件拆分且强制同壳连通**：明确每个 UI 子项目对应一套全部功能集成在一起的完整产品原型（绝非单功能独立 HTML）——SPA / 管理后台默认采用「单 `index.html` 外壳 + `pages/*.js`」，多独立页站点可采用「多 `*.html` + 公共 `scripts/shell.js` 与 `styles/common.css`（通过 `sessionStorage` 保持跨页点击时的角色与演示数据状态连贯）」，严禁产出脱离全局产品导航外壳的孤立单功能页。
  - **可读纯源码原则与演示顶栏双向隔离**：明确原型须为可直接跨迭代增量编辑的纯 HTML/CSS/JS 源码（严禁将前端框架编译压缩后的打包 minified bundle 拷入充当原型）；所有业务功能切换必走真实产品界面内的导航菜单/按钮，严禁将真实业务功能导航链接放进 `data-prototype-only="true"` 顶部原型辅助栏。
  - **全量一体基线与统一主入口预览交付**：子项目首次建基线即还原完整全局导航与存量功能页面，后续迭代统一在此全量原型上叠加；提交 PO Review 与回填 Scrum「实施详情」时始终发送子项目统一主入口 `<domainPrefix>/<subproject>/index.html` 并注明产品内真实点击路径（保持 `scripts/audit-sdlc.py` 确定性校验纯粹零冗余）。

## [2.10.6] - 2026-12-31

### Added
- **升格 `_sdlc/test/` 为极简四域第 4 域，并将 `@QA` 测试执行范围严格收敛至 `_sdlc/test/`（全 20 目标同步）**：
  - `_sdlc/` 正式确立 `scrum/`、`design/`、`deploy/`、`test/` 四大活跃目录（初始化默认创建 `_sdlc/test/.gitkeep`；`solo`、`@Developer`、`@QA` 可读可写，`@Tech-Lead`、`@Ops` 日常只读）。
  - `@QA` 是否有自动化 / E2E 测试用例要跑仅查看 `_sdlc/test/`（为空或仅含 `.gitkeep` 时仅做增量 `git diff` 审查与变更接口/路由直连核验，严禁扫描或运行项目其他目录下的 `tests/`、`e2e/`、`qa/`、`playwright/`、`pytest` 等，也严禁未获指令擅自新建测试脚本）。

## [2.10.5] - 2026-12-30

### Changed
- **放开 `@QA` 非生产纯说明文档就地直修门禁，消除文档笔误/漏同步跨角色打回空转（全 20 目标同步）**：
  - `_sdlc_utils.py`（`is_qa_allowed_doc_path` / `is_qa_allowed_doc_dir`）、`guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 放行 `@QA` 对根目录及活跃子项目纯说明文档（`README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md`）的写操作与 `mkdir -p doc/...`：非生产环境验收发现纯说明文档笔误、命令参数滞后或与已实现代码事实漏同步时，`@QA` 直接就地修改并在版本分支 `git commit & push`，免建 `🐛 缺陷` 任务、免打回 `@Developer` / `@Ops`（`prd` 生产冒烟阶段保持全仓 100% 只读）。
  - 继续硬拦截 `@QA` 修改一切业务源码、开发单测、运行与示例配置文件（含 `.env*`、`.env.example`、`.env.sample`、`config.*`）、`doc/` 下的非 Markdown 脚本/配置、AI 指令与角色契约（`AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`SKILL.md`、`.role.*.md`）、`_sdlc/manifest.json`、`_sdlc/README.md`、`_sdlc/design/**` 产品原型、`_sdlc/deploy/**` 脚本及 `frozenPaths` 冻结子项目。

## [2.10.4] - 2026-12-30

### Changed
- **环境配置/密码入库 100% 中立（含非生产与 `prd`）与初始化外置配置非阻断提醒（全 20 目标同步）**：
  - 明确插件对项目各环境配置文件、账密、Token 是否提交入 Git（含非生产与 `prd`）保持 100% 中立，不做任何禁止规定；`gzdc-sdlc-init`、`gzdc-project-onboarder` 及各角色严禁擅自将项目自身的环境配置文件（`.env*`、`config.*`、`application-*`、`secrets*` 等）写入 `.gitignore` 或替换为脱敏空壳（`.gitignore` 仅隔离本机 CLI/MCP 配置、`.role.*.md`、临时锁与 `.venv`/`node_modules`）；若项目自身已 `.gitignore` 了外置配置（仅存 `.example`），`init` 保持零询问不阻断，仅在完成汇报末行附 1 句提醒 PO 确认目标环境已预置或按需纳入 Git。
  - `@QA`（`gzdc-sdlc-qa` / `roles/qa.md`）增量安全审查明确聚焦接口响应体、前端产物暴露后端密钥与运行日志泄露，严禁将项目主动纳入 Git 的环境配置文件、部署编排或 `02_Seed*.sql` 环境/测试账密当作缺陷提单。
- **放开 `@Ops` 对活跃子项目分环境配置文件的写门禁（`guard-sdlc-paths.py` & `guard-dangerous-cmd.py`）**：
  - `_sdlc_utils.py`（`is_ops_allowed_env_config` / `is_ops_allowed_env_config_dir`）与 `_guard_cmd_core.py` 允许 `@Ops` 直接创建和维护活跃子项目下的分环境声明式配置文件（如 `.env.<env>`、`application-<env>.yml`、`bootstrap-<env>.properties`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env`、`config/<env>.yaml`，支持 `manifest.json` 自定义环境名），消除 `@Developer` 连不上远端环境却要代改环境配置的来回打回；同时继续硬拦截 `agent-hub` 托管模式下的 `local` 配置、可执行源码、基础构建清单（`package.json`、`pyproject.toml`、无环境后缀 `application.yml`）、`frozenPaths` 冻结目录与 QA 目录。
- **非交互测试账密固化建议与缺凭证零盲试即刻熔断（禁交互设密与跨机踢皮球）**：
  - 推荐通过 Git 配置或 `02_Seed*.sql` 固化确定性非交互初始/测试账密（禁设计依赖交互式 CLI 设密或仅打印在部署机容器日志的随机口令）；各角色全程采用已注入 MCP 或非交互参数（如 `BatchMode=yes`），一旦确认 Git 与目标环境均缺必需配置/凭证或鉴权失败，0 重试立即置为 `⚠️ 待PO裁决` 直报人类 PO 列出缺失项（严禁交互输密码、猜默认弱口令、编造假密钥、跨角色机器互连或在 AI 角色间输出 `👉 交接` 踢皮球）。

## [2.10.3] - 2026-12-30

### Changed
- **`@QA` 验收 5 项跨角色深度去重与 `pre-release` `🔵 待QA验收(prd)` 门禁豁免（全 20 目标同步）**：
  - `@QA` 免重复运行 `audit-sdlc.py`、免重跑本地全量编译/Lint/开发单测且审码免挑代码风格与常规静态类型、直接采信 `@Ops` 容器存活与基础 `/health` 探针、同 Commit 跨环境晋级免重做静态 `git diff` Code Review（分批提测/返修仅按单审增量）、`无 UI 变更` 任务零读取 `_sdlc/design/`；`audit-sdlc.py --mode pre-release` 豁免生产部署后待冒烟态 `🔵 待QA验收(prd)`。

## [2.10.2] - 2026-12-30

### Changed
- **开放新项目 / 新环境 `@Ops` 首次新建 `full/full_02_Seed_{env}.sql` 环境初始种子与 `audit-sdlc.py` 首次建基线豁免（全 20 目标同步）**：
  - `guard-sdlc-paths.py`、`guard-dangerous-cmd.py` 与 `_sdlc_utils.py`（`is_ops_initial_full_env_seed`）新增新项目/新环境初始种子冷启动放行：当 `_sdlc/deploy/db/<db_id>/full/full_02_Seed_{env}.sql` 在本地尚不存在、未追踪或为当前版本分支 `{x.y.z}` 首次新增（尚未落入 `<devBranch>` 基准分支）时，允许 `@Ops` 首次创建并在当期分支内调优（含 `mkdir -p _sdlc/deploy/db/<db_id>/full` 与 Shell 重定向写入）；一旦合入 `<devBranch>` 落定基线后即自动锁定只读，后续变更严格走 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql`，且继续硬拦截 `@Ops` 修改 `full_01_DDL.sql` 或跨环境通用 `full_02_Seed.sql`。
  - `scripts/audit-sdlc.py`（`--mode deliverable | pre-release`）对相对 `<devBranch>` 首次新建的非空 `full_01_DDL.sql` / `full_02_Seed[_{env}].sql` 基线脚本自动豁免阻断（空文件仍拦截），并在仓库尚未产生任何已发版语义化 Git Tag 前将非 `prd` 环境 `full_02_Seed_{env}.sql` 调整降级为 `Warning` 提醒（发版打 Tag 后及对既有 `full_01_DDL.sql` / `full_02_Seed_prd.sql` 的修改保持 `Blocker` 硬阻断）。
- **移除插件中「禁止向 Git 仓库提交明文密码/密钥」的规定与 `audit-sdlc.py` 明文密钥扫描拦截（适配企业内网私有 Git 仓库）**：
  - 移除 `rules/AGENTS.md`、`gzdc-sdlc-{db,infra,qa,archive}`、`gzdc-deliverable-auditor`、`gzdc-release-gatekeeper` 及 `render-sdlc-readme.py` 中禁止向 Git SQL/部署脚本写入明文密码、私钥或 API Key 的规则限制，并移除 `audit-sdlc.py` 中的 `_scan_secrets` 密钥阻断扫描（同时向下兼容旧版已渲染 `_sdlc/README.md` 的提示行，保留本机 `.gitignore` 对 CLI/MCP 配置文件的隔离约定）。

## [2.10.1] - 2026-12-30

### Changed
- **全模式取消「原型小改免打断直通」统一前置 PO 确认（全 20 目标同步）**：
  - 移除 `gzdc-sdlc-design`、`rules/AGENTS.md`、`roles/{solo,tech-lead}.md` 及 `SessionStart` 角色横幅中的「两级确认分流 / 小改免打断直通」规则——凡涉及界面或交互变更，无论原型改动大或小，一律先更新 `_sdlc/design/<subproject>/` 原型并整目录同步预览目录、置为 `👀 待PO确认` 停下请 PO/用户确认，严禁未经确认直接写业务代码或擅自派单 `@Developer`。
- **多角色 PO 确认后 3 动作派单分流与 `@Developer` 按派单范围领单隔离**：
  - `@Tech-Lead` 获 PO 确认原型与技术方案后严格分流为 3 种动作：① **仅登记任务（默认标准行为）**——将任务锁死为 `⚪ 待Dev开发` 并推送版本分支原型/契约后直接收束汇报，不输出交接行触发开发；② **开发当前任务**——自动核查并纳入尚未开发的 `⚪ 待Dev开发` 前置依赖单（前置单未锁死则暂停提示 PO 先确认），输出带明确目标清单的定向交接 `👉 交接：@Developer（指定开发任务：<TaskID清单>）`；③ **执行整个 Sprint**——执行严格整期全量预检（存在任何未锁定的 `📝/👀` 或裸单即暂停列出请 PO 先确认），全部就绪后输出 `👉 交接：@Developer（执行整个 Sprint）`。
  - `@Developer` 与 `gzdc-sdlc-scrum` 明确支持按指定 `<TaskID>` 清单精准领单开发（保持 Sprint 内其他无关 `⚪ 待Dev开发` 任务原状不动，杜绝单任务确认误触发全表开发）。

## [2.10.0] - 2026-12-30

### Added
- **新增零依赖秒级确定性合规与发版门禁 `scripts/audit-sdlc.py`（全 20 目标同步）**：
  - 支持 `--mode deliverable | pre-release | post-archive` 及 `--scrum-text-file`，在 `<100ms` 内一次性完成 `manifest.json <-> README.md` 渲染一致性、`.role.*.md` `configRevision` 漂移、`agent-hub` `local` 剔除、残留 `.WorkTree`/临时锁、`frozenPaths` 与 `db/**/full/` 基线零篡改（兼容零切分支 `origin/<devBranch>` 祖先判定）、`delta/{x.y.z}/` SQL 命名与 `full/` 归档合流、Scrum 表格结构（兼容 Outline ProseMirror 转义）、HTML 原型 `file://` 离线兼容性（禁 `<script type="module">` 与本地 `fetch()`、校验相对静态资源断链）及高危私钥/Token 扫描，日常提测与发版前后免默认冷启动只读审计子智能体。
- **新增唯一机器事实源渲染器 `scripts/render-sdlc-readme.py` 与 `.role.*.md` `configRevision` 平台配置漂移对账**：
  - 以 `_sdlc/manifest.json` 为仓库唯一 Golden Source 自动渲染 `_sdlc/README.md`（支持 `--check` 校验，移除废弃 `sdlc_readme.md.tpl`）；在 `agent-hub` 托管工作区支持 Day-2 环境切换对账与历史部署脚本归档（`_sdlc/_archived/<YYYYMMDD>/deploy/infra/` 全局自动豁免），并在托管模式下硬拦截本机 `local` 环境部署。
- **Codex 安装器 `install.py` 新增 `--agents-only` 与 `.pyc` 字节码预热**：
  - 消除 `codex plugin add` 用户挂载自定义 `.toml` Subagents 时重复注册 `hooks.json` 与 `skills/` 导致的双倍 Hook 执行问题。

### Changed
- **全链路提速去重与流程减负（保留完整 4 段式实施详情与 HTML 原型先行铁律）**：
  - **Hook 极速化与移除高频读工具进程级 Hook**：移除四端 `Read|Glob|Grep` 的 `PreToolUse` 进程级 Hook（省去 60%~70% 只读工具调用进程开销）；移除 `python3 -B`，将 `session-context.py`、`guard-sdlc-paths.py`、`guard-dangerous-cmd.py` 拆为 12 行 `PYTHONSAFEPATH` 安全薄入口 + `.pyc` 缓存核心模块并懒加载重型标准库；`SessionStart` 用纯 Python 直读 `.git/HEAD` 并直接注入 `configRevision` 对账结论与 `_ref.md` Outline Document UUID，消除开局空转读文件。
  - **HTML 原型支持 `file://` 兼容模块化拆分与整目录镜像同步**：支持拆分为轻量 `index.html` + `styles/*.css` + `scripts/*.js` + `pages/<module>.js` 经典脚本或多页共享外壳，同步 `designPreview.targetDir` 时整目录完整镜像覆盖；小改动仍先行更新原型防遗漏并免等确认直通。
  - **分波并发阈值、QA 免重跑同 commit 本地单测与 Outline 短前缀改状态**：仅当同一波次实际并发零重叠任务 `>= 2` 时才建 `../.WorkTree` 并发唤起 `gzdc-task-coder`（单单波次在 `{x.y.z}` 热上下文直通）；跨机用 `git show origin/<devBranch>:_sdlc/manifest.json` 零切分支读版本号；`@QA` 同 commit 免重复跑本地全量编译与开发单测；Outline 流转状态/波次仅 `patch` 前 8 列且禁传 `includeContent: true`，单 Sprint 超 15 单时温和提醒 PO 可适时封版归档。
  - **Dev / Ops 职责解耦对齐**：`@Developer` 聚焦业务代码、单测与 `01_DDL`/`02_Seed`（技能收敛为 `scrum+db`）；`@Ops` 全权维护扁平化 `_sdlc/deploy/infra/**`、分环境 `02_Seed_{env}.sql` 与 `03_Data*.sql`（技能扩充为 `ops+infra+db`）。

## [2.8.1] - 2026-12-27

### Added
- **新增 `cs`（Cyber Security 安全测试环境）非生产环境支持（全 20 目标同步）**：
  - 将 `cs` 纳入与 `dev / test / uat` 同级的非生产环境免确认自动部署、验收与安全门禁放行白名单（`guard-dangerous-cmd.py` 同步支持 `_sdlc/deploy/infra/cs/` 编排卷重建、`compose[._-]cs.yml` 及 `*-cs / cs-*` K8s 测试命名空间常规工作负载删除；仅 `prd` 保留 `pre-release` 与人类 PO 显式审批门禁）。
  - 同步更新 `_sdlc_utils.py`、`session-context.py`、`roles/{ops,qa,solo}.md`、`gzdc-release-gatekeeper` 及 `gzdc-sdlc-{init,infra,ops,qa,scrum}` 技能说明与多端 Hook 单测。

## [2.8.0] - 2026-12-25

### Fixed
- **加固全局防自篡改、高危豁免边界、冻结检索与生产 URL 门禁**：
  - `guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 在 `_sdlc/` 根目录判定前统一执行 `realpath` 全局防篡改检查，封堵非 `solo` 角色篡改 `~/.codex/hooks.json`、`~/.qwen/extensions/gzdc-sdlc-*` 等全局门禁或 `.role.*.md` 锚点；`resolve_role()` 自动识别工作区及关联主仓 `.role.<role>.md`。
  - 拆分毁灭性操作（`catastrophic=True`：`rm -rf /|.git|_sdlc`、`DROP DATABASE/SCHEMA`、云资源销毁、主干强推），确保 `GZDC_SDLC_ALLOW_PROTECTED=1` 仅预授权受保护基线/上线操作而绝不静默放行删库删根。
  - 修复 `frozenPaths` 在 `Grep(path=".")` / 无路径 `Glob` 下的全仓扫描绕过，同时豁免 `rg`/`grep` 搜索词参数与 `@QA` `curl` 负向 SQLi 测试载荷误报；修复 `environments.prd` 登记为 `https://...` URL 时的主机名提取、`perl -pi` / BSD `sed -i ''` 写目标解析及外部绝对路径误映射。
  - 为 `_sdlc/.archive-lock` 增加 30 分钟 TTL 防归档中断永久失锁；支持 `_sdlc/.prd-deploy-lock` 跨四端免 `.agents/` 目录依赖；链接 `.WorkTree` 自动回溯主仓读取 git-ignored 锚点与锁文件；补齐 Qwen `gzdc-task-coder` 与 Claude/Qwen 只读审计子智能体的 `outline` MCP 写权限禁用，并防止 `.venv`/`node_modules` 依赖软链被 `git add -A` 误提交。

### Changed
- **Prompt 大幅瘦身解耦与构建产物去重**：
  - 将 `scripts/build_targets.py` 中硬编码的角色章程抽离为 `core/gzdc-sdlc/roles/*.md` 声明式文件；彻底剥离个人 `solo` 模式中的多机器人飞书群 `/collect` / `👉 交接` 平台耦合噪音，精简 `AGENTS.md` 与 `session-context.py` 重复文本约 60%，并停止向 20 个运行时插件包重复复制 `_doc/`（减少 80 个冗余生成文件）。
  - 支持通用 `full/full_02_Seed.sql`、单任务（`== 1`）版本分支直通开发，修正文档中的 9 列索引与 4 Subagents 说明。

## [2.7.1] - 2026-12-25

### Changed
- **补全 `@QA` 全量验收通过统一回传 `@Tech-Lead` 汇总闭环与防 Codex 子智能体后提前退出护栏**：
  - `@QA` 在任意环境（非生产如 `dev`/`uat` 或生产 `prd`）完成本轮待测任务全量 `✅ QA通过({env})` 且无在途 `🔧 待Dev修复` 缺陷单时，统一输出 `👉 交接：@Tech-Lead` 回传总控；`@Tech-Lead` 先同步看板/分支并向人类 PO 汇总汇报验收成果（非生产环境止步等待指令，生产冒烟通过后请 PO 确认结项再执行 `gzdc-sdlc-archive` 归档）。
  - 强化 `@Developer`（尤其 Codex 多 Worktree 子智能体并发模式）在 `gzdc-deliverable-auditor` 自审 `PASS` 后禁止当作最终回复提前退出的强约束，确保同轮完成看板置 `🚀 待Ops部署`、`git push` 与 `👉 交接：@Ops`。
  - 清理 `gzdc-sdlc-init/SKILL.md` 中已下线的 `.sdlc.db-readonly.json` 历史描述。

## [2.7.0] - 2026-12-24

### Changed
- **下线独立可选 `@BA` 角色，回归 `Solo + 4 核心团队角色`（`5 × 4 = 20` 目标矩阵）并将 `@Tech-Lead /collect` 按需群聊需求采集内聚至 `@Tech-Lead`**：
  - 物理移除 `gzdc-sdlc-BA-{antigravity,claude,codex,qwen}` 4 个独立角色包及 `ba` Hook 分支，消除 `@BA -> @Tech-Lead` 双跳重复读库与上下文割裂。
  - `@Tech-Lead` 新增 `@Tech-Lead /collect` 飞书群纯人类讨论按需整理 5 分流规约：与需求无关时明确告知人类未添加或更新任何需求；归属存疑需求不改表先请人类确认；与当前 Sprint 无关需求不自动写 `Backlog` 先请人类确认是否写入 `Backlog`；明确归属当前 Sprint 的共识需求一步到位补齐方案与原型至 `👀 待PO确认`；明确拍板/砍单锁为 `⚪ 待Dev开发` / `🚫 已取消`，全程停在人工 PO 门禁不自动派发 `@Developer`。

## [2.6.1] - 2026-12-24

### Changed
- **纯后端项目强制 `designPreview: none` 最高优先级铁律（`gzdc-sdlc-init`）**：明确无论 `agent-hub` `.role.*.md` 或个人 `solo` 模式如何配置，只要第 1 步代码扫描识别项目无任何 `has_ui: true` 前端子项目（纯后端项目），原型预览配置一律强制设为 `none`（`targetDir: "none"`, `domainPrefix: ""`），免询问且不创建 `_sdlc/design/` 子项目目录；同时兼容结构化 `docker / vm / k8s` 部署环境及 `.sdlc.db-readonly.json` 本机只读数据库凭证隔离红线。

### Fixed
- **Outline / Markdown 表格写表防炸表红线（全 24 目标同步）**：明确禁止使用 `update_document(editMode="append")` 向表格追加行（防自动补空行导致脱表），强制采用 `fetch` 取表格末行 + `editMode="patch"` 单换行紧贴追加、单物理行 `<br>` 分段、禁用裸 `|` 以及更新后即时核验自愈。

## [2.6.0] - 2026-12-24

### Added
- **新增单 `@Developer`（及 `solo`）多 `.WorkTree` 无冲突并发编码能力（专职子智能体 `gzdc-task-coder` + 9 列波次看板 + 零额外轮次极速零重叠分波）**：
  - **新增专职编码子智能体 `gzdc-task-coder`（`access: worktree_coder`，仅装配于 `solo` 与 `developer`）**：支持 Antigravity（并行 `invoke_subagent`）、Claude Code（并行 `Agent`/`Task`）、OpenAI Codex（并行 `spawn_agent` + `.codex/agents/gzdc-task-coder.toml`）与 Qwen Code（并行 `task`）四端原生并发调度；在工具级剥离/禁用 `outline` MCP 与嵌套子智能体，严格限定在各自专属 `../.WorkTree/<repo>/<TaskID>` 内编码、执行轻量定向单测并提交至 `task/<TaskID>`，由主控串行 `git merge` 并统一执行 1 次全量测试构建门禁，配合主仓 `.venv`/`node_modules` 软链复用大幅压低 CPU/内存峰值。
  - **活跃 `sprint{x.y.z}` 升级为 9 列波次看板（新增第 8 列 `依赖/波次`，向下兼容存量 8 列迭代页与 8 列 `Backlog`）**：`@Tech-Lead` 锁单时零额外开销顺手标注前置依赖（`-` 或 `依赖 001`）；`@Developer` 在单任务时 `0s` 短路直通，在多任务（`≥ 2`）时禁止慢速全仓重扫，在同一推理轮次按「严格零重叠法则」（凡有依赖或触碰任意 1 个相同文件含 `db.py`、公共路由入口、同一 `delta/*.sql` 一律拆入先后 Wave）算出 `Wave 1..K`，并在同 1 次看板更新中回填 `依赖/波次` 列与 `🟡 Dev开发中` 状态，同时向同波子智能体注入 `SiblingReservedFiles` 同波禁改文件围栏，确保 100% 零合并冲突。

## [2.5.0] - 2026-12-23

### Added
- **新增可选团队角色 `@BA`（业务需求分析师），升级为 6 角色 × 4 平台 = 24 个插件包矩阵（`Solo` + 核心 4 角色 `TechLead` / `Developer` / `Ops` / `QA` + 可选角色 `BA`）**：
  - 新增专职业务需求采集角色插件 **`gzdc-sdlc-BA-{antigravity,claude,codex,qwen}`**（清单名 `gzdc-sdlc-ba-{antigravity,claude,codex,qwen}`），支持飞书项目群人类对话静默超时巡检（无需求时返回 `[BA_NO_REQUIREMENT]` 零打扰跳过）与群内主动 `@BA` 即时需求梳理。
  - **无缝接入 15 态显式状态机与第 8 列纯净契约**：达成共识的本迭代新需求结合只读代码库写出业务规则、验收口径与初步技术落点参考并置为 `📝 待TL设计`（严禁在 `实施详情` 列混写等待标签），未拍板或有分歧想法记入 `Backlog`（`📥 待排期`）；规划期未开工任务（`📝/👀/⚪`）需求变更原地更新并统一归位回 `📝 待TL设计`，已进入编码及后续阶段任务变更则新建 `📝 待TL设计` 关联增量单；活跃 Sprint 变更或对 `👀 待PO确认` 的拍板/砍单自动 `👉 交接：@Tech-Lead` 跟进原型与方案并停在 PO 拍板闸门（严禁未经人类下令自动派单 `@Developer`）。
  - **四端 Python Hook 物理只读隔离**：`_sdlc_utils.py`、`guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 对 `ba` 角色强制锁定全部业务源码、单元测试、`_sdlc/design/` 原型、`_sdlc/deploy/` SQL/部署脚本、`manifest.json` 及 `completed/` 100% `hard_deny` 只读（本地模式仅放行活跃 `sprint{x.y.z}.md` 与 `backlog.md`，Outline 模式受 `_ref.md` 防脑裂保护走 `outline` MCP）。

## [2.4.0] - 2026-12-23

### Changed
- **升级 Scrum 任务生命周期为「全链路 15 态角色 + 多环境 `{env}` 显式状态机」，彻底剥离第 8 列 `实施详情` 中的隐式等待标签**：
  - **显式标注责任方（`PO` / `TL` / `Dev` / `Ops` / `QA`）与部署/验证环境（`{env}` 取 `manifest.json` 登记的 `local/dev/test/uat/prd`）**：由原 7 态升级为全链路 15 态——`📥 待排期`（仅 `Backlog`） → `📝 待TL设计` ⇄ `👀 待PO确认` → `⚪ 待Dev开发` → `🟡 Dev开发中`（高优返修/缺陷单：`🔧 待Dev修复`；异常升级：`⚠️ 待TL裁决` / `⚠️ 待PO裁决`） → `🚀 待Ops部署`（Dev 提测态不绑死环境名） → `🔵 待QA验收({env})` → `❌ QA未通过({env})` / `✅ QA通过({env})`（人类可按需 `@Ops` 跨非生产环境晋级，如 `✅ QA通过(dev)` → `🔵 待QA验收(uat)` → `✅ QA通过(uat)`） → `⏳ 待PO批准上线` → `🔵 待QA验收(prd)` → `✅ QA通过(prd)` → `🟢 已上线`，并新增 `🚫 已取消` 供排入 Sprint 定号后中途砍单留痕（防任务流水号断号，归档时允许与 `🟢 已上线` 并存）。
  - **第 8 列 `实施详情` 纯净化与 QA 缺陷初始状态对齐**：严禁再将 `[方案待 PO 确认]`、`[待 TL 细化]` 等等待状态混写进 `实施详情` 列；`@QA` 在非生产环境检出问题新建的 `🐛 缺陷` 单初始置为 `🔧 待Dev修复`（`@Developer` 优先处理 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`），在 `Prd` 冒烟检出问题新建的 `🐛 缺陷` 单初始置为 `⚠️ 待PO裁决`（防未经 PO 拍板擅自热修或回滚）。
  - **精准开放 `@Ops` 对活跃 `sprint{x.y.z}`「状态列」的流转写权限**：`_sdlc_utils.py` 与 `gzdc-sdlc-ops` 放行 `@Ops` 更新活跃 `_sdlc/scrum/sprint{x.y.z}.md`（及 Outline MCP）任务状态列（用于流转 `🔵 待QA验收({env})` / `🔧 待Dev修复` / `⏳ 待PO批准上线` / `⚠️ 待PO裁决`），同时继续 100% 硬门禁锁定全部业务源码、`backlog.md`、`completed/`、`_sdlc/design/` 原型及 `_sdlc/deploy/` SQL/部署脚本只读。

## [2.3.3] - 2026-12-22

### Changed
- **新增「1:1 真实产品保真 + 原型辅助顶栏物理隔离与双重硬标注」跨 AI 防误判闭环（`solo` / `@Tech-Lead` 产出约束 + `auditor` / `@Developer` / `@QA` 下游防呆）**：
  - **真实产品区 100% 零原型污染（`gzdc-sdlc-design` & 全局第 5 条铁律）**：`solo` 与 `@Tech-Lead` 绘制 `_sdlc/design/<subproject>/index.html` 时，真实产品根节点以内的布局、组件、交互与文案（含 `placeholder`）必须尽可能与真实上线产品 1:1 一致，严禁在真实页面、表单或弹窗内部混入情景切换、数据重置、表单测试样例填充、模拟异步回调按钮、`./flow-*.html` 流程图入口或“（演示任意非空即可）”等非产品文案。
  - **按需启用唯一顶部原型辅助栏 + 视觉与源码双重硬标注**：无需额外辅助控件时保持 100% 纯净真实产品页；一旦需要情景切换/重置/预设/异步模拟或必出 `./flow-<topic>.html` 跳转入口，必须全部上移收敛至真实产品页面正上方的唯一独立顶栏（层级高于弹窗遮罩并按激活视图/弹窗上下文联动展示），同时具备视觉醒目标签（`【原型演示专用 · 非真实产品功能/内容】`）与源码硬边界（`data-prototype-only="true"` 属性 + `<!-- [PROTOTYPE-ONLY START/END] -->` 注释）。
  - **下游编码/测试防呆与 `gzdc-deliverable-auditor` 分级门禁**：`@Developer` 与 `@QA` 规则明确读取原型时自动忽略 `[PROTOTYPE-ONLY]` 顶栏且严禁将原型辅助元素写入真实代码；`gzdc-deliverable-auditor` 对本次迭代新增/修改模块将原型辅助混入真实产品区（或缺失双重标注）直接判 **Blocker**（4 角色下打回 `@Tech-Lead` 修正），对未触碰历史存量模块旧遗留记 **Warning** 提醒清理。

## [2.3.2] - 2026-12-21

### Fixed
- **加固 4 角色无头协同审批锁、Codex `hooks.json` Schema、Worktree 变量追踪与多项目 Monorepo 路径门禁**：
  - 统一校准四端 Hook 在多角色跨机器协同、单次 `.init-lock` / `.archive-lock` / `.prd-deploy-lock` 锁校验及 Monorepo 子项目路径匹配下的边界一致性。

## [2.3.1] - 2026-12-21

### Changed
- **升级 `gzdc-sdlc-init` 与 `gzdc-project-onboarder` 为「代码自动识别 + 存量统一迁入 `_sdlc/` + `agent-hub` 全程零询问」模式**：
  - **全模式通用免问与强制迁移清单汇报**：子项目清单、前端标识（`has_ui`）与数据库实例（`main` / `none`）一律通过扫描代码与依赖自动识别，冻结目录（`inactive`）仅以仓库根目录 `AGENTS.md` 明确声明为准，不再向用户猜测追问；老项目存量数据库脚本、部署脚本与静态原型不再询问 `migrate vs external_ref`，统一按标准物理迁入 `_sdlc/` 并同步更新全仓路径引用，**凡实际发生存量脚本或原型迁移，初始化完成后必须在回复中清晰列出 `原路径 -> _sdlc 新路径` 对照清单及已更新引用的文件列表**。
  - **`agent-hub` 团队托管环境（`.role.*.md`）100% 零询问直通**：直接读取 `agent-hub` 预先配置并下发的 `projectName`、`projectCode`、`initialVersion`、`devBranch`、`designPreview`、`environments` 与 `scrumBackend` / `outlineRootFolder`（自动按 `<Root Folder> / <项目名> / 迭代管理` 建树或走本地 `_sdlc/scrum/`），全程零提问完成初始化并推送 `<devBranch>`；当人类 PO 首次向 `@Tech-Lead` 提业务需求且仓库尚无 `_sdlc/` 时，由 `@Tech-Lead` 免询问自动先行完成 `gzdc-sdlc-init` 后无缝衔接需求规划。
- **修正 `@Tech-Lead` 角色定位为「技术 Leader（主要负责产品原型与技术方案设计）」**：
  - 将全矩阵插件元数据、角色章程、SessionStart 提示词、门禁报错文案及团队协同文档中 `@Tech-Lead` 的角色描述由原「PM + 系统架构师」统一修正为**「技术 Leader（主要负责产品原型与技术方案设计）」**。
- **简化 `gzdc-sdlc-init` / `gzdc-sdlc-design` 原型预览 Web Server 配置为「本机目录 + 域名前缀（`domainPrefix`）」**：
  - 初始化与首次设计原型询问 Web Server 时，**不再询问是否 `remote`**，直接询问**本机 Web Server 目录（`targetDir`）**与**访问域名前缀（`domainPrefix`）**（无需托管时记 `none`）；原型设计完成并自动覆盖拷贝至 `<targetDir>/<subproject>/` 后，直接拼接 `<domainPrefix>/<subproject>/index.html`（及按需产出的 `flow-*.html`）完整网站预览地址发给人类 PO。
- **完善 `gzdc-sdlc-init` 对未知 `dev / test / uat / prd` 环境与对应服务器 IP 地址的询问及按需登记机制**：
  - 初始化（及 `gzdc-project-onboarder` 老项目盘点接入）时，若未知项目的 `dev / test / uat / prd` 环境构成，主动向用户询问实际拥有的环境（不强求全套环境，如可能仅有 `dev + prd` 或 `uat + prd`）并记录各环境对应的服务器 IP 地址至 `_sdlc/README.md` 与 `_sdlc/manifest.json`（`environments`），同时在 `guard-dangerous-cmd.py`、`gzdc-sdlc-infra` 与 `gzdc-sdlc-ops` 中同步补齐对 `_sdlc/deploy/infra/test/` 测试环境目录的同级支持。
- **强化 PO 指令“开始开发 Sprint”时 `@Tech-Lead` 全量 Tasks「实施详情」预检门禁（防他人后续补录裸单直接开写）**：
  - 当 PO 让开始开发 Sprint 时，`@Tech-Lead`（及 `solo` 模式）必须先拉取最新 `sprint{x.y.z}`（本地文件或 Outline MCP）逐条检查全部 Tasks 是否均已具备完整锁定的第 8 列「实施详情」；凡发现后续由其他人直接添加、尚无「实施详情」的 Task，严禁直接派单开发，必须先与 PO 确认原型与技术细节并全部锁死后再派单给 `@Developer`（`@Developer` 领单发现无「实施详情」裸单时亦暂停退回 `@Tech-Lead`）。

## [2.3.0] - 2026-12-20

### Added
- **拆分原 `QA-Ops` 为独立的 `@Ops` 与 `@QA` 双角色，升级为 5 角色 × 4 平台 = 20 个插件包矩阵（`Solo` / `TechLead` / `Developer` / `Ops` / `QA`）**：
  - 新增专职运维部署角色插件 **`gzdc-sdlc-Ops-{antigravity,claude,codex,qwen}`**（`gzdc-sdlc-ops-*`）与测试审查角色插件 **`gzdc-sdlc-QA-{antigravity,claude,codex,qwen}`**（`gzdc-sdlc-qa-*`），建立 `Developer 提测 -> Ops 检查 DB 存量影响并部署 Dev -> QA 审查实测 -> Ops 按指令部署 UAT/Prd -> QA 执行 Smoke Test -> Tech-Lead 归档收口` 标准协同链路（`solo` 单兵模式同步内置完全同构闭环）。
  - 新增 **`gzdc-sdlc-ops` 技能**：在部署前只读对比 `delta/{x.y.z}/`（`01_DDL` / `02_Seed` / `03_Data`）与目标环境数据库真实存量数据，检查是否需要补充或修正 `03_Data` 迁移脚本；`local`、`dev`、`uat` 免确认自动部署（若需补 `03_Data` 或部署脚本报错，不建 Sprint 任务直接通知 `@Developer` 修复，`@Developer` 连续修改 2 次仍未通过则中断部署并通知人类 PO）；`prd` 生产环境部署强制要求人类 PO 显式确认（若 `prd` 部署前发现存量数据仍需补 `03_Data` 迁移或部署报错，立即中断并通知 PO 决策）。

### Changed
- **重构 `gzdc-sdlc-qa` 为「不出冗余报告、缺陷直落 Sprint」闭环，并升级 Scrum 状态为 7 态（`📥 待排期` / `⚪ 待开始` / `🟡 进行中` / `🔵 待验收` / `❌ 未通过` / `✅ 通过` / `🟢 已上线`）**：
  - `@QA`（及 `solo` 验收阶段）取消输出长篇二合一验收报告：无问题直接置为 `✅ 通过`；发现问题直接在活跃 `sprint{x.y.z}`（本地文件或 Outline MCP）新增 `🐛 缺陷` 任务——严重缺陷（影响功能使用、业务流转、数据正确性或安全）将原被测任务置为 `❌ 未通过`，小问题将原被测任务置为 `✅ 通过`。
  - `Dev` 与 `UAT` 阶段新增的严重及轻微 `🐛 缺陷` 任务均自动派给 `@Developer` 在本迭代立即修复（修复严重缺陷重提时将 `🐛 缺陷` 单与原 `❌ 未通过` 任务一并置回 `🔵 待验收`）；`Prd` Smoke Test 严格限定为无损只读检查，若发现异常录入 `🐛 缺陷` 单后立即通知人类 PO 决策（回滚或热修）。
- **扩展五角色 Hook 硬门禁与 `UAT` 环境免确认放行**：
  - `_sdlc_utils.py`、`guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 新增 `ops` 与 `qa` 细粒度隔离：`ops` 对仓库内全部业务代码与 `_sdlc/` 文件 100% 硬门禁只读（仅允许写本机 CLI 配置目录与 `/tmp/`），同时保留 `solo` 与 `ops` 对 `prd` 部署的确认门禁并硬 `deny` `tech-lead` / `developer` / `qa` 执行 `prd` 部署；放行 `_sdlc/deploy/infra/uat/` 编排与 K8s `uat` 测试命名空间常规重建。

### Removed
- 移除旧合并角色目录 `gzdc-sdlc-QA-Ops-{antigravity,claude,codex,qwen}`（由 `gzdc-sdlc-Ops-*` 与 `gzdc-sdlc-QA-*` 完全接替）。

## [2.2.6] - 2026-12-19

### Fixed
- **消除 `solo` 与 `@Developer` 合并清理 `.WorkTree` 时使用 Shell 变量（如 `WT=...` + `rm -rf "$WT/..."` / `git worktree remove "$WT"`）触发确认弹窗或 Codex 误拒的缺陷**：
  - `guard-dangerous-cmd.py` 新增基于静态单赋值（SSA）与引号感知的 Shell 变量解析器（`expand_static_shell_vars`），自动展开顶层明确静态路径变量（`$WT` / `${WT}`），同时对动态命令替换（`$(...)`）、未知环境变量及条件分支重赋值保持污染隔离，确保清理 Worktree 目录及其中临时构建产物、`cd "$WT" && git reset --hard / git clean -fd` 以及在 Worktree 内重构源码子目录全程零弹窗直通，且同步封堵通过变量间接写入 `full/` 或 `frozenPaths` 的绕过路径。
  - `_sdlc_utils.py` 与 `guard-dangerous-cmd.py` 联动解析 `_sdlc/manifest.json` 自定义 `git.worktreeRoot`（及大小写不敏感 `.worktree`），支持在 Worktree 尚未落盘创建前精准映射相对路径执行角色门禁，并补齐对 `@Tech-Lead` 与 `@QA-Ops` 执行 `git worktree add/remove/move` 的四端硬门禁拦截（保留全角色 `git worktree list` 只读核查）。

## [2.2.5] - 2026-12-19

### Fixed
- **修复 `2>&1` / 日志重定向导致只读访问或执行 `full/` 基线被误报为“写入篡改基线”的缺陷**：
  - `guard-dangerous-cmd.py` 改为带引号感知与 `cd` 目录追踪的真实写入目标识别（仅当 `full/` 本身作为 `>` / `>>`、`tee`、`cp`/`mv`、`rm`、`dd of=`、`sed -i` 或内联脚本文件写目标时才触发保护），彻底消除本地/测试部署执行 `psql -f .../full/... 2>&1`、`kubectl apply -f .../full/ > /tmp/deploy.log` 等常规命令的误拦截。

### Changed
- **`solo` 与研发测试期 Hook 危险动作精准降噪（守住生产红线，零误伤日常编码与 `local/dev` 部署）**：
  - **SQL 门禁语义分级与本地开发库放行**：采用引号感知的管道与 Heredoc 解析，自动豁免 `rg`/`grep`/`git log`/`git diff` 等代码检索及非管道 `cat/tee << 'EOF' > delta/...sql` 增量脚本写入；对明确连接本机开发测试库（`-h localhost` / `127.0.0.1` / `::1`、本地 `sqlite3`、非生产容器 `docker exec` 或 `local/dev` `docker compose exec`）的 `DROP TABLE`、`TRUNCATE` 与 `DROP INDEX/VIEW/...` 自动放行（未指明本机/远端库以及任何环境的 `DROP DATABASE / SCHEMA` 仍严格拦截）。
  - **本地/测试环境（`local` / `dev`）部署与 `prd` 只读校验松绑**：放行显式指向 `local/dev` 编排的 `docker compose down -v`；将 K8s 测试命名空间匹配扩展为支持项目前后缀（如 `-n myapp-dev`、`-n gzdc-test-01`、`-n *-staging`）并放行常规应用工作负载与 `-f _sdlc/deploy/infra/{local,dev}/...` 删除重建；豁免 `prd` 脚本 `bash -n` 语法校验与 `kubectl` / `helm` / `docker compose --dry-run`。
  - **`rm` 清理与 `solo` 源码重构优化**：`check_dangerous_rm` 新增追踪前置 `cd` 目录切换，扩充 `.venv`/`venv`/`vendor`/`.gradle`/`Pods` 等开发目录白名单并支持白名单与 `/tmp/<subdir>/*` 子路径通配符（如 `rm -rf dist/*`）及 `../.WorkTree/<repo>` 清理；在 `solo` 模式下放行活跃业务源码具体子目录重构删除（仍严格保护工作区根、已声明子项目根、顶层通配符、`.git`、`_sdlc/` 与 `frozenPaths`）。
  - **首次创建 `full/` 全量基线免弹窗**：`guard-sdlc-paths.py` 允许 `solo` 与 `@Tech-Lead` 在初始化或老项目接入时免弹窗新建尚不存在的真实 `full/` 基线文件（文件落盘后研发期修改仍受基线保护，`@Developer` / `@QA-Ops` 保持硬 `deny`）。

## [2.2.4] - 2026-12-18

### Changed
- **`@QA-Ops` Workspace 扩展自助装配放行与门禁防篡改加固**：
  - 允许 `@QA-Ops` 在项目级 CLI 隐藏配置目录（`.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json`）自助安装与维护所需的测试环境 MCP、Skill 及本地 Rule，支持多机器人群聊下 `@QA-Ops` 对话式自助装配。
  - 新增门禁与角色锚点防绕过保护：对所有非 `solo` 角色（`tech-lead`、`developer`、`qa-ops`）硬门禁拦截修改 `.role.*.md` 角色身份锚点、`hooks.json` 及已安装的 `gzdc-sdlc*` 门禁脚本（`guard-sdlc-paths.py`、`guard-dangerous-cmd.py`、`_sdlc_utils.py`、`session-context.py`）。

## [2.2.3] - 2026-12-18

### Added
- **四端角色越权硬门禁（`hard_deny=True`）与无头上线归档锁（`_sdlc/.archive-lock`）**：
  - 角色边界越权、`_ref.md` 脑裂双写，以及 `@Developer` / `@QA-Ops` 触碰 `full/` 基线、冻结目录、强推共享分支或执行 `prd` 生产部署在 Antigravity、Claude Code、Codex、Qwen Code 四端均强制硬 `deny`。
  - `solo` 与 `@Tech-Lead` 获批正式上线执行 `gzdc-sdlc-archive` 合流 `full/` 时，支持临时写入匹配当前版本号的 `_sdlc/.archive-lock` 免弹窗合流并在合流后即刻删除。
- **HTML 原型预览 Web Server（`designPreview`）前置询问与自动覆盖同步**：
  - 初始化及会话启动未配置 `designPreview` 时前置询问用户（支持 `remote` 远程 IP+目录、`local` 本机目录或 `none`），每次原型产出后自动覆盖拷贝至 `<WebServer目录>/<subproject>/`，确保多端/飞书协作下人类 PO 随时可在线预览原型。

### Changed
- **分角色人机把关与全自动研发/验收流水线调优**：
  - **`@Tech-Lead` 架构文档放行与前置对齐强化**：新增允许维护 `doc/**`、`docs/**`、`README*.md`、`CHANGELOG.md`、`AGENTS.md`、`CLAUDE.md`；Git 基准分支检测自动给出推荐分支（优先 `dev`/`develop`）请用户确认；拟定的技术方案与实施方案必须先给 PO 确认防返工；HTML 原型对「原功能改动或原功能内新增常规 CRUD」做完同步并告知用户预览地址后直接往下推进，对「新增独立页面 / 大改版 / 复杂 `flow-*.html`」等待用户确认。
  - **`@Developer` 与 `@QA-Ops` 职责定界与自动化松绑**：明确 `_sdlc/deploy/infra/` 部署脚本由 `@Developer` 开发维护，`@QA-Ops` 严格只读执行部署脚本（部署脚本缺陷一并打回 `@Developer` 修复）；为 `@QA-Ops` 放行独立黑盒验收测试与报告目录（`e2e/`、`qa/`、`tests/{e2e,qa}/`、`playwright/`、`cypress/`、`test-results/`、`.qa/`）；`gzdc-sdlc-archive` 在未配置 `git remote` 时自动完成本地归档收口。
  - **`guard-dangerous-cmd.py` 高危命令精准分级与 `prd` 生产部署强制确认**：自动剥离 `-m` / 非管道 `echo` 文本参数防撞词误报；放行常规构建缓存目录 `rm -rf`、单文件 `rm -f`、`../.WorkTree/<repo>/<task>` 清理、常规容器重建 `docker rm -f / rmi`、测试命名空间 `kubectl delete pod -n dev/test/...`、幂等 `DROP INDEX/VIEW/... IF EXISTS` 及 `.WorkTree` 内 `git clean -fd / reset --hard`；对 `prd` 生产环境部署执行全局要求用户显式确认（对 `@Developer` / `@QA-Ops` 硬 `deny`）。
  - **`QA-Ops` 角色命名全局统一**：将原 `gzdc-sdlc-QaOps-{antigravity,claude,codex,qwen}` 目录、清单 ID（`gzdc-sdlc-qa-ops-*`）、显示名称 `GZDC SDLC (QA-Ops)` 与门禁提示统一规范为 `QA-Ops` / `qa-ops`（保留环境变量 `qaops` 别名兼容），并修复 Antigravity 子智能体 `tools` 清单声明。

## [2.2.2] - 2026-12-17

### Added
- **Git 开发基准分支、`{x.y.z}` 版本分支与项目同级 `../.WorkTree` 任务隔离工作流（按角色与跨服务器分权）**：
  - **启动/初始化自动检测与确认**：`session-context.py` 与 `gzdc-sdlc-init` 自动只读检测本地 Git 仓库状态（无 Git → 询问是否 `git init` 及切开发分支，或选不启用 Git 记 `git.enabled: false` 仅本地修改；单分支 → 询问是否切新开发分支；多分支 → 询问选定 `devBranch`），由 `solo` 或 `@Tech-Lead` 持久化至 `_sdlc/manifest.json` 与 `_sdlc/README.md`（`@Developer` / `@QA-Ops` 未配置时自动暂停等待 `@Tech-Lead` 初始化，不触犯写门禁）。
  - **Sprint 版本分支与 `.WorkTree` 任务隔离**：启用 Git 时，新 Sprint 从 `devBranch` 切出纯数字 `{x.y.z}` 版本分支；`solo` 与 `@Developer` 统一在本机项目根目录同级创建 `../.WorkTree/<repo>/<TaskID>` 独立开发各 Task，完成后合并回本机 `{x.y.z}` 并立即删除对应 worktree 与临时分支。
  - **Sprint 归档 Git 合流闭环（`gzdc-sdlc-archive` + `gzdc-release-gatekeeper`）**：确认上线收口后，自动将 `{x.y.z}` 版本分支 `merge` 回 `devBranch`、打上纯数字 `{x.y.z}` Tag、推送本地 `devBranch`（及 Tag）至远端对应开发分支，全部成功后安全删除本地 `{x.y.z}` 分支。
  - **跨服务器多角色防卡旧分支与同级 `.WorkTree` 安全门禁加固**：`@Developer` 与 `@QA-Ops` 开工前先 `git fetch` 并同步 `devBranch` 获取最新 `currentVersion`（顺手清理本机已归档旧分支）再检出 `origin/{x.y.z}`；`guard-dangerous-cmd.py` 新增跨目录回溯识别同级 `../.WorkTree`，杜绝从主工作区通过 Shell 绕过冻结目录、`full/` 基线或角色写隔离。

### Changed
- **Scrum 升级为固定 8 列表格与 4 态条目分类（`✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`）**：
  - 本地 `_sdlc/scrum/{backlog.md, sprint{x.y.z}.md}` 与远端 Outline 页面统一新增第 2 列**「类型」**（`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`），支持精准区分新功能需求（`✨ 需求`）、功能/回归故障（`🐛 缺陷`）、重构/工程技术债（`🔧 优化`）及网络安全/业务安全加固（`🛡️ 安全`）。
  - 第 8 列**「实施详情」**引入按类型差异化的 4 段式模板：`✨ 需求`/`🔧 优化` 保持原型-契约-落点-验证结构；`🐛 缺陷` 采用复现-根因-修复影响面-回归验证结构（默认免出原型）；`🛡️ 安全` 采用风险威胁面-脱敏触发路径-加固与权限边界-正负向安全验证结构。
  - `gzdc-sdlc-qa` 与 `gzdc-deliverable-auditor` 同步升级：明确当前迭代提测未过直接原单退回 `🟡 进行中`（不重复建 Bug），存量故障/安全隐患新建独立 `🐛 缺陷` / `🛡️ 安全` 条目，且对 `🛡️ 安全` 条目强制执行正向业务可用性与负向越权/攻击拦截双重实测。
- **前端 HTML 原型「按改动幅度与明确度分级确认」机制（`gzdc-sdlc-design` + `gzdc-sdlc-scrum`）**：
  - 坚持「原型必先行同步更新防腐化，确认按轻重分两级」：对于**既有页面内的局部小改**（布局/间距/文案调整、UI 缺陷修复、增删改含义明确的常规字段/按钮）且用户需求明确无歧义时，同步更新 `index.html` 后直接进入编码/派单，不再暂停打断用户等待二次确认；仅在**全新功能或新增页面、既有页面大幅改版/主交互重构、需新增/变更 `flow-<topic>.html` 高复杂流程图、或交互需求存在留白**时，才暂停请用户预览确认后再写业务代码。

## [2.2.1] - 2026-12-17

### Changed
- **原型「存量功能基线先行补齐」硬标准（`AIP-S2.2.1-001`）**：升级 `gzdc-sdlc-design`、`rules/AGENTS.md`、`gzdc-sdlc-scrum` 与 `gzdc-deliverable-auditor`，要求产出或更新 `_sdlc/design/<subproject>/index.html` 时若尚未覆盖所属存量功能模块，必须先从源码 1:1 逆向还原补齐整个功能模块的完整存量基线原型，再叠加本次增量交互，杜绝脱离页面上下文的孤立弹窗或残缺片段原型。
- **`flow-<topic>.html` 通用拓扑复杂度准入准则（默认免出）与上下文就近挂载规范（`AIP-S2.2.1-002`）**：
  - 确立以执行拓扑复杂度为准绳的**默认免出**机制：单向线性序列、浅层确定性分流、同步请求-响应闭环及常规 CRUD/UI/技术重构一律免出独立流程图；仅在深层嵌套决策拓扑（≥ 2 层条件耦合）、含逆向环路的非线性状态机、异步时序解耦编排或高敏一致性/并发控制链路时产出。
  - 确立流程图入口**功能单元就近内聚**与**全局壳层严格隔离**空间规范：流程图链接必须内聚挂载于所属具体业务功能单元的局部视图容器内（严禁堆放至全局顶部导航栏、主菜单或全局原型辅助控制条等应用级全局壳层），且返回入口须携带对应视图路由标识或定位锚点实现原位双向回跳。
  - `gzdc-deliverable-auditor` 同步升级为双向合规审计：既拦截低复杂度免出场景的冗余流程图，也拦截必出场景将流程图入口违规堆放在全局壳层的行为。

## [2.2.0] - 2026-12-16

### Added
- **新增 Qwen Code 平台原生支持**：`scripts/build_targets.py` 与 Python Hooks 新增 `--host qwen` 支持，输出带 `qwen-extension.json`（含 `${extensionPath}` 生命周期 Hooks）、只读工具隔离 Subagents 与 `.qwen/settings.json` Outline MCP 指引的 `gzdc-sdlc-qwen` 扩展包。
- **新增 1 Human PO + 3 Agents 团队角色隔离插件矩阵（共 4 角色 × 4 平台 = 16 个构建包）**：
  - `gzdc-sdlc-TechLead-{antigravity,claude,codex,qwen}`：`@Tech-Lead`（PM + 架构师）专用，Hook 硬门禁禁止直接修改业务源码与单测。
  - `gzdc-sdlc-Developer-{antigravity,claude,codex,qwen}`：`@Developer`（开发 + 自测）专用，Hook 禁止篡改 `_sdlc/design/` 原型、项目基线及 `prd` 生产部署，提测推进至 `🔵 待验收`。
  - `gzdc-sdlc-QaOps-{antigravity,claude,codex,qwen}`：`@QA-Ops`（独立审查 + 测试服实测）专用，Hook 全局锁定业务代码、原型与部署脚本只读（仅允许更新 `sprint{x.y.z}.md` 验收状态），彻底落实运动员/裁判员物理隔离。
  - 所有角色内置串行 `git pull -> 执行职责 -> git commit & git push` 接力规范，并支持 `GZDC_SDLC_ROLE` 环境变量动态覆盖。
- **Scrum 六态流转与 `gzdc-sdlc-qa` 验收技能**：Sprint 任务状态新增 `🔵 待验收` 提测交接态；新增 `gzdc-sdlc-qa` 独立 `git diff` 审查、测试服部署实测与「二合一验收报告」标准作业流程。
- 更新 `.claude-plugin/marketplace.json`、`.agents/plugins/marketplace.json` 与根目录 `README.md` 四端四角色双源安装指南。

## [2.1.0] - 2026-12-16

### Added
- **原生多平台三端支持**：新增共享核心 `core/gzdc-sdlc/` 与零依赖构建器 `scripts/build_targets.py`，统一输出三个独立目标插件目录：
  - `gzdc-sdlc-antigravity`：面向 Antigravity 的完整插件包。
  - `gzdc-sdlc-claude`：面向 Claude Code 的标准插件包（含根目录 `.claude-plugin/marketplace.json` 支持 `/plugin marketplace add` 一键安装、`hooks/hooks.json` 与只读工具隔离 Subagents）。
  - `gzdc-sdlc-codex`：面向 OpenAI Codex CLI / Desktop 的插件包（含 `.codex-plugin/plugin.json`、原生 `.toml` 自定义 Subagents、`apply_patch` 补丁路径解析保护及一键安装/卸载脚本 `install.py`）。
- **多端协议自适应 Python Hooks**：`session-context.py`、`guard-sdlc-paths.py`、`guard-dangerous-cmd.py` 现支持 `--host antigravity|claude|codex`，并在 Claude Code 与 Codex 的含 `_sdlc/` 工作区启动时按需动态注入 7 条核心铁律（非 `_sdlc/` 项目零规则冗余）。
- 扩充 `tests/test_hooks.py` 与 GitHub Actions CI，覆盖三端 Hook 协议、构建同步检查（`--check`）、TOML 语法校验及 Codex 安装器无损合并测试。

### Removed
- 移除旧版单平台 `gzdc-sdlc/` 目录，统一由 `gzdc-sdlc-antigravity/`、`gzdc-sdlc-claude/`、`gzdc-sdlc-codex/` 替代。

## [2.0.0] - 2026-12-16

### Added
- 开源发布 `jw-ai-plugins` 仓库与 `gzdc-sdlc` v2.0.0 插件（四层协同架构、Scrum 本地/Outline 双后端、存量老项目双模接入与零依赖 Python Hook 安全门禁）。
