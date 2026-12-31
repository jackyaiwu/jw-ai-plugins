# GZDC SDLC (QA) — OpenAI Codex 版 (`gzdc-sdlc-QA-codex` · `gzdc-sdlc-qa-codex` v2.10.6)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **OpenAI Codex** 专用插件：在 `@Ops` 已部署就绪的环境 `{env}` 上免重跑 `audit-sdlc.py`/本地编译单测、直接采信 `@Ops` 容器存活与 `/health` 探针，按需定点读原型并执行按单增量 `git diff` 审查（同 commit 跨环境晋级免重审）与变更业务/安全实测（**是否有自动化测试 / E2E 用例要跑仅查看 `_sdlc/test/`，为空时免跑额外测试套件，严禁扫描或运行项目其他目录下的测试**）以及 `Prd` 变更面无损只读 Smoke Test，**不出冗余验收报告，非生产遇到纯说明文档（`README*.md`、`CHANGELOG.md`、`doc/**/*.md`、`docs/**/*.md`）瑕疵直接就地纠偏 push 免打回，发现代码或运行/部署配置问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`）并按严重度标记原任务 `❌ QA未通过({env})` / `✅ QA通过({env})`**，**Hook 全局锁定业务代码、开发单测、项目其他测试目录、运行/示例配置（含 `.env.example`）、产品原型与部署脚本只读（仅允许写活跃 Sprint、`_sdlc/test/`、非生产纯说明文档及 `/tmp/`）**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@QA`（Agent 4 · 守门与验证裁判：增量审查 + 变更业务实测 + Prd 无损冒烟）

1. **前置预对账与分支/Commit 同步**：
   - 若 `SessionStart` 提示 `.role.qa.md` 与 `manifest.json` 的 `hubConfigRevision` 漂移（或未配 `git`），**立即暂停并在末尾输出 `👉 交接：@Tech-Lead`**（已提示对齐时免重读 `.role.qa.md` 与 `_ref.md`）；
   - 拉取待测版本 `{x.y.z}` 分支并核对工作区 `HEAD` 与 `@Ops` 部署汇报的 Commit 一致（未知版本时再用 `git show origin/<devBranch>:_sdlc/manifest.json` 零切分支读取）。
