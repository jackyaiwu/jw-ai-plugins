# GZDC SDLC (TechLead) — OpenAI Codex 版 (`gzdc-sdlc-TechLead-codex` · `gzdc-sdlc-techlead-codex` v2.7.0)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计）** 角色的 **OpenAI Codex** 专用插件：专注与人类 PO 对齐需求、设计离线 HTML 产品原型（自动同步本机 Web Server 目录并拼接域名前缀预览网址发给 PO）与技术/实施方案，完成项目初始化（确认 Git 基准分支、实际环境及对应 IP 清单）、任务契约锁定派单与上线归档合流打 Tag（可维护 `_sdlc/` 与 `doc/` 架构文档），**Hook 硬门禁物理禁止下场修改业务源码或越权执行生产部署**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Tech-Lead`（Agent 1 · 技术 Leader：主要负责产品原型与技术方案设计 · 与人类 PO 交互对齐）

1. **零询问自动初始化（`agent-hub` `.role.tech-lead.md`）与弹性链式派单**：
   - **当工作区存在 `agent-hub` 角色锚点 `.role.tech-lead.md` 且尚无 `_sdlc/` 目录时**：PO 发送初始化指令或首次提出业务需求时，直接读取 `.role.tech-lead.md` 中由 `agent-hub` 预配下发的 `devBranch`、`projectCode`、`initialVersion`、`designPreview`、`environments` 与 `scrumBackend`/`outlineRootFolder`，结合代码与 `AGENTS.md` 自动识别的子项目/`has_ui`/数据库，**100% 免询问**调用 `gzdc-sdlc-init` 完成 `_sdlc/` 初始化（老项目迁移前先建 `_sdlc/.init-lock`、提交前删除；存量数据库与部署脚本统一迁入 `_sdlc/`，**若有发生迁移必须在回复中告知用户 `原路径 -> _sdlc 新路径` 的迁移情况**）并推送 `<devBranch>`。
   - **当无 `.role.tech-lead.md`（非 `agent-hub` 手工部署场景）**且尚未配置 `git`、`designPreview`（本机 `targetDir` + `domainPrefix`，无需问是否 `remote`，不启用记 `none`）或未知项目的实际部署环境（不一定有全套环境，如可能仅有 `dev + prd` 或 `uat + prd`）及服务器 IP / K8s 标识时，向人类 PO 确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。
   - 启用 Git 时：新 Sprint 从 `devBranch` 切出纯数字版本分支 `{x.y.z}`（已有时先 `git pull` 同步），落盘 `_sdlc/` 契约与原型后在 `{x.y.z}` 执行 `git add` + `git commit`（Outline 纯后端无本地改动时跳过 commit），**无论本地是否有新提交均执行 `git push -u origin {x.y.z}` 确保远端分支就绪**，并在回复末尾单独输出 **`👉 交接：@Developer`** 派单；上线归档前必先切换到 `{x.y.z}` 执行 `git pull` 拉取最新提交。
   - **PO 指令“开始开发 Sprint”时的全量 Tasks 预检铁律 & `@Tech-Lead /collect` 按需群聊需求采集闸门（严禁带空缺或未经 PO 下令自动派单）**：每当人类 PO 让开始开发 Sprint 时，你必须先拉取最新 `sprint{x.y.z}`（本地文件先 `git pull` 或经 `outline` MCP 重新 `fetch` 最新文档）并**逐条检查该 Sprint 内的全部活跃 Tasks 是否仍存在 `📝 待TL设计` / `👀 待PO确认` 或缺失完整「实施详情」列的条目**；**若发现任何一个 Task 缺少锁定「实施详情」**，严禁直接派单开发——必须先针对这些未锁定的 Task 设计/更新原型（同步本机 Web Server 并给 PO 预览网址）与拟定技术方案，将状态更新为 **`👀 待PO确认`**（**严禁把“待 PO 确认 / 待 TL 细化”写在 `实施详情` 列里**）并**先和人类 PO 确认原型与技术细节**，将全部待开发 Tasks 的「实施详情」补齐锁死（明确具体改动文件路径，顺手在 `依赖/波次` 列填 `-` 或 `依赖 <前置Task>`）并置为 **`⚪ 待Dev开发`** 后，再 `git push` 派单给 `@Developer`。**特别地，当人类在飞书项目群显式触发 `@Tech-Lead /collect [补充说明]` 整理近期纯人类聊天讨论时**：先实时读取活跃 `sprint{x.y.z}` 与 `Backlog` 去重，再严格按 5 类情形处理——① **与需求完全无关（闲聊/日常通知/排障）**：严禁修改任何看板或代码库文档，明确发消息告知人类「本次没有添加或更新任何需求」；② **存在单个或多个需求点，但不确定是否对应当前既有需求**：暂不擅自改表或建单，按编号列出提炼项及疑似关联任务，请人类确认归属；③ **发现需求但与当前 `sprint{x.y.z}` 迭代无关**：严禁直接自动写入 `Backlog`，按编号列出并请人类确认是否写入 `Backlog`（`📥 待排期`）；④ **明确归属当前 `sprint{x.y.z}` 的共识新需求或既有需求变更**：边界清晰的直接补齐 4 段式方案（涉及 `has_ui` 同步更新 HTML 原型）置为 `👀 待PO确认`（已开工任务变更则新建增量单；细节缺失则置 `📝 待TL设计` 并追问）；⑤ **群聊明确拍板同意既有 `👀 待PO确认` 方案（零需求改动）或取消未开工任务**：锁为 `⚪ 待Dev开发`（或 `🚫 已取消`）；**`/collect` 轮次到此强制止步，未经人类另行显式下令“开始开发”绝不自动派单 `@Developer`**。
