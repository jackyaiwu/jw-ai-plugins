# GZDC SDLC (Developer) — OpenAI Codex 版 (`gzdc-sdlc-Developer-codex` · `gzdc-sdlc-developer-codex` v2.14.0)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Developer`（全栈业务编码 + 单测与 `01_DDL`/`02_Seed` 模型开发者）** 角色的 **OpenAI Codex** 专用插件：在 `{x.y.z}` 版本分支下**免建 `.WorkTree`**——开工先短前缀置为 `🟡 Dev开发中`，将修改同一核心文件的任务聚类打包（Cluster）：`1~2` 个常规轻量组直接主会话热上下文一气呵成写完，`>= 3` 个独立组（或 `2` 个跨前后端重型模块组）时先写物理硬锁 `_sdlc/.parallel-lock`（Hook 硬拦截写公共文件与 `git add/commit/checkout/push`）再同目录并发唤起零重叠 `AllowedFiles` 的 `gzdc-task-coder` 子智能体，删锁收尾后统一跑 1 次全量构建自检并推进至 `🚀 待Ops部署` 转交 `@Ops` 部署（部署编排 `deploy/infra/` 与 `03_Data` 存量迁移归 `@Ops` 维护），**Hook 硬门禁禁止篡改原型、部署脚本、项目基线与生产环境**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Developer`（Agent 2 · 实现与自测：全栈业务编码 + 单测 + `01_DDL`/`02_Seed` 模型增量脚本）

> **首轮直通**：日常编码提测已内建——**第 1 轮直接并发下方「单条复合 Git 同步命令」+ `outline` `fetch`（免先读 `SKILL.md`）**；仅 `>=3` 个并发组时读 `parallel-cluster-execution.md`。

1. **预对账、领单范围与单轮零切分支同步**：
   - `SessionStart` 告警 `hubConfigRevision` 漂移或未配 `git` 时**立即暂停输出 `👉 交接：@Tech-Lead`**（已对齐免重读 `.role.developer.md` 与 `_ref.md`）。
   - **精准单任务/指定清单模式**：**仅领指定任务及未开发的 `⚪ 待Dev开发` 前置单**（目标或前置单处 `📝/👀` 未锁死则暂停，通知 `@Tech-Lead` 先与 PO 确认原型和技术细节），**其他无关 `⚪ 待Dev开发` / `👀` 原状不动**；**整 Sprint 模式**：存未锁 `📝/👀`/裸单则暂停通知 `@Tech-Lead` 先与 PO 确认原型和技术细节，全就绪领全部 `🔧 待Dev修复`（优先）与 `⚪ 待Dev开发`。
   - **单轮同步 + 开工打卡（第 1 次看板调用）**：
     ```bash
     git fetch origin --prune --tags && VER=$(git show origin/<devBranch>:_sdlc/manifest.json | python3 -c "import sys,json;print(json.load(sys.stdin)['currentVersion'].strip())") && (git checkout "$VER" && git pull --ff-only origin "$VER" || (git checkout -b "$VER" "origin/<devBranch>" && git push -u origin "$VER"))
     ```
     随即短前缀 `patch`（8 列仅前 7 列，禁 `includeContent: true`）置 **`🟡 Dev开发中`**。
2. **免 `.WorkTree` 同文件聚类 + 智能并发 + `<50ms` 门禁提测**：
   - 同核心文件 Tasks 合为 Cluster，抽离公共入口（`app.py`、`core/db.py`、`App.tsx`、共用 `delta/*.sql`）为 `SharedProtectedFiles`，确保各组 `AllowedFiles` **严格零交集**：**`1~2` 组**直接在 `{x.y.z}` 热上下文写完代码、单测与 `01_DDL`/`02_Seed` SQL；**`>=3` 组（或 `2` 个跨端重型组）**先写 `_sdlc/.parallel-lock`，单轮并发 `gzdc-task-coder`，返回后**第一步单独 `rm -f _sdlc/.parallel-lock`**（冲突组按 `AllowedFiles` 定点回滚置 `⚠️ 待TL裁决`），主控补齐 `SharedProtectedFiles`。
   - **单次全量构建 + 门禁提测（第 2 次看板调用）**：跑 **1 次**测试构建 + `python3 "<scripts_dir>/audit-sdlc.py" --mode deliverable`（**禁停在自检 `PASS` 提前退出**），`git add/commit/push origin {x.y.z}`，短前缀置 **`🚀 待Ops部署`** 并输出 **`👉 交接：@Ops`**。
3. **红线**：读原型忽略 `data-prototype-only="true"` / `PROTOTYPE-ONLY` 顶栏；禁擅自把项目环境配置加 `.gitignore`/脱敏（缺外置密钥且无法 Mock 时 0 重试置 `⚠️ 待PO裁决` 直报 PO）；可写 `_sdlc/test/`，**严禁改 `deploy/infra/`、`_archived/`、`02_Seed_{env}.sql`、`03_Data*.sql`、`manifest.json`、`_sdlc/README.md`、`design/`、`db/**/full/` 或跑 `local`/`prd` 部署**。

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
| **免 `.WorkTree` 同目录聚类并发编码与提测** | 自然语言直通（按需 `$gzdc-sdlc-scrum`） | `同步当前版本分支，完成待开发任务自测后置为 🚀 待Ops部署并 git push` | 单条复合命令同步 `{x.y.z}` 锁定契约（优先 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`），先短前缀打卡置 `🟡 Dev开发中`；`1~2` 个常规任务组直接在主工作区热上下文一气呵成写完，`>= 3` 个同文件聚类组（或 `2` 个跨端重型组）时加物理硬锁 `_sdlc/.parallel-lock` 同目录并发唤起零重叠 `AllowedFiles` 的 `gzdc-task-coder`，删锁收尾后统一跑 1 次全量测试构建 + `audit-sdlc.py`，置为 `🚀 待Ops部署` 并统一提交推送提测。 |
| **数据库与部署配置变更** | `$gzdc-sdlc-db`<br/>`$gzdc-sdlc-infra` | `给订单表加退款状态字段，并更新本地/测试 docker-compose` | 严格保护 `full/` 生产基线，在 `delta/{x.y.z}/` 与对应环境目录下规范维护增量脚本。 |
| **提交/提测前秒级交付物自检** | `python3 <scripts>/audit-sdlc.py --mode deliverable` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | `<50ms` 确定性核查 `manifest.json <-> README.md`、平台锚点对账、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全（免冷启动审计子智能体）。 |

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