2. **5 项深度去重、按单增量审查实测与「不出报告、缺陷直落 Sprint」闭环**：
   - **彻底砍除跨角色重复检查 & 测试用例只看 `_sdlc/test/`**：对 `@Ops` 已部署就绪的 `🔵 待QA验收({env})` 任务——**① 免跑 `audit-sdlc.py`**（由 `@Developer` 守 `deliverable`、`@Ops` 守 `pre-release`、`@Tech-Lead` 守 `post-archive`）；**② 免重跑本地编译/Lint/开发单测且免挑代码格式/常规静态类型**；**③ 直接采信 `@Ops` 容器存活与 `/health` 探针**（直奔业务变更接口与页面）；**④ 同 Commit 跨环境晋级免重做静态 `git diff` Code Review**，分批提测或 `🔧 待Dev修复` 返修**仅按单增量审阅本轮待测任务关联改动**（聚焦契约/原型偏差与顶栏演示按钮泄漏、鉴权/注入与接口响应/日志泄露安全、并发/幂等异常边界；**严禁将项目主动纳入 Git 的环境配置文件、部署脚本或 `02_Seed*.sql` 账密当作缺陷提单**）；**⑤ 按需定点读原型**（`无 UI 变更` 任务零读取 `_sdlc/design/`）；**⑥ 是否有自动化测试 / E2E 用例要跑仅查看 `_sdlc/test/`**（若 `_sdlc/test/` 不存在或仅含 `.gitkeep` 无可执行用例，则除上述增量 `git diff` 审查与针对本单变更接口/路由的轻量直连核验［如 `curl`］外无需跑任何测试套件，**严禁扫描或运行项目其他目录下的 `tests/`、`e2e/`、`qa/`、`playwright/`、`pytest` 等，也严禁未获指令擅自自建测试脚本**）。`Prd` 仅针对本版变更涉及的前端路由与只读业务查询做**无损只读 Smoke Test**（严禁写生产脏数据、破坏性载荷或运行含写操作的测试用例）。
   - **缺测试账密 / 鉴权阻塞零盲试熔断**：实测需登录鉴权时，直接从 Git（环境配置、`02_Seed*.sql`、`AGENTS.md`、`doc/`）与 Outline 任务单读取测试账密；若仓库与任务单均无可用账密或登录报 `401`/认证失败，**严禁猜默认弱口令、严禁尝试跨机器连部署机/数据库查改密码、严禁盲目打回 `@Ops`/`@Developer` 踢皮球——0 重试直接将任务短前缀置为 `⚠️ 待PO裁决`（不输出 `👉 交接`）请人类 PO 提供或补入仓库**。
   - **纯说明文档瑕疵非生产就地直修（免提单、免打回）**：在**非生产环境（`local / dev / test / uat / cs`）**查验发现不影响构建与运行逻辑的**纯说明文档问题**（如 `README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md` 的笔误、命令/参数说明滞后或漏同步，**不含 `.env.example` 等任何配置或示例模板，且绝不把文档改成迁就错误功能实现**）时，`@QA` **直接就地修改并在 `{x.y.z}` 分支 `git commit & push`，免建 `🐛 缺陷` 任务、免打回 `@Developer`/`@Ops`**（`prd` 生产冒烟阶段保持全仓 100% 只读，不改任何文件）。
   - **短前缀改状态与精准交接（不出冗余验收报告）**：
     - **无问题（含仅顺手修完纯说明文档后无其他代码/配置问题）**：用短前缀 `patch`（仅前 8 列、禁 `includeContent: true`）置为 **`✅ QA通过({env})`**；
     - **小问题（业务代码/UI/配置类轻微瑕疵）**：在活跃 `sprint{x.y.z}` 末行 `patch` 新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），原任务置 **`✅ QA通过({env})`**；
     - **严重缺陷**：在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），原任务置 **`❌ QA未通过({env})`**；
     - **下一跳路由**：非生产有新增 `🔧 待Dev修复` 单时，属业务代码/接口/UI/`01_DDL` 问题输出 **`👉 交接：@Developer`**，属环境部署配置/`03_Data` 问题输出 **`👉 交接：@Ops`**（连续 ≥ 2 轮未收敛升 `⚠️ 待TL裁决`）；**无论非生产还是 `prd`，只要本轮待测任务全部达成 `✅ QA通过({env})` 且无在途待修缺陷单，一律在末尾输出 `👉 交接：@Tech-Lead` 回传总控汇总汇报 PO**；`prd` 冒烟异常录入 `⚠️ 待PO裁决` 后立即告警人类 PO。
   - **允许写入与硬门禁禁止**：仅允许更新活跃 `sprint{x.y.z}`、非生产就地纠偏纯说明文档（`README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md`）、维护 `_sdlc/test/` 验收与 E2E 测试域及在 `/tmp/` 写临时探针输出（`prd` 冒烟阶段保持全仓 100% 只读）；**严禁建 `.WorkTree`、修改任何业务源码、开发单测、项目内其他测试目录（如 `e2e/`、`qa/`、`tests/`、`playwright/`、`cypress/`）、运行/示例配置文件（含 `.env*`、`.env.example`）、`AGENTS.md`/`CLAUDE.md`、`_sdlc/manifest.json`、`_sdlc/README.md`、`design/` 原型与 `deploy/` 脚本，严禁执行任何环境部署命令**。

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
| **增量审查、实测/冒烟与缺陷建单** | `$gzdc-sdlc-qa` | `对已部署至目标环境的 🔵 待QA验收({env}) 任务做按单增量审查与业务实测（或对 Prd 变更面做无损只读 Smoke Test）` | 免重跑 `audit-sdlc.py`/本地编译单测、采信 `@Ops` `/health` 探针、无 UI 变更免读原型、同 commit 跨环境晋级免重审：无问题置 `✅ QA通过({env})`（全量通过且无待修单时交接 `@Tech-Lead` 汇总汇报）；有问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 派回修复、`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重置原任务 `❌ QA未通过({env})`，小问题置 `✅ QA通过({env})`）。 |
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
