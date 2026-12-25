---
name: gzdc-sdlc-archive
description: >-
  Execute the mandatory post-release closure workflow once version {x.y.z} is confirmed live:
  (1) merge DB (including universal 02_Seed.sql and per-env 02_Seed_{env}.sql) and dual-track Infra delta/{x.y.z}/ into full/,
  (2) migrate any deferred unfinished tasks out before archiving sprint{x.y.z} into completed (in local _sdlc/scrum/completed/ or Outline MCP completed page),
  (3) auto-create next sprint{next} and sync _sdlc/README.md, manifest.json (and _sdlc/scrum/_ref.md if Outline),
  (4) when git.enabled is true, merge local version branch {x.y.z} into devBranch, create version tag {x.y.z}, push devBranch (and tag) to remote, and delete local {x.y.z} branch after all succeed,
  and (5) verify with gzdc-release-gatekeeper.
---

# 发版上线与收口归档闭环 (`gzdc-sdlc-archive`)

> **触发前提**：仅在版本 `{x.y.z}`（统一纯数字格式）已完成目标环境部署验证并**经用户明确确认正式上线**后执行。未上线前严禁提前合流 `full/` 或归档 Sprint。

---

## 阶段 A：发版前把关（Pre-Release）

正式发布前，调用 **`gzdc-release-gatekeeper`**（模式：`pre-release`）核验：
- 当前活跃 `sprint{x.y.z}`（本地 `_sdlc/scrum/sprint{x.y.z}.md` 或 `_sdlc/scrum/_ref.md` 指向的 Outline 页面）中计划本版本发布的任务（含 `@QA` 新增的 `🐛 缺陷` 任务，排除 `🚫 已取消` 砍单条目）均已完成验证置为 **`✅ QA通过({env})`**，且**无任何 `❌ QA未通过({env})`、`🔧 待Dev修复`、`⚠️ 待TL裁决` 或 `⚠️ 待PO裁决` 阻断条目**（若有经 PO 批准延期的未完成任务已确认迁出方案）；
- 目标环境在 `_sdlc/deploy/infra/<env>/`（或 `_ref.md` 原路径）下的部署脚本齐备；
- （若启用数据库）`deploy/db/` 与启用了双轨的 `deploy/infra/` 下的 `delta/{x.y.z}/` 脚本完整、无空文件且无明文密钥。

---

## 阶段 B：确认上线后收口归档（Post-Release · 仅 `solo` / `@Tech-Lead` 执行）

> **前置同步（`git.enabled: true` 时必做）**：动手改任何归档文件前，先切换到本次归档的纯数字版本分支 `{x.y.z}`——若存在远端分支（如多角色运行在不同电脑/服务器），**必须先执行 `git fetch origin --prune && git checkout {x.y.z} && git pull origin {x.y.z}`** 拉取 `@Developer` 已从其机器 worktree 合并推送的代码与 `@QA` 最终验收状态（确认 `@Ops` 完成 `Prd` 部署且 `@QA` 的 `Prd` Smoke Test 已通过）；同时在本机执行 `git worktree list` 确认本机无残留未合并 worktree（`solo` 同机模式必查；多角色异机模式下 `.WorkTree` 仅在 `@Developer` 机器上创建并已在提测前合并清理）。

### 第 1 步：DB 与双轨 Infra 的 Delta 合流至 Full
遍历已启用的数据库实例（若 `数据库实例: none` 则跳过 DB 合流）与启用了 `full/delta` 双轨的 Infra 目录（若存在 `_ref.md`，在其指向的原物理路径执行合流）：
1. **数据脚本合流 (`deploy/db/<db_id>/`)**：
   - 若 `delta/{x.y.z}/{x.y.z}_01_DDL.sql` 存在：合流更新至 `full/full_01_DDL.sql`；
   - 若跨环境通用 `{x.y.z}_02_Seed.sql` 存在：**合流至 `full/full_02_Seed.sql`（若项目采用分环境全量 Seed 则同步合流至各已登记环境的 `full_02_Seed_{env}.sql`）**；
   - 若分环境 `{x.y.z}_02_Seed_{env}.sql` 存在：分别合流至对应环境的 `full/full_02_Seed_{env}.sql`；
   - `{x.y.z}_03_Data*.sql` 为存量迁移脚本，**保留在 `delta/{x.y.z}/` 留档，不合流进 `full_02_Seed`**。
