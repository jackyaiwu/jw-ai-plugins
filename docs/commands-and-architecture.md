# 命令大全、四层协同架构与 Python Hook 安全门禁详解

[← 返回项目主页 (`README.md`)](../README.md) · [`_sdlc/` 三域规范与工作流详解 →](./sdlc-directory-and-workflow.md) · [多 AI 角色组团指南 →](../README_TEAM.md)

本文档提供 `GZDC SDLC` 插件在 **Google Antigravity、Claude Code、OpenAI Codex、Qwen Code** 四大平台的命令语法对照、**9 个核心 Skills 与 4 个专职 Subagents** 完整参考，以及底层 **Python Hook 安全硬门禁** 的架构与防护机制说明。

---

## 一、四大 AI 编程工具命令语法对照

安装插件后，你既可以直接用**自然语言对话**（AI 会根据意图自动匹配对应 Skill 与 Subagent），也可以输入**显式命令**精准调用：

| AI 编程工具 | 技能 / 命令调用前缀 | 示例（以初始化与迭代管理为例） | 子智能体（Subagent）显式唤起方式 |
| :--- | :--- | :--- | :--- |
| **Google Antigravity (`agy`)** | `/gzdc-sdlc-<名称>` | `/gzdc-sdlc-init`<br/>`/gzdc-sdlc-design` | `@gzdc-deliverable-auditor` |
| **Claude Code (`claude`)** | `/<插件清单名>:gzdc-sdlc-<名称>` | `/gzdc-sdlc-claude:gzdc-sdlc-init`<br/>`/gzdc-sdlc-claude:gzdc-sdlc-design` | `@gzdc-deliverable-auditor` |
| **OpenAI Codex (`codex`)** | `$gzdc-sdlc-<名称>` | `$gzdc-sdlc-init`<br/>`$gzdc-sdlc-design` | 对话中指明委派 `gzdc-deliverable-auditor` |
| **Qwen Code (`qwen`)** | `/gzdc-sdlc-<名称>` | `/gzdc-sdlc-init`<br/>`/gzdc-sdlc-design` | `@gzdc-deliverable-auditor` |

*(注：Claude Code 团队角色版的 `<插件清单名>` 为对应角色名，如 `gzdc-sdlc-techlead-claude`、`gzdc-sdlc-developer-claude` 等。)*

---

## 二、9 个核心 Skills 与 4 个专职 Subagents 全景速查

### 1. 9 个标准作业程序（Skills）

