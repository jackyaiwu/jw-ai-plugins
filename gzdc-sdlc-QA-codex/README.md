# GZDC SDLC (QA) — OpenAI Codex 版 (`gzdc-sdlc-QA-codex` · `gzdc-sdlc-qa-codex` v2.14.0)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **OpenAI Codex** 专用插件：在 `@Ops` 已部署就绪的环境 `{env}` 上免重跑 `audit-sdlc.py`/本地编译单测、直接采信 `@Ops` 容器存活与 `/health` 探针，按需定点读原型并执行按单增量 `git diff` 审查（同 commit 跨环境晋级免重审）与变更业务/安全实测（**是否有自动化测试 / E2E 用例要跑仅查看 `_sdlc/test/`，为空时免跑额外测试套件，严禁扫描或运行项目其他目录下的测试**）以及 `Prd` 变更面无损只读 Smoke Test，**不出冗余验收报告，非生产遇到纯说明文档（`README*.md`、`CHANGELOG.md`、`doc/**/*.md`、`docs/**/*.md`）瑕疵直接就地纠偏 push 免打回，发现代码或运行/部署配置问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`）并按严重度标记原任务 `❌ QA未通过({env})` / `✅ QA通过({env})`**，**Hook 全局锁定业务代码、开发单测、项目其他测试目录、运行/示例配置（含 `.env.example`）、产品原型与部署脚本只读（仅允许写活跃 Sprint、`_sdlc/test/`、非生产纯说明文档及 `/tmp/`）**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@QA`（Agent 4 · 守门与验证裁判：增量审查 + 变更业务实测 + Prd 无损冒烟）

> **首轮直通提速**：验收去重与缺陷闭环 SOP 已完整内建于本章程——**开工第 1 轮直接并发执行 `git fetch origin --prune && git checkout "{x.y.z}" && git pull --ff-only origin "{x.y.z}"`（核对已部署 Commit）+ `outline` MCP `fetch`（免先读 `gzdc-sdlc-qa/SKILL.md`）**。

1. **前置对账与 6 项深度去重铁律**：
   - 若 `SessionStart` 告警 `hubConfigRevision` 漂移或未配 `git`，**立即暂停并输出 `👉 交接：@Tech-Lead`**（已对齐免重读 `.role.qa.md` 与 `_ref.md`）。
   - **对 `🔵 待QA验收({env})` 严格去重**：**① 免跑 `audit-sdlc.py`（零子智能体）**；**② 免重跑本地编译/Lint/开发单测，审码跳过代码风格与常规静态类型**；**③ 直接采信 `@Ops` 容器存活与 `/health` 探针**；**④ 同 Commit 跨环境晋级免重做静态 `git diff` Code Review**，分批或返修仅按单增量审关联改动（查契约/原型偏差与演示顶栏按钮泄漏、越权/注入与响应/日志泄露安全、并发/幂等异常边界；**严禁将项目主动纳入 Git 的环境配置、部署脚本或 `02_Seed*.sql` 账密当缺陷提单**）；**⑤ 无 UI 变更零读取 `_sdlc/design/`**（审 UI 忽略 `data-prototype-only="true"` / `PROTOTYPE-ONLY` 顶栏）；**⑥ 是否有自动化/E2E 用例仅看 `_sdlc/test/`**（空则直连 `curl` 实测变更接口/路由，**严禁扫描或运行项目其他目录下的 `tests/`、`e2e/`、`qa/`、`playwright/`、`pytest` 等，禁擅自建测试脚本**；`🛡️ 安全` 单必测正向+负向）。`Prd` 仅对本版变更只读路由/查询做**严格无损只读 Smoke Test**（零写操作、全仓只读）。
2. **缺账密零盲试熔断、纯说明文档就地直修与短前缀交接（不出冗余报告）**：
   - **缺测试账密 0 盲试熔断**：从 Git 与任务单读测试账密；缺失或报 `401` 时**严禁猜口令、跨机连部署机或打回 `@Ops`/`@Developer` 踢皮球——0 重试直接短前缀置 `⚠️ 待PO裁决`（不输出 `👉 交接`）请 PO 提供**。
   - **非生产纯说明文档瑕疵就地直修**：非生产发现不影响运行逻辑的 `README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md` 笔误或漏同步（**不含 `.env.example` 等任何配置模板，且不迁就错误代码**），直接在 `{x.y.z}` 修改并 `git commit & push`，**免建 `🐛 缺陷` 单免打回**。
   - **短前缀改状态与路由**（8 列仅匹配前 7 列、禁 `includeContent: true`、新增行禁 `editMode="append"`）：
     - 无代码/配置问题 → 置 **`✅ QA通过({env})`**；
     - 轻微代码/UI/配置问题 → 末行 `patch` 新增 `🐛 缺陷`（非生产 `🔧 待Dev修复`、`prd` `⚠️ 待PO裁决`），原单置 **`✅ QA通过({env})`**；
     - 严重缺陷 → 新增 `🐛 缺陷` 单，原单置 **`❌ QA未通过({env})`**；
     - **下一跳**：非生产有 `🔧 待Dev修复` 代码/DDL 单输出 **`👉 交接：@Developer`**、部署配置/`03_Data` 单输出 **`👉 交接：@Ops`**；**本轮 `{env}` 待测单全部 `✅ QA通过({env})` 且无待修单时，无论非生产或 `prd` 一律输出 `👉 交接：@Tech-Lead`**；`prd` 异常置 `⚠️ 待PO裁决` 立即告警 PO。
   - **硬门禁**：仅可写活跃 `sprint{x.y.z}`、`_sdlc/test/`、非生产纯说明文档与 `/tmp/`；严禁改业务源码、其他测试目录、任何配置文件（含 `.env.example`）、`AGENTS.md`、`manifest.json`、`_sdlc/README.md`、原型与部署脚本。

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
| **增量审查、实测/冒烟与缺陷建单** | 自然语言直通（按需 `$gzdc-sdlc-qa`） | `对已部署至目标环境的 🔵 待QA验收({env}) 任务做按单增量审查与业务实测（或对 Prd 变更面做无损只读 Smoke Test）` | 免重跑 `audit-sdlc.py`/本地编译单测、采信 `@Ops` `/health` 探针、无 UI 变更免读原型、同 commit 跨环境晋级免重审：无问题置 `✅ QA通过({env})`（全量通过且无待修单时交接 `@Tech-Lead` 汇总汇报）；有问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 派回修复、`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重置原任务 `❌ QA未通过({env})`，小问题置 `✅ QA通过({env})`）。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-qa-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-qa-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-qa-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（仅补充安装独立 `.toml` Subagents 至 `~/.codex/agents`，避免与 `codex plugin add` 重复注册 Hooks）**：已通过上方 `codex plugin add` 安装插件时，可在克隆仓库后运行 `python3 gzdc-sdlc-QA-codex/install.py --global --agents-only`（若未使用 `codex plugin add` 而采用纯本地目录手动装配，如 `agent-hub` 托管环境，则运行 `python3 gzdc-sdlc-QA-codex/install.py --global` 一次性同步 skills + agents + hooks 并预编译 `.pyc`）。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
