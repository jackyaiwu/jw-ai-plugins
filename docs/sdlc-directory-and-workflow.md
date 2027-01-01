# `_sdlc/` 极简四域规范与全流程机制详解

[← 返回项目主页 (`README.md`)](../README.md) · [命令大全与 Hook 安全门禁 →](./commands-and-architecture.md) · [多 AI 角色组团指南 →](../README_TEAM.md)

本文档详细介绍 `GZDC SDLC` 插件在业务项目中维护的 **`_sdlc/` 极简目录结构**、**老项目自动识别与无损迁入机制**，以及**从需求、原型、隔离编码、存量数据预检部署、QA 缺陷闭环到上线归档**的完整工程细则。

---

## 一、`_sdlc/` 极简四域目录结构与配置说明

启用本插件后，项目根目录只维护一个极简的 **`_sdlc/`** 目录，砍掉冗余的形式主义文档目录（不在 `_sdlc/` 内建架构图、部署说明文档或冗长测试报告目录），仅聚焦研发交付最核心的四件事：**迭代计划 (`scrum/`)**、**产品原型 (`design/`)**、**数据库与环境部署 (`deploy/`)**、**验收与 E2E 测试 (`test/`)**。

```text
<你的项目根目录>/
└── _sdlc/
    ├── README.md                            # 【自动渲染视图】项目画像、Git 开发分支、原型目录与域名前缀、子项目矩阵、环境与 IP 表、托管模式
    ├── manifest.json                        # 【唯一机器事实源】基准版本 / 活跃端 / full 保护路径 / 冻结路径 / git / designPreview / environments
    │
    ├── scrum/                               # 1. 迭代管理（本地模式结构如下；若选 Outline 云端模式则仅放唯一一个 _ref.md）
    │   ├── README.md                        #    迭代路线图总表（对应 Outline「迭代管理」）
    │   ├── backlog.md                       #    未排期需求池 ({短码}-BL-0001，统一标准 8 列，状态：📥 待排期)
    │   ├── sprint0.1.0.md                   #    当前活跃迭代（纯数字 {x.y.z}，统一标准 8 列 · 4 类任务 · 15 态角色+环境显式流转，Task ID 终身锁定）
    │   └── completed/                       #    已上线历史迭代归档
    │
    ├── design/                              # 2. 产品原型与按需流程图（100% 兼容 file:// 本地双击直开，零后端依赖）
    │   └── <前端子项目>/
    │       ├── index.html                   #    1:1 真实产品完整基线 + 增量静态交互原型（原型辅助控件与 ./flow-*.html 入口按需统一置于页面正上方独立顶栏）
    │       └── flow-checkout.html           #    （默认免出，仅高复杂拓扑按需产出）业务流程图 HTML（锚点原位返回 ./index.html#checkout）
    │
    ├── deploy/                              # 3. 部署管理（仅分 db 数据脚本 + infra 基础设施两块）
    │   ├── db/<db_id>/                      #    默认 main/（无数据库项目记 none，不建此目录）
    │   │   ├── full/                        #    已上线生产全量基线（full_01_DDL.sql + full_02_Seed_{env}.sql，研发期物理禁改）
    │   │   └── delta/0.1.0/                 #    本迭代增量脚本（01_DDL / 通用或分环境 02_Seed / 03_Data 存量迁移修补）
    │   └── infra/
    │       ├── dockerfiles/                 #    跨环境共用镜像构建：<子项目>.Dockerfile
    │       ├── local/                       #    （按实际拥有环境建，不强求全套）本地开发联调编排（如 docker-compose.yml）
    │       ├── dev/                         #    （按需）开发环境部署脚本与配置
    │       ├── test/                        #    （按需）测试环境部署脚本与配置
    │       ├── uat/                         #    （按需）UAT 预发验收环境部署脚本与配置
    │       └── prd/                         #    生产环境部署配置（如 Compose / K8s 清单）
    │
    └── test/                                # 4. 验收与 E2E 测试唯一目录（初始化默认含 .gitkeep；Developer / QA / solo 可读写，Tech-Lead / Ops 只读）
```

