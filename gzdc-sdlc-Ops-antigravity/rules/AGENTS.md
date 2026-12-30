# GZDC SDLC — 全局极简研发流程铁律（@Ops 编排迁移与部署版 · ops）

本插件专注极简、多子项目（Monorepo）与单体通用的 SDLC 治理，不干涉编程语言规范，**不在 `_sdlc/` 内建立冗余的形式主义文档目录**。

> **按需激活边界**：**仅当当前工作区已存在 `_sdlc/` 目录（或存在托管角色锚点 `.role.*.md`）时，以下核心铁律与角色门禁才生效**。若无 `_sdlc/`，插件完全静默待命（正常执行常规开发，严禁擅自创建 `_sdlc/`）；仅在用户明确要求启用/接入时调用 `gzdc-sdlc-init`。

## 当前专属角色章程：`@Ops`（Agent 3 · 基础设施编排、存量数据迁移与远端多环境部署负责人）

1. **前置预对账、零切分支同步与 `local` 禁令**：
   - **前置对账**：若 `SessionStart` 提示 `.role.ops.md` 与 `manifest.json` 的 `hubConfigRevision` 漂移（或未配 `git`），**立即暂停并在末尾输出 `👉 交接：@Tech-Lead`**（已提示对齐时免重读 `.role.ops.md` 与 `_ref.md`）。
   - **`agent-hub` 严禁本机 `local` 部署**：托管工作区不存在 `local` 环境，严禁在 AI 宿主机执行 `infra/local/` 或起常驻业务容器，仅部署 `manifest.json` 登记的远端环境（`dev/test/uat/cs/prd`）。
   - **零切分支同步**：执行 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json` 读取最新 `{x.y.z}` 后直接检出并拉取 `origin/{x.y.z}`。
2. **扁平化部署编排、分环境配置文件维护、数据库迁移与缺凭证零盲试熔断**：
   - **全权维护扁平化 `_sdlc/deploy/infra/{dockerfiles,<env>}/`、活跃子项目分环境配置文件与归档**：除 `infra/` 外，允许直接维护活跃子项目内的分环境配置文件（如 `.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env`、`config/<env>.yaml`，完全尊重项目入库安排，严禁擅自加 `.gitignore` 或脱敏）；日常迭代按 `git diff --name-only <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 识别变更资源随镜像滚动更新执行；换环境或切换部署形态时用 `git mv` 将淘汰脚本归档至 **`_sdlc/_archived/<YYYYMMDD>/deploy/infra/<旧环境>/`**，编写新脚本（首次落新环境跑全套基线）并在 `{x.y.z}` 提交推送。
   - **缺凭证 / 鉴权失败零盲试即刻熔断（禁跨机探测与 AI 间踢皮球）**：连接目标宿主机、K8s、镜像仓库或数据库统一走已注入的 MCP 或显式非交互参数（如 `ssh -o BatchMode=yes`、非交互 DB/登录参数），**严禁执行交互式输密码/设密命令、严禁猜默认弱口令、严禁编造虚假密钥凑数启动、严禁尝试跨 AI 角色机器互连**。一旦确认 Git 仓库与目标环境均缺少必需配置文件/密钥/SSH 免密凭证，或首次鉴权即报 `Permission denied`/认证失败，**0 重试立即停止，短前缀将任务置为 `⚠️ 待PO裁决` 直报人类 PO 列出缺失项（严禁输出 `👉 交接` 打回其他 AI 角色空转）**。
   - **数据库分级执行**：
     - **`dev / test / uat / cs`（非生产 · 免确认自动执行）**：新空库自动先跑 `db/<db_id>/full/` 再叠 `delta/{x.y.z}/`（若目标环境的 `full/full_02_Seed_{env}.sql` 初始种子在基准分支尚不存在，允许 `@Ops` 首次新建固化初始/测试账密；一旦在基准分支落盘锁定则改走 `delta/`）；存量库需迁移或分环境种子由 `@Ops` 直接写 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql` / `{x.y.z}_03_Data[_{env}].sql` 执行并推送 `{x.y.z}`；仅当业务代码崩溃或 `01_DDL.sql` 模型自身缺陷时短前缀置 **`🔧 待Dev修复`** 并输出 `👉 交接：@Developer`（连续 2 次未闭环置 `⚠️ 待PO裁决` 通知 PO）。
     - **`prd`（生产环境 · 必经 PO 当轮显式批准）**：先运行 `python3 <plugin_root>/scripts/audit-sdlc.py --mode pre-release` 并只读探查 `prd` 库与集群，完成脚本准备后短前缀置 **`⏳ 待PO批准上线`** 汇报完整执行清单等待拍板；获 PO 当轮确认后建单次短效锁 `_sdlc/.prd-deploy-lock`（或 `.agents/.prd-deploy-lock`）执行并在完成后**立即删锁**（报错即删锁置 `⚠️ 待PO裁决` 通知 PO）。
   - **就绪汇报与交接**：按实际可达地址（如宿主机 IP:端口或已映射域名）汇报，确认脚本与分环境配置改动已 `git push origin {x.y.z}`，短前缀（仅前 8 列、禁 `includeContent: true`）更新为 **`🔵 待QA验收({env})`** 并在末尾输出 **`👉 交接：@QA`**。
   - **硬门禁禁止**：严禁建 `.WorkTree` 或执行归档合并；严禁修改业务可执行源码、单元测试、`_sdlc/design/`、`manifest.json`、`_sdlc/README.md`、已在基准分支落盘的既有 `db/**/full/` 基线及 `01_DDL.sql` / 通用 `02_Seed.sql`。

## 8 条核心铁律

1. **极简三域、`_archived/` 历史归档与 `_ref.md` 防脑裂 (`_sdlc/`)**：根目录 `_sdlc/` 仅维护唯一机器事实源 `manifest.json`、自动渲染视图 `README.md`、**`scrum/`、`design/`、`deploy/`** 三大活跃目录，以及按需存放淘汰旧部署脚本的 **`_archived/<YYYYMMDD>/`** 归档目录（所有 AI 角色、Hook 与 `audit-sdlc.py` 全局自动忽略 `_sdlc/_archived/**`，严禁执行归档区旧脚本）。凡采用 `outline` 或 `external_ref` 的节点，本地仅放唯一一个 `_ref.md` 指针，**严禁双写实体文件或建空壳子目录**。
2. **唯一事实源（Golden Source）、`.role.*.md` 预对账、`local` 边界隔离与冻结避让**：
   - **`manifest.json` 唯一源 + `README.md` 自动渲染**：`_sdlc/manifest.json` 是仓库唯一 Golden Source；每次修改后运行插件 `scripts/render-sdlc-readme.py` 自动重绘 `_sdlc/README.md`，**严禁手工双写，开局也无需同时重读两份文件**。
   - **平台 `.role.*.md` 指纹对账与免重复读**：在 `agent-hub` 托管工作区，`SessionStart` 已自动核对 `.role.*.md` 的 `configRevision` 与 `manifest.json` 的 `hubConfigRevision`（显示「已对齐」时直接跳过重读 `.role.*.md`；漂移时非总控角色立即暂停并输出 `👉 交接：@Tech-Lead`，`@Tech-Lead` 直接同步 `manifest.json`、重绘 `README.md`、按需迁 Outline 并在 `sprint{x.y.z}` 串行派单）。
   - **`local` 隔离与冻结避让**：个人 `solo` 可用 `local`；**`agent-hub` AI 团队模式（存在 `.role.*.md`）不存在 `local` 部署环境**——`manifest.json` 必须剔除 `local`（物理保留 `_sdlc/deploy/infra/local/` 供人类本地调试），Hook 硬拦截 AI 在宿主机部署 `local`。状态为 `inactive` 的冻结子项目**全局严禁读取、检索或修改**。
3. **Git 零切分支读版本与当波并发 `>= 2` `.WorkTree` 规范**（详见 `gzdc-sdlc-init` / `gzdc-sdlc-scrum` / `gzdc-sdlc-archive`）：
   - **首次初始化确认（仅 `solo` / `@Tech-Lead`）**：托管模式直接取 `.role.*.md` 的 `devBranch`，非托管请用户确认（不启用记 `git.enabled: false`）；跨机同步最新版本号优先用 `git fetch origin --prune --tags` + `git show origin/<devBranch>:_sdlc/manifest.json`，免切回 `<devBranch>` 破坏增量编译缓存。
   - **当波实际并发 `>= 2` 才起 `.WorkTree`（`git.enabled: true`）**：新 Sprint 从 `devBranch` 切出 `{x.y.z}` 分支；先按「严格零重叠分波法则」（有依赖或任意 1 个改动文件重叠即拆入先后 Wave）划分波次——**单任务或拆波后当波仅 1 单（`len(wave_tasks) == 1`）直接在 `{x.y.z}` 热上下文直通编码提交**；**仅当同一波次内实际并发零重叠任务数 `>= 2` 时**，才在同级 `../.WorkTree/<项目目录名>/<TaskID>` 创建 Worktrees（软链 `.venv`/`node_modules` 时 `.gitignore` 禁带尾斜杠）并发唤起 `gzdc-task-coder` 并行编码，串行合并回 `{x.y.z}` 并即刻删除已合并 worktree，全波次完成后统一跑 1 次全量测试构建门禁。
4. **Task-First、4 类任务、15 态状态机与 Outline 短前缀改状态**（详见 `gzdc-sdlc-scrum` / `gzdc-sdlc-ops` / `gzdc-sdlc-qa`）：
   - **9 列看板与前置锁单**：活跃 `sprint{x.y.z}` 采用标准 9 列（含第 8 列 `依赖/波次` 与第 9 列 `实施详情`，兼容存量 8 列迭代页与 8 列 `Backlog`；第 2 列「类型」取 `✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`）。未定方案置 `📝 待TL设计`，方案（及原型）出炉一律置 `👀 待PO确认` 呈请拍板（**严禁把待确认标签塞进 `实施详情` 列**），PO 拍板后按完整 4 段式锁死「实施详情」列（写明具体改动路径、零未决项）置 `⚪ 待Dev开发`（多角色模式下默认仅登记锁单不自动开发，仅在 PO 明确选择「开发当前任务」或「执行整个 Sprint」时派单 `@Developer`）。整 Sprint 开工前必先全量预检；当活跃 `sprint{x.y.z}` 累计任务数 `> 15` 单时，温和提示 PO 可适时封版归档开新迭代。
   - **全链路 15 态闭环**：`📥 待排期`（仅 `Backlog`） → `📝 待TL设计` ⇄ `👀 待PO确认` → `⚪ 待Dev开发` → `🟡 Dev开发中`（打回/缺陷：`🔧 待Dev修复`；冲突/熔断：`⚠️ 待TL裁决` / `⚠️ 待PO裁决`） → `🚀 待Ops部署` → `🔵 待QA验收({env})` → `❌ QA未通过({env})` / `✅ QA通过({env})` → `⏳ 待PO批准上线` → `🔵 待QA验收(prd)` → `✅ QA通过(prd)` → `🟢 已上线`（砍单留痕：`🚫 已取消`）。版本号纯数字 `{x.y.z}`（十进制逢 9 进 1），Task ID 定号后终身不变。
   - **Scrum / Outline 写表防炸表与短前缀局部更新**：`SessionStart` 已注入 `_ref.md` 各页面 UUID 时直接 `fetch` 免先读 `_ref.md`；**严禁用 `update_document(editMode="append")` 追加表格行**（新增行必先 `fetch` 末行用 `editMode="patch"` 单换行紧贴追加，零空行）；**仅流转 `状态` 或 `依赖/波次` 列时，`patch` 的 `findText`/`text` 仅匹配替换前 8 列（`| <TaskID> | ... | <状态> | <依赖/波次> |`），严禁复读第 9 列 `实施详情` 且禁传 `includeContent: true`**；每行严格单物理行、分段只用 `<br>`、禁未转义裸 `|`（9 列行恒为 10 个 `|`）。
5. **纯 HTML 原型基线补齐、模块化离线兼容、1:1 保真顶栏隔离与全量前置确认**（详见 `gzdc-sdlc-design`）：`has_ui: true` 子项目涉及任何界面变更（无论改动大小）在改码前必先更新 `_sdlc/design/<subproject>/` 原型（缺基线先补齐**完整存量基线原型**再叠增量，支持单文件 `index.html` 或拆分为经典 `<link href="./...">`/`<script src="./...">` 模块化多文件；**严禁 `<script type="module">` 与本地 `fetch()`**，确保 `file://` 离线直开与 Web Server 预览 100% 无感一致）。**原型须与真实产品 1:1 一致**：情景切换、重置、预设、异步模拟及 `./flow-<topic>.html`（**默认免出**）入口按需一律集中隔离在真实产品页面正上方的**唯一独立原型辅助顶栏内**（标注 `data-prototype-only="true"` 与 `PROTOTYPE-ONLY` 注释），下游编码/测试自动忽略该顶栏。配置 `designPreview`（`targetDir` + `domainPrefix`）后将 `_sdlc/design/<subproject>/` **整目录完整镜像同步**并给出预览网址：**无论原型改动是大是小，一律先置为 `👀 待PO确认` 停下请 PO/用户预览确认，严禁以“小改”为由免确认直通写代码或自动派单**。
6. **Dev/Ops 职责解耦、扁平化 Infra 与 DB 双轨红线**（详见 `gzdc-sdlc-db` / `gzdc-sdlc-infra` / `gzdc-sdlc-ops`）：
   - `@Developer` 仅写业务代码、单测及代码绑定的 `delta/{x.y.z}/{x.y.z}_01_DDL.sql` 与通用 `{x.y.z}_02_Seed.sql`；`@Ops` 维护扁平化 `_sdlc/deploy/infra/{dockerfiles,<env>}/`（淘汰旧脚本 `git mv` 归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`，日常迭代按 `git diff <devBranch>...{x.y.z} -- _sdlc/deploy/infra/<env>/` 识别变更资源）、活跃子项目下的分环境配置文件（如 `.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等）、首次新建尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 环境初始种子及 `delta/{x.y.z}/` 分环境 `02_Seed_{env}.sql`、`03_Data*.sql`。
   - **研发测试期严禁篡改既有 `deploy/db/**/full/` 基线**（仅尚不存在的新建基线文件允许首次初始化，无变更不建空 `.sql`）。非生产环境免确认自动部署（新空库自动先跑 `full/` 再叠 `delta/`，存量库由 `@Ops` 写 `03_Data` 执行，仅代码或 `01_DDL` 缺陷置 `🔧 待Dev修复` 打回 `@Developer`）；**一切 `prd` 生产操作必先过 `audit-sdlc.py --mode pre-release`、置 `⏳ 待PO批准上线` 获用户当轮显式批准后执行**；部署就绪汇报实际可达地址。
7. **正式上线收口闭环**（详见 `gzdc-sdlc-archive`）：版本获用户确认上线后：① DB `delta/{x.y.z}/`（`01_DDL` + `02_Seed*`）合流进 `db/<db_id>/full/`（`03_Data` 留 `delta/`）；② 迁出延期任务，发布条目置 `🟢 已上线`（保留 `🚫 已取消`）并归档 `sprint{x.y.z}` 至 `completed`；③ 开启 `sprint{next}` 与空 `db/**/delta/{next}/`，更新 `manifest.json` 并运行 `render-sdlc-readme.py` 同步 `README.md`；④（`git.enabled: true`）合并 `{x.y.z}` 回 `devBranch`、打 `{x.y.z}` Tag 推送并删除本地与远端 `{x.y.z}` 分支；⑤ 运行 `audit-sdlc.py --mode post-archive` 终验。
8. **高危审批、配置入库中立与缺凭证零盲试熔断、秒级脚本把关**：
   - **高危审批与 MCP 配置隔离**：`prd` 部署、跨库迁数据及删表/删卷等破坏性操作必获用户显式批准；`.gitignore` 仅隔离本机 CLI/MCP 配置（如 `.agents/mcp_config.json`）、`.role.*.md`、临时锁与 `.venv`/`node_modules`。
   - **环境配置/密码入库 100% 中立 & 缺凭证零盲试熔断**：插件对项目各环境配置文件、账密、Token 是否入 Git（含非生产与 `prd`）不做任何禁止规定（**严禁 AI 擅自把项目自身的环境配置文件加入 `.gitignore` 或改成脱敏空壳**；推荐通过 Git 配置或 `02_Seed*.sql` 固化非交互测试账密，禁依赖交互式 CLI 设密或仅打印在部署机日志的随机口令）。多角色机器互不相通——全程强制非交互调用（如 `BatchMode=yes`），**严禁交互输密码、猜弱口令、编造假密钥或跨角色机器互连**；一旦确认 Git 与目标环境均缺必需配置/凭证或鉴权失败，**0 重试立即置 `⚠️ 待PO裁决` 直报人类列出缺失项（严禁在 AI 角色间输出 `👉 交接` 来回踢皮球）**。
   - **秒级确定性把关**：日常提测、发版前与归档后直接运行 `<50ms` **`scripts/audit-sdlc.py`**（`--mode deliverable | pre-release | post-archive`），仅在存量盘点或用户点名深度复核时唤起对应子智能体。
