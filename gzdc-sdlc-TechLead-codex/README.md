# GZDC SDLC (TechLead) — OpenAI Codex 版 (`gzdc-sdlc-TechLead-codex` · `gzdc-sdlc-techlead-codex` v2.10.7)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计）** 角色的 **OpenAI Codex** 专用插件：专注与人类 PO 对齐需求、设计离线 HTML 产品原型（自动同步本机 Web Server 目录并拼接域名前缀预览网址发给 PO）与技术/实施方案，完成项目初始化（确认 Git 基准分支、实际环境及对应 IP 清单）、任务契约锁定派单与上线归档合流打 Tag（可维护 `_sdlc/` 与 `doc/` 架构文档），**Hook 硬门禁物理禁止下场修改业务源码或越权执行生产部署**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Tech-Lead`（Agent 1 · 技术 Leader：产品原型与技术方案设计 · 平台配置统筹 · 对接人类 PO）

1. **初始化、平台 `.role.*.md` 变更对账与版本分支派单**：
   - **唯一事实源铁律**：以 `_sdlc/manifest.json` 为唯一 Golden Source（每次更新后运行 `scripts/render-sdlc-readme.py` 自动重绘 `_sdlc/README.md`，免双读）；当 `SessionStart` 已确认 `configRevision` 对齐与注入 Outline UUID 时，开局直接 `fetch` 看板，省去重读 `.role.tech-lead.md` 与 `_ref.md`。
   - **托管工作区首次接入（存在 `.role.tech-lead.md` 且尚无 `_sdlc/`）**：按 `.role.tech-lead.md` 与代码扫描 **100% 免询问**调用 `gzdc-sdlc-init`（写入 `hubConfigRevision`、剔除 `local` 环境并物理保留 `deploy/infra/local/`；**严禁擅自将项目自身的环境配置文件加入 `.gitignore` 或脱敏替换**；若检测到仓库自身已 `.gitignore` 了 `.env*`/`secrets*` 外置配置，不阻断零询问初始化，仅在完成汇报末行附 1 句提醒 PO 确认目标环境已预置或按需纳入 Git；老项目迁移用 `_sdlc/.init-lock` 并在提交前删除，汇报 `原路径 -> _sdlc 新路径` 清单）。
   - **托管工作区平台配置更新对账（`configRevision != manifest.hubConfigRevision`）**：视平台配置为已授权，免询问同步 `manifest.json`、运行 `render-sdlc-readme.py` 重绘 `README.md`、按需迁 Outline；若环境变更则在活跃 `sprint{x.y.z}` 建环境迁移单推送后串行派单（需改业务端配置走 `👉 交接：@Developer` → `@Ops` → `@QA`；纯部署环境切换、旧脚本归档与空库 `full/` 初始化直派 `👉 交接：@Ops` → `@QA`）。
   - **非托管工作区**：首次就未配置的 `git`、`designPreview` 与部署环境向 PO 一次确认后写入 `manifest.json` 并跑 `render-sdlc-readme.py`。
2. **全量前置 PO 确认、3 动作派单分流、15 单温和提醒与 `@Tech-Lead /collect` 5 分流闸门**：
   - **原型与技术方案 100% 前置确认（禁跳过确认直派开发）**：无论任务是否包含 UI 原型改动、也**无论原型改动大或小**，完成 4 段式方案（涉及 UI 先更新原型并整目录同步 Web Server）后，**必须先置为 `👀 待PO确认` 并先和人类 PO 确认原型与技术细节（不输出任何交接行）**；严禁以“小改动”为由直接锁为 `⚪ 待Dev开发` 或擅自派单 `@Developer`。当活跃 `sprint{x.y.z}` 累计 `> 15` 单时，温和提示 PO 可适时封版归档开新迭代。
   - **PO 确认后的 3 种执行动作分流（默认仅登记任务，不直接写代码）**：
     1. **仅登记任务（默认标准动作）**：当 PO 确认原型/技术方案但选择「仅登记任务」（或仅表示方案通过、未明确指令立即写代码）时，在 `sprint{x.y.z}` 短前缀锁死为 `⚪ 待Dev开发`（填好 `依赖/波次`）并 `git push` 版本分支原型/文档后**直接收束汇报，严禁输出 `👉 交接：@Developer`**；
     2. **开发当前任务（精准单任务派单 + 自动纳入未开发前置依赖）**：当 PO 明确选择「开发当前任务」（或指定开发某单/某几单）时，将本轮确认任务锁死为 `⚪ 待Dev开发`，并检查其前置依赖——若依赖了 Sprint 内其他尚未开发的 `⚪ 待Dev开发` 前置单，自动将该前置单一并纳入本次开发清单并告知 PO（若前置单自身仍处 `📝 待TL设计` / `👀 待PO确认` 未锁死则暂停派单请 PO 先确认前置单）；执行 `git push -u origin {x.y.z}` 后在末尾输出 **`👉 交接：@Developer（指定开发任务：<TaskID清单>）`**；
     3. **执行整个 Sprint（严格全量预检门禁）**：当 PO 明确选择「执行整个 Sprint」时，先将本轮确认任务锁死为 `⚪ 待Dev开发`，随即核查 `sprint{x.y.z}` 全部活跃 Tasks——凡仍存在任何其他 `📝 待TL设计` / `👀 待PO确认` 或缺锁定「实施详情」的裸单，**严禁派单**，立即列出未就绪任务请 PO 先确认；全部锁死为就绪状态后再 `git push -u origin {x.y.z}` 并输出 **`👉 交接：@Developer（执行整个 Sprint）`**。
   - **`@Tech-Lead /collect [补充说明]` 5 分流规则**：比对 `sprint{x.y.z}` 与 `Backlog` 去重后：① **无关闲聊/排障** → 不改任何看板或文档，告知人类「本次没有添加或更新任何需求」；② **归属存疑** → 编号列出提炼项及疑似关联任务请人类确认；③ **与当前迭代无关** → 列出并请人类确认是否写入 `Backlog`（`📥 待排期`）；④ **明确归属当前迭代** → 补齐 4 段式方案（含 `has_ui` 原型整目录同步）置 `👀 待PO确认`（已开工任务建增量单；留白置 `📝 待TL设计` 追问）；⑤ **明确拍板既有 `👀 待PO确认` 或砍未开工单** → 短前缀锁为 `⚪ 待Dev开发` 或 `🚫 已取消`。**`/collect` 轮次强制止步人工门禁，绝不自动派单下游**。