### `_sdlc/manifest.json` 极简配置示例

详细项目画像以 `_sdlc/README.md` 为唯一人工可读事实源（单体根项目 `path` 记 `"."`，多子项目 Monorepo 按子目录登记）；`manifest.json` 仅保留供 Python Hook 与自动化流程读取的核心字段：

```json
{
  "currentVersion": "0.1.0",
  "activeSubprojects": ["server", "web"],
  "protectedFullPaths": ["_sdlc/deploy/**/full/"],
  "frozenPaths": ["legacy-app/"],
  "git": {
    "enabled": true,
    "devBranch": "dev"
  },
  "designPreview": {
    "targetDir": "/var/www/html/prototypes/my-app",
    "domainPrefix": "https://proto.example.com/my-app"
  },
  "environments": {
    "dev": "192.168.1.10",
    "uat": "192.168.1.11",
    "prd": "k8s:prd-cluster"
  }
}
```

> **防脑裂原则（`_ref.md`）**：凡采用云端或外部托管的节点（例如 Scrum 选择 Outline 云端模式），本地对应目录仅放置唯一一个 `_ref.md` 指针文件，Hook 物理拦截在该目录内双写实体 Markdown 文件。

---

## 二、新项目初始化与老项目无损接入（`gzdc-sdlc-init`）

无论全新空项目、单体仓库还是多子项目（Monorepo）存量老仓库，执行 `/gzdc-sdlc-init` 均可一键接入：

1. **代码自动扫描识别（零多余追问）**：
   - **子项目、前端属性与数据库自动识别**：AI 自动扫描仓库目录、包配置（`package.json` / `pyproject.toml` / `go.mod` / `pom.xml` 等）、前端视图与数据库连接/SQL，自动判定单体或子项目清单、各端 `has_ui` 属性以及数据库实例（`main` 或无库 `none`），无需人工逐项回答。
   - **冻结目录（`inactive`）精确识别**：仅以仓库根目录 `AGENTS.md` 中明确声明的冻结/废弃目录为准（未声明的一律视为 `active`，不猜测追问）；一旦登记为 `inactive`（写入 `frozenPaths`），Hook 全局禁止 AI 偷读、检索或修改其中代码。
2. **存量老项目统一物理迁入 `_sdlc/` + 强制汇报迁移清单**：
   - 若老仓库已有散落的 SQL 脚本（`db/`、`sql/`、`migrations/`）、部署配置（`Dockerfile`、`docker-compose*`、`k8s/`、`deploy/`）或静态 HTML 原型，专职子智能体 `gzdc-project-onboarder` 会先只读盘点引用链路，再统一迁入 `_sdlc/` 标准目录（Git 仓库优先用 `git mv` 保留历史），并**全仓同步更新 Compose、CI、Makefile、脚本与文档中的路径引用**。
   - **透明可追溯**：凡实际发生了存量数据库脚本、部署脚本或原型文件的迁移，初始化完成回复中**必列出完整的 `原路径 -> _sdlc 新路径` 对照表以及已同步更新引用的文件清单**。
3. **两种环境下的确认策略**：
   - **个人电脑 `solo` 模式**：仅对当前对话未指定的 5 项基础设施参数（是否启用 Git 与 `devBranch`、3 字母项目短码、原型预览本机目录 `targetDir` 与域名前缀 `domainPrefix`、起始版本与实际部署环境及 IP、Scrum 选本地还是 Outline）集中询问确认一次。
   - **`agent-hub` 多角色团队环境（存在 `.role.*.md`）**：直接读取 `.role.tech-lead.md` 中预配下发的全部元数据，**100% 零询问自动完成初始化（或首次提业务需求时自动先行初始化）**并推送 `<devBranch>`。

---

## 三、迭代管理：Task-First、4 类任务、15 态角色+多环境显式闭环与双后端

