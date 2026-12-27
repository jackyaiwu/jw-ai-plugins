# 项目 SDLC 总指引 (`_sdlc/README.md`)

> **唯一事实源**：涉及子项目边界、环境配置、数据库实例、Git 开发分支或 `_ref.md` 外部引用路径时，**必须先查阅本文件**（同目录下的 `manifest.json` 存放供 Hook 读取的极简保护与 Git 配置字段，变更版本、冻结路径或开发分支时须同步更新）。严禁写入任何明文密码、私钥或真实 API Key。

---

## 1. 项目基础画像 (Project Profile)

| 配置项 | 当前值 | 说明 |
| :--- | :--- | :--- |
| **项目名称** | `<PROJECT_NAME>` | 项目标识 |
| **项目短码 (`projectCode`)** | `PRJ` | 3 字母大写短码，用于任务 ID（`PRJ-BL-0001` / `PRJ-S0.1.0-001`） |
| **当前基准版本** | `0.1.0` | 版本号统一采用纯数字 `{x.y.z}`（十进制逢 9 进 1，如 `1.2.9` -> `1.3.0`） |
| **环境列表** | `dev, prd` | 按实际拥有环境填写（不一定有 `dev / test / uat / cs / prd` 全套，如可能仅有 `dev + prd` 或 `uat + prd`；可含 `local`） |
| **数据库实例** | `main` | 对应 `_sdlc/deploy/db/<db_id>/`（无数据库项目填 `none`） |
| **Git 工作流模式** | `enabled` | `enabled`（启用分支与 `../.WorkTree` 隔离开发）或 `disabled`（纯本地文件修改） |
| **Git 开发基准分支** | `develop` | 每次新 Sprint 从此分支切出 `{x.y.z}` 分支；归档时合并回此分支并打 Tag 推送（`disabled` 时填 `none`） |
| **Worktree 根目录** | `../.WorkTree` | 位于项目根目录同级的 `.WorkTree` 目录，按 Task 独立创建并在合并回 `{x.y.z}` 后清理 |
| **原型预览 Web Server** | 目录：`/var/www/html/prototypes/prj`；域名前缀：`https://proto.example.com/prj` | 本机目录（`targetDir`）+ 域名前缀（`domainPrefix`），不启用填 `none`；原型完成后自动覆盖拷贝并直接将 `<domainPrefix>/<subproject>/index.html` 发给 PO |

---

## 2. 子项目注册矩阵 (Subproject Registry)

> 单体项目（源码直接在仓库根目录）注册一行 `path: "."` 即可。状态为 `inactive`（已冻结）的子项目，全局严禁读取、检索或修改（并将路径同步登记至 `manifest.json` 的 `frozenPaths`）。

| 子项目 ID (`id`) | 源码目录 (`path`) | 端类型 (`type`) | 状态 (`status`) | 需 UI 原型 (`has_ui`) | 说明 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `server` | `server/` | `backend` | `active` | `false` | 后端服务 |
| `web` | `web/` | `web` | `active` | `true` | 前端应用 |

---

## 3. 环境与部署总览 (Environments)

> 仅记录项目实际拥有的环境与对应服务器 IP 地址（不一定有 `dev / test / uat / cs / prd` 全套环境，如可能只有 `dev + prd` 或 `uat + prd`），严禁写入任何明文密码或私钥。

| 环境名 | 服务器 IP 地址 | 访问地址 / 域名 | 部署形态 | 编排入口 |
| :--- | :--- | :--- | :--- | :--- |
| `dev` | `192.168.1.10` | `http://192.168.1.10:...` | Docker Compose / 脚本 | `_sdlc/deploy/infra/dev/` |
| `prd` | `192.168.1.20` | `https://...` | Docker Compose / K8s | `_sdlc/deploy/infra/prd/` |

---

## 4. 三大模块托管模式 (`native` / `outline` / `external_ref`)

> 采用 `outline` 或 `external_ref` 的节点内**仅放唯一一个 `_ref.md` 指针文件**，所有读写直接在远端 Outline（通过 MCP）或原物理路径执行，严禁在本地 `_sdlc/` 节点内双写实体文件或建空壳子目录。

| 模块路径 | 托管模式 (`native` / `outline` / `external_ref`) | 实际物理路径 / 远端入口 |
| :--- | :--- | :--- |
| `_sdlc/scrum/` | `native` | `_sdlc/scrum/` |
| `_sdlc/design/` | `native` | `_sdlc/design/` |
| `_sdlc/deploy/db/main/` | `native` | `_sdlc/deploy/db/main/` |
| `_sdlc/deploy/infra/` | `native` | `_sdlc/deploy/infra/` |
