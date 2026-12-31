# GZDC SDLC — OpenAI Codex 版 (`gzdc-sdlc-codex` · `gzdc-sdlc-codex` v2.10.7)

面向 **OpenAI Codex** 的单人全栈（`solo`）极简研发全生命周期治理（SDLC）插件，统一 **产品原型、迭代管理、部署管理、验收测试（`_sdlc/test/`）** 四大标准。

---

## 一、角色职责与硬门禁边界

## 当前角色定位：单兵全栈模式（`solo`）

- 适用于 **1 名开发者 + AI 全流程辅助开发**（支持本机 `local` 与远端环境，与多角色保持完全同构 15 态闭环，零多机器人平台噪音）：
  1. **规划、唯一事实源与全功能同壳模块化原型全量前置确认**：以 `_sdlc/manifest.json` 为唯一 Golden Source（修改后跑 `scripts/render-sdlc-readme.py` 重绘 `_sdlc/README.md`，免同时读两份文件），确认 `devBranch`；在改码前先行维护 1:1 产品保真离线纯 HTML/CSS/JS 源码原型（子项目全部功能集成在同一产品导航外壳内，按 SPA `pages/*.js` 或多页共享 `shell.js` 模块化拆分，禁编译 bundle 与孤立无外壳页，整目录同步预览目录并发统一主入口 `index.html` + 产品内点击路径；**无论原型改动大小一律先置 `👀 待PO确认` 停下请用户确认原型与方案，严禁小改免打断直通**），获确认后锁死完整 4 段式「实施详情」列（置 `⚪ 待Dev开发`；超 15 单时温和提示封版归档）。
  2. **按波并发阈值开发**：从 `devBranch` 切出 `{x.y.z}` 分支——单任务或严格零重叠拆波后当波仅 1 单（`len == 1`）直接在 `{x.y.z}` 热上下文直通完成；**仅当同一波次内实际并发零重叠任务 `>= 2` 时**建 `../.WorkTree` 并发唤起 `gzdc-task-coder`，串行合并即删 worktree，统一跑 1 次全量测试构建 + `scripts/audit-sdlc.py --mode deliverable` 秒级门禁后短前缀置为 `🚀 待Ops部署`。
  3. **部署、去重增量验收与归档**：按 `gzdc-sdlc-ops` 部署 `{env}`（非生产免确认自动部署，`prd` 经用户确认后部署，就绪置 `🔵 待QA验收({env})`；遇到外置配置/凭证缺失或鉴权失败时 0 盲试即刻置 `⚠️ 待PO裁决` 请用户补齐，不交互卡死、不猜弱口令）；按 `gzdc-sdlc-qa` 免重跑 `audit-sdlc.py`/本地编译单测、采信部署 `/health` 探针并按需读原型，直接做按单增量 `git diff` 独立审查（同 commit 跨环境晋级免重审，尊重项目入 Git 的环境配置账密不误报缺陷）+ `{env}` 变更业务实测（是否有自动化测试 / E2E 用例要跑仅查看 `_sdlc/test/`，为空时免跑额外测试套件；无问题置 `✅ QA通过({env})`，有问题在 Sprint 新增 `🐛 缺陷` 任务闭环）；上线确认后合流 DB `full/`、归档为 `🟢 已上线`、更新 `manifest.json` 重绘 `README.md`、合入 `devBranch` 打 `{x.y.z}` Tag 删 `{x.y.z}` 分支并跑 `audit-sdlc.py --mode post-archive`。
- *(如需在本地临时验证多角色门禁边界，可设置环境变量 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。)*

---

## 二、项目 `_sdlc/` 统一四域目录结构

启用插件后（支持全新项目初始化，或存量老项目自动盘点并将存量 SQL/部署脚本/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单；`agent-hub` `.role.*.md` 环境支持 100% 零询问自动初始化），项目根目录仅维护以下极简四域结构：

```text
../.WorkTree/<project-root-name>/<TaskID>/   # [启用 Git 时] 项目同级 Task 隔离开发 worktree（合并回 {x.y.z} 分支后即刻删除）
<project-root>/
└── _sdlc/
    ├── README.md                            # 唯一详细事实源：项目画像、Git 开发分支、原型目录与域名前缀、子项目矩阵、环境与IP表、托管模式
    ├── manifest.json                        # 极简机器配置（currentVersion / activeSubprojects / protectedFullPaths / frozenPaths / git / designPreview / environments）
    ├── scrum/                               # 1. 敏捷计划（本地模式如下；Outline 模式仅放唯一一个 _ref.md）
    │   ├── README.md                        # 迭代路线图总表（对应 Outline「迭代管理」）
    │   ├── backlog.md                       # 统一需求池 ({CODE}-BL-0001)
    │   ├── sprint0.1.0.md                   # 当前活跃迭代（纯数字 {x.y.z}，标准 9 列含『依赖/波次』、4 态类型与 15 态角色+环境显式状态机）
    │   └── completed/                       # 已上线历史迭代归档
    ├── design/                              # 2. 原型与按需流程图（纯 HTML 兼容 file:// 双击直开）
    │   └── <subproject>/
    │       ├── index.html                   # 1:1 真实产品完整基线+增量原型（原型辅助控件与 ./flow-*.html 入口按需统一置于页面正上方独立顶栏）
    │       └── flow-refund.html             # （默认免出，高复杂拓扑按需产出）流程图 HTML（带路由/锚点原位返回 ./index.html#refund）
    ├── deploy/                              # 3. 部署脚本（仅分 db 数据 + infra 基础设施两块）
    │   ├── db/<db_id>/                      # 默认 main/（无库项目不建）：full/ + delta/{x.y.z}/
    │   └── infra/
    │       ├── dockerfiles/                 # 跨环境共用镜像构建：<subproject>.Dockerfile
    │       ├── local/                       # （按需）本地环境编排
    │       ├── dev/                         # （按实际拥有环境建，不一定有全套）开发联调环境脚本
    │       ├── test/                        # （按需）测试环境脚本
    │       ├── uat/                         # （按需）UAT 验收环境脚本
    │       └── prd/                         # 生产环境脚本
    └── test/                                # 4. 验收与 E2E 测试唯一目录（初始化默认含 .gitkeep；Developer / QA / solo 可读写，Tech-Lead / Ops 只读）
```

