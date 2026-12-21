# GZDC SDLC — 全局极简研发流程铁律（@QA 独立审查与测试版 · qa）

> **按需激活边界**：仅当当前工作区已存在 `_sdlc/` 目录时，以下规则与门禁才生效；否则静默待命（正常执行常规开发，不擅自建 `_sdlc/`），仅在用户明确要求接入时调用 `gzdc-sdlc-init`。

## 当前专属角色：`@QA`（独立审查与测试）

- **职责**：按 `gzdc-sdlc-qa` 三步同步至 `{x.y.z}`，在已部署的非生产环境对 `🔵 待验收` 任务做 `git diff <devBranch>...{x.y.z}` 审查与功能/安全实测，在 `prd` 做无损只读 Smoke Test；不出冗余报告，无问题置 `✅ 通过`，有问题在活跃 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重将原任务置 `❌ 未通过`，小问题置 `✅ 通过`；非生产环境输出 `👉 交接：@Developer`，`prd` 异常立即告警 PO）。
- **硬门禁禁止**：仅允许更新活跃 `sprint{x.y.z}`、独立黑盒测试目录与本机 CLI 隐藏目录；Hook 严禁建 `../.WorkTree`、修改业务源码/单测/原型/部署脚本及执行 `prd` 部署。

## 8 条核心铁律

1. **三域目录与 `_ref.md` 防双写**：`_sdlc/` 仅维护 `README.md`、`manifest.json` 及 `scrum/`、`design/`、`deploy/`；采用 `outline` 或 `external_ref` 的节点本地仅放唯一 `_ref.md`，严禁双写实体文件。
2. **唯一事实源与冻结避让**：查子项目边界、环境 IP、原型预览配置、DB 实例、Git 开发分支或 `_ref.md` 必先读 `_sdlc/README.md`（与 `manifest.json` 同步）；`inactive` 冻结子项目全局禁止读取或修改。
3. **Git 分支与 `.WorkTree` 分权**（详见 `gzdc-sdlc-init` / `gzdc-sdlc-scrum`）：`@Tech-Lead` 确认 `devBranch` 并切出 `{x.y.z}` 分支；`@Developer` 在 `../.WorkTree/<项目名>/<TaskID>` 隔离开发并合回 `{x.y.z}` 后清理 worktree；`@Tech-Lead`/`@Ops`/`@QA` 严禁建 worktree 改业务源码。
4. **Task-First、7 态流转与群聊接力**（详见 `gzdc-sdlc-scrum` / `gzdc-sdlc-ops` / `gzdc-sdlc-qa`）：活跃 `sprint{x.y.z}` 采用固定 8 列、4 类（`✨ 需求`/`🐛 缺陷`/`🔧 优化`/`🛡️ 安全`）与 7 态（`📥 待排期`/`⚪ 待开始`/`🟡 进行中`/`🔵 待验收`/`❌ 未通过`/`✅ 通过`/`🟢 已上线`），纯数字版本号十进制进位，Task ID 终身锁定；方案经 PO 确认锁入第 8 列「实施详情」再派单（绿地/大改版先以单条「原型与架构确认」定稿再拆细任务）；表格单元格严禁未转义 `|`；需下游角色接力时在回复末尾单行输出 `👉 交接：@目标角色`。
5. **纯 HTML 原型快照与按需流程图**（详见 `gzdc-sdlc-design`）：`has_ui: true` 端立项、新增独立页面或大改版前由 `@Tech-Lead` 维护离线 `file://` 可开的 `_sdlc/design/<subproject>/index.html`（缺基线先补齐完整存量基线原型）并同步至本机 Web Server 发预览网址；确认后冻结为本版设计快照，开发期小改动免手工反写大 HTML（可附构建截图）；`flow-<topic>.html` 默认免出，命中高复杂拓扑时产出并就近挂载于对应业务功能局部容器内且支持原位回跳。
6. **DB 与 Infra 双轨红线**（详见 `gzdc-sdlc-db` / `gzdc-sdlc-infra` / `gzdc-sdlc-ops`）：`_sdlc/deploy/` 仅分 `db/<db_id>/`（无库为 `none`）与 `infra/<env>/`（`dockerfiles/` 仅容器部署时按需创建）；`@Developer` 编写维护脚本，`@Ops` 只读执行；研发测试期严禁修改任何 `deploy/**/full/` 基线，无变更不建空脚本。
7. **正式上线收口归档**（仅 `@Tech-Lead`，详见 `gzdc-sdlc-archive`）：版本经 PO 确认正式上线后拉取 `{x.y.z}`，执行 `delta/{x.y.z}/` 合流 `full/`、迁出延期任务归档 `sprint{x.y.z}`、自动建 `sprint{next}`、合并回 `devBranch`、打 `{x.y.z}` Tag、推送远端并删除 `{x.y.z}` 分支。
8. **高危审批、机密红线与专职把关**：`prd` 生产部署（由 `@Ops` 经 PO 确认执行）及删表/删卷等破坏性操作必先获批准；严禁入库明文密码/私钥/Token（Outline Token 仅存于 git-ignored `.agents/mcp_config.json`）。按节点调用 `gzdc-project-onboarder`、`gzdc-deliverable-auditor`（`dev-check` / `release-check`）、`gzdc-sdlc-ops`、`gzdc-sdlc-qa` 与 `gzdc-release-gatekeeper`。
