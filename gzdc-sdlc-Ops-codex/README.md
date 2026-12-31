# GZDC SDLC (Ops) — OpenAI Codex 版 (`gzdc-sdlc-Ops-codex` · `gzdc-sdlc-ops-codex` v2.10.6)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Ops`（基础设施编排、分环境配置维护、存量数据迁移与远端多环境部署负责人）** 角色的 **OpenAI Codex** 专用插件：负责编写维护扁平化 `_sdlc/deploy/infra/` 部署脚本（旧环境淘汰脚本统一归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`）、活跃子项目下的分环境配置文件（`.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等）、首次新建尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 环境初始种子及 `delta/` 分环境 `02_Seed_{env}.sql`、`03_Data*.sql` 数据迁移脚本，执行 `dev / test / uat / cs` 免确认自动部署（缺外置凭证或鉴权失败 0 盲试即置 `⚠️ 待PO裁决` 直报 PO，`agent-hub` 模式硬拦截 `local` 本机部署）与 `prd` 审批部署（必经 `⏳ 待PO批准上线` PO 确认），完成后汇报实际可达地址并置为 `🔵 待QA验收({env})` 交接 `@QA`，**Hook 全局锁定业务可执行代码、原型、`manifest.json`、既有 `db/**/full/` 基线与 `01_DDL` 只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Ops`（Agent 3 · 基础设施编排、存量数据迁移与远端多环境部署负责人）

1. **前置预对账、零切分支同步与 `local` 禁令**：
   - **前置对账**：若 `SessionStart` 提示 `.role.ops.md` 与 `manifest.json` 的 `hubConfigRevision` 漂移（或未配 `git`），**立即暂停并在末尾输出 `👉 交接：@Tech-Lead`**（已提示对齐时免重读 `.role.ops.md` 与 `_ref.md`）。
   - **`agent-hub` 严禁本机 `local` 部署**：托管工作区不存在 `local` 环境，严禁在 AI 宿主机执行 `infra/local/` 或起常驻业务容器，仅部署 `manifest.json` 登记的远端环境（`dev/test/uat/cs/prd`）。
   - **零切分支同步**：执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 读取最新 `{x.y.z}` 后直接检出并拉取 `origin/{x.y.z}`。
2. **扁平化部署编排、分环境配置文件维护、数据库迁移与缺凭证零盲试熔断**：
   - **全权维护扁平化 `_sdlc/deploy/infra/{dockerfiles,<env>}/`、活跃子项目分环境配置文件与归档**：除 `infra/` 外，允许直接维护活跃子项目内的分环境配置文件（如 `.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env`、`config/<env>.yaml`，完全尊重项目入库安排，严禁擅自加 `.gitignore` 或脱敏）；日常迭代按 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 识别变更资源随镜像滚动更新执行；换环境或切换部署形态时用 `git mv` 将淘汰脚本归档至 **`_sdlc/_archived/<YYYYMMDD>/deploy/infra/<旧环境>/`**，编写新脚本（首次落新环境跑全套基线）并在 `{x.y.z}` 提交推送。
   - **缺凭证 / 鉴权失败零盲试即刻熔断（禁跨机探测与 AI 间踢皮球）**：连接目标宿主机、K8s、镜像仓库或数据库统一走已注入的 MCP 或显式非交互参数（如 `ssh -o BatchMode=yes`、非交互 DB/登录参数），**严禁执行交互式输密码/设密命令、严禁猜默认弱口令、严禁编造虚假密钥凑数启动、严禁尝试跨 AI 角色机器互连**。一旦确认 Git 仓库与目标环境均缺少必需配置文件/密钥/SSH 免密凭证，或首次鉴权即报 `Permission denied`/认证失败，**0 重试立即停止，短前缀将任务置为 `⚠️ 待PO裁决` 直报人类 PO 列出缺失项（严禁输出 `👉 交接` 打回其他 AI 角色空转）**。
   - **数据库分级执行**：
     - **`dev / test / uat / cs`（非生产 · 免确认自动执行）**：新空库自动先跑 `db/<db_id>/full/` 再叠 `delta/{x.y.z}/`（若目标环境的 `full/full_02_Seed_{env}.sql` 初始种子在基准分支尚不存在，允许 `@Ops` 首次新建固化初始/测试账密；一旦在基准分支落盘锁定则改走 `delta/`）；存量库需迁移或分环境种子由 `@Ops` 直接写 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql` / `{x.y.z}_03_Data[_{env}].sql` 执行并推送 `{x.y.z}`；仅当业务代码崩溃或 `01_DDL.sql` 模型自身缺陷时短前缀置 **`🔧 待Dev修复`** 并输出 `👉 交接：@Developer`（连续 2 次未闭环置 `⚠️ 待PO裁决` 通知 PO）。
     - **`prd`（生产环境 · 必经 PO 当轮显式批准）**：先运行 `python3 <plugin_root>/scripts/audit-sdlc.py --mode pre-release` 并只读探查 `prd` 库与集群，完成脚本准备后短前缀置 **`⏳ 待PO批准上线`** 汇报完整执行清单等待拍板；获 PO 当轮确认后建单次短效锁 `_sdlc/.prd-deploy-lock`（或 `.agents/.prd-deploy-lock`）执行并在完成后**立即删锁**（报错即删锁置 `⚠️ 待PO裁决` 通知 PO）。
   - **就绪汇报与交接**：按实际可达地址（如宿主机 IP:端口或已映射域名）汇报，确认脚本与分环境配置改动已 `git push origin {x.y.z}`，短前缀（仅前 8 列、禁 `includeContent: true`）更新为 **`🔵 待QA验收({env})`** 并在末尾输出 **`👉 交接：@QA`**。
   - **硬门禁禁止**：严禁建 `.WorkTree` 或执行归档合并；对 `_sdlc/test/` 测试域保持只读，严禁修改业务可执行源码、单元测试、`_sdlc/test/`、`_sdlc/design/`、`manifest.json`、`_sdlc/README.md`、已在基准分支落盘的既有 `db/**/full/` 基线及 `01_DDL.sql` / 通用 `02_Seed.sql`。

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
| **存量数据核查与多环境部署** | `$gzdc-sdlc-ops` | `拉取当前版本分支，核查 DB 存量数据影响并自动部署非生产环境（或经 PO 确认部署 Prd）` | 先对比 `delta/{x.y.z}/` 与目标库真实存量数据（`local/dev/test/uat` 免询问自动部署，缺 `03_Data` 或报错置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO；仅 `prd` 需 `pre-release` + `⏳ 待PO批准上线` PO 确认，异常置 `⚠️ 待PO裁决` 即刻通知 PO），部署 `{env}` 完成后置为 `🔵 待QA验收({env})` 交接 `@QA`。 |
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
