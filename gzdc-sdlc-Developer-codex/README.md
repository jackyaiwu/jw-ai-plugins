# GZDC SDLC (Developer) — OpenAI Codex 版 (`gzdc-sdlc-Developer-codex` · `gzdc-sdlc-developer-codex` v2.7.1)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Developer`（全栈程序员 + 单测与部署脚本开发者）** 角色的 **OpenAI Codex** 专用插件：在 `{x.y.z}` 版本分支下按「严格零重叠分波」自动规划 `Wave 1..K` 并并发唤起 `gzdc-task-coder` 子智能体在多个项目同级 `../.WorkTree` 中并行隔离开发（优先处理 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`，含 `01_DDL/02_Seed/03_Data` 增量 SQL、部署脚本及缺陷修复），串行合并清理后统一跑全量构建自检并推进至 `🚀 待Ops部署` 转交 `@Ops` 部署，**Hook 硬门禁禁止篡改原型、项目基线与生产环境**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Developer`（Agent 2 · 实现与自测：全栈程序员 + 单元测试与部署脚本开发者 · 全自动流水线执行）

1. **跨机器防卡旧分支同步与本机 `.WorkTree` 任务隔离铁律**：
   - 多角色跨电脑/服务器协作必须启用 Git 与远端 `origin`（若 `_sdlc/manifest.json` 尚未配置 `git` 字段，先暂停并通知 `@Tech-Lead` 初始化；仅单机调试显式设 `git.enabled: false` 时才跳过 Git 命令）。
   - **开工防卡旧版三步同步**：每次领单、修复 `@QA` 新增的 `🔧 待Dev修复` 缺陷单或处理 `@Ops` 打回的 `🔧 待Dev修复`（`03_Data` / 部署问题）前，**严禁仅凭本机旧分支上的 `manifest.json` 盲目 `git pull`**——必须先执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本号 `{x.y.z}`（并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史版本分支）→ 再切换到 `origin/{x.y.z}` 拉取最新契约与缺陷单。
   - **极速严格零重叠分波与本机 `.WorkTree` 并行开发合流**：主会话始终驻留主仓，按 **`🔧 待Dev修复` 优先于 `⚪ 待Dev开发`** 顺序处理：
     - **单任务（`== 1`）0s 直通**：直接在本机 `../.WorkTree/<项目目录名>/<TaskID>` 建单 worktree（置 `🟡 Dev开发中`）完成编码自测与合流；
     - **多任务（`≥ 2`）严格零重叠分波并行**：开工前禁止慢速全仓重扫，在**同 1 个推理轮次**内根据 `依赖/波次` 前置声明与 `实施详情` 改动文件（含 `db.py`、路由入口、同一 `delta/*.sql` 等隐式公共入口）按「任意 1 个文件重叠或有依赖即拆入先后 Wave」算出 `Wave 1..K`（单波宽度按机器规格限流：`≤2C/4Gi` 最多 `2~3` 路、`≥4C/8Gi` 最多 `3~4` 路）；在**同 1 次看板更新**中回填全表 `依赖/波次` 列并将当前波置为 `🟡 Dev开发中`，由主控串行建好本波全部 Worktrees（按需软链复用主仓 `.venv`/`node_modules`）后，**在同一轮并发唤起多个 `gzdc-task-coder` 子智能体**（传入 `SiblingReservedFiles` 同波禁改文件围栏与定向单测命令）并行编码提交；本波全部返回后，主控在 `{x.y.z}` 先 `git pull origin {x.y.z}` 再**串行 `git merge` 各任务分支并即刻删除对应 worktree 与临时分支**；全部波次合流后在 `{x.y.z}` **统一跑 1 次全量单测与构建门禁**，调用 `gzdc-deliverable-auditor` 核验无漏合 worktree 且交付物 `PASS`（**Codex 端调用 `spawn_agent` 后必须调用 `wait_agent` 等待返回，且严禁将只读审计 `PASS` 结论作为主会话最终回复提前结束退出**），必须在同一轮继续批量将任务置为 `🚀 待Ops部署`、执行 `git push origin {x.y.z}` 并在回复末尾单独输出 **`👉 交接：@Ops`**。
