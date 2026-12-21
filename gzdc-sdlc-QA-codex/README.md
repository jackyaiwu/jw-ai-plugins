# GZDC SDLC (QA) — OpenAI Codex 版 (`gzdc-sdlc-QA-codex` · `gzdc-sdlc-qa-codex` v2.3.2)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **OpenAI Codex** 专用插件：在 `@Ops` 已部署就绪的环境上执行 `Dev` 独立 `git diff` 审查与功能/安全实测以及 `UAT/Prd` Smoke Test，**不出冗余验收报告，发现问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务并按严重度标记原任务 `❌ 未通过` / `✅ 通过`**，**Hook 全局锁定业务代码、开发单测与部署脚本只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色：`@QA`（独立审查与测试）

- **职责**：按 `gzdc-sdlc-qa` 三步同步至 `{x.y.z}`，在已部署的非生产环境对 `🔵 待验收` 任务做 `git diff <devBranch>...{x.y.z}` 审查与功能/安全实测，在 `prd` 做无损只读 Smoke Test；不出冗余报告，无问题置 `✅ 通过`，有问题在活跃 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重将原任务置 `❌ 未通过`，小问题置 `✅ 通过`；非生产环境输出 `👉 交接：@Developer`，`prd` 异常立即告警 PO）。
- **硬门禁禁止**：仅允许更新活跃 `sprint{x.y.z}`、独立黑盒测试目录与本机 CLI 隐藏目录；Hook 严禁建 `../.WorkTree`、修改业务源码/单测/原型/部署脚本及执行 `prd` 部署。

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
    │   ├── sprint0.1.0.md                   # 当前活跃迭代（纯数字 {x.y.z}，固定 8 列含 4 态类型与 ✅ 通过/❌ 未通过 7 态）
    │   └── completed/                       # 已上线历史迭代归档
    ├── design/                              # 2. 原型与按需流程图（纯 HTML 兼容 file:// 双击直开）
    │   └── <subproject>/
    │       ├── index.html                   # 完整功能基线 + 增量交互原型（高复杂功能局部容器内就近跳 ./flow-*.html）
    │       └── flow-refund.html             # （默认免出，高复杂拓扑按需产出）流程图 HTML（带路由/锚点原位返回 ./index.html#refund）
    └── deploy/                              # 3. 部署脚本（仅分 db 数据 + infra 基础设施两块）
        ├── db/<db_id>/                      # 默认 main/（无库项目不建）：full/ + delta/{x.y.z}/
        └── infra/
            ├── dockerfiles/                 # （按需，仅启用容器部署时创建）跨环境共用镜像构建：<subproject>.Dockerfile
            ├── local/                       # （按需）本地环境编排
            ├── dev/                         # （按实际拥有环境建，不一定有全套）开发联调环境脚本
            ├── test/                        # （按需）测试环境脚本
            ├── uat/                         # （按需）UAT 验收环境脚本
            └── prd/                         # 生产环境脚本（按需配 full/ + delta/{x.y.z}/）
```

> 完整的四层组件参考与端到端实战指南请见 **[`_doc/README.md`](./_doc/README.md)**。

---

## 三、本角色核心用法（支持「使用命令」与「AI 聊天」）

| 研发动作 | 使用命令（显式调用） | AI 聊天（自然语言对话示例） | AI 会自动执行什么？ |
| :--- | :--- | :--- | :--- |
| **独立审查、实测/冒烟与缺陷建单** | `$gzdc-sdlc-qa` | `对已部署至非生产环境的 🔵 待验收 任务做 git diff 审查与实测（或对 Prd 做无损只读 Smoke Test）` | 不出冗余报告：无问题置 `✅ 通过`；发现问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重置原任务 `❌ 未通过`，小问题置 `✅ 通过`）并流转修复。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 7 态同步、离线 HTML 原型与 `full/` 基线安全。 |
| **发版前 Go/No-Go 就绪守门** | `委派 subagent `gzdc-release-gatekeeper`` | `部署 Prd 前帮我检查当前版本是否满足 pre-release 条件` | 只读核查活跃 `sprint{x.y.z}` 任务均已 `✅ 通过`（无 `❌ 未通过` 阻断）、环境编排与 `delta/` 增量脚本完整无明文密钥。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同飞书机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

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

- **可选增强（安装独立 `.toml` 自定义 Subagents 至本地 `~/.codex/agents`）**：如需额外挂载 `agents/*.toml`，可在克隆仓库后运行 `python3 gzdc-sdlc-QA-codex/install.py --global`。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
