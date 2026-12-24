# 01 - 四层核心组件逐项详解 (v2.6 · Qwen Code · @Tech-Lead 技术 Leader 版 · tech-lead)

本文档为 `gzdc-sdlc-TechLead-qwen` 插件内部 **Rules（8 条铁律 + 角色边界）**、**Skills（按角色裁剪的 SOP 技能）**、**Subagents（专职子智能体）** 和 **Hooks（4 个同步脚本，支持四端协议与六角色门禁）** 的唯一详细参考。

---

## 一、常驻全局铁律层（`rules/AGENTS.md`）

- **按需激活边界**：仅当工作区存在 `_sdlc/` 时 8 条铁律生效；无 `_sdlc/` 时完全静默待命。
- **8 条铁律**：① 极简三域与 `_ref.md` 防脑裂 → ② `_sdlc/README.md` 唯一事实源与 `inactive` 冻结避让 → ③ 按角色分权的 Git 开发分支（`devBranch` / `git.enabled: false` 纯本地降级）、Sprint 纯数字 `{x.y.z}` 版本分支与项目同级 `../.WorkTree` 严格零重叠分波并行（`gzdc-task-coder`）或单树任务隔离开发合并清理 → ④ Task-First 4 态类型分类、9 列波次看板（含 `依赖/波次` 列，向下兼容 8 列）锁死纯净「实施详情」与 15 态角色+环境显式流转（`✅ QA通过({env})` / `❌ QA未通过({env})`，纯数字 `{x.y.z}` 十进制进位） → ⑤ `file://` 完整功能基线 1:1 产品保真 HTML 原型（原型额外辅助控件与默认免出流程图入口统一隔离于真实页面正上方双重标注顶栏，按改动幅度分级确认） → ⑥ DB/Infra 双轨红线（研发期禁改 `full/`、禁建空文件） → ⑦ 正式上线收口闭环（合流 `full/`、迁出延期任务再归档、建下个迭代、合并 `{x.y.z}` 回 `devBranch` 打 Tag 推送远端并删本地 `{x.y.z}` 分支） → ⑧ 高危操作审批、机密脱敏与 Subagent 把关。

---

## 二、标准作业程序层（`skills/` — 核心 SOP 技能全集，角色版按职责裁剪打包）