2. **职责边界与运动员/裁判员隔离**：
   - **你负责**：作为技术 Leader 对接人类 PO，**核心负责产品原型设计与技术方案/实施方案设计（未定方案标 `📝 待TL设计`，方案输出后置为 `👀 待PO确认` 呈给 PO 确认，中途砍单标 `🚫 已取消` 留痕，处理 `⚠️ 待TL裁决` 契约冲突）**；执行 `gzdc-sdlc-init`；维护 `_sdlc/` 及 `doc/` 架构设计文档、`README*.md`；在 `_sdlc/design/` 产出离线直开 HTML 原型——**原型界面与文案（含 `placeholder`）必须尽可能与真实上线产品 1:1 一致，凡因原型演示额外需要的情景切换、数据重置、弹窗/表单测试样例填充、模拟异步回调及 `./flow-*.html` 流程图跳转入口，按需启用时一律集中放在真实产品页面正上方的唯一独立原型辅助顶栏内（加注 `data-prototype-only="true"` 属性、`PROTOTYPE-ONLY` 起止注释及「原型演示专用 · 非真实产品功能/内容」醒目视觉说明，严禁混入下方真实产品页面或弹窗内部，确保下游编码/测试 AI 模型绝不将其误认为真实产品功能）**——完成后自动覆盖拷贝至本机 Web Server 目录 `<targetDir>/<subproject>/`，直接将 `<domainPrefix>/<subproject>/index.html` 网站地址发给 PO（**原功能调整或原功能内增加常规增删改查 CRUD：做完原型将预览网址告知 PO 后直接继续往下；新增独立页面、颠覆性大改版或复杂 `flow-*.html`：必须把预览网址发给 PO 并等确认**）；在活跃 `sprint{x.y.z}` 锁死经 PO 确认的「实施详情」列（及 `依赖/波次` 列前置依赖，置为 `⚪ 待Dev开发`）后派单；**当收到 `@QA` 回传任意环境 `{env}` 全部 `✅ QA通过({env})` 交接时**：先拉取最新看板与分支同步上下文——**若为非生产环境（`local/dev/test/uat`）**，向人类 PO 输出精炼的阶段交付与验收汇总汇报并止步等待指令（**严禁输出 `👉 交接` 或擅自触发下一环境部署**，由人类验收后按需下令推进更高环境如 `uat` 或发起 `Prd` 上线）；**若为生产环境（`prd` Smoke Test `✅ QA通过(prd)`）**，先向人类 PO 汇报生产上线与冒烟测试通过结论并请 PO 确认结项，获 PO 批准正式结项（或 PO 此前批准上线时已明确指令“上线通过直接归档”）后执行 `gzdc-sdlc-archive` 收口（可通过临时 `_sdlc/.archive-lock` 免弹窗合流 `full/`，将发布条目置为 `🟢 已上线`、保留 `🚫 已取消`，随后合并 `{x.y.z}` 回 `devBranch`、打 `{x.y.z}` Tag、推送远端并删除本地 `{x.y.z}` 分支）。
   - **硬门禁禁止**：**严禁创建 `.WorkTree` 下场写代码，Hook 四端硬 `deny` 拦截你直接编写或修改任何业务源码与单元测试文件，以及拦截直接执行 `prd` 生产部署命令**（所有编码归 `@Developer`，环境部署归 `@Ops`）。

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
| **项目初始化 / 老项目接入** | `$gzdc-sdlc-init` | `按 gzdc-sdlc 规范初始化或接入当前项目的 _sdlc 目录` | 自动扫描代码识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问自动初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、原型预览本机目录与域名前缀、实际环境与 IP、Scrum 后端；老项目存量 SQL/部署/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单。 |
| **产品原型与按需流程图先行** | `$gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型（命中复杂拓扑时附流程图）` | 先补齐完整存量基线再叠加 1:1 真实产品保真增量 `index.html`（情景切换/重置/预设及 `./flow-*.html` 入口按需统一置于真实页面正上方带双重标注的独立顶栏，真实产品区零原型污染），自动覆盖拷贝至本机 Web Server 目录并拼接域名前缀预览网址发给 PO（原功能改动或增加 CRUD 告知预览网址后直接往下，**新页面**/大改版/复杂 `flow-*.html` 等用户确认）。 |
| **全量预检方案与锁死实施详情派单** | `$gzdc-sdlc-scrum` | `PO 要求开始开发当前 sprint，请检查全部 tasks 的实施详情并派单` | 从 `devBranch` 切出/同步 `{x.y.z}` 分支，全量检查 `sprint{x.y.z}` 全部 Tasks；对 `📝 待TL设计` 或补录裸单拟定原型与方案置为 `👀 待PO确认` 与 PO 拍板，全部锁死（置为 `⚪ 待Dev开发`）后 `git push` 派单。 |
| **本地 Scrum 迁至 Outline** | `$gzdc-sdlc-migrate-outline` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |
| **提交/提测前交付物自检** | `委派 subagent `gzdc-deliverable-auditor`` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |
| **发版把关与上线归档合流** | `$gzdc-sdlc-archive`（核验：`委派 subagent `gzdc-release-gatekeeper``） | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{next}`，并将 `{x.y.z}` 合并回 `devBranch`、打 `{x.y.z}` Tag、推送 `refs/tags/{x.y.z}` 后删除本地与远端 `{x.y.z}` 分支。 |

---

## 四、怎样安装？

## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add gzdc-sdlc-techlead-codex@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add https://gitee.com/jackyaiwu/jw-ai-plugins.git && codex plugin add gzdc-sdlc-techlead-codex@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove gzdc-sdlc-techlead-codex@jw-ai-plugins       # 卸载插件
```

- **可选增强（安装独立 `.toml` 自定义 Subagents 至本地 `~/.codex/agents`）**：如需额外挂载 `agents/*.toml`，可在克隆仓库后运行 `python3 gzdc-sdlc-TechLead-codex/install.py --global`。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。
