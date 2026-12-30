# GZDC SDLC (QA) — OpenAI Codex 版 (`gzdc-sdlc-QA-codex` · `gzdc-sdlc-qa-codex` v2.10.2)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **OpenAI Codex** 专用插件：在 `@Ops` 已部署就绪的环境 `{env}` 上执行独立 `git diff` 审查与功能/安全实测以及 `UAT/Prd` Smoke Test，**不出冗余验收报告，发现问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`）并按严重度标记原任务 `❌ QA未通过({env})` / `✅ QA通过({env})`**，**Hook 全局锁定业务代码、开发单测与部署脚本只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@QA`（Agent 4 · 守门与验证裁判：独立审查 + 环境实测 + Prd 无损冒烟）

1. **前置预对账与零切分支同步**：
   - 若 `SessionStart` 提示 `.role.qa.md` 与 `manifest.json` 的 `hubConfigRevision` 漂移（或未配 `git`），**立即暂停并在末尾输出 `👉 交接：@Tech-Lead`**（已提示对齐时免重读 `.role.qa.md` 与 `_ref.md`）；
   - 执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 确认真实活跃版本 `{x.y.z}` 后直接检出并拉取最新 `origin/{x.y.z}`。
2. **免重跑本地构建单测、独立审查实测与「不出报告、缺陷直落 Sprint」闭环**：
   - **分环境验证（砍除同 commit 重复本地编译单测）**：对 `@Ops` 已部署就绪的 `🔵 待QA验收({env})` 任务——先跑 `<50ms` `scripts/audit-sdlc.py --mode deliverable`（`prd` 跑 `--mode pre-release`），**不再重复运行已由 `@Developer`/`@Ops` 通过的本地全量编译、Lint 与开发单测套件**；非生产环境直接专注独立 `git diff <devBranch>...{x.y.z}` 语义/契约/安全审查（核对「实施详情」与原型真实产品区，忽略 `data-prototype-only="true"` 顶栏与 `_sdlc/_archived/`）+ `{env}` 真实已部署服务的全量功能/接口/安全正负向实测；`Prd` 仅执行**无损只读 Smoke Test**（严禁写生产脏数据或破坏性载荷）。
   - **短前缀改状态与精准交接（不出冗余验收报告）**：
     - **无问题**：用短前缀 `patch`（仅前 8 列、禁 `includeContent: true`）置为 **`✅ QA通过({env})`**；
     - **小问题**：在活跃 `sprint{x.y.z}` 末行 `patch` 新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），原任务置 **`✅ QA通过({env})`**；
     - **严重缺陷**：在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），原任务置 **`❌ QA未通过({env})`**；
     - **下一跳路由**：非生产有新增 `🔧 待Dev修复` 单时，属业务代码/接口/UI/`01_DDL` 问题输出 **`👉 交接：@Developer`**，属环境部署配置/`03_Data` 问题输出 **`👉 交接：@Ops`**（连续 ≥ 2 轮未收敛升 `⚠️ 待TL裁决`）；**无论非生产还是 `prd`，只要本轮待测任务全部达成 `✅ QA通过({env})` 且无在途待修缺陷单，一律在末尾输出 `👉 交接：@Tech-Lead` 回传总控汇总汇报 PO**；`prd` 冒烟异常录入 `⚠️ 待PO裁决` 后立即告警人类 PO。
   - **允许写入与硬门禁禁止**：仅允许更新活跃 `sprint{x.y.z}`、在独立黑盒测试目录（`**/e2e/`、`**/qa/`、`**/tests/{e2e,qa}/`、`**/playwright/`、`**/cypress/`、`test-results/`、`.qa/`、`/tmp/`）写测试脚本；**严禁建 `.WorkTree`、修改任何业务源码、开发单测、`design/` 原型与 `deploy/` 脚本，严禁执行任何环境部署命令**。

---

## 二、项目 `_sdlc/` 统一三域目录结构

启用插件后（支持全新项目初始化，或存量老项目自动盘点并将存量 SQL/部署脚本/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单；`agent-hub` `.role.*.md` 环境支持 100% 零询问自动初始化），项目根目录仅维护以下极简三域结构：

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
    └── deploy/                              # 3. 部署脚本（仅分 db 数据 + infra 基础设施两块）
        ├── db/<db_id>/                      # 默认 main/（无库项目不建）：full/ + delta/{x.y.z}/
        └── infra/
            ├── dockerfiles/                 # 跨环境共用镜像构建：<subproject>.Dockerfile
            ├── local/                       # （按需）本地环境编排
            ├── dev/                         # （按实际拥有环境建，不一定有全套）开发联调环境脚本
            ├── test/                        # （按需）测试环境脚本
            ├── uat/                         # （按需）UAT 验收环境脚本
            └── prd/                         # 生产环境脚本（按需配 full/ + delta/{x.y.z}/）
```

> 完整的四层组件参考与端到端实战指南请见 **[`docs/commands-and-architecture.md`](https://github.com/jackyaiwu/jw-ai-plugins/blob/main/docs/commands-and-architecture.md)**。

---

## 三、本角色核心用法（支持「使用命令」与「AI 聊天」）

| 研发动作 | 使用命令（显式调用） | AI 聊天（自然语言对话示例） | AI 会自动执行什么？ |
| :--- | :--- | :--- | :--- |
| **独立审查、实测/冒烟与缺陷建单** | `$gzdc-sdlc-qa` | `对已部署至目标环境的 🔵 待QA验收({env}) 任务做 git diff 审查与实测（或对 Prd 做无损只读 Smoke Test）` | 不出冗余报告：无问题置 `✅ QA通过({env})`（全量通过且无待修缺陷时交接 `@Tech-Lead` 汇总汇报）；发现问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 派回 `@Developer`、`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重置原任务 `❌ QA未通过({env})`，小问题置 `✅ QA通过({env})`）。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |
| **发版前 Go/No-Go 就绪守门** | `委派 subagent `gzdc-release-gatekeeper`` | `部署 Prd 前帮我检查当前版本是否满足 pre-release 条件` | 只读核查活跃 `sprint{x.y.z}` 任务均已 `✅ QA通过({env})`（无 `❌ QA未通过({env})` / `🔧 待Dev修复` / `⚠️ 待*裁决` 阻断）、环境编排齐备与 `delta/` 增量脚本命名合规无空文件。 |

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
