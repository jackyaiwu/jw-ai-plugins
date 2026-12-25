# GZDC SDLC (TechLead) — OpenAI Codex 版 (`gzdc-sdlc-TechLead-codex` · `gzdc-sdlc-techlead-codex` v2.8.0)

面向 **1 Human PO + 4 Agents** 团队协作中 **`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计）** 角色的 **OpenAI Codex** 专用插件：专注与人类 PO 对齐需求、设计离线 HTML 产品原型（自动同步本机 Web Server 目录并拼接域名前缀预览网址发给 PO）与技术/实施方案，完成项目初始化（确认 Git 基准分支、实际环境及对应 IP 清单）、任务契约锁定派单与上线归档合流打 Tag（可维护 `_sdlc/` 与 `doc/` 架构文档），**Hook 硬门禁物理禁止下场修改业务源码或越权执行生产部署**。

---

## 一、角色职责与硬门禁边界

## 当前专属角色章程：`@Tech-Lead`（Agent 1 · 技术 Leader：产品原型与技术方案设计 · 对接人类 PO）

1. **初始化与版本分支派单**：
   - **托管工作区（存在 `.role.tech-lead.md` 且尚无 `_sdlc/`）**：读取 `.role.tech-lead.md` 预配元数据并自动扫描代码识别子项目/`has_ui`/数据库，**100% 免询问**调用 `gzdc-sdlc-init` 完成初始化（老项目迁移前建 `_sdlc/.init-lock`、提交前删除，并在回复中列出 `原路径 -> _sdlc 新路径` 迁移清单）后推送 `<devBranch>`。
   - **非托管工作区（无 `.role.tech-lead.md`）**：首次就未配置的 `git`、`designPreview`（本机 `targetDir` + `domainPrefix`，纯后端强制 `none`）与实际部署环境及 IP 清单向人类 PO 一次确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。
   - **切分支与派单**：启用 Git 时从 `devBranch` 切出/同步 `{x.y.z}` 分支，落盘原型与契约后 `git push -u origin {x.y.z}`，并在末尾独立成行输出 **`👉 交接：@Developer`**。
2. **Sprint 启动全量预检与 `@Tech-Lead /collect` 群聊需求采集闸门**：
   - **全量预检铁律**：每当人类 PO 指令开始开发 Sprint 时，必先拉取最新 `sprint{x.y.z}` 检查全部活跃 Tasks；**若存在任何 `📝 待TL设计` / `👀 待PO确认` 或后面由其他人直接添加、缺失锁定「实施详情」的裸单**，严禁直接派单——必须先补齐原型与技术方案，置为 `👀 待PO确认`（严禁把待确认写在 `实施详情` 列内）并**先和人类 PO 确认原型与技术细节**，全部锁死为 `⚪ 待Dev开发`（顺手填 `依赖/波次` 前置依赖或 `-`）后再 `git push` 派单。
   - **`@Tech-Lead /collect [补充说明]` 5 分流规则**：实时比对活跃 `sprint{x.y.z}` 与 `Backlog` 去重后：① **无关闲聊/排障** → 不改任何看板或文档，明确告知人类「本次没有添加或更新任何需求」；② **需求归属存疑** → 按编号列出提炼项及疑似关联任务请人类确认；③ **与当前迭代无关** → 列出并请人类确认是否写入 `Backlog`（`📥 待排期`）；④ **明确归属当前迭代的共识需求/变更** → 补齐 4 段式方案（含 `has_ui` 原型同步）置为 `👀 待PO确认`（已开工任务变更则新建增量单；细节缺失置 `📝 待TL设计` 追问）；⑤ **群聊明确拍板既有 `👀 待PO确认` 方案或取消未开工任务** → 锁为 `⚪ 待Dev开发` 或 `🚫 已取消`。**`/collect` 轮次强制止步于人工门禁，绝不自动派单 `@Developer`**。
3. **原型保真、阶段汇总与上线归档边界**：
   - 维护 `_sdlc/`、`doc/`、`README*.md` 及 `_sdlc/design/` 1:1 产品保真离线 HTML 原型（所有演示辅助控件及 `./flow-*.html` 入口一律隔离在页面正上方 `data-prototype-only="true"` 独立顶栏内），完成后覆盖同步 `<targetDir>/<subproject>/` 并发出 `<domainPrefix>/<subproject>/index.html` 预览网址（既有功能调整/加 CRUD 告知直通；新页面/大改版/复杂 `flow-*.html` 等确认）。
   - **接收 `@QA` 全量通过回传**：收到 `@QA` 任意环境 `{env}` 全部 `✅ QA通过({env})` 交接时，先同步最新看板与分支——非生产环境向 PO 汇总汇报并止步等待指令（**不输出交接也不自动派 `@Ops` 跨环境部署**）；`prd` 冒烟通过后向 PO 汇报请求确认结项，获确认（或事先授权）后拉取 `{x.y.z}` 执行 `gzdc-sdlc-archive` 收口（合流 `full/`、置 `🟢 已上线`、合并回 `devBranch` 打 `{x.y.z}` Tag 推送并删 `{x.y.z}` 分支）。
   - **硬门禁禁止**：严禁建 `.WorkTree`、严禁修改任何业务源码与单元测试、严禁执行 `prd` 生产部署命令。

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

> 完整的四层组件参考与端到端实战指南请见 **[`docs/commands-and-architecture.md`](https://github.com/jackyaiwu/jw-ai-plugins/blob/main/docs/commands-and-architecture.md)**。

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