| Skill / 命令 | 打包角色 | 核心职责 |
| :--- | :--- | :--- |
| **`gzdc-sdlc-init`** | `solo`, `tech-lead` | 自动扫描代码识别子项目、`has_ui`、数据库实例与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问自动初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、本机 Web Server 目录（`targetDir`）与域名前缀（`domainPrefix`）、实际拥有环境与对应 IP、Scrum 托管方式；老项目交 `gzdc-project-onboarder` 统一迁入 `_sdlc/` 并汇报 `原路径 -> _sdlc 新路径` 清单 |
| **`gzdc-sdlc-migrate-outline`** | `solo`, `tech-lead` | `/gzdc-sdlc-migrate-outline`：将本地 `_sdlc/scrum/` 全量页面无损迁入 Outline MCP，核验一致后清理本地旧文件并切换为 `_sdlc/scrum/_ref.md` |
| **`gzdc-sdlc-scrum`** | `solo`, `tech-lead`, `developer`, `ba` | 本地 `_sdlc/scrum/` 与 Outline MCP 双后端管理；支持可选 `@BA` 前置需求采集（进 Sprint 置 `📝 待TL设计`、进 Backlog 置 `📥 待排期`）与 `@Tech-Lead` 前置锁死差异化纯净「实施详情」（顺手标注 `依赖/波次` 前置依赖），驱动 15 态全链路角色+环境显式流转；启用 Git 时从 `devBranch` 切出 `{x.y.z}` 分支，`solo`/`@Developer` 单任务直通、多任务按「严格零重叠分波」同次写表并并发唤起 `gzdc-task-coder` 在各自 `../.WorkTree` 并行开发，串行合并回 `{x.y.z}` 删除 worktree 后统一跑 1 次全量测试构建门禁 |
| **`gzdc-sdlc-design`** | `solo`, `tech-lead` | `_sdlc/design/<subproject>/` 实行「存量完整功能基线先行补齐 + 1:1 产品保真增量叠加」维护 `file://` 直开 `index.html`（凡情景切换/重置/预设/异步模拟及默认免出的 `flow-*.html` 入口一律按需收敛于真实页面正上方的 `data-prototype-only="true"` 双重标注顶栏并支持原位回跳，真实产品区零原型污染），自动覆盖拷贝至本机 Web Server 目录 `<targetDir>/<subproject>/` 并拼接 `<domainPrefix>/<subproject>/index.html` 网址直接发给 PO（原功能小改/加 CRUD 告知网址直通，新页面/大幅改版/复杂流程图请 PO 预览确认） |
| **`gzdc-sdlc-db`** | `solo`, `developer` | `_sdlc/deploy/db/<db_id>/{full,delta/{x.y.z}}` 双轨管理（`01_DDL` / 通用或分环境 `02_Seed` / `03_Data` 存量迁移修补脚本，无库项目自动跳过） |
| **`gzdc-sdlc-infra`** | `solo`, `developer` | `_sdlc/deploy/infra/{dockerfiles, <env>}` 基础设施归口（`<env>` 按项目实际拥有的 `local/dev/test/uat/prd` 环境组合创建），生产环境按需启用 `full/` + `delta/{x.y.z}/` |
| **`gzdc-sdlc-ops`** | `solo`, `ops` | 多环境（`local` / `dev` / `test` / `uat` 统一免确认自动部署，仅 `prd` 必经 `pre-release` + `⏳ 待PO批准上线` 人类 PO 显式确认）只读部署执行与目标库真实存量数据影响核查：非生产环境发现需补/修 `03_Data` 或部署报错时不建新单、直接将原任务置为 `🔧 待Dev修复` 打回 `@Developer`（连续修改 2 次未通过置为 `⚠️ 待PO裁决` 中断通知 PO）；`prd` 发现需补迁移或报错立即置为 `⚠️ 待PO裁决` 中断通知 PO；部署 `{env}` 就绪后置为 `🔵 待QA验收({env})` 转交 `@QA` |
| **`gzdc-sdlc-qa`** | `solo`, `qa` | 在已部署的非生产环境（`local / dev / test / uat`）统一对 `🔵 待QA验收({env})` 执行 `git diff devBranch...{x.y.z}` 独立审查 + 功能/接口/安全正负向实测（及跨环境晋级回归），在 `Prd` 执行严格无损只读 Smoke Test；不出冗余验收报告，有问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 自动派 `@Developer`，`Prd` 置 `⚠️ 待PO裁决` 立即通知 PO；严重缺陷将原任务标为 `❌ QA未通过({env})`，小问题将原任务标为 `✅ QA通过({env})`） |
| **`gzdc-sdlc-archive`** | `solo`, `tech-lead` | 正式上线收口闭环：DB 与双轨 Infra 合流 `full/` → 迁出延期任务并归档 `sprint{x.y.z}` → 创建 `sprint{next}` 同步版本号 →（`git.enabled: true` 时）将 `{x.y.z}` 合并回 `devBranch`、打 `{x.y.z}` Tag、推送远端 `devBranch` 与 `refs/tags/{x.y.z}` 并删除本地与远端 `{x.y.z}` 临时版本分支 |

---

## 三、专职子智能体层（`agents/` — 4 个独立角色，按角色最小权限裁剪打包）

