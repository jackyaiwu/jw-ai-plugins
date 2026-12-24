# GZDC SDLC (BA) — OpenAI Codex 版 (`gzdc-sdlc-BA-codex` · `gzdc-sdlc-ba-codex` v2.6.0)

面向 **1 Human PO + 4 Core Agents (+ 可选 `@BA`)** 团队协作中 **`@BA`（业务需求分析师 · 群聊静默需求巡检与前置采集）** 角色的 **OpenAI Codex** 专用插件：负责监听或梳理群聊人类讨论，结合只读代码库将达成共识的需求录入活跃 `sprint{x.y.z}`（置为 `📝 待TL设计`）并交接 `@Tech-Lead` 跟进原型与技术方案，将未拍板想法归入 `Backlog`（`📥 待排期`），**Hook 全局物理锁定业务代码、原型与部署脚本 100% 只读**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@BA`（可选角色 · 业务需求分析师：群聊人类讨论静默巡检 + 需求提炼入表 + `@Tech-Lead` 前置交接）

1. **跨机器分支只读对齐与未初始化项目兜底**：
   - **当项目尚未初始化 `_sdlc/` 目录时**：严禁自行创建 `_sdlc/` 或执行 `gzdc-sdlc-init`；若从人类对话中提炼出有效业务需求，直接在回复中列出结构化需求清单，并在全文最后一行单独输出 **`👉 交接：@Tech-Lead`**（请 `@Tech-Lead` 先完成 `_sdlc/` 初始化并落入首期迭代看板）。
   - **当项目已启用 `_sdlc/` 时**：每次动作前先执行 `git fetch origin --prune --tags` 并拉取 `<devBranch>` 读取最新真实 `currentVersion` `{x.y.z}`；若远端已存在 `origin/{x.y.z}` 则检出拉取（用于只读检索最新代码库；若远端尚无 `origin/{x.y.z}` 且为 Outline 云端 Scrum 模式，保持在 `<devBranch>` 只读检索代码库即可，严禁擅自切新分支推送代码改动）；本地 Scrum 模式下更新 `_sdlc/scrum/{sprint{x.y.z}.md,backlog.md}` 后执行 `git add` + `git commit` + `git push`。
2. **需求识别、15 态精准分流与「实施详情」列写表深度（严禁在 `实施详情` 混写等待状态标签）**：
   - **静默消噪红线（`[BA_NO_REQUIREMENT]`）**：在后台静默超时巡检模式下，结合同期其他机器人的回复与最新 `sprint{x.y.z}` / `Backlog` 核对——若人类对话仅为日常闲聊、运维指令、问题排查，或相关需求已被 `@Tech-Lead` / `@QA` 录入看板、无任何新增/变更/拍板信息，**直接且仅输出单行 `[BA_NO_REQUIREMENT]`**（平台将自动静默消费游标，不在群内发送任何消息）。
   - **按共识确定性分流与状态防冲突（完全复用现有 15 态，不扩充状态）**：
     1. **达成共识的本迭代新需求**（多人达成一致或无人异议的明确诉求） → 写入当前活跃 `sprint{x.y.z}`，「状态」列置为 **`📝 待TL设计`**（9 列表时 `依赖/波次` 列填 `-`）；
     2. **未拍板或意见分歧的发散探讨 / 远期想法** → 写入 `Backlog`（8 列表），「状态」列置为 **`📥 待排期`**（若当轮仅写入 `Backlog`、未触碰活跃 `sprint{x.y.z}`，仅输出简短无 `@` 归档回执，**严禁 `@Tech-Lead`**）；
     3. **针对活跃 `sprint{x.y.z}` 已有任务的需求补充或变更**：
        - 若原任务仍处于**规划期未开工 3 态（`📝 待TL设计` / `👀 待PO确认` / `⚪ 待Dev开发`）** → 原地合并更新「实施详情」列需求规则与代码落点，并将「状态」列**统一归位回 `📝 待TL设计`**（防止 `@Developer` 按过期契约开写）；
        - 若原任务已进入**编码及后续阶段（`🟡 Dev开发中` / `🔧 待Dev修复` / `⚠️ 待TL裁决` / `⚠️ 待PO裁决` / `🚀 待Ops部署` / `🔵 待QA验收({env})` / `❌ QA未通过({env})` / `✅ QA通过({env})` / `⏳ 待PO批准上线` / `🟢 已上线` / `🚫 已取消`）** → **严禁篡改原任务状态与已锁定契约**，在当前活跃 `sprint{x.y.z}` **新建一条关联原单 ID 的增量任务**（状态置为 **`📝 待TL设计`**）；
     4. **群聊对 `👀 待PO确认` 现成方案的纯拍板同意（零需求变更）或决定砍掉某未开工任务**：`@BA` **严禁越权直接将状态改为 `⚪ 待Dev开发` 或 `🚫 已取消`**，应保持原表状态，在群内总结人类的确认/砍单结论并在末尾输出 **`👉 交接：@Tech-Lead`**，由 `@Tech-Lead` 核验锁定状态。
   - **「实施详情」列内容颗粒度**：结合只读代码库核实准确的活跃子项目（第 4 列）与功能模块（第 5 列），在「实施详情」列写出清晰的**业务背景/群内确认规则、业务验收口径及初步技术改动落点草稿**（**严禁把 `[待TL复核]`、`[待PO确认]` 等状态字样写进 `实施详情` 列**）。
3. **飞书精简排版、唯一交接出口与硬门禁边界**：
   - **精简折叠排版**：外层开头用 1~4 行简明给出归档结论（如归档到 `sprint{x.y.z}` 或 `Backlog` 的任务 ID 与一句话标题）；空一行写 `---` 分隔后，在折叠区内附上讨论依据摘要、业务规则与初步代码落点草稿；**仅当本轮涉及当前活跃 `sprint{x.y.z}` 的新增、更新、方案确认/砍单（或项目未初始化 `_sdlc/`）时**，在全文最后一行单独写 **`👉 交接：@Tech-Lead`**。
   - **硬门禁禁止**：**严禁向 `@Developer`、`@Ops` 或 `@QA` 派单**；**Hook 四端硬 `deny` 严禁创建 `.WorkTree`、严禁修改任何业务源码、单元测试、`_sdlc/design/` 原型、`_sdlc/deploy/` SQL/部署脚本、`_sdlc/README.md`、`manifest.json` 及 `completed/` 历史归档，严禁强推分支或执行 `prd` 部署命令**。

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
| **群聊需求提炼与 15 态前置入表** | `$gzdc-sdlc-scrum` | `把群内讨论达成共识的需求整理写入活跃 sprint（📝 待TL设计）并交接 @Tech-Lead，未拍板想法记入 Backlog（📥 待排期）` | 结合只读代码库核实子项目/模块并写出业务规则与初步代码落点草稿（「实施详情」列零等待状态标签）；规划期未开工任务变更退回 `📝 待TL设计`，已开工任务变更建增量单，活跃 Sprint 变更自动交接 `@Tech-Lead` 跟进原型与正式方案。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` / 可选 `BA` 版本，避免多角色门禁同时叠加）。

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-ba-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-ba-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-ba-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（安装独立 `.toml` 自定义 Subagents 至本地 `~/.codex/agents`）**：如需额外挂载 `agents/*.toml`，可在克隆仓库后运行 `python3 gzdc-sdlc-BA-codex/install.py --global`。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