> 完整的四层组件参考与端到端实战指南请见 **[`docs/commands-and-architecture.md`](https://github.com/jackyaiwu/jw-ai-plugins/blob/main/docs/commands-and-architecture.md)**。

---

## 三、本角色核心用法（支持「使用命令」与「AI 聊天」）

| 研发动作 | 使用命令（显式调用） | AI 聊天（自然语言对话示例） | AI 会自动执行什么？ |
| :--- | :--- | :--- | :--- |
| **项目初始化 / 老项目接入** | `$gzdc-sdlc-init` | `按 gzdc-sdlc 规范初始化或接入当前项目的 _sdlc 目录` | 自动扫描代码识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问自动初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、原型预览本机目录与域名前缀、实际环境与 IP、Scrum 后端；老项目存量 SQL/部署/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单。 |
| **产品原型与按需流程图先行** | `$gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型（命中复杂拓扑时附流程图）` | 维护子项目全功能集成同壳的可读纯 HTML/CSS/JS 原型（SPA 单壳 `index.html` + `pages/*.js` 或多页共享 `shell.js`，禁编译打包 bundle 与孤立无外壳页；情景切换/重置/预设及 `./flow-*.html` 入口按需统一置于真实页面正上方带双重标注的独立顶栏，禁放业务导航），整目录覆盖同步至本机 Web Server 并始终发送统一主入口 `index.html` + 产品内点击路径给 PO（无论改动大小一律先置 `👀 待PO确认` 等确认后再开发）。 |
| **需求拆单与分波并行 `.WorkTree` 开发** | `$gzdc-sdlc-scrum` | `开始把当前 sprint 里的所有待办任务开发完` | 从 `devBranch` 切出 `{x.y.z}` 分支，预检补齐「实施详情」（`⚪ 待Dev开发`）后按「严格零重叠分波」写入 `依赖/波次` 列，并发唤起 `gzdc-task-coder` 在项目同级 `../.WorkTree` 并行开发（`🟡 Dev开发中`）、串行合并回 `{x.y.z}` 并删除 worktree，置为 `🚀 待Ops部署`。 |
| **数据库与部署配置变更** | `$gzdc-sdlc-db`<br/>`$gzdc-sdlc-infra` | `给订单表加退款状态字段，并更新本地/测试 docker-compose` | 严格保护 `full/` 生产基线，在 `delta/{x.y.z}/` 与对应环境目录下规范维护增量脚本。 |
| **本地 Scrum 迁至 Outline** | `$gzdc-sdlc-migrate-outline` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |
| **存量数据核查与多环境部署** | `$gzdc-sdlc-ops` | `拉取当前版本分支，核查 DB 存量数据影响并自动部署非生产环境（或经 PO 确认部署 Prd）` | 先对比 `delta/{x.y.z}/` 与目标库真实存量数据（`local/dev/test/uat` 免询问自动部署，缺 `03_Data` 或报错置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO；仅 `prd` 需 `pre-release` + `⏳ 待PO批准上线` PO 确认，异常置 `⚠️ 待PO裁决` 即刻通知 PO），部署 `{env}` 完成后置为 `🔵 待QA验收({env})` 交接 `@QA`。 |
| **增量审查、实测/冒烟与缺陷建单** | `$gzdc-sdlc-qa` | `对已部署至目标环境的 🔵 待QA验收({env}) 任务做按单增量审查与业务实测（或对 Prd 变更面做无损只读 Smoke Test）` | 免重跑 `audit-sdlc.py`/本地编译单测、采信 `@Ops` `/health` 探针、无 UI 变更免读原型、同 commit 跨环境晋级免重审：无问题置 `✅ QA通过({env})`（全量通过且无待修单时交接 `@Tech-Lead` 汇总汇报）；有问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 派回修复、`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重置原任务 `❌ QA未通过({env})`，小问题置 `✅ QA通过({env})`）。 |
| **发版把关与上线归档合流** | `$gzdc-sdlc-archive`（核验：`委派 subagent `gzdc-release-gatekeeper``） | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{next}`，并将 `{x.y.z}` 合并回 `devBranch`、打 `{x.y.z}` Tag、推送 `refs/tags/{x.y.z}` 后删除本地与远端 `{x.y.z}` 分支。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（仅补充安装独立 `.toml` Subagents 至 `~/.codex/agents`，避免与 `codex plugin add` 重复注册 Hooks）**：已通过上方 `codex plugin add` 安装插件时，可在克隆仓库后运行 `python3 gzdc-sdlc-codex/install.py --global --agents-only`（若未使用 `codex plugin add` 而采用纯本地目录手动装配，如 `agent-hub` 托管环境，则运行 `python3 gzdc-sdlc-codex/install.py --global` 一次性同步 skills + agents + hooks 并预编译 `.pyc`）。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