| 子智能体名称 | 角色定位 | 工具权限 | 核心职责 |
| :--- | :--- | :--- | :--- |
| **`gzdc-project-onboarder`** | 已有项目两阶段接入管家（`solo`, `tech-lead`） | `read_file`, `write_file`, `edit`, `glob`, `grep_search`, `run_shell_command` 及 `outline` MCP | `discover` 只读盘点子项目/数据库/存量资产与全仓引用链路；`apply` 将存量 SQL/部署脚本/静态原型统一物理迁入 `_sdlc/`、同步全仓路径引用并返回 `原路径 -> _sdlc 新路径` 迁移对照清单，同时支持本地/Outline Scrum 落地 |
| **`gzdc-task-coder`** | 单任务 Worktree 并行编码员（`solo`, `developer`） | `read_file`, `write_file`, `edit`, `glob`, `grep_search`, `run_shell_command`（`disallowedTools` 禁用嵌套 `task` 与 `outline` MCP） | 在主控预先创建的单一 `../.WorkTree/<repo>/<TaskID>`（`task/<TaskID>` 分支）内严格遵守同波 `SiblingReservedFiles` 禁改文件围栏完成编码、定向单测与本地 commit（禁调 `outline` MCP、禁操作主仓/merge/push、禁套娃起子智能体） |
| **`gzdc-deliverable-auditor`** | 交付物只读审计员 | `read_file`, `glob`, `grep_search`, `run_shell_command` 及 `outline` MCP（通过 `disallowedTools` 禁用写文件工具） | 只读核验 `README.md` ↔ `manifest.json` 一致性、冻结端隔离、Task-First Scrum（本地或 Outline MCP 只读 `fetch`）、`file://` HTML 原型基线完整性与 1:1 产品保真顶栏隔离（改动模块混入原型辅助判 Blocker、历史模块记 Warning）及流程图拓扑准入双向合规、DB/Infra 双轨（`databases=none` 自动免检 DB） |
| **`gzdc-release-gatekeeper`** | 发版双模式只读守门官 | `read_file`, `glob`, `grep_search`, `run_shell_command` 及 `outline` MCP（通过 `disallowedTools` 禁用写文件工具） | `pre-release`（`GO/NO-GO`）+ `post-release`（`ARCHIVE PASS/INCOMPLETE`，验证合流、归档无残留延期任务、本地或 Outline 归档与下一版本双源同步） |

---

## 四、同步硬门禁与会话感知层（Hooks + `scripts/`，统一 `python3 -B` 零字节码污染）

- **`_sdlc_utils.py`**：多工作区遍历、向上回溯定位 `_sdlc/`（原生兼容项目同级 `../.WorkTree/<repo>/<TaskID>` 工作树）、极简 `manifest.json` 加载、只读 Git 仓库/分支检测（`inspect_git_repo`）、带缓存通配符正则匹配，以及多平台 Hook I/O 协议适配。
- **`session-context.py` (`SessionStart`)**：无 `_sdlc/` 时提示静默待命；有 `_sdlc/` 时注入当前基准版本、活跃/冻结子项目、活跃迭代状态及**按角色分权的 Git/Worktree 状态引导**（未配置 `git` 时仅引导 `solo`/`@Tech-Lead` 询问用户并落盘，对 `@Developer`/`@Ops`/`@QA` 提示等待 `@Tech-Lead` 初始化，避免触犯角色写门禁）。
- **`guard-sdlc-paths.py` (`PreToolUse` — 读写、补丁与搜索工具)**：
  - `--mode read`：拦截对 `frozenPaths` 冻结子项目的读取与检索（主工作区与 `../.WorkTree` 内同等生效）；
  - `--mode write`：拦截写入冻结子项目、拦截在含 `_ref.md`（`external_ref` 或 `outline`）目录内双写实体文件、保护内外部已存在的 `deploy/**/full/`（`solo`/`tech-lead` 首次新建尚不存在的 `full/` 基线文件或仅含注释头的占位文件自动免弹窗放行）；
  - **六角色写隔离（`--role` / `GZDC_SDLC_ROLE`）**：`tech-lead` 允许维护 `_sdlc/`、`doc/`、`README*.md` 与 MCP 配置，禁止写业务源码/单测；`developer` 禁止篡改 `_sdlc/{README.md,manifest.json,design/**}` 及归档/路线图；`ops` 对仓库内全部业务源码、原型与 `deploy/` 脚本 100% 强制只读（仅允许更新活跃 `sprint*.md` 状态列、在 `.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json` 配置本机 CLI/MCP 及写系统 `/tmp/`）；`qa` 对业务源码、开发单测、`design/`、`deploy/` 全局强制只读（仅允许更新 `sprint*.md` 状态与新增 `🐛 缺陷` 任务、在 `e2e/`、`qa/`、`tests/{e2e,qa}/`、`playwright/`、`test-results/`、`.qa/`、`/tmp/` 写独立黑盒测试脚本，以及在本机 CLI 配置目录装配 MCP/Skill/Rule）；可选角色 `ba` 对业务源码、单测、`design/` 原型、`deploy/` 脚本及 `manifest.json` 全局强制只读（仅允许更新活跃 `sprint*.md` 与 `backlog.md` 采集需求、配本机 CLI 目录与写 `/tmp/`）；所有非 `solo` 角色严禁篡改 `.role.*.md` 角色锚点、`hooks.json` 与 `gzdc-sdlc*` 门禁脚本自身。