### 1. 本地 Markdown 与 Outline 云端双后端
- **本地模式**：在 `_sdlc/scrum/` 维护 `README.md`、`backlog.md`、`sprint{x.y.z}.md` 与 `completed/`，开箱即用。
- **Outline 云端模式**：对接团队自建或云端 [Outline](https://github.com/outline/outline) MCP，自动创建 `迭代管理` › `Backlog` / `sprint{x.y.z}` / `completed` 标准文档树（API Token 自动写入本地 git-ignored MCP 配置文件，绝不入库）。本地起步的项目后续也可随时通过 `/gzdc-sdlc-migrate-outline` 一键无损迁移上云。

### 2. 统一 8 列迭代看板（兼容存量 9 列）与 4 类差异化「实施详情」
改任何业务代码前，当前活跃 `sprint{x.y.z}` 必须存在对应任务行（`sprint{x.y.z}` 与 `Backlog` 统一标准 8 列：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`，同时向下兼容存量含 `依赖/波次` 的 9 列历史迭代页），技术/实施方案经用户（PO）确认后按第 2 列「类型」锁死「实施详情」列（如有前置依赖直接写在「2. 数据与契约变更」首句；仅更新状态时 Outline 短前缀只截取替换前 7 列）：
- **`✨ 需求` / `🔧 优化`**：写明原型路径（或免出说明）、接口/数据模型契约（及前置依赖，如有）、代码改动落点与验收标准；
- **`🐛 缺陷`**：写明关联原任务 ID + 复现路径、精确到 `文件:行号` 的根因、修复影响面与回归验证点（默认免出原型）；
- **`🛡️ 安全`**：写明风险威胁面、脱敏触发路径、加固与权限边界，以及**正向业务通行 + 负向越权/攻击阻断**双重验证要求。

> **启动整 Sprint 开发全量预检门禁**：当用户/PO 指令“开始开发当前 Sprint”时，AI（`solo` 或 `@Tech-Lead`）必先拉取最新 `sprint{x.y.z}` 逐条检查全部 Tasks 是否均已锁死第 8 列「实施详情」（兼容存量 9 列）。若发现他人后续补录了尚无「实施详情」的裸单，必须先与用户确认原型和技术细节并补齐锁死后，方可进入编码或派单。

### 3. Sprint 任务全链路 15 态流转闭环（角色 + 环境显式可见）

为了彻底消除将 `[方案待 PO 确认]`、`[待 TL 细化]` 等等待状态混写在 `实施详情` 列里的乱象，第 7 列 **`状态`** 统一采用短角色名（`PO / TL / Dev / Ops / QA`）与环境参数（`{env}` 取 `manifest.json` 登记的 `local / dev / test / uat / prd`）显式标识当前责任方与环境验证进度：

```mermaid
flowchart TD
    BL["📥 待排期 (仅 Backlog)"] -->|"排入 Sprint 定号"| TLD["📝 待TL设计"]
    TLD -->|"TL 输出原型+技术方案"| POC["👀 待PO确认"]
    POC -->|"PO 提出修改意见"| TLD
    POC -->|"PO 拍板 · 锁死实施详情"| TODO["⚪ 待Dev开发"]
    TODO -->|"打卡开工（免 .WorkTree）"| WIP["🟡 Dev开发中"]
    FIX["🔧 待Dev修复 (Ops打回 / QA缺陷单)"] -->|"打卡修复（免 .WorkTree）"| WIP
    WIP -->|"遇原型/契约冲突"| TLA["⚠️ 待TL裁决"]
    TLA --> FIX
    WIP -->|"自测全绿 + 交付物审计通过"| OPS["🚀 待Ops部署"]
    OPS -->|"非生产缺 03_Data / 部署报错"| FIX
    OPS -->|"2 次失败熔断"| POA["⚠️ 待PO裁决"]
    OPS -->|"Ops 完成目标环境 {env} 部署"| QAW["🔵 待QA验收({env})"]
    QAW -->|"无问题（或仅小瑕疵另建 🔧 待Dev修复 单）"| QAP["✅ QA通过({env})"]
    QAW -->|"检出严重缺陷（另建 🔧 待Dev修复 单）"| QAF["❌ QA未通过({env})"]
    QAF -.->|"随关联缺陷修复一并重提"| OPS
    QAP -->|"人类按需 @Ops 部署更高非生产环境"| QAW
    QAP -->|"Ops 完成 pre-release + Prd 预检"| PRDW["⏳ 待PO批准上线"]
    PRDW -->|"PO 批准 + Ops 完成 Prd 部署"| QAPRD["🔵 待QA验收(prd)"]
    QAPRD -->|"Prd 只读冒烟通过"| PASSPRD["✅ QA通过(prd)"]
    QAPRD -->|"Prd 冒烟异常（另建 ⚠️ 待PO裁决 单）"| POA
    PASSPRD -->|"正式上线确认后归档合流"| LIVE["🟢 已上线"]
    TLD -.->|"中途砍单保留流水号留痕"| CANCEL["🚫 已取消"]
```

- 版本号统一采用纯数字 `{x.y.z}`（默认 `0.1.0`，开启下一版未指定时按十进制逢 9 进 1，如 `0.1.9` → `0.2.0`）。
- Task ID（如 `VAI-S0.1.0-001`）一旦排入 Sprint 终身锁定不变，延期迁出亦保持原 ID。

---

## 四、Git 版本分支与团队版免 `.WorkTree` 同目录聚类并发机制

- **个人 `solo` 模式（当前分支热上下文极速直通）**：
  - 启用 Git（`git.enabled: true`）时从 `devBranch` 切出纯数字 `{x.y.z}` 分支，**所有任务直接在 `{x.y.z}` 热上下文连续开发提交，免建 `../.WorkTree`、免子智能体冷启动**（`git.enabled: false` 时直接修改本地文件）；同时看板跳过跨角色排队中间态，验证完成一步置为 `✅ QA通过({env})` / `✅ 已验证({env})`。
- **团队 `@Developer` 模式（免 `.WorkTree` · 同文件聚类 + 智能阈值同目录并发 + `_sdlc/.parallel-lock` 物理硬锁）**：
  1. 新 Sprint 从开发基准分支 `devBranch`（如 `dev`）切出纯数字版本分支 `{x.y.z}`，`@Developer` 开工先执行 1 次短前缀 `patch` 打卡置为 `🟡 Dev开发中`。
  2. 将重度修改同一核心业务文件的多个 Tasks 聚类打包（Cluster，同一上下文按依赖连续写完），并将公共路由/DB/契约入口抽离为主控独占的 `SharedProtectedFiles`（确保各并发组 `AllowedFiles` 严格零交集）：`1~2` 个常规轻量任务组直接在主会话热上下文一气呵成写完；当聚类后 `>= 3` 个独立执行组（或 `2` 个跨前后端子项目重型模块组）时，主控写入临时 **`_sdlc/.parallel-lock`**（Python Hook 物理硬拦截任何写公共文件及 `git add/commit/checkout/push`），同目录单轮并发唤起 `gzdc-task-coder` 在各自 `AllowedFiles` 内编码与定向单测。
  3. 子智能体返回后主控**第一步单独执行 `rm -f _sdlc/.parallel-lock` 删锁**（失败/冲突组仅按其 `AllowedFiles` 定点回滚），补齐公共入口后统一执行 1 次全量测试构建 + `audit-sdlc.py --mode deliverable`、统一 `git commit & push` 并置为 `🚀 待Ops部署` 转交 `@Ops`。

---

## 五、纯 HTML 全功能同壳离线原型、在线预览同步与全量前置确认（`_sdlc/design/`）

1. **100% 离线直开 + 子项目全量功能同壳一体 + 可读纯源码与顶栏双向隔离**：
   - 每个前端子项目（`_sdlc/design/<子项目>/`）维护**一套全部功能集成在一起**的可读纯 HTML/CSS/JS 源码原型（严禁拷入前端编译压缩后的打包 bundle）：SPA / 管理后台默认采用「单 `index.html` 外壳 + `pages/*.js` 按模块拆分」，多独立页站点可采用「多 `*.html` + 公共 `scripts/shell.js` 与 `styles/common.css`（`sessionStorage` 保持跨页角色/数据状态连贯）」，禁用 `<script type="module">` 与本地 `fetch()`，确保浏览器 `file://` 双击离线直开与 Web Server 预览 100% 一致。
   - **杜绝碎片或孤立单功能原型**：首次建立原型基线时必从现有前端源码 1:1 逆向还原该子项目完整的全局导航与全部存量功能页面，后续需求均在此全量原型上叠加修改；严禁按单功能建脱离全局导航外壳的孤立 HTML，也严禁只画孤立弹窗或残缺表单。
   - **原型辅助顶栏双向物理隔离 + 双重硬标注（防下游 AI 误判）**：真实产品页面区（含弹窗、表单与 `placeholder` 文案）必须与真实上线产品 1:1 一致，业务模块之间的导航切换必走真实产品菜单/按钮；凡因原型演示额外需要的情景/角色切换、数据重置、表单测试样例填充、模拟异步回调及流程图入口，按需一律集中置于真实产品页面正上方的唯一独立顶栏（同时具备 `data-prototype-only="true"` / `PROTOTYPE-ONLY` 源码边界与「原型演示专用 · 非真实产品功能/内容」视觉声明，且严禁在演示顶栏内放置真实业务功能导航链接）。
2. **本机 Web Server 整目录镜像同步与统一主入口预览交付**：
   - 配置本机 Web Server 目录（`targetDir`）与访问域名前缀（`domainPrefix`）后，每次原型更新自动将 `_sdlc/design/<子项目>/` 整目录镜像同步至 `<targetDir>/<子项目>/`，并**始终发送唯一主入口 `<domainPrefix>/<子项目>/index.html` + 产品内真实点击路径**（如“左侧菜单 → 订单管理”）给用户/PO（纯本地双击可设为 `none`）。
3. **按模式分级的前置确认机制**：
   - **个人 `solo` 模式（两级弹性直通）**：新增独立页面、新模块或复杂交互改版先置 `👀 待PO确认` 等用户预览拍板；**既有页面局部微调、UI Bug 修复或用户明确要求直接写代码时免打断直通**（老项目支持在统一全局导航外壳下按触达模块渐进补齐页面）。
   - **多角色团队模式（`@Tech-Lead` 全量前置确认）**：无论原型改动大小，同步更新原型并发送预览网址后**一律置为 `👀 待PO确认` 暂停等待 PO 确认**，PO 确认后默认**仅登记任务**（锁为 `⚪ 待Dev开发` 不派单），也可显式选择**开发当前任务**或**执行整个 Sprint**。
4. **`flow-*.html` 默认免出与顶部原型辅助栏联动挂载**：
   - 单向线性步骤、浅层分支、同步请求闭环与常规 CRUD **一律免出流程图**；
   - 仅当命中深层嵌套条件（≥ 2 层耦合）、有环非线性状态机、跨窗口异步编排或高敏资损并发链路时按需产出 `flow-<topic>.html`，其跳转入口**统一收归真实产品页正上方的 `data-prototype-only="true"` 顶部原型辅助栏内（按激活业务视图联动展示，绝不混入下方真实产品界面或弹窗内）**，并支持带锚点原位回跳（`./index.html#<view>`）。

---

## 六、DB/Infra 双轨基线、存量数据预检、QA 缺陷闭环与上线归档

### 1. 数据库与分环境基础设施双轨制（`_sdlc/deploy/`）
- **数据库脚本（`deploy/db/<db_id>/`）**：
  - `full/`：已上线生产全量基线（`full_01_DDL.sql` + `full_02_Seed_{env}.sql`），**研发测试期由 Hook 物理锁死禁改**；
  - `delta/{x.y.z}/`：当前迭代增量脚本，按 `01_DDL.sql`（结构变更）→ `02_Seed[.sql|_{env}.sql]`（通用或分环境字典/种子配置）→ `03_Data[_{env}].sql]`（存量历史数据迁移/修补）三层归口，无变更不建空文件。
- **基础设施（`deploy/infra/`）**：共用 `dockerfiles/<子项目>.Dockerfile` + 按项目实际拥有的环境子集建立 `local/`、`dev/`、`test/`、`uat/`、`prd/`（不强求全套环境），`prd` 支持按需启用 `full/ + delta/` 双轨。

### 2. 部署前真实存量数据影响核查（`gzdc-sdlc-ops`）
- 含 DB 改动的版本部署前，AI 先只读连接目标库，对比 `delta/{x.y.z}/` 与真实存量表结构及数据分布，核查是否遗漏 `03_Data` 存量迁移：
  - **`local` / `dev` / `test` / `uat`**：免确认自动部署；若需补 `03_Data` 或部署报错，打回开发修复（多角色下连续修改 2 次仍未过则自动熔断并通知人类 PO）；
  - **`prd` 生产环境**：**执行前强制要求用户/PO 显式确认**；一旦发现生产存量数据缺迁移或部署报错，立即停机告警人类 PO 决策，严禁擅自改动生产现场。

### 3. QA 审查实测与「零冗余报告、缺陷直落 Sprint」（`gzdc-sdlc-qa`）
- 在已部署环境上：`Dev` 执行 `git diff <devBranch>...{x.y.z}` 独立挑刺审查 + 全量功能/接口/安全正负向实测；`UAT` 与 `Prd` 执行 Smoke Test（`Prd` 严格限定为无损只读冒烟）。
- **不出冗长验收报告**：
  - 完全无问题 → 任务直接置为 **`✅ QA通过({env})`**；
  - 发现**小问题**（不影响核心功能与主流程）→ 在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`，写实复现与 `文件:行号` 根因），原被测任务标为 **`✅ QA通过({env})`**；
  - 发现**严重缺陷**（影响功能、数据准确性或安全）→ 在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`），并将原被测任务改为 **`❌ QA未通过({env})`** 阻断发版；
  - 非生产新增的所有 `🔧 待Dev修复` 任务均在本迭代闭环修复验过；`Prd` 冒烟异常录入 `⚠️ 待PO裁决` 缺陷单后立即通知人类 PO 决策回滚或热修。

### 4. 正式上线五步收口归档（`gzdc-sdlc-archive`）
版本确认正式上线后，一条指令自动完成全部收口并由 `<50ms` `audit-sdlc.py --mode post-archive` 秒级终审：
1. **增量合流基线**：将 `delta/{x.y.z}/` 的 `01_DDL`、`02_Seed*` 合流写入 `full/`（`03_Data` 留档不进 `Seed`；团队无头环境支持临时 `_sdlc/.archive-lock` 免弹窗合流并在合流后即刻删除）；
2. **迁出延期任务并归档 Sprint**：先将未随本版上线的延期条目保 ID 迁出，再把本版全部发布条目置为 `🟢 已上线`，将 `sprint{x.y.z}` 归档至 `completed`；
3. **开启下一版本**：自动创建 `sprint{next}` 与空 `delta/{next}/`，更新 `manifest.json` 版本号并运行 `render-sdlc-readme.py` 重绘 `_sdlc/README.md`；
4. **Git 合流与打 Tag**（启用 Git 时）：将 `{x.y.z}` 合并回 `devBranch` → 打 `{x.y.z}` 版本 Tag → 推送远端 `devBranch` 与 Tag → 安全删除本地 `{x.y.z}` 分支；
5. **秒级终验**：`python3 <scripts>/audit-sdlc.py --mode post-archive --archived-version {x.y.z}` 复核输出 `ARCHIVE PASS`。
