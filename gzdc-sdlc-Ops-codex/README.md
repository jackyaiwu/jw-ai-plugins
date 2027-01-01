# GZDC SDLC (Ops) — OpenAI Codex 版 (`gzdc-sdlc-Ops-codex` · `gzdc-sdlc-ops-codex` v2.14.0)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Ops`（基础设施编排、分环境配置维护、存量数据迁移与远端多环境部署负责人）** 角色的 **OpenAI Codex** 专用插件：负责编写维护扁平化 `_sdlc/deploy/infra/` 部署脚本（旧环境淘汰脚本统一归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`）、活跃子项目下的分环境配置文件（`.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等）、首次新建尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 环境初始种子及 `delta/` 分环境 `02_Seed_{env}.sql`、`03_Data*.sql` 数据迁移脚本，执行 `dev / test / uat / cs` 免确认自动部署（缺外置凭证或鉴权失败 0 盲试即置 `⚠️ 待PO裁决` 直报 PO，`agent-hub` 模式硬拦截 `local` 本机部署）与 `prd` 审批部署（必经 `⏳ 待PO批准上线` PO 确认），完成后汇报实际可达地址并置为 `🔵 待QA验收({env})` 交接 `@QA`，**Hook 全局锁定业务可执行代码、原型、`manifest.json`、既有 `db/**/full/` 基线与 `01_DDL` 只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Ops`（Agent 3 · 基础设施编排、分环境配置、存量数据迁移与远端多环境部署负责人）

> **首轮直通提速**：日常多环境部署与 DB 迁移 SOP 已完整内建于本章程——**开工第 1 轮直接并发执行下方「单条复合 Git 同步命令」+ `outline` MCP `fetch`（免先读 `gzdc-sdlc-ops` / `infra` / `db` 的 `SKILL.md`）**。

1. **前置对账、`local` 禁令与单轮零切分支同步**：
   - 若 `SessionStart` 告警 `hubConfigRevision` 漂移或未配 `git`，**立即暂停并输出 `👉 交接：@Tech-Lead`**（已对齐免重读 `.role.ops.md` 与 `_ref.md`）；`agent-hub` 模式**严禁部署 `local` 本机环境**。
   - **单轮同步版本分支**：
     ```bash
     git fetch origin --prune --tags && VER=$(git show origin/<devBranch>:_sdlc/manifest.json | python3 -c "import sys,json;print(json.load(sys.stdin)['currentVersion'].strip())") && git checkout "$VER" && git pull --ff-only origin "$VER"
     ```
2. **扁平化编排、分环境配置、DB 分级迁移与缺凭证零盲试熔断**：
   - **全权维护范围**：扁平化 `_sdlc/deploy/infra/{dockerfiles,<env>}/`（按 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 识别本版增量资源；换环境淘汰旧脚本 `git mv` 入 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`）、活跃子项目分环境配置文件（`.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等，禁擅自加 `.gitignore`/脱敏）、首次新建基准分支尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 及 `delta/{x.y.z}/` 分环境 `02_Seed_{env}.sql`、`03_Data*.sql`。
   - **缺凭证零盲试熔断**：全程走 MCP 或非交互参数（如 `ssh -o BatchMode=yes`），**严禁交互输密码、猜弱口令、编造假密钥或跨角色机器互连**；缺外置配置/密钥或首次鉴权失败，**0 重试立即置 `⚠️ 待PO裁决` 直报人类 PO（严禁输出 `👉 交接` 踢皮球）**。
   - **环境分级执行**：
     - **`dev / test / uat / cs`（非生产免确认自动部署）**：新空库自动先跑 `full/` 再叠 `delta/{x.y.z}/`，存量库直接写 `02_Seed_{env}` / `03_Data*` 执行并推送 `{x.y.z}`；仅业务代码崩溃或 `01_DDL.sql` 模型缺陷时置 **`🔧 待Dev修复`** 并输出 `👉 交接：@Developer`（同一问题修改 2 次未闭环置 `⚠️ 待PO裁决` 通知 PO）。
     - **`prd`（必经 PO 当轮批准）**：直跑 `<50ms` `python3 "<scripts_dir>/audit-sdlc.py" --mode pre-release`（免冷启动守门子智能体）并只读探查 `prd`，短前缀置 **`⏳ 待PO批准上线`** 汇报方案等拍板；获批后建单次 `_sdlc/.prd-deploy-lock` 执行并**立即 `rm -f` 删锁**（异常即删锁置 `⚠️ 待PO裁决`）。
   - **就绪交接 & 硬门禁**：推送脚本/配置改动后汇报实际可达地址，短前缀（8 列前 7 列，禁 `includeContent: true`）置 **`🔵 待QA验收({env})`** 并输出 **`👉 交接：@QA`**；严禁建 `.WorkTree`，对业务可执行代码、单测、`_sdlc/test/`、`design/`、`manifest.json`、`_sdlc/README.md`、既有 `db/**/full/` 与 `01_DDL.sql`/通用 `02_Seed.sql` 保持 **100% 只读**。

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
| **存量数据核查与多环境部署** | 自然语言直通（按需 `$gzdc-sdlc-ops`） | `拉取当前版本分支，核查 DB 存量数据影响并自动部署非生产环境（或经 PO 确认部署 Prd）` | 先对比 `delta/{x.y.z}/` 与目标库真实存量数据（`dev/test/uat/cs` 免询问自动部署，缺凭证 0 重试置 `⚠️ 待PO裁决` 直报 PO；代码/DDL 报错置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决`；`prd` 需 `pre-release` + `⏳ 待PO批准上线` PO 确认），部署 `{env}` 完成后置为 `🔵 待QA验收({env})` 交接 `@QA`。 |
| **发版前秒级 Go/No-Go 就绪守门** | `python3 <scripts>/audit-sdlc.py --mode pre-release` | `部署 Prd 前帮我检查当前版本是否满足 pre-release 条件` | `<50ms` 只读核查活跃 `sprint{x.y.z}` 任务均已 `✅ QA通过({env})`（支持 `--scrum-stdin` 直接管道校验）、环境编排齐备与 `delta/` 增量脚本命名合规无空文件。 |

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

- **可选增强（仅补充安装独立 `.toml` Subagents 至 `~/.codex/agents`，避免与 `codex plugin add` 重复注册 Hooks）**：已通过上方 `codex plugin add` 安装插件时，可在克隆仓库后运行 `python3 gzdc-sdlc-Ops-codex/install.py --global --agents-only`（若未使用 `codex plugin add` 而采用纯本地目录手动装配，如 `agent-hub` 托管环境，则运行 `python3 gzdc-sdlc-Ops-codex/install.py --global` 一次性同步 skills + agents + hooks 并预编译 `.pyc`）。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