| 命令标识 | 装配角色 | 自然语言对话示例 | 核心职责说明 |
| :--- | :--- | :--- | :--- |
| **`gzdc-sdlc-init`** | `solo`, `tech-lead` | `按 gzdc-sdlc 规范初始化或接入当前项目` | 自动扫描识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；老项目统一将存量 SQL/部署脚本/原型物理迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单（`agent-hub` `.role.*.md` 环境 100% 零询问直通；个人 `solo` 模式仅确认一次未指定配置，中小型存量项目支持热上下文无锁直迁）。 |
| **`gzdc-sdlc-design`** | `solo`, `tech-lead` | `帮我先设计退款管理页的交互原型` | 维护同壳可读纯 HTML/CSS/JS `file://` 离线 `index.html` 原型（情景切换/重置/预设及 `flow-*.html` 入口按需统一隔离于真实页面正上方带 `data-prototype-only="true"` 与视觉声明的独立顶栏），自动覆盖同步至本机 Web Server 目录并拼接 `domainPrefix` 在线预览网址（`solo` 新页面先确认、局部小改免打断直通；团队版 `@Tech-Lead` 保持全量前置 PO 确认）。 |
| **`gzdc-sdlc-scrum`** | `tech-lead`, `developer`<br/>*(`solo` 已内建至核心规则)* | `把当前 sprint 里的待办任务全部开发完` | 管理本地或 Outline 云端统一标准 8 列（兼容存量 9 列）· 4 类（需求/缺陷/优化/安全）· 15 态角色+环境显式任务表；支持 `@Tech-Lead /collect` 按需群聊纯人类讨论需求整理及启动 Sprint 前全量预检「实施详情」防裸单开写；切 `{x.y.z}` 版本分支并在主工作区免 `.WorkTree` 直通或加 `_sdlc/.parallel-lock` 按 `AllowedFiles` 同目录聚类并发编码、统一自测与推送。 |
| **`gzdc-sdlc-db`** | `developer`, `ops`<br/>*(`solo` 已内建至核心规则)* | `给订单表加退款状态字段并生成增量 SQL` | 在 `_sdlc/deploy/db/<db_id>/delta/{x.y.z}/` 下按 `01_DDL`、`02_Seed`（通用或分环境）、`03_Data`（存量数据迁移）规范维护增量脚本，保护 `full/` 基线零误改。 |
| **`gzdc-sdlc-infra`** | `ops`<br/>*(`solo` 已内建至核心规则)* | `更新本地 docker-compose 和测试环境部署脚本` | 在扁平化 `_sdlc/deploy/infra/` 下按共用 `dockerfiles/` 与项目实际拥有的环境目录维护编排与部署配置（淘汰旧脚本归档至 `_sdlc/_archived/`）。 |
| **`gzdc-sdlc-migrate-outline`** | `solo`, `tech-lead` | `把本地 _sdlc/scrum 迁移到 Outline 知识库` | 自动配置本地 git-ignored MCP 凭证，将本地 Scrum 全部路线图、Backlog、活跃 Sprint 与历史归档无损迁入 Outline，核验一致后切换为 `_sdlc/scrum/_ref.md`。 |
| **`gzdc-sdlc-ops`** | `ops`<br/>*(`solo` 已内建至核心规则)* | `检查 DB 改动对存量数据的影响并部署到 Dev` | 部署前只读对比 `delta/{x.y.z}/` 与目标库真实存量数据；非生产环境免确认自动部署；`prd` 强制经 `audit-sdlc.py --mode pre-release` + `⏳ 待PO批准上线` PO 确认，就绪后置 `🔵 待QA验收({env})` 交接 QA。 |
| **`gzdc-sdlc-qa`** | `qa`<br/>*(`solo` 已内建至核心规则)* | `对已部署至 Dev 的待验收任务做审查与实测` | 在已部署环境 `{env}` 执行按单增量 `git diff` 审查 + `_sdlc/test/` 变更业务/接口/安全正负向实测，以及 `Prd` 无损只读 Smoke Test；不出冗余报告，非生产纯说明文档瑕疵就地直修，代码/配置问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务闭环。 |
| **`gzdc-sdlc-archive`** | `solo`, `tech-lead` | `当前版本已正式上线，请执行发版收口归档` | 确认上线后自动将 `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、开启下一版 `sprint{next}`，并将 `{x.y.z}` 合并回 `devBranch`、打 `{x.y.z}` Tag、推送远端后安全删除本地 `{x.y.z}` 分支，运行 `audit-sdlc.py --mode post-archive` 终验。 |

### 2. 4 个专职子智能体（Subagents）

| 子智能体名称 | 装配角色 | 工具权限隔离 | 核心职责说明 |
| :--- | :--- | :--- | :--- |
| **`gzdc-project-onboarder`** | `solo`, `tech-lead` | 读写权限（`discover` 阶段严格只读） | **老项目接入管家**：两阶段工作——`discover` 只读盘点代码子项目、数据库、存量资产与全仓引用脚本；`apply` 统一将存量 SQL/部署/原型物理迁入 `_sdlc/`、同步全仓引用并返回精确的 `原路径 -> _sdlc 新路径` 对照表。 |
| **`gzdc-task-coder`** | `developer` | **同目录文件围栏读写**（禁用 `outline` MCP 与嵌套子智能体） | **同目录 `AllowedFiles` 聚类并发编码员**（仅团队版 `@Developer` 装配；`solo` 与 `1~2` 个轻量任务组直走主会话热上下文免冷启动）：在聚类后 `>= 3` 个独立组（或 `2` 个跨端重型组）且主控加好 `_sdlc/.parallel-lock` 时并发唤起，直接在主工作区各自零交集 `AllowedFiles` 内完成编码与定向单测（Hook 硬拦截写公共文件与 `git add/commit`）。 |
| **`gzdc-deliverable-auditor`** | `tech-lead`, `developer`, `qa` | **纯只读工具**（禁用一切写文件工具） | **交付物深度合规审计员**（日常及 `solo` 模式统一由 `<50ms` `scripts/audit-sdlc.py --mode deliverable` 确定性脚本极速替代）：按需深度复核契约、原型与基线安全。 |
| **`gzdc-release-gatekeeper`** | `tech-lead`, `ops`, `qa` | **纯只读工具**（禁用一切写文件工具） | **发版双模式深度守门官**（日常及 `solo` 模式统一由 `<50ms` `scripts/audit-sdlc.py --mode pre-release / post-archive` 极速替代）：按需深度复核发版前 `GO / NO-GO` 与归档收口完整性。 |

---

## 三、插件四层协同架构与单核 20 目标矩阵

本仓库采用 **「单一共享核心 (`core/gzdc-sdlc/`) + 零依赖构建器 (`scripts/build_targets.py`)」** 架构，一键编译生成 **5 种角色（`Solo` / `TechLead` / `Developer` / `Ops` / `QA`）× 4 大平台（`Antigravity` / `Claude` / `Codex` / `Qwen`）= 20 个原生插件包**。

每个插件包内部由以下四层机制紧密咬合：

```mermaid
flowchart TD
    subgraph L4["第 4 层：同步硬门禁与上下文感知 (Python 3.9+ 标准库 Hooks)"]
        H1["SessionStart: session-context.py<br/>非 _sdlc 项目静默放行 · 注入版本/环境 IP/预览域名/活跃 Sprint 与角色专属 Git 状态"]
        H2["PreToolUse: guard-sdlc-paths.py<br/>拦截冻结目录读写检索 · 拦截 _ref.md 双写 · 保护 full/ 生产基线 · 执行五角色写隔离"]
        H3["PreToolUse: guard-dangerous-cmd.py<br/>拦截高危删库/删根/强推/未授权 prd 部署 · 防主仓与 ../.WorkTree 内 Shell 绕过写门禁"]
    end

    subgraph L1["第 1 层：常驻核心铁律 (rules/AGENTS.md)"]
        R["按需激活边界 + 当前角色专属章程 + 8 条极简研发铁律"]
    end

    subgraph L2["第 2 层：按角色最小权限装配的 SOP 技能 (skills/)"]
        S["init · design · scrum · db · infra · migrate-outline · ops · qa · archive"]
    end

    subgraph L3["第 3 层：读写权限物理隔离的子智能体 (agents/)"]
        A["project-onboarder (盘点迁入) · task-coder (同目录文件围栏并发编码) · deliverable-auditor (只读审计) · release-gatekeeper (只读守门)"]
    end

    H1 --> R --> L2 --> L3
    H2 -. "工具级读写拦截" .-> L2
    H3 -. "Shell 级命令拦截" .-> L2