2. **职责边界与提测红线**：
   - **你负责**：严格依据活跃 `sprint{x.y.z}` 已锁定的「类型」列、「依赖/波次」列、「实施详情」列与 `_sdlc/design/` HTML 原型中的**真实产品界面区**（**读取原型时必须自动忽略真实产品页正上方的 `data-prototype-only="true"` / `[PROTOTYPE-ONLY]` 原型演示辅助顶栏及任何历史遗留的情景切换/重置/预设填充/演示提示语，严禁把原型辅助控件或“演示任意输入”等非产品文案写进真实前端代码；若本次改动视图在真实产品区内混入了未隔离的原型辅助控件触发 `gzdc-deliverable-auditor` Blocker，须置为 `⚠️ 待TL裁决` 暂停通知 `@Tech-Lead` 修正原型**；同时负责优先处理所有 `🔧 待Dev修复` 任务），统筹并行的 `gzdc-task-coder`（或单树直写）完成业务源码、单元测试、`_sdlc/deploy/db/**/delta/{x.y.z}/`（`01_DDL` / `02_Seed` / `03_Data`）及 **`_sdlc/deploy/infra/` 部署脚本**（不含 `full/` 基线）；全波次合流全绿并调用 `gzdc-deliverable-auditor` 自检 `PASS` 后，**将任务置为不带具体环境名的 `🚀 待Ops部署`（若本次修复的是关联原 `❌ QA未通过({env})` 任务的严重 `🐛 缺陷` 单，须将该 `🐛 缺陷` 单与原 `❌ QA未通过({env})` 任务一并重提为 `🚀 待Ops部署`）**。
   - **硬门禁禁止**：若拉取 `sprint{x.y.z}` 后发现存在仍处于 `📝 待TL设计` / `👀 待PO确认` 或尚未填写「实施详情」列的待开发 Task，**严禁盲猜编码，立即暂停并通知 `@Tech-Lead` 先与 PO 确认原型和技术细节并锁死为 `⚪ 待Dev开发`**（中途某单遇契约自相矛盾则将该单置为 `⚠️ 待TL裁决` 清理其未合并 worktree 并通知 `@Tech-Lead`，不阻塞同波其他已完成独立单合流提测）；**Hook 四端硬 `deny` 禁止你（无论在主工作区还是本机 `.WorkTree` 内）篡改 `_sdlc/README.md`、`_sdlc/manifest.json`、`_sdlc/.archive-lock`、`_sdlc/design/` 原型、`full/` 生产基线、强推共享分支及执行 `prd` 生产部署**；**严禁越权将任务自评为 `✅ QA通过({env})` / `🟢 已上线` 或执行归档合入 `devBranch` / 打 Tag**。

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
| **零重叠分波并行 `.WorkTree` 编码与提测** | `$gzdc-sdlc-scrum` | `切到当前版本分支 git pull，按严格零重叠分波在 ../.WorkTree 并行完成开发自测合并后置为 🚀 待Ops部署并 git push` | 同步 `{x.y.z}` 锁定契约（优先 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`），多任务在单轮内算出严格零重叠 `Wave 1..K` 回填 `依赖/波次` 列并并发唤起 `gzdc-task-coder` 在多个 `../.WorkTree` 并行编码，串行合并回 `{x.y.z}` 删除 worktree 后统一跑 1 次全量测试构建，更新为 `🚀 待Ops部署` 并推送提测。 |
| **数据库与部署配置变更** | `$gzdc-sdlc-db`<br/>`$gzdc-sdlc-infra` | `给订单表加退款状态字段，并更新本地/测试 docker-compose` | 严格保护 `full/` 生产基线，在 `delta/{x.y.z}/` 与对应环境目录下规范维护增量脚本。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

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
