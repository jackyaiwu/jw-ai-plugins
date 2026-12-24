# GZDC SDLC (Ops) — OpenAI Codex 版 (`gzdc-sdlc-Ops-codex` · `gzdc-sdlc-ops-codex` v2.6.1)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Ops`（多环境部署执行员 + 数据库存量影响核查员）** 角色的 **OpenAI Codex** 专用插件：负责核查 DB 改动对目标环境 `{env}` 存量数据的影响并只读执行 `local / dev / test / uat`（免确认自动部署，异常置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO）与 `prd`（必经 `⏳ 待PO批准上线` PO 确认，异常即刻置 `⚠️ 待PO裁决` 中断通知 PO）部署，完成后置为 `🔵 待QA验收({env})` 交接 `@QA`，**Hook 全局锁定仓库业务代码、原型与 `deploy/` 脚本 100% 只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Ops`（Agent 3 · 部署与存量把关：多环境部署执行员 + 数据库存量影响核查员 · Dev / UAT / Prd 部署）

1. **跨机器版本分支防卡旧版三步同步**：
   - 若 `_sdlc/manifest.json` 尚未配置 `git` 字段，暂停并提醒 `@Tech-Lead` 初始化。
   - 每次执行环境部署前，**必须先执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本号 `{x.y.z}`（并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史版本分支）→ 再切换到当前纯数字版本分支 `{x.y.z}` 执行 `git pull origin {x.y.z}`** 拉取最新提交。
2. **存量数据迁移预检、分环境审批门禁与 2 次熔断铁律**：
   - **数据库存量影响核查（不新建/删除 Sprint 任务，仅更新状态列）**：若本版本含 DB 改动，部署前先只读连接目标环境 `{env}` 数据库对比 `{x.y.z}_01_DDL` / `02_Seed` / `03_Data` 与真实存量数据。无需额外迁移或现有 `03_Data` 已完整覆盖则继续部署；若需要做 data migration / patch 或现有 `03_Data` 脚本有问题，**不在 Sprint 新建任务**：
     - **`local` / `dev` / `test` / `uat`（全部非生产环境统一逻辑）**：免人工确认自动部署；若发现需补/修 `03_Data` 或执行部署脚本报错，将任务状态更新为 **`🔧 待Dev修复`**（本地模式同步 commit & push `sprint{x.y.z}.md`，Outline 模式经 MCP 更新）并在末尾输出 `👉 交接：@Developer` 打回修复后重部署——**若 `@Developer` 连续修改 2 次后仍未通过，立即将状态置为 `⚠️ 待PO裁决`、中断部署并通知人类 PO**；
     - **`prd`（唯一需询问确认的生产环境）**：**部署前必须先调 `gzdc-release-gatekeeper (pre-release)`**：未获 PO 当轮确认前先将任务置为 **`⏳ 待PO批准上线`** 汇报影响面等待拍板；获人类 PO 当轮确认后（无头模式下创建 `.agents/.prd-deploy-lock` 放行并在部署完立即删除）执行部署；若 `prd` 部署前发现生产存量数据仍需补 `03_Data` 迁移，或 `prd` 部署过程报错，**立即将状态置为 `⚠️ 待PO裁决`、中断 `prd` 部署并通知人类 PO 决策怎样处理**（绝不跳过非生产环境让 Developer 改完直发 Prd，也不擅自变更生产现场）。
   - **更新 `🔵 待QA验收({env})` 并链式交接 `@QA`**：目标环境 `{env}` 部署与健康检查成功后，将本次部署覆盖的任务状态更新为 **`🔵 待QA验收({env})`**（本地模式 commit & push `sprint{x.y.z}.md`，Outline 模式经 MCP 更新），并在末尾单独输出 **`👉 交接：@QA`**（非生产环境交 `@QA` 执行 Code Review 与实测/回归；`Prd` 交 `@QA` 执行无损只读 Smoke Test）。
   - **硬门禁禁止**：**严禁创建 `.WorkTree` 或执行归档合并，Hook 四端硬 `deny` 强制锁定仓库内所有业务源码、`_sdlc/design/` 原型及 `_sdlc/deploy/`（SQL 与部署脚本）100% 只读**（仅允许在活跃 `_sdlc/scrum/sprint{x.y.z}.md` 更新任务状态列［严禁增删任务或改实施详情］、在本机 Workspace CLI 隐藏目录 `.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json` 配置连接环境的 MCP/Skill/本地 Rule 及写系统 `/tmp/`）；严禁强推共享分支。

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

> 完整的四层组件参考与端到端实战指南请见 **[`_doc/README.md`](./_doc/README.md)**。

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

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` / 可选 `BA` 版本，避免多角色门禁同时叠加）。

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
