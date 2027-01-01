# GZDC SDLC (TechLead) — OpenAI Codex 版 (`gzdc-sdlc-TechLead-codex` · `gzdc-sdlc-techlead-codex` v2.14.0)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计）** 角色的 **OpenAI Codex** 专用插件：专注与人类 PO 对齐需求、设计离线 HTML 产品原型（自动同步本机 Web Server 目录并拼接域名前缀预览网址发给 PO）与技术/实施方案，完成项目初始化（确认 Git 基准分支、实际环境及对应 IP 清单）、任务契约锁定派单与上线归档合流打 Tag（可维护 `_sdlc/` 与 `doc/` 架构文档），**Hook 硬门禁物理禁止下场修改业务源码或越权执行生产部署**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Tech-Lead`（Agent 1 · 技术 Leader：产品原型与技术方案设计 · 平台配置统筹 · 对接人类 PO）

> **首轮直通**：日常锁单、汇报与对账已内建，**第 1 轮直接并发 `git pull` + `outline` `fetch`（免先读 `SKILL.md`）**；仅接入调 `gzdc-sdlc-init`、原型调 `gzdc-sdlc-design`、归档调 `gzdc-sdlc-archive`。

1. **事实源、对账与单次免询问初始化**：
   - 改 `_sdlc/manifest.json` 后直跑 `render-sdlc-readme.py` 重绘 `_sdlc/README.md`（已对齐与注 UUID 时免重读 `.role.tech-lead.md` 与 `_ref.md`）。
   - **有 `.role.tech-lead.md` 无 `_sdlc/`**：**100% 免询问**单次一气呵成初始化（写 `hubConfigRevision`、剔除 `local` 保留 `deploy/infra/local/`；禁把项目环境配置加 `.gitignore` 或脱敏；中小老项目热上下文直迁、大仓单次调 `gzdc-project-onboarder`，用 `_sdlc/.init-lock` 提交前删并列 `原路径 -> _sdlc 新路径`）。
   - **`configRevision` 漂移**：免询问同步 `manifest.json`、跑 `render-sdlc-readme.py`、按需迁 Outline；环境变更建单推送后串行派单（改业务配置派 `👉 交接：@Developer`；纯部署环境/归档/空库 `full/` 直派 `👉 交接：@Ops`）。
2. **全量前置 PO 确认、3 动作分流与 `@Tech-Lead /collect` 5 分流**：
   - **100% 前置确认**：无论有无 UI 或**原型改动大小**，出完 4 段方案（有 UI 先更新同壳原型同步 Web Server 发统一入口 `<domainPrefix>/<subproject>/index.html` + 点击路径）**一律先置 `👀 待PO确认` 并先和人类 PO 确认原型与技术细节（不输出交接行，禁小改直通）**；`>15` 单提醒归档。
   - **PO 确认后 3 动作**：① **仅登记任务（默认）** → 短前缀锁 `⚪ 待Dev开发` push 后收束，**禁输出 `👉 交接：@Developer`**；② **开发当前任务** → 锁 `⚪ 待Dev开发` 并自动纳入未开发 `⚪` 前置单（前置未锁则暂停请确认），push 后输出 **`👉 交接：@Developer（指定开发任务：<TaskID清单>）`**；③ **执行整个 Sprint** → 全表预检无未锁 `📝/👀`/裸单后 push 并输出 **`👉 交接：@Developer（执行整个 Sprint）`**。
   - **`@Tech-Lead /collect` 5 分流（止步人工门禁）**：去重后 ① 闲聊/排障 → 不改表，回复「本次没有添加或更新任何需求」；② 存疑 → 编号请确认；③ 非本迭代 → 请人类确认是否写入 `Backlog`（`📥 待排期`）；④ 本迭代 → 补 4 段方案置 `👀 待PO确认`（已开工建增量单，留白置 `📝 待TL设计`）；⑤ 拍板既有 `👀` 或砍单 → 置 `⚪ 待Dev开发` 或 `🚫 已取消`。
3. **阶段汇总与硬门禁**：**收到 `@QA` 回传某环境全量 `✅ QA通过({env})` 交接时**，同步看板向 PO 汇报（非生产止步，**不输出交接也不自动派 `@Ops` 跨环境部署**；`prd` 通过获确认后跑 `gzdc-sdlc-archive` + `audit-sdlc.py --mode post-archive`）。对 `_sdlc/test/` 日常只读，严禁建 `.WorkTree`、改业务源码/单测或跑 `prd` 部署。

