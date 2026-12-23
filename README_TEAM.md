# 多 AI 角色组团协同开发指南（`1 Human PO + 4 Core Agents + 可选 @BA`）

[← 返回个人开发版主页（`README.md`）](./README.md) · [`_sdlc/` 规范与工作流详解](./docs/sdlc-directory-and-workflow.md) · [命令大全与 Hook 门禁详解](./docs/commands-and-architecture.md)

本文档专门面向**「多 AI 机器人组团协同开发」**情景（例如在飞书群 / 企微群 / Slack 或多服务器终端中，由 **1 名人类产品负责人 + 4 个专职 AI 角色** 协同完成软件研发、多环境部署与质量验收全生命周期）。

> 如果你只是**一个人使用单个 AI 工具**开发项目，无需安装本页的角色拆分插件，直接返回 **[主页安装单人全栈版](./README.md)** 即可（单兵版已内置与多角色完全同构的 `Ops` 存量数据核查与 `QA` 缺陷建单闭环）。

---

## 一、为什么多 AI 组团需要 4 个物理隔离的角色插件？

遵循**「无利益冲突的岗位合并，存在运动员/裁判员冲突或环境/生产高危权限的岗位物理隔离」**原则，我们将软件研发的技术岗位（技术 Leader、全栈工程师、运维发布工程师、代码审查员、测试工程师）收敛为 **4 个独立 AI 角色**。

如果给不同 AI 角色装同一套无权限区分的插件，很容易出现“技术 Leader 聊完方案顺手把代码写了”、“运维遇到部署报错擅自改生产脚本”或“测试员测出 Bug 自己下场替开发改代码（裁判下场踢球）”。因此本仓库从同一套 `_sdlc/` 核心协议编译出 **5 套物理隔离的团队角色插件（4 核心角色 + 1 可选 `@BA`）× 4 大平台 = 20 个团队专用插件包**：

| 群内角色 | 合并承担的岗位 | 推荐 CLI 选型 | 内置组件（最小权限裁剪） | Python Hook 物理硬门禁（代码级防越权） |
| :--- | :--- | :--- | :--- | :--- |
| **人类 (你)**<br/>`Product Owner` | 产品负责人 / 业务决策人 | 人类群主 | — | **掌舵与拍板**：决定做什么、拍板原型与技术方案取舍、批准 `Prd` 生产部署与上线归档、裁决生产异常或连续未收敛熔断 |
| **`@BA`（可选）**<br/>`BA` 插件 | 业务需求分析师（群聊静默巡检 + 需求采集） | `agy` / `codex` / `qwen` / `claude` | **1 Skill + 1 Subagent**<br/>`scrum` + `deliverable-auditor` | **业务源码、单测、`design/` 原型、`deploy/` 脚本与 `manifest.json` 100% 硬门禁只读**；仅允许维护活跃 `sprint*.md`（置 `📝 待TL设计`）与 `backlog.md`（置 `📥 待排期`）及 Outline MCP，活跃 Sprint 变更仅交接 `@Tech-Lead`（严禁派单开发/运维/测试） |
| **`@Tech-Lead`**<br/>`TechLead` 插件 | 技术 Leader（主要负责产品原型与技术方案设计） | `agy` *(推荐长上下文理解与方案规划)* | **5 Skills + 3 Subagents**<br/>`init` · `migrate-outline` · `design` · `scrum` · `archive` | **硬门禁禁止修改业务源码/单测、禁建 `.WorkTree`、禁执行 `prd` 部署**（允许维护 `_sdlc/` 治理契约与 HTML 原型、`doc/` 架构文档、`README*.md`；在 `agent-hub` `.role.tech-lead.md` 环境下支持 **100% 零询问自动初始化**并将老项目存量脚本统一迁入 `_sdlc/` 汇报迁移路径；负责产品原型与技术方案设计获 PO 确认后派单，及上线确认后归档合流） |
| **`@Developer`**<br/>`Developer` 插件 | 全栈程序员 + 单元测试与部署/SQL 脚本开发者 | `agy` / `codex` / `claude` / `qwen` | **3 Skills + 1 Subagent**<br/>`scrum` · `db` · `infra` + `deliverable-auditor` | **硬门禁禁止篡改 `_sdlc/design/` 原型、`manifest.json`、`_sdlc/README.md`、`full/` 基线、强推共享分支及执行 `prd` 部署**；严禁越权将任务自评为 `✅ QA通过({env})` |
| **`@Ops`**<br/>`Ops` 插件 | 多环境部署执行员 + 数据库存量影响核查员 | `codex` / `qwen` / `agy` / `claude` | **1 Skill + 1 Subagent**<br/>`ops` + `release-gatekeeper` | **仓库全部业务代码、`_sdlc/design/` 与 `_sdlc/deploy/` 100% 硬门禁只读**（仅允许更新活跃 `sprint*.md` 状态列［如 `🔵 待QA验收({env})` / `🔧 待Dev修复` / `⏳ 待PO批准上线` / `⚠️ 待PO裁决`］、写本机 CLI 配置目录装配 SSH/DB/K8s MCP 与 `/tmp/`）；`local/dev/test/uat` 免确认自动部署（需补 `03_Data` 或报错置 `🔧 待Dev修复` 打回开发，连续 2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO）；**`prd` 部署强制要求 PO 确认**（`prd` 缺迁移或报错立即置 `⚠️ 待PO裁决` 中断通知 PO） |
| **`@QA`**<br/>`QA` 插件 | Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester | `codex` *(建议与开发异构，交叉挑刺找 Bug)* | **1 Skill + 2 Subagents**<br/>`qa` + `deliverable-auditor` · `release-gatekeeper` | **业务源码、开发单测、`design/`、`deploy/` 部署与 DB 脚本全局强制只读，禁执行 `prd` 部署**；不出冗余报告，仅允许更新 `sprint*.md`（标 `✅ QA通过({env})` / `❌ QA未通过({env})` 及新增 `🐛 缺陷` 任务）、在 `e2e/`/`qa/`/`test-results/` 写独立黑盒测试脚本及配本机 CLI 目录 |

