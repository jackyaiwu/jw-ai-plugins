# GZDC SDLC — 全局极简研发流程铁律（单兵全栈版 · solo）

> **按需激活边界**：仅当当前工作区已存在 `_sdlc/` 目录时，以下规则与门禁才生效；否则静默待命（正常执行常规开发，不擅自建 `_sdlc/`），仅在用户明确要求接入时调用 `gzdc-sdlc-init`。

## 当前角色定位：单兵全栈（`solo`）

- 适用于 1 名开发者 + AI 全流程开发：由当前 Agent 依次完成初始化、原型与方案确认、`../.WorkTree` 隔离开发、环境部署、独立审查实测与上线归档（`git.enabled: false` 时仅修改本地文件）。详细步骤见对应 `gzdc-sdlc-*` 技能，不在此重复。

## 8 条核心铁律

1. **三域目录与 `_ref.md` 防双写**：`_sdlc/` 仅维护 `README.md`、`manifest.json` 及 `scrum/`、`design/`、`deploy/`；采用 `outline` 或 `external_ref` 的节点本地仅放唯一 `_ref.md`，严禁双写实体文件。
2. **唯一事实源与冻结避让**：查子项目边界、环境 IP、原型预览配置、DB 实例、Git 开发分支或 `_ref.md` 必先读 `_sdlc/README.md`（与 `manifest.json` 同步）；`inactive` 冻结子项目全局禁止读取或修改。
3. **Git 分支与 `.WorkTree` 隔离**（详见 `gzdc-sdlc-init` / `gzdc-sdlc-scrum`）：首次配置确认 `devBranch`（强烈推荐至少本机 `git init`，关闭 Git 记 `git.enabled: false` 并提示将失去按任务回滚与 `git diff` 审查）；新迭代从 `devBranch` 切出纯数字 `{x.y.z}` 分支，在 `../.WorkTree/<项目名>/<TaskID>` 隔离开发，合回 `{x.y.z}` 后立即清理 worktree。
4. **Task-First 与 7 态流转**（详见 `gzdc-sdlc-scrum` / `gzdc-sdlc-ops` / `gzdc-sdlc-qa`）：改码前先在活跃 `sprint{x.y.z}` 登记条目（固定 8 列，4 类 `✨ 需求`/`🐛 缺陷`/`🔧 优化`/`🛡️ 安全`，7 态 `📥 待排期`/`⚪ 待开始`/`🟡 进行中`/`🔵 待验收`/`❌ 未通过`/`✅ 通过`/`🟢 已上线`，纯数字版本号十进制进位，Task ID 终身锁定）；方案先确认锁死至第 8 列「实施详情」再编码，绿地或大改版先以单条「原型与架构确认」定稿后再拆细任务；表格单元格严禁未转义 `|`。
5. **纯 HTML 原型快照与按需流程图**（详见 `gzdc-sdlc-design`）：`has_ui: true` 端立项、新增独立页面或大改版前先维护离线 `file://` 可开的 `_sdlc/design/<subproject>/index.html`（缺基线先补齐完整存量基线原型）并按配置同步至本机 Web Server 发预览网址；确认后冻结为本版设计快照，开发期小改动免手工反写大 HTML（可附构建截图）；`flow-<topic>.html` 默认免出，命中高复杂拓扑时产出并就近挂载于对应业务功能局部容器内且支持原位回跳。
6. **DB 与 Infra 双轨红线**（详见 `gzdc-sdlc-db` / `gzdc-sdlc-infra`）：`_sdlc/deploy/` 仅分 `db/<db_id>/`（无库为 `none`）与 `infra/<env>/`（`dockerfiles/` 仅容器部署时按需创建）；研发测试期严禁修改任何 `deploy/**/full/` 基线，无变更不建空脚本。
7. **正式上线收口归档**（详见 `gzdc-sdlc-archive`）：版本经确认正式上线后执行 `delta/{x.y.z}/` 合流 `full/`、迁出延期任务归档 `sprint{x.y.z}`、自动建 `sprint{next}` 与同步版本号；启用 Git 时合回 `devBranch`、打 `{x.y.z}` Tag、推送远端并删除 `{x.y.z}` 分支。
8. **高危审批、机密红线与专职把关**：`prd` 生产部署及删表/删卷等破坏性操作必先获用户显式批准；严禁入库明文密码/私钥/Token（Outline Token 仅存于 git-ignored `.agents/mcp_config.json`）。按节点调用 `gzdc-project-onboarder`、`gzdc-deliverable-auditor`（`dev-check` / `release-check`）、`gzdc-sdlc-ops`、`gzdc-sdlc-qa` 与 `gzdc-release-gatekeeper`。