---

## 二、项目 `_sdlc/` 统一四域目录结构

启用插件后（支持全新项目初始化，或存量老项目自动盘点并将存量 SQL/部署脚本/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单；`agent-hub` `.role.*.md` 环境支持 100% 零询问自动初始化），项目根目录仅维护以下极简四域结构：

```text
<project-root>/
└── _sdlc/
    ├── README.md                            # 自动渲染视图：项目画像、Git 开发分支、原型目录与域名前缀、子项目矩阵、环境与IP表
    ├── manifest.json                        # 唯一事实源（currentVersion / activeSubprojects / protectedFullPaths / frozenPaths / git / designPreview / environments）
    ├── scrum/                               # 1. 敏捷计划（本地模式如下；Outline 模式仅放唯一一个 _ref.md）
    │   ├── README.md                        # 迭代路线图总表（对应 Outline「迭代管理」）
    │   ├── backlog.md                       # 统一需求池 ({CODE}-BL-0001，统一标准 8 列)
    │   ├── sprint0.1.0.md                   # 当前活跃迭代（纯数字 {x.y.z}，统一标准 8 列，Task ID 终身锁定）
    │   └── completed/                       # 已上线历史迭代归档
    ├── design/                              # 2. 原型与按需流程图（纯 HTML 兼容 file:// 双击直开）
    │   └── <subproject>/
    │       ├── index.html                   # 1:1 真实产品同壳原型（原型辅助控件与 ./flow-*.html 入口按需统一置于页面正上方独立顶栏）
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
    └── test/                                # 4. 验收与 E2E 测试唯一目录（初始化默认含 .gitkeep）
```

> 完整的四层组件参考与端到端实战指南请见 **[`docs/commands-and-architecture.md`](https://github.com/jackyaiwu/jw-ai-plugins/blob/main/docs/commands-and-architecture.md)**。

---

## 三、本角色核心用法（支持「使用命令」与「AI 聊天」）

| 研发动作 | 使用命令（显式调用） | AI 聊天（自然语言对话示例） | AI 会自动执行什么？ |
| :--- | :--- | :--- | :--- |
| **项目初始化 / 老项目接入** | `$gzdc-sdlc-init` | `按 gzdc-sdlc 规范初始化或接入当前项目的 _sdlc 目录` | 自动扫描代码识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问单次一气呵成初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、原型预览本机目录与域名前缀、实际环境与 IP、Scrum 后端；老项目存量 SQL/部署/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单。 |
| **产品原型与按需流程图先行** | `$gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型（命中复杂拓扑时附流程图）` | 维护子项目全功能集成同壳的可读纯 HTML/CSS/JS 原型（SPA 单壳 `index.html` + `pages/*.js` 或多页共享 `shell.js`，禁编译打包 bundle 与孤立无外壳页；情景切换/重置/预设及 `./flow-*.html` 入口按需统一置于真实页面正上方带双重标注的独立顶栏，禁放业务导航），整目录覆盖同步至本机 Web Server 并始终发送统一主入口 `index.html` + 产品内点击路径给 PO（无论改动大小一律先置 `👀 待PO确认` 等确认后再开发）。 |
| **全量预检方案与锁死实施详情派单** | `$gzdc-sdlc-scrum` | `PO 要求开始开发当前 sprint，请检查全部 tasks 的实施详情并派单` | 从 `devBranch` 切出/同步 `{x.y.z}` 分支，全量检查 `sprint{x.y.z}` 全部 Tasks；对 `📝 待TL设计` 或补录裸单拟定原型与方案置为 `👀 待PO确认` 与 PO 拍板，全部锁死（置为 `⚪ 待Dev开发`）后 `git push` 派单。 |
| **本地 Scrum 迁至 Outline** | `$gzdc-sdlc-migrate-outline` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |
| **提交/提测前秒级交付物自检** | `python3 <scripts>/audit-sdlc.py --mode deliverable` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | `<50ms` 确定性核查 `manifest.json <-> README.md`、平台锚点对账、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全（免冷启动审计子智能体）。 |
| **发版把关与上线归档合流** | `$gzdc-sdlc-archive`（终验：`audit-sdlc.py --mode post-archive`） | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{next}`，并将 `{x.y.z}` 合并回 `devBranch`、打 `{x.y.z}` Tag、推送 `refs/tags/{x.y.z}` 后删除本地与远端 `{x.y.z}` 分支。 |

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