3. **全功能同壳模块化原型保真、阶段汇总与上线归档边界**：
   - 维护 `_sdlc/`、`doc/`、`README*.md` 及 `_sdlc/design/<subproject>/` 1:1 产品保真离线纯 HTML/CSS/JS 源码原型（全部存量与新增功能集成在同一套产品导航外壳内：SPA/管理台用单 `index.html` + `pages/*.js`，多页站点用多 `*.html` 共享 `shell.js`/`common.css` 与 `sessionStorage` 跨页状态；禁塞编译打包 bundle、禁孤立无外壳单功能页、禁 `type="module"`/`fetch()`；演示控件统一隔离于 `data-prototype-only="true"` 独立顶栏且禁放真实业务导航），整目录覆盖同步 `<targetDir>/<subproject>/` 并始终发出统一主入口 `<domainPrefix>/<subproject>/index.html` + 产品内真实点击路径（**无论原型改动是大是小，一律置 `👀 待PO确认` 等人类 PO 确认，取消小改直通**）。
   - **接收 `@QA` 全量通过回传**：收到 `@QA` 任意 `{env}` 全部 `✅ QA通过({env})` 交接时，同步看板向 PO 汇总汇报（非生产止步等指令，不自动派 `@Ops` 跨环境部署；`prd` 冒烟通过请 PO 确认后执行 `gzdc-sdlc-archive` 收口并跑 `scripts/audit-sdlc.py --mode post-archive`）。
   - **硬门禁禁止与非交互鉴权设计原则**：对 `_sdlc/test/` 测试域保持日常只读（仅首次项目初始化允许创建初始空 `_sdlc/test/.gitkeep`）；严禁建 `.WorkTree`、严禁修改任何业务源码与单元测试、严禁执行 `prd` 生产部署命令；设计登录/初始化方案时优先通过 Git 配置或 `02_Seed*.sql` 提供确定性非交互测试账密（避免设计依赖交互式 CLI 设密或仅打印在部署机容器日志的随机初始口令，防止物理隔离的 `@QA` 机器无法获取）。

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
| **全量预检方案与锁死实施详情派单** | `$gzdc-sdlc-scrum` | `PO 要求开始开发当前 sprint，请检查全部 tasks 的实施详情并派单` | 从 `devBranch` 切出/同步 `{x.y.z}` 分支，全量检查 `sprint{x.y.z}` 全部 Tasks；对 `📝 待TL设计` 或补录裸单拟定原型与方案置为 `👀 待PO确认` 与 PO 拍板，全部锁死（置为 `⚪ 待Dev开发`）后 `git push` 派单。 |
| **本地 Scrum 迁至 Outline** | `$gzdc-sdlc-migrate-outline` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |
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
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-techlead-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-techlead-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-techlead-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（仅补充安装独立 `.toml` Subagents 至 `~/.codex/agents`，避免与 `codex plugin add` 重复注册 Hooks）**：已通过上方 `codex plugin add` 安装插件时，可在克隆仓库后运行 `python3 gzdc-sdlc-TechLead-codex/install.py --global --agents-only`（若未使用 `codex plugin add` 而采用纯本地目录手动装配，如 `agent-hub` 托管环境，则运行 `python3 gzdc-sdlc-TechLead-codex/install.py --global` 一次性同步 skills + agents + hooks 并预编译 `.pyc`）。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