2. **基础设施基线合流 (`deploy/infra/**/`)**：
   - 若某环境（如 `prd` K8s）启用了 `full/` + `delta/{x.y.z}/` 且本版本有变更 YAML，将其最新配置合流更新回对应 `full/`。

> 注：为同时兼容桌面交互式终端与飞书等无头（Headless）长连接环境，`solo` 或 `@Tech-Lead` 在已获人类 PO 明确批准上线、正式开始合流 `full/` 前，可先写入临时归档锁 `_sdlc/.archive-lock`（内容为当前待归档版本号 `{x.y.z}`，有效期 ≤ 30 分钟），`guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py` 校验归档锁有效后将免弹窗放行 `full/` 合流写入；**合流步骤一结束，必须立即执行 `rm -f _sdlc/.archive-lock` 删除锁文件**（严禁将 `.archive-lock` 提交入库）。

### 第 2 步：延期任务迁出与 Sprint 归档（区分本地模式与 Outline 模式）
1. **先迁出未上线延期任务（防埋没丢失）**：检查活跃 `sprint{x.y.z}` 中是否存在未随本次版本上线的延期条目（如 `📝 待TL设计` / `👀 待PO确认` / `⚪ 待Dev开发` / `🟡 Dev开发中` / `🔧 待Dev修复` / `🚀 待Ops部署` / `🔵 待QA验收(*)`；注：若存在 `❌ QA未通过(*)` 或 `⚠️ 待*裁决` 条目，必须先修复验过或经人类 PO 显式裁决延期迁出；已显式标为 `🚫 已取消` 的砍单条目保留在本迭代归档留痕防流水号断号，无需迁出）；若有延期条目，**必须先将其移入下一版本 `sprint{next}`（或退回 `Backlog` 并置为 `📥 待排期`，严格保持其已锁定的任务 ID 不变）**。
2. 将 `sprint{x.y.z}` 中所有本次实际发布条目（即除 `🚫 已取消` 外的所有条目）的「状态」由 `✅ QA通过({env})` 改为 `🟢 已上线`（**严格保持原「类型」与「优先级」不变**）。
3. **归档移动**：
   - **本地模式（无 `_sdlc/scrum/_ref.md`）**：将 `sprint{x.y.z}.md` 移入 `_sdlc/scrum/completed/sprint{x.y.z}.md`，并更新 `_sdlc/scrum/README.md` 状态（`🟢 已上线`）、上线日期与归档链接。
   - **Outline 模式（存在 `_sdlc/scrum/_ref.md`）**：通过 `outline` MCP 调用 `move_document` 将 `sprint{x.y.z}` 移动至 `completed` 父文档下，调用 `update_document` 将页面图标由 `🚀` 改为 `🏁`，并更新 `迭代管理` 总览页的路线图状态（`🟢 已上线`）与上线日期。

### 第 3 步：自动开启下一迭代并同步版本号
1. 按十进制逢 9 进 1 计算纯数字下一版本号 `{next}`（如 `1.2.9` -> `1.3.0`）：
   - **本地模式**：若 `_sdlc/scrum/` 下尚无 `sprint{next}.md`，创建 `_sdlc/scrum/sprint{next}.md` 并在 `_sdlc/scrum/README.md` 登记；
   - **Outline 模式**：若 `迭代管理` 下尚无 `sprint{next}`，调用 `outline` MCP `create_document`（`title: "sprint{next}"`, `icon: "🚀"`, `fullWidth: true`, `parentDocumentId: <迭代管理ID>`，正文不带 H1）创建下一迭代页面，在 `迭代管理` 总览表通过 `editMode: "patch"`（严禁用 `editMode: "append"` 产生空行脱表；单行 `<br>` 禁 `\n` 与单元格裸 `|`）紧贴末行登记，**并同步更新本地 `_sdlc/scrum/_ref.md` 中「当前活跃迭代」的页面标题、Document ID 与 URL**。
