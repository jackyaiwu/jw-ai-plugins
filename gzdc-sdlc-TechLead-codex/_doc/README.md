# `gzdc-sdlc-TechLead-codex` 插件全景总览 (v2.6 · OpenAI Codex · @Tech-Lead 技术 Leader 版 · tech-lead)

**显示名称**：GZDC SDLC (TechLead) (OpenAI Codex)  
**插件标识**：`gzdc-sdlc-TechLead-codex`（清单名：`gzdc-sdlc-techlead-codex`）  
**角色模式**：`tech-lead`（@Tech-Lead 技术 Leader 版 · tech-lead）  
**当前版本**：`2.6.1`

---

## 1. 插件定位与极简设计理念

`gzdc-sdlc-TechLead-codex` 是面向 **OpenAI Codex**、**走极致精简路线且原生支持多子项目（Monorepo）与单体项目**的 SDLC 研发流程治理插件。

核心设计准则：
- **非启用仓库静默待命**：全局安装本插件后，在没有 `_sdlc/` 的普通/临时项目中保持静默待命，绝不阻断常规编码。
- **零形式主义文档**：砍掉架构图、部署架构图、UI 规范文档、审查报告目录等一切冗余产物，只管研发最核心的三件事——**计划 (`scrum/`)**、**完整功能基线离线纯 HTML 原型与默认免出按需流程图 (`design/`)**、**数据与分环境基础设施部署 (`deploy/`)**。
- **Scrum 双后端（本地文件 vs Outline 云端 MCP）**：初始化时询问用户使用本地 `_sdlc/scrum/` 还是团队自建/云端 **Outline**（`https://github.com/outline/outline`，自动配置 `.codex/config.toml` 并加 `.gitignore`）；本地起步的项目后期也可随时通过 `$gzdc-sdlc-migrate-outline` 一键迁移上云。
- **代码自动识别、老项目统一迁入与 `agent-hub` 零询问初始化**：自动扫描代码识别子项目、前端属性（`has_ui`）与数据库实例（冻结目录仅以根目录 `AGENTS.md` 声明为准）；老项目存量数据库脚本、部署脚本与静态原型统一物理迁入 `_sdlc/` 标准结构、同步更新全仓引用并强制汇报 `原路径 -> _sdlc 新路径` 清单；`agent-hub`（`.role.*.md`）团队环境 100% 零询问自动初始化，个人 `solo` 模式仅一次确认未指定配置。

---

## 2. 四层协同架构

```mermaid
flowchart TD
    subgraph L4["第 4 层：同步硬门禁与上下文注入 (Hooks + Python Scripts)"]
        H1["SessionStart: session-context.py<br/>多工作区回溯 · 非 _sdlc 静默待命 · 注入版本/冻结端/活跃 sprint 及按角色分权的 Git/Worktree 状态"]
        H2["PreToolUse: guard-sdlc-paths.py<br/>拦截冻结子项目读写检索 · 拦截 _ref.md 双写 · 保护内外部 full/ (含同级 .WorkTree 内门禁生效)"]
        H3["PreToolUse: guard-dangerous-cmd.py<br/>拦截删库/删云资源/Git 强推 + 拦截主仓与同级 .WorkTree 内的 Shell 绕过写 full/ 与触碰冻结端"]
    end

    subgraph L1["第 1 层：常驻全局铁律 (rules/AGENTS.md)"]
        R["8 条极简纪律<br/>按需激活 · 三域隔离 · Git 版本分支与 .WorkTree 隔离开发 · Task-First 纯数字版本 · file:// 原型 · DB/Infra 双轨"]
    end

    subgraph L2["第 2 层：按角色装配的 SOP 技能 / 命令 (skills/)"]
        S1["gzdc-sdlc-init<br/>代码自动识别 · agent-hub 零询问 / solo 一次确认 · 存量统一迁入 _sdlc/"]
        S7["gzdc-sdlc-migrate-outline<br/>本地 Scrum 一键无损迁移至 Outline MCP"]
        S2["gzdc-sdlc-scrum<br/>切 {x.y.z} 分支 · 零重叠分波并行 ../.WorkTree 开发与合并清理 · 9 列波次 4 类型 15 态 Scrum"]
        S3["gzdc-sdlc-design<br/>完整基线 file:// 原型 (同步本机目录并发域名前缀网址) ↔ 按需流程图"]
        S4["gzdc-sdlc-db<br/>多库 DB 双轨 (01_DDL / 02_Seed / 03_Data)"]
        S5["gzdc-sdlc-infra<br/>Infra (dockerfiles + 按需 local/dev/test/uat/prd)"]
        S9["gzdc-sdlc-ops<br/>存量数据影响核查 + 非生产环境自动部署 & prd 确认部署"]
        S8["gzdc-sdlc-qa<br/>git diff 审查 + Dev 实测 & UAT/Prd Smoke Test + 缺陷建单"]
        S6["gzdc-sdlc-archive<br/>Full 合流 + 归档 Sprint + 合入 devBranch 打 Tag 推送并删本地版本分支"]
    end

    subgraph L3["第 3 层：4 个专职子智能体 (agents/ · 按角色裁剪)"]
        A1["gzdc-project-onboarder<br/>两阶段管家：discover 只读盘点 + apply 统一迁入 _sdlc/ 并汇报迁移路径"]
        A4["gzdc-task-coder<br/>单任务 Worktree 并行编码员 (同波文件围栏 + 定向轻量自测)"]
        A2["gzdc-deliverable-auditor<br/>4 项只读交付审计 (含双源一致性与无库免检)"]
        A3["gzdc-release-gatekeeper<br/>发版前 Go/No-Go 与上线后收口守门官"]
    end

    H1 --> R
    R --> L2
    L2 --> L3
    H2 -. "读写双保护" .-> S4
    H2 -. "读写双保护" .-> S5
    H2 -. "上线合流弹窗放行" .-> S6
    H3 -. "防 Shell 绕过" .-> S4
    H3 -. "防高危销毁" .-> S5
```

---

## 3. 插件自身目录结构

```text
gzdc-sdlc-TechLead-codex/
├── .codex-plugin/
│   └── plugin.json                     # OpenAI Codex 插件清单（v2.7.0 · @Tech-Lead 技术 Leader 版 · tech-lead）
├── install.py                          # 可选本地安装器（自动链接 skills/agents 并合并 hooks.json）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库按需注入）
├── hooks.json                          # Codex 插件 Hook 配置（拦截 apply_patch / Bash / 角色越界，--role tech-lead）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
├── skills/                             # 5 个按角色装配的 Agent Skills（支持 $gzdc-sdlc-* 调用）
├── agents/                             # 3 个 Codex 原生 TOML 自定义 Subagents
└── _doc/                               # 插件内部设计文档
```

---

## 4. 文档导航

- **[01 - 四层核心组件逐项详解](./01-components-reference.md)**
- **[02 - 端到端研发全生命周期流转指南](./02-lifecycle-walkthrough.md)**
- **[03 - 多子项目极简三域 `_sdlc/` 架构与 `_ref.md` 设计方案](./03-multi-subproject-sdlc-plan.md)**
