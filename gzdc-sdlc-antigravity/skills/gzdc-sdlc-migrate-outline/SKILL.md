---
name: gzdc-sdlc-migrate-outline
description: >-
  Migrate local _sdlc/scrum/ files (README.md, backlog.md, active sprint{x.y.z}.md, and completed/ sprints)
  to a self-hosted or cloud Outline knowledge base (https://github.com/outline/outline) via Outline MCP.
  Configures .agents/mcp_config.json (with .gitignore secret protection) when needed, builds the standard
  8-column (4-type, 7-state) Scrum document tree on Outline, verifies data parity, removes superseded local scrum markdown files,
  and writes _sdlc/scrum/_ref.md as the single source-of-truth pointer.
  Use when the user invokes /gzdc-sdlc-migrate-outline or asks to migrate local Scrum/Sprint files to Outline.
---

# 本地 Scrum 迁移至 Outline 命令 (`gzdc-sdlc-migrate-outline`)

将本地 `_sdlc/scrum/{README.md, backlog.md, sprint*.md, completed/}` 一键无损迁移至 **Outline**（`https://github.com/outline/outline`），并切换为 Outline MCP 云端唯一事实源模式。

---

## 第 1 步：只读盘点本地 `_sdlc/scrum/`

1. 若已存在 `_sdlc/scrum/_ref.md` 且托管模式为 `outline`，告知用户已处于 Outline 模式，询问是补传残留文件还是切换新实例。
2. 盘点待迁移文件（`README.md`、`backlog.md`、活跃 `sprint{x.y.z}.md`、`completed/sprint*.md`），统计页面数与任务总行数。

---

## 第 2 步：确认或配置 Outline MCP 连接

- **已挂载 `outline` MCP**：调用 `list_collections` / `list_documents` 查看结构，向用户确认复用当前实例及目标存放路径（如 `Personal › 项目 › <项目名>`）。
- **未配置 `outline` MCP（或需连新实例）**：
  1. 向用户询问 **Outline URL**、**API Token** 与**目标存放路径**；
  2. 按 `gzdc-sdlc-init` 第 3.1 节标准格式（URL 去末尾 `/` 补 `/mcp`、`Authorization: Bearer <TOKEN>`）合并写入 `.agents/mcp_config.json`，并强制确保 `.agents/mcp_config.json` 已加入 `.gitignore`；
  3. 提示用户在 `... > MCP Servers` 刷新启用 `outline` 后回复“继续”，并通过 `fetch(resource="user", id="current_user")` 确认连通。

---

## 第 3 步：在 Outline 建树并无损迁移数据

写入规范：`title` 独立传参，**迁移本地 `.md` 时剥离首行 `# ` 一级标题**；含 8 列任务表的页面传 `fullWidth: true`；原样保留所有既定 `任务ID`、类型、优先级与状态；**写入前将表格单元格内所有未转义竖线 `|` 替换为 `/` 或顿号**，防止 Outline 服务端解析表格时静默截断行尾内容。

依次调用 `outline` MCP `create_document`：
1. **`迭代管理`**（`icon: "🗂️"`, `fullWidth: true`，父级为 `<项目主页ID>` 或 `collectionId`）：迁入 `README.md` 的元数据规范与路线图总表。
2. **`Backlog`**（`icon: "📋"`, `fullWidth: true`，父级为 `迭代管理`）：迁入 `backlog.md`。
3. **`completed`**（`icon: "🏁"`，父级为 `迭代管理`）及历史归档：按版本号升序将 `completed/sprint*.md` 逐个创建为 `completed` 子页面（`title: "sprint{x.y.z}"`, `icon: "🏁"`, `fullWidth: true`）。
4. **当前活跃 `sprint{x.y.z}`**（`icon: "🚀"`, `fullWidth: true`，父级为 `迭代管理`）：迁入活跃 `sprint{x.y.z}.md`。
5. **回填总览链接**：调用 `update_document` 将 `迭代管理` 路线图总表中的本地相对链接替换为刚生成的真实 Outline 文档 URL。

---

## 第 4 步：核验并切换本地为 `_sdlc/scrum/_ref.md`

1. **远端抽检**：用 `fetch` 核验 `迭代管理`、`Backlog` 与活跃 `sprint{x.y.z}` 的任务条数与本地 100% 一致。
2. **防双源切换**：
   - 精确移除已被接管的本地 `_sdlc/scrum/{README.md, backlog.md, sprint*.md}` 及已迁空的 `completed/` 目录（避免 `rm -rf` 触发高危拦截）；
   - 按 `gzdc-sdlc-init/resources/scrum_outline_ref.md.tpl` 生成 **`_sdlc/scrum/_ref.md`**（仅填域名、页面标题、Document ID 与 URL，**严禁写 Token**）；
   - 更新 **`_sdlc/README.md`** 第 4 节，将 `_sdlc/scrum/` 托管模式改为 `outline` 并填入 `迭代管理` URL。
3. 向用户输出迁移后的 `迭代管理` 直达链接与各页面 ID 清单。