2. 在已启用的数据库与双轨 Infra 目录下创建空目录 `delta/{next}/`（不建空 `.sql` / `.yaml`）；
3. 同步更新 **`_sdlc/README.md`** 与 **`_sdlc/manifest.json`** 的当前基准版本（`currentVersion`）为 `{next}`。

### 第 4 步：Git 版本分支合流、打 Tag、推送远端与清理本地版本分支（仅 `git.enabled: true`）
读取 `_sdlc/manifest.json` 中的 `git` 配置：
- 若 `git.enabled == false`（纯本地文件模式）：跳过本步，直接进入阶段 C。
- 若 `git.enabled == true`（设开发基准分支为 `<devBranch>`，本次归档版本为 `{x.y.z}`）：
  1. **收口提交**：将第 1~3 步产生的归档收口改动提交至当前本地版本分支 `{x.y.z}`（`git add` + `git commit -m "chore(archive): close sprint {x.y.z} and prepare {next}"`），确保 `{x.y.z}` 工作区完全干净。
  2. **合并版本号分支 `{x.y.z}` 到本地开发基准分支 `<devBranch>`**：
     ```bash
     git checkout <devBranch>
     # 若已配置远端（如 origin），先 git pull <remote> <devBranch> 同步远端开发分支
     git merge --no-ff {x.y.z} -m "chore(release): merge sprint {x.y.z} into <devBranch>"
     ```
  3. **在 `<devBranch>` 打上纯数字版本号 Tag `{x.y.z}`**：
     ```bash
     git tag -a {x.y.z} -m "Release {x.y.z}"
     ```
  4. **推送本地开发分支与全限定 Tag 到远端（防同名 branch/tag 引用歧义）**：
     - 检查 `git remote`（默认 `origin`）：
       - **已配置远端（如 `origin`）**：
         ```bash
         git push origin <devBranch>:<devBranch>
         git push origin refs/tags/{x.y.z}:refs/tags/{x.y.z}
         ```
         **远端推送异常红线**：（注意：必须使用全限定 `refs/tags/{x.y.z}:refs/tags/{x.y.z}`，严禁跑裸 `git push origin {x.y.z}` 导致与尚未删除的本地同名 `{x.y.z}` 分支发生 `matches more than one` 歧义报错！）若推送失败（网络/权限/冲突），**严禁删除本地 `{x.y.z}` 分支**，必须先报告错误并待推送成功后才可进入下一步。
       - **未配置任何 `remote`**：自动跳过远端推送步骤（无需停下反问），直接进入下一步完成本地 `{x.y.z}` 分支清理，并在归档报告中注明“当前仓库未配置 Git remote，已完成本地合并与打 Tag”。
  5. **上述合并、打 Tag 与推送全部成功后，删除本地与远端临时版本号分支 `{x.y.z}`**：
     ```bash
     git branch -d {x.y.z}
     # 若已配置远端 origin 且远端存在 refs/heads/{x.y.z} 分支，同步清理远端临时版本分支（远端仅保留 <devBranch> 与正式 {x.y.z} Tag）：
     git push origin --delete refs/heads/{x.y.z} || true
     ```
     *(严格使用安全删除 `-d`，严禁在未合流或推送失败时使用 `-D` 强删。)*

---

## 阶段 C：归档后守门终审

调用 **`gzdc-release-gatekeeper`**（模式：`post-release`）复核全部步骤无遗漏，拿到 `ARCHIVE PASS` 方可结束。