```

---

## 四、Python Hook 代码级安全硬门禁详解

单靠系统提示词（Prompt）约束大模型，在长上下文或复杂排障时仍可能发生“顺手删库”、“误改生产全量 SQL”或“测试角色自己下场改业务代码”。因此 `GZDC SDLC` 内置了仅依赖 **Python 3.9+ 标准库（零第三方包依赖）** 的生命周期 Hook 脚本，在工具真正落盘或执行前同步把关：

### 1. 非 `_sdlc/` 项目 100% 静默零干扰
- 所有 Hook 脚本启动时通过向上回溯（兼容同级 `../.WorkTree/<项目>/<任务>`）查找 `_sdlc/` 目录；
- **只要当前项目没有 `_sdlc/` 目录，Hook 立即静默放行，不注入冗余规则、不拦截任何常规操作**，你可以放心地全局安装插件。

### 2. 文件读写与搜索门禁（`guard-sdlc-paths.py`）
- **冻结子项目（`frozenPaths`）读写双封锁**：不仅禁止修改 `inactive` 历史废弃子项目，连 `Read / Glob / Grep` 读取检索也一并拦截，既防误改也防止老代码污染 AI 上下文。
- **生产全量基线（`deploy/**/full/`）保护**：研发测试期严禁改写已存在的 `full/` 基线文件（首次初始化新建 `full/` 自动免弹窗；正式上线归档时支持通过匹配当前版本号的临时 `_sdlc/.archive-lock` 免弹窗合流并在合流后即刻删除）。
- **`_ref.md` 防脑裂保护**：目录内存在 `_ref.md`（如 Outline 云端 Scrum 模式）时，硬拦截在该目录新建本地 `sprint*.md` / `backlog.md` 等实体文件。

### 3. 团队角色版高危命令拦截与本地开发精准降噪（`guard-dangerous-cmd.py` · 仅 16 个团队角色包挂载）

*(注：个人桌面 `solo` 版不再挂载 `guard-dangerous-cmd.py`，直接复用本地桌面 AI 工具原生沙箱与交互审批以实现零 Shell Hook 开销；以下门禁在 16 个多角色团队包 `TechLead / Developer / Ops / QA` 中严格启用。)*
- **严格拦截的红线动作**：
  - 删根、删子项目根、删 `.git` 或 `_sdlc/` 的破坏性 `rm -rf`，以及主工作区 `git reset --hard` / `git clean -f`；
  - 远端或未指明本机的 `DROP TABLE / TRUNCATE`、任何环境的 `DROP DATABASE / SCHEMA`、非测试编排的 `docker volume rm / compose down -v`、生产命名空间 `kubectl delete`；
  - `git push --force` 强推共享分支，以及未经用户确认直接执行 `_sdlc/deploy/infra/prd` 生产部署；
  - 通过 Shell 重定向（`>` / `tee` / `cp` / `mv` / `sed -i` 等）绕过文件工具篡改 `full/` 基线、冻结目录或越过角色写边界（内置静态 Shell 变量展开器，封堵通过 `$WT/...` 间接越界）。
- **日常开发零误伤智能降噪**：
  - 自动识别并豁免 `git commit -m`、`echo`、非管道 `cat << 'EOF' > delta/...sql` 文本内容以及 `rg / grep / git log / git diff` 代码检索中的关键字撞词；
  - 自动区分 `2>&1` 日志重定向与真实写目标（如 `psql -f .../full/... 2>&1` 只读执行绝不误报）；
  - 自动放行 `rm -rf dist / build / .next / node_modules / .venv` 等常规构建缓存清理、`../.WorkTree/<repo>/<task>` 工作树清理（含静态变量路径 `rm -rf "$WT"`）、明确连接本机开发库（`localhost / 127.0.0.1` / 本地 SQLite / 本地测试容器）的 `DROP TABLE / TRUNCATE`、以及 `local / dev / test / uat` 测试容器与 K8s 测试命名空间重建。

### 4. 五角色物理权限隔离矩阵与防越狱自保护

| 角色模式 | 允许写入范围 | Hook 硬门禁禁止（`hard_deny`） |
| :--- | :--- | :--- |
| **`Solo`（个人全栈版）** | 全仓可写（受冻结端、`_ref.md` 与 `full/` 基线保护） | 禁止触碰 `frozenPaths`、研发期禁改 `full/`、`prd` 部署必须经用户确认 |
| **`@Tech-Lead`** | `_sdlc/**`（其中 `_sdlc/test/` 日常只读，仅首次初始化允许建空 `_sdlc/test/.gitkeep`）、`doc/**`、`docs/**`、`README*.md`、`.gitignore`、本机 CLI 配置 | **禁写任何业务源码、单测及 `_sdlc/test/` 用例、禁建 `.WorkTree`、禁执行 `prd` 部署** |
| **`@Developer`** | 业务源码、单元测试、`_sdlc/test/**`、`deploy/db/**/delta/`（`01_DDL`/`02_Seed`）、活跃 `sprint*.md` | **禁改 `_sdlc/design/` 原型、`deploy/infra/`、`03_Data`、`manifest.json`、`_sdlc/README.md`、`full/` 基线、禁强推分支、禁执行 `prd` 部署** |
| **`@Ops`** | `_sdlc/deploy/infra/`、分环境配置文件、`03_Data`/`02_Seed_{env}`、活跃 `sprint*.md` 状态列、本机 CLI 配置与 `/tmp/` | **禁改业务源码、单测、`_sdlc/test/`、原型、`01_DDL`、既有 `full/` 基线、禁建 `.WorkTree`**；`prd` 部署必经 PO 确认 |
| **`@QA`** | 活跃 `sprint*.md`、**`_sdlc/test/**` 验收与 E2E 测试域**、非生产纯说明文档（`README*.md`/`CHANGELOG.md`/`CONTRIBUTING.md`/`doc/**/*.md`/`docs/**/*.md`）、本机 CLI 配置与 `/tmp/` | **禁改业务源码、开发单测、项目内其他测试目录（如 `e2e/`、`qa/`、`playwright/`）、运行/示例配置、`design/` 原型、`deploy/` SQL 与部署脚本、禁建 `.WorkTree`、禁执行 `prd` 部署** |

- **防越狱自保护**：所有非 `solo` 团队角色一律由 Hook 硬拦截篡改 `.role.*.md` 角色身份锚点、`hooks.json` 以及已安装的 `gzdc-sdlc*` 门禁脚本自身。
- **高级环境变量**：
  - `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa`：在单兵插件会话中临时切换并验证指定团队角色的门禁边界；
  - `GZDC_SDLC_ALLOW_PROTECTED=1`：在 Codex 等严格非交互终端会话中，供获批正式上线的归档操作放行受保护基线合流。
