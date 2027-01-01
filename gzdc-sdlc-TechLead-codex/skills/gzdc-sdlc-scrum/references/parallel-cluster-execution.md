# 免 `.WorkTree` 同目录聚类并发（`AllowedFiles` + `_sdlc/.parallel-lock`）执行手册

仅当完成同文件任务聚类（Cluster）后，**独立执行组数 `>= 3`（或存在 `2` 个跨前后端子项目的重型模块组）** 时读取并执行本手册（`1~2` 个常规轻量任务组直接由主会话在当前 `{x.y.z}` 主工作区热上下文一气呵成写完，无需创建 `.parallel-lock` 或冷启动子智能体）。

## 1. 同文件聚类打包（Cluster）与公共入口抽离（`SharedProtectedFiles`）
- **同文件聚类**：将重度修改同一核心业务文件/模块的多个 Tasks 合并为一个独立执行组（Cluster，组内按前置依赖在同一上下文连续写完），彻底避免多个并发子智能体争抢同一文件；
- **公共聚合入口归主控独占（`SharedProtectedFiles`）**：将路由聚合入口（如 `app.py`、`App.tsx`、`router/index.ts`）、全局 DB 升级挂载（如 `core/db.py`）、共享枚举/契约、依赖清单（`pyproject.toml` / `package.json`）及多组共同触碰的 `delta/{x.y.z}/{x.y.z}_01_DDL.sql` / `02_Seed.sql` 统一列入 `SharedProtectedFiles` 由主控收尾接线；
- **严格零交集 `AllowedFiles`**：每个并发执行组 `Cluster 1..M` 分配专属可写路径集合 `AllowedFiles`，任意两组 `AllowedFiles` **必须 100% 严格零交集（Disjoint）**；单轮并发路数建议控制在 `2 ~ 4` 路以内。

## 2. 派发前加物理硬锁 `_sdlc/.parallel-lock`
主控在启动并发子智能体前，先在当前工作区写入临时并发锁 `_sdlc/.parallel-lock`：
```bash
cat <<'EOF' > _sdlc/.parallel-lock
{
  "protectedFiles": [
    "server/src/app.py",
    "server/src/core/db.py",
    "web/src/App.tsx",
    "_sdlc/deploy/db/main/delta/**"
  ]
}
EOF
```
- `_sdlc/.parallel-lock` 生效期间，底层 Python Hook（`guard-sdlc-paths.py` 与 `guard-dangerous-cmd.py`）物理硬拦截：
  1. 任何对 `protectedFiles` 公共文件的工具写入或 Shell 重定向/内联修改/删除；
  2. 任何对活跃 `_sdlc/.parallel-lock` 的覆写篡改或复合绕过命令；
  3. 一切修改 Git 索引/工作树/分支状态的命令（如 `git add`、`git commit`、`git checkout`、`git switch`、`git restore`、`git reset`、`git merge`、`git push`、`git stash`、`git worktree`）。

## 3. 单轮同目录并发唤起 `gzdc-task-coder`
- 在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `agent_type="gzdc-task-coder"` 与 `fork_turns="none"`；若当前 CLI 仅支持内置类型可回退 `agent_type="worker"` 并在 `message` 中附带 `AllowedFiles` 与 `SharedProtectedFiles` 围栏）为所有独立执行组（`Cluster 1..M`）并行创建子智能体，**随后必须调用 `wait_agent`（旧版 CLI 为 `wait`）阻塞等待所有已派发子智能体全部返回**后再单独执行 `rm -f _sdlc/.parallel-lock` 解锁与统一提交（同样调用只读审计子智能体后也必须 `wait_agent` 并在主会话继续完成 `git push`、看板同步与末尾 `👉 交接` 后方可结束本轮）。
- 每个子智能体 Prompt 必含：① `ClusterID` 与组内 `TaskID(s)` / `类型`；② `AllowedFiles` 专属可写相对路径清单；③ `SharedProtectedFiles` 主控独占禁改清单；④ 完整 4 段式 `实施详情`（提醒忽略 `data-prototype-only="true"` 顶栏）；⑤ 针对本组 `AllowedFiles` 的轻量定向校验命令（禁跑全量 `vite build` / `npm install`，禁执行 `git add/commit`，禁占固定端口；公共文件挂载项统一通过 `NEEDS_SERIAL_FOLLOWUP` 返回）。

## 4. 即刻删锁、按组定点回滚隔离与主控统一提交
1. **第一步单独解除并发锁**：全部子智能体返回后，主控立即单独执行：
   ```bash
   rm -f _sdlc/.parallel-lock
   ```
2. **失败/冲突组局部定点回滚（零误伤其他组）**：若某个 `Cluster k` 返回 `BLOCKED_CONTRACT_CONFLICT` 或执行失败，**严禁全仓 `git reset --hard`**——仅针对该组的 `AllowedFiles` 定点回滚（对已追踪文件 `git checkout -- <ClusterK_TrackedAllowedFiles>`，对本组新建未追踪文件 `rm -f <ClusterK_NewFiles>`），将该组关联任务记为 `⚠️ 待TL裁决`，其他已完成组产物 100% 原地保留；
3. **主控公共入口接线与统一门禁提交**：主控按各组返回的 `NEEDS_SERIAL_FOLLOWUP` 统一修改 `SharedProtectedFiles` 完成路由/Schema/DB 接线，在主工作区统一跑 **1 次**受影响子项目全量测试构建 + `<50ms` `python3 <plugin_root>/scripts/audit-sdlc.py --mode deliverable`（核验零残留 `.parallel-lock`），最后统一 `git add`、`git commit`、`git push origin {x.y.z}` 并用短前缀将任务置为 `🚀 待Ops部署` 转交 `@Ops`。