> **全局防越狱自保护**：所有非 `solo` 团队角色一律由 Hook 硬拦截修改 `.role.*.md` 角色身份锚点、`hooks.json` 及 `gzdc-sdlc*` 门禁脚本自身。

### 20 个团队角色插件目录索引（4 核心角色 + 可选 `@BA`）

| 角色系列 | Antigravity (`agy`) | Claude Code (`claude`) | OpenAI Codex (`codex`) | Qwen Code (`qwen`) |
| :--- | :--- | :--- | :--- | :--- |
| **`@Tech-Lead`** | [`gzdc-sdlc-TechLead-antigravity`](./gzdc-sdlc-TechLead-antigravity/README.md) | [`gzdc-sdlc-TechLead-claude`](./gzdc-sdlc-TechLead-claude/README.md) | [`gzdc-sdlc-TechLead-codex`](./gzdc-sdlc-TechLead-codex/README.md) | [`gzdc-sdlc-TechLead-qwen`](./gzdc-sdlc-TechLead-qwen/README.md) |
| **`@Developer`** | [`gzdc-sdlc-Developer-antigravity`](./gzdc-sdlc-Developer-antigravity/README.md) | [`gzdc-sdlc-Developer-claude`](./gzdc-sdlc-Developer-claude/README.md) | [`gzdc-sdlc-Developer-codex`](./gzdc-sdlc-Developer-codex/README.md) | [`gzdc-sdlc-Developer-qwen`](./gzdc-sdlc-Developer-qwen/README.md) |
| **`@Ops`** | [`gzdc-sdlc-Ops-antigravity`](./gzdc-sdlc-Ops-antigravity/README.md) | [`gzdc-sdlc-Ops-claude`](./gzdc-sdlc-Ops-claude/README.md) | [`gzdc-sdlc-Ops-codex`](./gzdc-sdlc-Ops-codex/README.md) | [`gzdc-sdlc-Ops-qwen`](./gzdc-sdlc-Ops-qwen/README.md) |
| **`@QA`** | [`gzdc-sdlc-QA-antigravity`](./gzdc-sdlc-QA-antigravity/README.md) | [`gzdc-sdlc-QA-claude`](./gzdc-sdlc-QA-claude/README.md) | [`gzdc-sdlc-QA-codex`](./gzdc-sdlc-QA-codex/README.md) | [`gzdc-sdlc-QA-qwen`](./gzdc-sdlc-QA-qwen/README.md) |
| **`@BA`（可选）** | [`gzdc-sdlc-BA-antigravity`](./gzdc-sdlc-BA-antigravity/README.md) | [`gzdc-sdlc-BA-claude`](./gzdc-sdlc-BA-claude/README.md) | [`gzdc-sdlc-BA-codex`](./gzdc-sdlc-BA-codex/README.md) | [`gzdc-sdlc-BA-qwen`](./gzdc-sdlc-BA-qwen/README.md) |

