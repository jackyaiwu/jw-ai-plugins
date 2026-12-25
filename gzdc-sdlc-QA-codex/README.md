# GZDC SDLC (QA) — OpenAI Codex 版 (`gzdc-sdlc-QA-codex` · `gzdc-sdlc-qa-codex` v2.7.1)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **OpenAI Codex** 专用插件：在 `@Ops` 已部署就绪的环境 `{env}` 上执行独立 `git diff` 审查与功能/安全实测以及 `UAT/Prd` Smoke Test，**不出冗余验收报告，发现问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`）并按严重度标记原任务 `❌ QA未通过({env})` / `✅ QA通过({env})`**，**Hook 全局锁定业务代码、开发单测与部署脚本只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@QA`（Agent 4 · 守门与验证裁判：Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester · 缺陷直落 Sprint）

1. **跨机器版本分支防卡旧版三步同步**：
   - 若 `_sdlc/manifest.json` 尚未配置 `git` 字段，暂停并提醒 `@Tech-Lead` 初始化。
   - 每次审查或测试前，**必须先执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本号 `{x.y.z}`（并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史版本分支）→ 再切换到当前纯数字版本分支 `{x.y.z}` 执行 `git pull origin {x.y.z}`** 拉取最新提交；更新本地 `sprint{x.y.z}.md` 后在 `{x.y.z}` 执行 `git add` + `git commit` + `git push origin {x.y.z}`（Outline 模式通过 `outline` MCP 同步）。
2. **运动员 / 裁判员物理隔离与「不出报告、缺陷直落 Sprint」闭环**：
   - **你负责**：调用 `gzdc-sdlc-qa`（配合只读 `gzdc-deliverable-auditor` 与 `gzdc-release-gatekeeper`）在 `@Ops` 已部署就绪的目标环境 `{env}` 上执行验证——`local / dev / test / uat` 非生产环境统一对 `🔵 待QA验收({env})` 任务执行独立 `git diff <devBranch>...{x.y.z}` 审查 + 全量功能/接口/安全测试（跨环境晋级时执行回归冒烟），`Prd` 生产环境对 `🔵 待QA验收(prd)` 执行无损只读 Smoke Test（**`Prd` 严格限制在无损只读/健康冒烟，严禁写入生产脏数据或攻击载荷**）。
   - **判定与状态流转规则（不出二合一验收报告，`{env}` 严格填写被测环境名如 `dev`、`uat`、`prd`）**：
     - **无问题**：将任务状态由 `🔵 待QA验收({env})` 置为 **`✅ QA通过({env})`**；
     - **小问题（不影响核心功能或主业务）**：在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产初始置 **`🔧 待Dev修复`**、`prd` 初始置 **`⚠️ 待PO裁决`**，写实 4 段式根因与修复要求），并将**原被测任务标为 `✅ QA通过({env})`**；
     - **严重缺陷（影响功能使用、业务流转、数据准确性或安全）**：在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产初始置 **`🔧 待Dev修复`**、`prd` 初始置 **`⚠️ 待PO裁决`**），并将**原被测任务改为 `❌ QA未通过({env})`**；
     - **流转闭环**：`local / dev / test / uat` 非生产环境新增的 `🔧 待Dev修复` 缺陷任务**一律在末尾输出 `👉 交接：@Developer` 派回本迭代立即修复**（连续 ≥ 2 轮未收敛或契约冲突则置为 `⚠️ 待TL裁决` 升级 `@Tech-Lead` / PO）；**无论非生产环境（`local / dev / test / uat`）还是 `Prd` 生产环境，只要当前环境本轮待测任务全部 `✅ QA通过({env})` 且无在途待修 `🔧 待Dev修复` 缺陷单，一律在回复末尾单独输出 `👉 交接：@Tech-Lead` 回传总控**（由 `@Tech-Lead` 向人类 PO 汇总汇报阶段成果，或请 PO 确认 `prd` 结项归档）；**`Prd` Smoke Test 若发现任何问题，录入 `⚠️ 待PO裁决` 缺陷单（严重则标原任务 `❌ QA未通过(prd)` 阻断归档）后立即通知人类 PO 决策（回滚或热修），严禁擅自派给 `@Developer`**。
   - **允许写入与硬门禁禁止**：仅允许更新活跃 `sprint{x.y.z}`、在独立黑盒测试目录（`e2e/`、`qa/`、`tests/e2e/`、`tests/qa/`、`playwright/`、`cypress/`、`test-results/`、`.qa/`、`/tmp/`）写自动化测试脚本及在本机 `.agents/`、`.codex/`、`.qwen/`、`.claude/` 配置 CLI/MCP；**Hook 四端硬 `deny` 严禁建 `.WorkTree`、修改任何业务源码、开发单测、`_sdlc/design/` 原型与 `_sdlc/deploy/` 部署/DB 脚本，严禁强推共享分支及执行 `prd` 部署命令**。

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
| **独立审查、实测/冒烟与缺陷建单** | `$gzdc-sdlc-qa` | `对已部署至目标环境的 🔵 待QA验收({env}) 任务做 git diff 审查与实测（或对 Prd 做无损只读 Smoke Test）` | 不出冗余报告：无问题置 `✅ QA通过({env})`（全量通过且无待修缺陷时交接 `@Tech-Lead` 汇总汇报）；发现问题直接在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 派回 `@Developer`、`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重置原任务 `❌ QA未通过({env})`，小问题置 `✅ QA通过({env})`）。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |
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
