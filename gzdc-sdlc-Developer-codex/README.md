# GZDC SDLC (Developer) — OpenAI Codex 版 (`gzdc-sdlc-Developer-codex` · `gzdc-sdlc-developer-codex` v2.3.2)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Developer`（全栈程序员 + 单测与部署脚本开发者）** 角色的 **OpenAI Codex** 专用插件：在 `{x.y.z}` 版本分支下使用项目同级 `../.WorkTree` 全自动隔离开发各 Task（含 `01_DDL/02_Seed/03_Data` 增量 SQL、部署脚本及修复 `@QA` 缺陷单），提测推进至 `🔵 待验收` 转交 `@Ops` 部署，**Hook 硬门禁禁止篡改原型、项目基线与生产环境**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色：`@Developer`（实现与自测）

- **职责**：开工前按 `gzdc-sdlc-scrum` 做三步同步（`git fetch --prune` → 同步 `devBranch` → 切至 `{x.y.z}`）；按已锁定的「实施详情」在 `../.WorkTree/<项目名>/<TaskID>` 独立完成业务代码、单测、`delta/` SQL 与 `deploy/infra/` 脚本；合并回 `{x.y.z}` 并删除 worktree 后调 `gzdc-deliverable-auditor` 自检，置为 `🔵 待验收`、`git push` 并输出 `👉 交接：@Ops`。
- **硬门禁禁止**：发现缺失第 8 列「实施详情」的补录单时严禁盲猜编码，立即暂停并通知 `@Tech-Lead` 先与 PO 确认原型和技术细节；Hook 硬 `deny` 篡改 `_sdlc/README.md`、`manifest.json`、`_sdlc/design/`、`full/` 基线与执行 `prd` 部署，严禁自评 `✅ 通过` 或执行归档。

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
| **`.WorkTree` 领单编码与提测** | `$gzdc-sdlc-scrum` | `切到当前版本分支 git pull，在 ../.WorkTree 按 Task 完成开发自测合并后置为 🔵 待验收并 git push` | 同步 `{x.y.z}` 锁定契约，各 Task 在项目同级 `../.WorkTree` 独立开发并合并回 `{x.y.z}`、删除 worktree，自测全绿后更新为 `🔵 待验收` 并推送提测。 |
| **数据库与部署配置变更** | `$gzdc-sdlc-db`<br/>`$gzdc-sdlc-infra` | `给订单表加退款状态字段，并更新本地/测试 docker-compose` | 严格保护 `full/` 生产基线，在 `delta/{x.y.z}/` 与对应环境目录下规范维护增量脚本。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 7 态同步、离线 HTML 原型与 `full/` 基线安全。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同飞书机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-developer-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-developer-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-developer-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（安装独立 `.toml` 自定义 Subagents 至本地 `~/.codex/agents`）**：如需额外挂载 `agents/*.toml`，可在克隆仓库后运行 `python3 gzdc-sdlc-Developer-codex/install.py --global`。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