---

## 二、跨服务器（多机器）`Dev → Ops → QA → UAT/Prd → Tech-Lead` 接力工作流

4 个角色通常部署在**不同的电脑或独立服务器**上，通过**远端 Git 仓库（`origin`）**（及可选的 Outline MCP）共享同一个项目 `_sdlc/` 三域目录：
- **`agent-hub` 零询问自动初始化与存量统一迁入**：当工作区存在 `agent-hub` 下发的角色锚点 `.role.tech-lead.md` 且尚无 `_sdlc/` 时，PO 发送初始化指令或首次提出业务需求，`@Tech-Lead` 直接读取 `.role.tech-lead.md` 预配元数据并自动扫描代码识别子项目与数据库，**100% 零询问完成 `_sdlc/` 初始化**（老项目存量 SQL、部署脚本与静态原型统一物理迁入 `_sdlc/`、同步更新全仓引用并在回复中列出 `原路径 -> _sdlc 新路径` 清单）后推送 `<devBranch>`。
- **`@Tech-Lead` 启动 Sprint 全量 Tasks 预检（防他人补录裸单直接开写）**：每当 PO 让开始开发 Sprint 时，`@Tech-Lead` 必先全量检查 `sprint{x.y.z}` 的全部 Tasks 是否均已有完整第 8 列「实施详情」；若有后面其他人直接添加、尚未写「实施详情」的 Task，必须先与 PO 确认原型与技术细节并全部锁死后，才 `git push` 派单给 `@Developer`（`@Developer` 领单若发现漏网空详情裸单也会暂停退回 `@Tech-Lead`）。
- **`.WorkTree` 仅在 `@Developer` 所在服务器本机存在**：`@Developer` 在本机 `../.WorkTree/<repo>/<TaskID>` 完成 Task 开发后，合并回本机 `{x.y.z}` 分支、删除本机 worktree，置为不带具体环境名的 `🚀 待Ops部署` 并 `git push origin {x.y.z}` 转交 `@Ops`。
- **防卡旧版本分支三步同步**：`@Developer`、`@Ops` 与 `@QA` 每次动作前必先 `git fetch origin --prune --tags` 并拉取 `<devBranch>` 读取最新真实 `currentVersion`（顺手 `git branch -d` 清理本机已归档旧分支），再检出 `origin/{x.y.z}`。
- **`@Ops` 存量数据预检、带 `{env}` 环境状态流转与 2 次熔断**：`@Ops` 部署前只读对比 `delta/{x.y.z}/` 与目标库真实存量数据。`local / dev / test / uat` 免确认自动部署——若需补充/修补 `03_Data` 或部署脚本报错，不建新单、直接将原任务置为 `🔧 待Dev修复` 打回 `@Developer` 修复（`@Developer` 修改 2 次仍未通过则置为 `⚠️ 待PO裁决` 中断部署并通知 PO）；目标环境 `{env}` 部署完成后统一置为 `🔵 待QA验收({env})` 转交 `@QA`；`prd` 未获当轮批准前先置 `⏳ 待PO批准上线` 汇报获 PO 显式确认，一旦发现 `prd` 存量数据仍需补 `03_Data` 或部署报错，立即置 `⚠️ 待PO裁决` 中断并通知 PO 决策。
- **`@QA` 缺陷直落 Sprint 与 `✅ QA通过({env}) / ❌ QA未通过({env})` 15 态闭环**：`@QA` 不出冗长二合一报告——无问题直接置为 `✅ QA通过({env})`（人类可按需 `@Ops` 触发更高非生产环境如 `uat` 部署）；发现问题直接在活跃 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重缺陷将原被测任务置为 `❌ QA未通过({env})`，小问题将原被测任务置为 `✅ QA通过({env})`），非生产环境新增缺陷单初始置为 `🔧 待Dev修复` 并自动派给 `@Developer` 本迭代立即修复（严重缺陷修复重提时连同原 `❌ QA未通过({env})` 任务一并置回 `🚀 待Ops部署`）；`Prd` 无损只读 Smoke Test 发现异常新增 `⚠️ 待PO裁决` 缺陷单后立即告警 PO 决策。

