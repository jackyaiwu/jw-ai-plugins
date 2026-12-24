# 03 - 多子项目极简三域 `_sdlc/` 架构与 `_ref.md` 外部引用设计方案

> **适用样本**：包含后端、管理台、双小程序、原生 App 及已冻结历史端的多子项目（Monorepo）仓库，以及源码在根目录（`path: "."`）的单体项目。

---

## 一、极致精简与防漏设计要点

1. **只留三大核心目录（`scrum` / `design` / `deploy`）**：
   - **`_sdlc/scrum/`**：支持**本地文件模式**（`scrum/README.md`、`backlog.md`、`sprint1.2.3.md`、`completed/`）与 **Outline 云端 MCP 模式**（远端维护同构 9 列波次 Sprint / 8 列 Backlog 4 类型 `迭代管理` 文档树，向下兼容存量 8 列页，本地仅留 `_sdlc/scrum/_ref.md`，且支持后期 `/gzdc-sdlc-developer-claude:gzdc-sdlc-migrate-outline` 一键迁移上云）；纯数字 `{x.y.z}` 版本号，严格执行 **Task-First 改码前先按 `✨ 需求 / 🐛 缺陷 / 🔧 优化 / 🛡️ 安全` 落单**，归档前先迁出延期任务防丢失。
   - **`_sdlc/design/`**：按子项目建 `design/<subproject>/`，实行「存量功能基线先行补齐 + 1:1 真实产品保真增量叠加」维护 100% 兼容 **`file://` 本地离线双击直开** 的 `index.html` 静态原型（既有页明确局部小改静默同步直通，新功能/新页/大幅改版/复杂流程图前置请用户预览确认）；凡情景切换、重置数据、表单预设及默认免出的 `flow-*.html`（仅高复杂度非线性/异步拓扑产出）跳转入口，按需统一隔离于真实产品页面正上方的 `data-prototype-only="true"` 双重标注顶栏内并支持带锚点/路由原位双向回跳，确保真实产品区零原型污染、零额外说明文档。
   - **`_sdlc/deploy/`**：仅分 **`db/`（数据）** 和 **`infra/`（基础设施）** 两块：
     - `db/<db_id>/`（无库项目设为 `none` 不建此目录）：`full/` + `delta/1.2.3/`，增量支持跨环境通用 `1.2.3_02_Seed.sql`（免去三环境重复复制）及分环境 `1.2.3_02_Seed_{env}.sql`；
     - `infra/`：按共用 `dockerfiles/` + 项目实际拥有的各环境目录（如 `local/`、`dev/`、`test/`、`uat/`、`prd/` 的实际子集，不强求全套环境）组织，生产环境按需启用 `full/` + `delta/1.2.3/` 双轨。
2. **防双源漂移的极简 `manifest.json`（含按角色分权的 Git / `.WorkTree`、本机原型预览与环境 IP 配置）**：
   - 详细项目画像以 `_sdlc/README.md` 为唯一事实源（单体项目 `path` 填 `"."`）；
   - `_sdlc/manifest.json` 极简维护供 Python Hook 与自动化流程读取的核心字段：
     ```json
     {
       "currentVersion": "1.7.3",
       "activeSubprojects": ["server", "admin", "miniapp-recording", "miniapp-relationship", "app-relationship"],
       "protectedFullPaths": [
         "_sdlc/deploy/**/full/",
         "my-server/db/full/",
         "my-server/deploy/k8s/full/",
         "my-admin/deploy/k8s/full/"
       ],
       "frozenPaths": ["legacy-app/", "legacy-mac/"],
       "git": {
         "enabled": true,
         "devBranch": "develop",
         "worktreeRoot": "../.WorkTree"
       },
       "designPreview": {
         "targetDir": "/var/www/html/prototypes/my-monorepo",
         "domainPrefix": "https://proto.example.com/my-monorepo"
       },
       "environments": {
         "dev": "192.168.1.10",
         "prd": "192.168.1.20"
       }
     }
     ```
3. **存量老项目统一物理迁入 `_sdlc/` + `_ref.md` 防双写脑裂 + 全链路防绕过**：
   - 接入已有项目时，自动扫描代码识别子项目、`has_ui` 与数据库（冻结目录以 `AGENTS.md` 声明为准），并将存量数据库脚本、部署脚本与静态 HTML 原型**统一按标准物理迁移至 `_sdlc/` 三域目录**、同步更新全仓脚本引用并在回复中向用户汇报 `原路径 -> _sdlc 新路径` 清单；对于采用云端/外部引用的节点（如 Scrum 选择 Outline 模式时的 `_sdlc/scrum/_ref.md`，或历史已声明的 `_ref.md` 外部引用目录），本地仅保留唯一一个 `_ref.md` 指针文件；
   - Hook 同时在**文件读取工具**（拦截偷读 `frozenPaths`）、**文件写入工具**（拦截改 `full/`、改 `frozenPaths`、在 `_ref.md` 目录双写，且首次空注释初始化 `full/` 自动免弹窗）和 **Shell 命令工具**（拦截通过重定向/`cp`/`mv`/`sed -i` 绕过写 `full/` 或触碰冻结子项目）三路把关。

---

## 二、标准目录结构对照

### 1. 全新项目（Native 原生模式）

```text
<project-root>/
└── _sdlc/
    ├── README.md                              # 唯一详细事实源总指引
    ├── manifest.json                          # 极简机器保护与 Git 配置
    ├── scrum/
    │   ├── README.md                          # 迭代路线图总表
    │   ├── backlog.md
    │   ├── sprint0.1.0.md
    │   └── completed/
    ├── design/
    │   └── web/
    │       ├── index.html                     # file:// 离线直开 1:1 真实产品完整基线+增量原型 (按需顶部独立原型辅助栏联动跳 -> ./flow-*.html)
    │       └── flow-checkout.html             # (默认免出，高复杂拓扑按需) 流程图 HTML (原位锚点返回 -> ← ./index.html#checkout)
    └── deploy/
        ├── db/main/
        │   ├── full/                          # full_01_DDL.sql + full_02_Seed_local.sql
        │   └── delta/0.1.0/                   # 0.1.0_01_DDL.sql / 0.1.0_02_Seed[.sql|_{env}.sql] / 03_Data
        └── infra/
            ├── dockerfiles/                   # server.Dockerfile, web.Dockerfile
            ├── local/                         # docker-compose.yml
            ├── dev/
            ├── uat/
            └── prd/
```

### 2. Outline 云端 Scrum 与历史 `_ref.md` 指针模式结构对照（注：`gzdc-sdlc-init` 新接入老项目时已默认将存量 `design/deploy` 统一迁入上方第 1 种 Native 结构）

```text
my-monorepo/_sdlc/
├── README.md                                  # 登记 5 个活跃端、2 个 inactive 冻结端及模块模式
├── manifest.json                              # 登记外部 db/full、k8s/full 与 frozenPaths
├── scrum/_ref.md                              # [Outline] -> 指向 Outline「<项目名> › 迭代管理」文档树（或选 [Native] 本地文件）
├── design/
│   ├── admin/_ref.md                          # [Ref] -> docs/admin/design/
│   ├── miniapp-a/_ref.md                      # [Ref] -> docs/miniapp-a/design/
│   └── miniapp-b/_ref.md                      # [Ref] -> docs/miniapp-b/design/
└── deploy/
    ├── db/main/_ref.md                        # [Ref] -> my-server/db/
    └── infra/_ref.md                          # [Ref] -> 表格映射 server 与 admin 的 Dockerfile、compose(dev) 与 k8s(prd)
```
