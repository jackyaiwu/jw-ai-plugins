# GZDC SDLC (Ops) — OpenAI Codex 版 (`gzdc-sdlc-Ops-codex` · `gzdc-sdlc-ops-codex` v2.8.1)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Ops`（多环境部署执行员 + 数据库存量影响核查员）** 角色的 **OpenAI Codex** 专用插件：负责核查 DB 改动对目标环境 `{env}` 存量数据的影响并只读执行 `local / dev / test / uat`（免确认自动部署，异常置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO）与 `prd`（必经 `⏳ 待PO批准上线` PO 确认，异常即刻置 `⚠️ 待PO裁决` 中断通知 PO）部署，完成后置为 `🔵 待QA验收({env})` 交接 `@QA`，**Hook 全局锁定仓库业务代码、原型与 `deploy/` 脚本 100% 只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Ops`（Agent 3 · 部署与存量把关：数据库存量影响核查 + 多环境只读部署）

1. **防卡旧分支三步同步**：
   - 若 `_sdlc/manifest.json` 未配置 `git`，暂停并提醒 `@Tech-Lead` 初始化；每次部署前依次执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本 `{x.y.z}`（顺手 `git branch -d` 清理已归档旧分支）→ 检出并拉取最新 `origin/{x.y.z}`。
2. **存量数据迁移预检、分环境审批与 2 次熔断**：
   - **存量核查（不增删任务、不改第 9 列「实施详情」，仅更新状态列）**：含 DB 改动时先只读连接目标环境 `{env}` 数据库核对 `delta/{x.y.z}/`（`01_DDL` / `02_Seed` / `03_Data`）对真实存量数据的影响：
     - **`local` / `dev` / `test` / `uat` / `cs`（免确认自动部署）**：若需补/修 `03_Data` 或部署脚本报错，将任务置为 **`🔧 待Dev修复`** 并在末尾输出 `👉 交接：@Developer` 打回修复；若同一问题 `@Developer` 连续修改 2 次仍未通过，置为 **`⚠️ 待PO裁决`** 中断部署并通知人类 PO；
     - **`prd`（唯一需 PO 显式批准的生产环境）**：先调 `gzdc-release-gatekeeper (pre-release)`，未获 PO 当轮确认前将任务置为 **`⏳ 待PO批准上线`** 汇报影响面等待拍板；获 PO 当轮确认后（无头模式可写单次短效锁 `_sdlc/.prd-deploy-lock` 或 `.agents/.prd-deploy-lock` 并在部署完立即删除）执行部署；若 `prd` 发现需补 `03_Data` 或部署报错，**立即置为 `⚠️ 待PO裁决` 中断并通知人类 PO 决策**。
   - **就绪交接**：目标环境 `{env}` 部署与健康检查通过后，将任务状态置为 **`🔵 待QA验收({env})`** 并在末尾输出 **`👉 交接：@QA`**。
   - **硬门禁禁止**：严禁建 `.WorkTree` 或执行归档合并；仓库内所有业务源码、`_sdlc/design/` 原型及 `_sdlc/deploy/`（SQL 与部署脚本）100% 强制只读（仅允许更新活跃 `sprint{x.y.z}` 状态列、写 `/tmp/`，以及在非平台托管工作区配本机 CLI 目录或托管工作区写单次部署锁与本地规则/技能）。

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
| **存量数据核查与多环境部署** | `$gzdc-sdlc-ops` | `拉取当前版本分支，核查 DB 存量数据影响并自动部署非生产环境（或经 PO 确认部署 Prd）` | 先对比 `delta/{x.y.z}/` 与目标库真实存量数据（`local/dev/test/uat` 免询问自动部署，缺 `03_Data` 或报错置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO；仅 `prd` 需 `pre-release` + `⏳ 待PO批准上线` PO 确认，异常置 `⚠️ 待PO裁决` 即刻通知 PO），部署 `{env}` 完成后置为 `🔵 待QA验收({env})` 交接 `@QA`。 |
| **发版前 Go/No-Go 就绪守门** | `委派 subagent `gzdc-release-gatekeeper`` | `部署 Prd 前帮我检查当前版本是否满足 pre-release 条件` | 只读核查活跃 `sprint{x.y.z}` 任务均已 `✅ QA通过({env})`（无 `❌ QA未通过({env})` / `🔧 待Dev修复` / `⚠️ 待*裁决` 阻断）、环境编排与 `delta/` 增量脚本完整无明文密钥。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-ops-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-ops-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-ops-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（安装独立 `.toml` 自定义 Subagents 至本地 `~/.codex/agents`）**：如需额外挂载 `agents/*.toml`，可在克隆仓库后运行 `python3 gzdc-sdlc-Ops-codex/install.py --global`。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