```mermaid
sequenceDiagram
    autonumber
    actor PO as 人类 PO
    participant TL as @Tech-Lead (技术 Leader：产品原型与技术方案)
    participant DEV as @Developer (实现与自测)
    participant OPS as @Ops (存量核查与多环境部署)
    participant QA as @QA (独立审查与测试/冒烟)

    PO->>TL: 指令开始开发当前 Sprint / 提出需求与拍板方案及新页原型
    TL->>TL: 拉取最新 sprint{x.y.z} 全量检查全部 Tasks（若有他人后续添加无「实施详情」的 Task，先与 PO 确认原型与技术细节）
    TL->>DEV: 切出/同步 {x.y.z} 分支 -> 同步 HTML 原型 + 确认全部 Tasks 均经 📝 待TL设计 -> 👀 待PO确认 锁死第 8 列「实施详情」(⚪ 待Dev开发) -> git push 派单 @Developer

    DEV->>DEV: 三步同步最新 {x.y.z} -> 在本机 ../.WorkTree/<repo>/<TaskID> (🟡 Dev开发中) 开发代码+单测+01_DDL/02_Seed/03_Data+infra -> merge 并清理 worktree
    DEV->>OPS: 自测全绿 + auditor 核查 -> 置为 🚀 待Ops部署 -> git push origin {x.y.z} 转交 @Ops

    OPS->>OPS: 三步同步最新 {x.y.z} -> 对比目标库真实存量数据与 delta/ 脚本
    alt Dev 发现需补/修 03_Data 迁移或部署报错
        OPS->>DEV: 不建新单，置为 🔧 待Dev修复 打回 @Developer（连续修改 2 次未过置 ⚠️ 待PO裁决 中断通知 PO）
    else Dev 部署就绪
        OPS->>QA: 免确认完成 Dev 部署 -> 置为 🔵 待QA验收(dev) 通知 @QA 执行审查与实测
    end

    QA->>QA: 三步同步最新 {x.y.z} -> git diff (devBranch...{x.y.z}) 独立审查 + Dev 全量功能/接口/安全实测
    alt 发现严重缺陷或小问题
        QA->>DEV: 在 sprint{x.y.z} 新增 🔧 待Dev修复 缺陷单（严重则原任务置 ❌ QA未通过(dev)，小问题则原任务置 ✅ QA通过(dev)）-> 自动派给 @Developer 本迭代立即修复
    else 全部无问题 (✅ QA通过(dev))
        QA->>PO: 全部任务置为 ✅ QA通过(dev) -> 汇报 PO（人类按需 @Ops 部署 UAT 或批准 Prd 发布）
    end

    PO->>OPS: 按需指令部署 UAT / 批准部署 Prd
    OPS->>QA: 完成 UAT（置 🔵 待QA验收(uat)）或 Prd（⏳ 待PO批准上线 -> 获批后置 🔵 待QA验收(prd)）部署 -> 通知 @QA 执行 Smoke Test
    QA->>TL: UAT (-> ✅ QA通过(uat)) / Prd（无损只读 -> ✅ QA通过(prd)；异常录 ⚠️ 待PO裁决 缺陷单通知 PO）通过 -> 获 PO 上线确认后通知 @Tech-Lead
    TL->>TL: 拉取最新 {x.y.z} -> /gzdc-sdlc-archive（合流 full + 归档 sprint + 建下个迭代 + merge 回 devBranch 打 Tag 推送并删本地 {x.y.z} 分支）
```

### 各角色日常调用速查