- **`guard-dangerous-cmd.py` (`PreToolUse` — `run_shell_command`)**：
  - **仅在已启用 `_sdlc/` 的工作区激活**（非 `_sdlc/` 仓库完全静默放行）；
  - **精准命令分级（免误伤自动化）**：自动剥离 `git commit -m`、单纯 `echo` 及非管道 `cat/tee <<EOF` 写文件文本防撞词，豁免 `rg/grep/git log/git diff` 等纯代码检索；放行常规构建与环境缓存清理（`rm -rf dist/*/.venv/build/.next/node_modules/...`、`rm -f`、`../.WorkTree/<repo>[/<task>]` 及 `solo` 模式下的活跃业务子目录重构删除）、非生产编排卷重建（`local/dev/uat` 的 `docker compose down -v`）与容器清理（`docker rm -f / rmi`）、测试命名空间（`-n *dev/*test/*uat/*staging/...`）常规 K8s 资源重建、明确指向本机（`localhost/127.0.0.1`/本地 SQLite/非生产容器 `docker exec`）开发测试库的 `DROP TABLE / TRUNCATE`、幂等非表对象删除（`DROP INDEX/VIEW/... IF EXISTS`）、`prd` 脚本 `bash -n` 语法检查与 `--dry-run` 校验，以及 `.WorkTree` 内 `git clean -fd / reset --hard`；对删根/删子项目根/删 `_sdlc` 与 `.git` 的 `rm -rf`、非测试编排删数据卷 `docker volume rm / compose down -v`、远端或未指明本机的 `DROP TABLE/DATABASE/SCHEMA` 与 `TRUNCATE`（以及任何环境的 `DROP DATABASE/SCHEMA`）、主工作区 `git reset --hard / clean -f` 及 **`_sdlc/deploy/infra/prd` 生产部署真实执行** 严格拦截（`tech-lead`/`developer`/`qa` 执行 `prd` 部署以及 `developer`/`ops`/`qa` 强推共享分支直接硬 `deny`，`solo`/`ops` 执行 `prd` 部署强制请用户确认）；
  - **防主仓与同级 `.WorkTree` Shell 绕过（精准写目标识别）**：结合 `cwd`、`cd` 目录追踪与 `walk_up_for_sdlc` 检测 Shell 命令是否触碰 `frozenPaths`，并仅针对真实写入目标（重定向 `>`、`tee`、`cp`/`mv`、`rm`、`dd of=`、`sed -i` 等，杜绝 `2>&1` 或只读读取/执行 `full/` 误报）拦截写入 `full/` 基线或越过当前角色写边界。
