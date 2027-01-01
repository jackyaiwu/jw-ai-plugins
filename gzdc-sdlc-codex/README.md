# GZDC SDLC — OpenAI Codex 版 (`gzdc-sdlc-codex` · `gzdc-sdlc-codex` v2.13.0)

面向 **OpenAI Codex** 的单人本机全栈极速版（`solo`）研发全生命周期治理（SDLC）插件：统一 **产品原型、迭代管理、部署管理、验收测试（`_sdlc/test/`）** 四大标准，专为单人热上下文直通开发深度瘦身（**零 `.WorkTree` 拆合开销、免跨角色中间排队态空转、原型大小改动分级直通、`<50ms` `audit-sdlc.py` 秒级把关**）。

---

## 一、角色职责与硬门禁边界

## 当前角色定位：单兵全栈极速模式（`solo`）

- 面向 **1 人本地电脑 + AI 全流程直通**（支持 `local` 与远端环境，零跨机交接、零 `.WorkTree`、零排队中间态）：新页面先出 HTML 原型确认，局部微调/修 Bug 免打断直通；在 `{x.y.z}` 一气呵成完成代码、单测、增量 SQL 与部署实测（问题当场直修），`<50ms` `scripts/audit-sdlc.py` 秒级把关。（临时测团队门禁设 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`。）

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
| **项目初始化 / 老项目接入** | `$gzdc-sdlc-init` | `按 gzdc-sdlc 规范初始化或接入当前项目的 _sdlc 目录` | 自动扫描代码识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问自动初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、原型预览本机目录与域名前缀、实际环境与 IP、Scrum 后端；老项目存量 SQL/部署/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单。 |
| **产品原型与弹性分级确认** | `$gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型` | 维护子项目同壳可读纯 HTML/CSS/JS 离线原型（演示辅助控件与默认免出的 `./flow-*.html` 统一隔离于顶部双重标注辅助栏），同步本机 Web Server 并发统一主入口 `index.html` + 点击路径：新页面/复杂改版先置 `👀 待PO确认` 等拍板，局部微调/修 Bug 免打断直通。 |
| **需求拆单与热上下文直通开发** | 自然语言直通（规则内建） | `开始把当前 sprint 里的待办任务开发完` | 从 `devBranch` 切出 `{x.y.z}` 分支，**免建 `.WorkTree`、免拆波次、免中间排队态打卡**，直接在当前分支热上下文连续完成代码、单测、增量 SQL 与部署验证，一步更新为 `✅ QA通过({env})` / `✅ 已验证({env})`。 |
| **DB 双轨、多环境部署与就地验证** | 自然语言直通（规则内建） | `检查 DB 影响并部署到本地/测试环境验证（或经我确认部署 Prd）` | 保护已提交 `full/` 基线，在 `delta/{x.y.z}/` 与扁平化 `deploy/infra/<env>/` 维护脚本；非生产免确认部署并按 `_sdlc/test/` 直连实测（**问题当场直修重验**，一步置 `✅ QA通过({env})`），`prd` 必过 `audit-sdlc.py --mode pre-release` + 用户确认 + 只读冒烟。 |
| **本地 Scrum 迁至 Outline** | `$gzdc-sdlc-migrate-outline` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |
| **秒级合规与发版门禁自检** | `python3 <plugin>/scripts/audit-sdlc.py` | `提交或发版前检查当前项目的 _sdlc 合规性` | `<50ms` 零依赖确定性核查 `manifest.json <-> README.md`、冻结端隔离、Scrum 表格、离线 HTML 原型与 `full/` 基线安全（`deliverable / pre-release / post-archive`），免冷启动审计子智能体。 |
| **正式上线五步收口归档** | `$gzdc-sdlc-archive` | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{next}`，合并 `{x.y.z}` 回 `devBranch` 打 Tag 删分支，并运行 `audit-sdlc.py --mode post-archive` 秒级终验。 |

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