| 当前角色 | 核心阶段 | 显式命令示例 | 自然语言派单 Prompt 示例 |
| :--- | :--- | :--- | :--- |
| **`@Tech-Lead`** | 初始化定 `devBranch` / 全量预检 Sprint 锁契约派单 | `/gzdc-sdlc-init`<br/>`/gzdc-sdlc-design`<br/>`/gzdc-sdlc-scrum` | `开始开发当前 sprint（先全量检查全部 tasks 是否都已有实施详情，若有后面补录尚无详情的 task 先和我确认原型与技术细节，全部锁死后推送派单）` |
| **`@Developer`** | `../.WorkTree` 按 Task 隔离编码、修复缺陷与提测 | `/gzdc-sdlc-scrum`<br/>`/gzdc-sdlc-db`<br/>`/gzdc-sdlc-infra` | `切到当前版本分支 git pull，在项目同级 ../.WorkTree 完成代码、增量 SQL、部署脚本与单测，合并清理 worktree 后置为 🚀 待Ops部署并 git push 转交 @Ops` |
| **`@Ops`** | 存量数据迁移影响核查与 `Dev / UAT / Prd` 部署 | `/gzdc-sdlc-ops` | `拉取当前版本分支，核查 DB 改动对目标库真实存量数据的影响并部署目标环境（完成后置为 🔵 待QA验收({env}) 通知 @QA）` |
| **`@QA`** | 独立审查、`Dev` 实测、`UAT/Prd` Smoke Test 与缺陷建单 | `/gzdc-sdlc-qa` | `对 @Ops 已部署的 🔵 待QA验收({env}) 任务做独立 git diff 审查与实测（或对 UAT/Prd 做 Smoke Test），有问题直接在 Sprint 新增 🐛 缺陷单并更新 ✅ QA通过({env}) / ❌ QA未通过({env}) 状态` |
| **`@Tech-Lead`** | 正式上线后归档、合入 `devBranch`、打 Tag 与删版本分支 | `/gzdc-sdlc-archive` | `人类 PO 已确认当前版本正式上线，请拉取最新版本分支，执行发版收口归档（合并回 devBranch、打 Tag、推送远端并删除本地版本分支）` |

*(注：命令前缀在 Antigravity 与 Qwen Code 中为 `/`，在 Codex 中为 `$`，在 Claude Code 中为 `/<插件清单名>:`。)*

---

## 三、怎样安装团队角色插件？（支持 GitHub 与 Gitee 双源）

> **前置环境**：本机已安装 **Python 3.9+**（安全门禁脚本仅使用 Python 标准库，零第三方依赖）。
>
> **互斥启用提醒**：**每个机器人的 CLI 实例内仅安装启用它所属的那一个角色插件**（例如 `@Ops` 实例只装 `Ops` 包，`@QA` 实例只装 `QA` 包，切勿在同一个 CLI 实例内同时启用多个角色包或与单人 `Solo` 包混装，避免多套 Hook 门禁叠加）。

---

### 1. Google Antigravity（`agy`）

| 角色 | 仓库目录名 (`<DIR>`) | 安装后清单名 (`<NAME>`) |
| :--- | :--- | :--- |
| **`@Tech-Lead`** | `gzdc-sdlc-TechLead-antigravity` | `gzdc-sdlc-techlead-antigravity` |
| **`@Developer`** | `gzdc-sdlc-Developer-antigravity` | `gzdc-sdlc-developer-antigravity` |
| **`@Ops`** | `gzdc-sdlc-Ops-antigravity` | `gzdc-sdlc-ops-antigravity` |
| **`@QA`** | `gzdc-sdlc-QA-antigravity` | `gzdc-sdlc-qa-antigravity` |

- **从 GitHub 安装**（按机器人所属角色四选一）：
  ```bash
  # [@Tech-Lead]
  agy plugin install https://github.com/jackyaiwu/jw-ai-plugins/tree/main/gzdc-sdlc-TechLead-antigravity

  # [@Developer]
  agy plugin install https://github.com/jackyaiwu/jw-ai-plugins/tree/main/gzdc-sdlc-Developer-antigravity

  # [@Ops]
  agy plugin install https://github.com/jackyaiwu/jw-ai-plugins/tree/main/gzdc-sdlc-Ops-antigravity

  # [@QA]
  agy plugin install https://github.com/jackyaiwu/jw-ai-plugins/tree/main/gzdc-sdlc-QA-antigravity
  ```
