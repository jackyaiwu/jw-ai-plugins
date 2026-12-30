# 多任务并发波次（`len(wave_tasks) >= 2`）`.WorkTree` 执行手册

仅当完成严格零重叠分波后，**当前波次 `Wave k` 内实际零重叠并发任务数 `>= 2`** 时读取并执行本手册（当 `len(wave_tasks) == 1` 时直接在 `{x.y.z}` 分支热上下文直通编码提交，无需创建 `.WorkTree` 或冷启动子智能体）。

## 1. 硬件自适应单波并发宽度与隐式公共文件识别
- **隐式公共入口必计入重叠判定**：涉及 DB 表改动必含 `db.py` 与同一 `delta/{x.y.z}/*.sql`；新增路由/页面必含聚合挂载入口（如 `app.py`/`router.py`/`App.tsx`）；增改依赖必含 `pyproject.toml`/`package*.json`。
- **单波并发上限**：`<= 2 CPU` 或 `<= 4 GiB RAM` 单波上限 `2` 路（含前端 TS）~ `3` 路（纯后端）；`>= 4 CPU` 且 `>= 8 GiB RAM` 单波上限 `3 ~ 4` 路，超出顺延下一 Wave。

## 2. 主控串行建树与依赖软链复用
`.git` 写操作仅限主控串行执行：
```bash
mkdir -p "../.WorkTree/<repo-name>"
git worktree add -b "task/<TaskID>" "../.WorkTree/<repo-name>/<TaskID>" "{x.y.z}"
```
- 若主仓对应子项目已存在 git-ignored `.venv` 或 `node_modules` 且该 Task 不改依赖清单，主控将其 `ln -s` 软链至对应 Worktree（确认根目录 `.gitignore` 中 `.venv` 与 `node_modules` **不带末尾 `/`**，严禁软链入库）。

## 3. 单轮并发唤起 `gzdc-task-coder`
- 在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `agent_type="gzdc-task-coder"` 与 `fork_turns="none"`；若当前 CLI 仅支持内置类型可回退 `agent_type="worker"` 并在 `message` 中附带任务围栏）为本波（`Wave k`）的所有 Tasks 并行创建子智能体，**随后必须调用 `wait_agent`（旧版 CLI 为 `wait`）阻塞等待本波所有已派发子智能体全部返回**后再进入串行合流（同样调用只读审计子智能体后也必须 `wait_agent` 并在主会话继续完成 `git push`、看板同步与末尾 `👉 交接` 后方可结束本轮）。
- 每个子智能体 Prompt 必含：① `TaskID` 与 `类型`；② `WorktreePath` 绝对路径与 `task/<TaskID>`；③ 完整 4 段式 `实施详情`（提醒忽略 `data-prototype-only="true"` 顶栏）；④ `SiblingReservedFiles`（同波禁改文件围栏）；⑤ 轻量定向校验命令（不跑重复全量 `vite build`，不占固定端口）。

## 4. 波次串行合流与即刻清理
- 返回 `BLOCKED_CONTRACT_CONFLICT` 的单记为 `⚠️ 待TL裁决`，直接执行 `git worktree remove --force "../.WorkTree/<repo-name>/<TaskID>" && git branch -D "task/<TaskID>"`，不阻塞同波其他已完成单；
- 已完成提交的单在 `{x.y.z}` 串行合并并即刻删树（若有 `NEEDS_SERIAL_FOLLOWUP` 公共入口单行挂载由主控在此串行补齐）：
```bash
git checkout "{x.y.z}"
# 多机远端必做：git pull origin "{x.y.z}"
git merge --no-ff "task/<TaskID>" -m "feat(<TaskID>): merge task into {x.y.z}"
git worktree remove "../.WorkTree/<repo-name>/<TaskID>"
git branch -d "task/<TaskID>"
```
- 全部波次合并清理完毕后，在 `{x.y.z}` 主仓统一跑 1 次全量测试构建 + `python3 <plugin_root>/scripts/audit-sdlc.py --mode deliverable`。
