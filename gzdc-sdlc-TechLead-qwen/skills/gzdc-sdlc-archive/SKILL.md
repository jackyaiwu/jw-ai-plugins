---
name: gzdc-sdlc-archive
description: >-
  Post-release closure workflow once `{x.y.z}` is live: merge DB deltas into `full/`, archive `sprint{x.y.z}`,
  open `sprint{next}`, sync `manifest.json` + `README.md`, merge/tag `{x.y.z}` into `devBranch`, and verify with `audit-sdlc.py`.
---

# 发版上线与收口归档闭环 (`gzdc-sdlc-archive`)

> **触发前提**：仅在版本 `{x.y.z}`（纯数字格式）已完成生产部署与 Smoke Test 验证并**经用户明确确认正式上线**后执行。未上线前严禁提前合流 `full/` 或归档 Sprint。

---

## 阶段 A：发版前秒级把关（Pre-Release）

正式发布 `prd` 前，直接运行 `<50ms` **`python3 "<scripts_dir>/audit-sdlc.py" --mode pre-release`**（Outline 模式可用 `--scrum-stdin` 直接管道传入或传 `--scrum-text-file`）核验活跃 `sprint{x.y.z}` 非取消任务均已达成非生产 **`✅ QA通过({env})`**、`infra/prd/` 齐备且 `delta/{x.y.z}/` 命名合规无空文件。

---

## 阶段 B：确认上线后收口归档（Post-Release · 仅 `solo` / `@Tech-Lead` 执行）

> **前置同步（`git.enabled: true`）**：执行 `git fetch origin --prune && git checkout {x.y.z} && git pull origin {x.y.z}` 拉取全量代码、部署/`03_Data` 脚本与验收状态，并确认无残留临时锁文件（如 `_sdlc/.parallel-lock`）或未清理 worktree。

### 第 1 步：数据库 `delta/{x.y.z}/` 合流至 `full/`（扁平化 Infra 随分支合并自动生效）
遍历 `manifest.json` 登记的 `databases`（无库跳过；合流前可写临时锁 `_sdlc/.archive-lock`［内容 `{x.y.z}`］免弹窗，**合流一结束立即 `rm -f _sdlc/.archive-lock` 删锁**）：
1. `{x.y.z}_01_DDL.sql` → 合流至 `full/full_01_DDL.sql`；
2. 通用 `{x.y.z}_02_Seed.sql` → 合流至 `full/full_02_Seed.sql`（若采用分环境全量 Seed 则同步合流至各环境 `full_02_Seed_{env}.sql`）；
3. 分环境 `{x.y.z}_02_Seed_{env}.sql` → 合流至对应 `full/full_02_Seed_{env}.sql`；
4. `{x.y.z}_03_Data*.sql` **原地保留在 `delta/{x.y.z}/` 留档，严禁合流进 `full_02_Seed`**。

### 第 2 步：延期任务迁出与 Sprint 归档
1. 未上线延期任务先迁入 `sprint{next}`（或退回 `Backlog` 置 `📥 待排期`，原任务 ID 不变）；`🚫 已取消` 保留在本迭代归档留痕；
2. 将本次发布条目状态由 `✅ QA通过({env})` 改为 `🟢 已上线`（Outline 模式用短前缀 `editMode: "patch"` 仅替换前 7 列［兼容存量 9 列旧表前 8 列］，禁 `includeContent: true`）；
3. 本地模式移入 `_sdlc/scrum/completed/sprint{x.y.z}.md` 并更新 `_sdlc/scrum/README.md`；Outline 模式 `move_document` 移入 `completed` 下（图标 `🏁`）并更新 `迭代管理` 总览页。

### 第 3 步：开启下一迭代、更新 `manifest.json` 并重绘 `_sdlc/README.md`
1. 按十进制逢 9 进 1 计算 `{next}`：本地建 `_sdlc/scrum/sprint{next}.md`；Outline 模式 `create_document` 创建 `sprint{next}`（`icon: "🚀"`, `fullWidth: true`）、`patch` 登记到 `迭代管理` 总览表，**并同步更新本地 `_sdlc/scrum/_ref.md` 当前活跃迭代标题、Document ID 与 URL**；
2. 在已启用数据库下建空目录 `db/<db_id>/delta/{next}/`（不建空 `.sql`）；
3. 更新 **`_sdlc/manifest.json`** 的 `"currentVersion": "{next}"`，运行 **`python3 "<scripts_dir>/render-sdlc-readme.py"`** 自动重绘 `_sdlc/README.md`。

### 第 4 步：Git 版本分支合流、打 Tag、推送远端与清理版本分支（仅 `git.enabled: true`）
1. 在 `{x.y.z}` 提交第 1~3 步归档改动（确认 `_sdlc/.archive-lock` 已删除）；
2. 合并回 `<devBranch>` 并打版本 Tag：
   ```bash
   git checkout <devBranch>
   # 有远端时先 git pull origin <devBranch>
   git merge --no-ff {x.y.z} -m "chore(release): merge sprint {x.y.z} into <devBranch>"
   git tag -a {x.y.z} -m "Release {x.y.z}"
   ```
3. 有远端 `origin` 时推送并清理临时版本分支：
   ```bash
   git push origin <devBranch>:<devBranch>
   git push origin refs/tags/{x.y.z}:refs/tags/{x.y.z}
   git branch -d {x.y.z}
   git push origin --delete refs/heads/{x.y.z} || true
   ```

---

## 阶段 C：归档后秒级终验

直接运行 `<50ms` **`python3 "<scripts_dir>/audit-sdlc.py" --mode post-archive --archived-version {x.y.z}`** 复核全部步骤无遗漏，拿到 `ARCHIVE PASS` 方可结束。