- **从 Gitee（国内镜像）安装** *(将 `<DIR>` 替换为上表对应目录名)*：
  ```bash
  git clone --depth 1 https://gitee.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && agy plugin install /tmp/jw-ai-plugins/<DIR> && rm -rf /tmp/jw-ai-plugins
  ```
- **日常管理**：`agy plugin list` · `agy plugin disable/enable <NAME>` · `agy plugin uninstall <NAME>`

---

### 2. Claude Code（`claude`）

- **第 1 步：添加插件源（GitHub 或 Gitee 二选一）**：
  ```bash
  # GitHub 源
  claude plugin marketplace add jackyaiwu/jw-ai-plugins

  # 或 Gitee 国内镜像源
  claude plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git
  ```
- **第 2 步：按机器人所属角色安装（四选一）**：
  ```bash
  # [@Tech-Lead]
  claude plugin install gzdc-sdlc-techlead-claude@jw-ai-plugins

  # [@Developer]
  claude plugin install gzdc-sdlc-developer-claude@jw-ai-plugins

  # [@Ops]
  claude plugin install gzdc-sdlc-ops-claude@jw-ai-plugins

  # [@QA]
  claude plugin install gzdc-sdlc-qa-claude@jw-ai-plugins
  ```
- **日常管理**：`claude plugin list` · `claude plugin uninstall <插件名>`

---

### 3. OpenAI Codex（`codex`）

- **第 1 步：添加插件源（GitHub 或 Gitee 二选一）**：
  ```bash
  # GitHub 源
  codex plugin marketplace add jackyaiwu/jw-ai-plugins

  # 或 Gitee 国内镜像源
  codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git
  ```
- **第 2 步：按机器人所属角色安装（四选一）**：
  ```bash
  # [@Tech-Lead]
  codex plugin add gzdc-sdlc-techlead-codex@jw-ai-plugins

  # [@Developer]
  codex plugin add gzdc-sdlc-developer-codex@jw-ai-plugins

  # [@Ops]
  codex plugin add gzdc-sdlc-ops-codex@jw-ai-plugins

  # [@QA]
  codex plugin add gzdc-sdlc-qa-codex@jw-ai-plugins
  ```
- **日常管理**：`codex plugin list` · `codex plugin marketplace upgrade` · `codex plugin remove <插件名>@jw-ai-plugins`

---

### 4. Qwen Code（`qwen`）

| 角色 | 仓库目录名 (`<DIR>`) | 安装后清单名 (`<NAME>`) |
| :--- | :--- | :--- |
| **`@Tech-Lead`** | `gzdc-sdlc-TechLead-qwen` | `gzdc-sdlc-techlead-qwen` |
| **`@Developer`** | `gzdc-sdlc-Developer-qwen` | `gzdc-sdlc-developer-qwen` |
| **`@Ops`** | `gzdc-sdlc-Ops-qwen` | `gzdc-sdlc-ops-qwen` |
| **`@QA`** | `gzdc-sdlc-QA-qwen` | `gzdc-sdlc-qa-qwen` |

- **从 GitHub 安装**（按机器人所属角色四选一）：
  ```bash
  # [@Tech-Lead]
  git clone --depth 1 https://github.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/gzdc-sdlc-TechLead-qwen && rm -rf /tmp/jw-ai-plugins

  # [@Developer]
  git clone --depth 1 https://github.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/gzdc-sdlc-Developer-qwen && rm -rf /tmp/jw-ai-plugins

  # [@Ops]
  git clone --depth 1 https://github.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/gzdc-sdlc-Ops-qwen && rm -rf /tmp/jw-ai-plugins

  # [@QA]
  git clone --depth 1 https://github.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/gzdc-sdlc-QA-qwen && rm -rf /tmp/jw-ai-plugins
  ```
- **从 Gitee（国内镜像）安装** *(将 `<DIR>` 替换为上表对应目录名)*：
  ```bash
  git clone --depth 1 https://gitee.com/jackyaiwu/jw-ai-plugins.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/<DIR> && rm -rf /tmp/jw-ai-plugins
  ```
- **日常管理**：交互界面内 `/extensions`（或 `/extensions list`） · `qwen extensions disable/enable <NAME>` · `qwen extensions uninstall <NAME>`
