# GZDC SDLC (Developer) — OpenAI Codex 版 (`gzdc-sdlc-Developer-codex` · `gzdc-sdlc-developer-codex` v2.10.7)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Developer`（全栈业务编码 + 单测与 `01_DDL`/`02_Seed` 模型开发者）** 角色的 **OpenAI Codex** 专用插件：在 `{x.y.z}` 版本分支下按「严格零重叠分波」自动规划 `Wave 1..K` 并并发唤起 `gzdc-task-coder` 子智能体在项目同级 `../.WorkTree` 中并行隔离开发，串行合并清理后统一跑全量构建自检并推进至 `🚀 待Ops部署` 转交 `@Ops` 部署（部署编排 `deploy/infra/` 与 `03_Data` 存量迁移归 `@Ops` 维护），**Hook 硬门禁禁止篡改原型、部署脚本、项目基线与生产环境**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Developer`（Agent 2 · 实现与自测：全栈业务编码 + 单测 + `01_DDL`/`02_Seed` 模型增量脚本）

1. **前置预对账、零切分支同步与当波并发 `>= 2` `.WorkTree` 开发**：
   - **前置门禁与按派单范围领单**：若 `SessionStart` 提示 `.role.developer.md` 与 `manifest.json` 的 `hubConfigRevision` 漂移（或未初始化 `git`），**立即暂停并在末尾输出 `👉 交接：@Tech-Lead`**（已提示对齐时免重读 `.role.developer.md` 与 `_ref.md`）。**严格遵守上游派单范围**：
     - **精准单任务/指定清单模式**（上游 `@Tech-Lead` 交接或人类指令指定了目标 `<TaskID>` 清单）：**仅领取并流转所指定的任务**（若目标单显式依赖了 Sprint 内其他尚未开发的 `⚪ 待Dev开发` 前置单，自动将该前置单一并纳入；若目标单或其前置依赖单仍处 `📝 待TL设计` / `👀 待PO确认` 或缺锁定「实施详情」，暂停并 `👉 交接：@Tech-Lead`），**Sprint 内其他已登记的无关 `⚪ 待Dev开发` / `👀 待PO确认` 任务保持原状不动，严禁擅自顺手全量开发**；
     - **整 Sprint 模式**（指令为「执行整个 Sprint」或未限定具体任务）：先检查全 Sprint 活跃任务，若仍混有 `📝 待TL设计` / `👀 待PO确认` 或缺锁定「实施详情」的裸单，暂停并通知 `@Tech-Lead` 先与 PO 确认原型和技术细节；全部就绪时领取所有 `🔧 待Dev修复` 与 `⚪ 待Dev开发` 任务。
   - **零切分支同步**：执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 读取真实活跃版本 `{x.y.z}` 后直接检出拉取 `origin/{x.y.z}`（免来回切换 `<devBranch>` 破坏增量编译缓存）。
   - **执行策略（`🔧 待Dev修复` 优先于 `⚪ 待Dev开发`）**：
     - **先做严格零重叠分波规划**：按改动文件零交集与前置依赖划分 `Wave 1..K`（`2~4` 路上限），在 Outline 用短前缀 `patch`（仅前 8 列，不碰第 9 列详情、禁 `includeContent: true`）回填 `依赖/波次` 与 `🟡 Dev开发中`；
     - **当波仅 1 单（`len(wave_tasks) == 1`，含全迭代单任务或重叠拆波后的单单波次）**：直接在当前 `{x.y.z}` 分支热上下文直通完成业务源码、单测及代码绑定的 `delta/{x.y.z}/{x.y.z}_01_DDL.sql` / 通用 `{x.y.z}_02_Seed.sql` 并本地 commit，零 Worktree 与子智能体冷启动损耗；
     - **当波并发 `>= 2` 单（`len(wave_tasks) >= 2`）**：主控串行建好本波 `../.WorkTree/<项目目录名>/<TaskID>`（软链 `.venv`/`node_modules` 时确保 `.gitignore` 不带尾斜杠、严禁软链入库）后并发唤起 `gzdc-task-coder` 子智能体并行编码；本波返回后在 `{x.y.z}` 串行 `git merge` 并即刻删除对应 worktree 与临时分支（遇契约冲突仅将局部单置 `⚠️ 待TL裁决` 并清理其 worktree）。
   - **全量构建 + 秒级 `audit-sdlc.py` 门禁 + 同轮提测**：全波次完成后统一跑 1 次全量测试构建与 `python3 <plugin_root>/scripts/audit-sdlc.py --mode deliverable` 秒级合规门禁（**严禁停在自检 `PASS` 提前退出**），同轮短前缀将任务批量置为 `🚀 待Ops部署`、`git push origin {x.y.z}` 并在末尾输出 **`👉 交接：@Ops`**。
2. **职责边界、非交互配置纪律与硬门禁红线**：
   - 读取 `_sdlc/design/` 原型时自动忽略正上方 `data-prototype-only="true"` / `[PROTOTYPE-ONLY]` 演示辅助顶栏，严禁把任何原型辅助控件或演示文案写进真实业务代码。
   - **配置入库中立与非交互初始化**：完全尊重项目对各环境配置/账密的入库安排（**严禁擅自将项目环境配置文件加入 `.gitignore` 或改成脱敏空壳**）；涉及登录鉴权初始化时优先通过配置文件或 `02_Seed.sql` 固化非交互默认测试账密，严禁设计必须靠部署机交互式 CLI 设密或仅打印在容器日志的随机初始口令。若因缺失外置配置/密钥且无法单测 Mock 而阻塞，0 重试即刻置 `⚠️ 待PO裁决` 直报人类 PO（严禁交互输密码、猜弱口令或跨角色机器探测）。
   - **硬门禁禁止**：对 `_sdlc/test/` 验收测试域可读可写，但严禁修改 `_sdlc/deploy/infra/`、`_sdlc/_archived/`、分环境 `02_Seed_{env}.sql` 或 `03_Data*.sql`（均归 `@Ops` 负责；业务目录内的分环境配置文件双方均可按需维护）；严禁篡改 `manifest.json`、`_sdlc/README.md`、`_sdlc/design/` 原型、`deploy/db/**/full/` 基线、在 `agent-hub` 宿主机启动常驻 `local` 服务、强推共享分支或执行 `prd` 部署。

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

- **可选增强（仅补充安装独立 `.toml` Subagents 至 `~/.codex/agents`，避免与 `codex plugin add` 重复注册 Hooks）**：已通过上方 `codex plugin add` 安装插件时，可在克隆仓库后运行 `python3 gzdc-sdlc-Developer-codex/install.py --global --agents-only`（若未使用 `codex plugin add` 而采用纯本地目录手动装配，如 `agent-hub` 托管环境，则运行 `python3 gzdc-sdlc-Developer-codex/install.py --global` 一次性同步 skills + agents + hooks 并预编译 `.pyc`）。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
