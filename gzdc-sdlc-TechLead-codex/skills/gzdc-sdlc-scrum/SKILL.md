---
name: gzdc-sdlc-scrum
description: >-
  On-demand reference & slash playbook for unified 8-column Scrum planning, Outline short-prefix patches, and `>=3`-cluster
  `_sdlc/.parallel-lock` execution (routine daily coding/locking rules are already pre-loaded via SessionStart).
---

# 跨子项目 Scrum 敏捷计划与免 `.WorkTree` 同目录聚类并发 (`gzdc-sdlc-scrum`)

## 1. 托管后端与 Outline 高速防炸表 5 铁律

1. **本地模式（无 `_sdlc/scrum/_ref.md`）**：直接读写 `_sdlc/scrum/{README.md, backlog.md, sprint{x.y.z}.md, completed/}`。
2. **Outline 模式（有 `_sdlc/scrum/_ref.md`）**：`SessionStart` 已注 UUID 时直调 `outline` `fetch` / `update_document` 免读 `_ref.md`（建页不带 `# `、表格页 `fullWidth: true`）：
   - **① 严禁 `editMode: "append"` 追加表格行**：必先 `fetch` 末行用 `editMode: "patch"` 单 `\n` 紧贴追加（零空行）；
   - **② 短前缀无回显改状态**：仅改 `状态` 时 `findText`/`text` **只截取前 **7 列****（兼容 9 列旧表前 8 列），禁复读 `实施详情`、禁传 `includeContent: true`；
   - **③ 单物理行 + `<br>`** 分段（禁真实换行）；**④ 禁未转义裸 `|`**（标准 8 列恒为 **9 个 `|`**，兼容 9 列恒 10 个 `|`）；**⑤ `> 15` 单温和提醒封版归档**。

---

## 2. 单轮零切分支同步与免 `.WorkTree` 同目录聚类并发

1. **Step A · 版本分支与单条复合同步命令**：
   - **`@Tech-Lead`**：从 `devBranch` 切 `{x.y.z}`；方案与原型获 PO 确认后锁 `⚪ 待Dev开发` 并 `git push -u origin {x.y.z}`——按 PO 动作分流：**① 仅登记任务（默认，禁输出交接行）** / **② 开发当前任务（自动带上未开发 `⚪ 待Dev开发` 前置依赖单，输出 `👉 交接：@Developer（指定开发任务：<TaskID清单>）`）** / **③ 执行整个 Sprint（过下方全量预检后输出 `👉 交接：@Developer（执行整个 Sprint）`）**。
   - **`@Developer` 单条命令零切分支同步（免切回 `<devBranch>` 破坏编译缓存）**：
     ```bash
     git fetch origin --prune --tags && VER=$(git show origin/<devBranch>:_sdlc/manifest.json | python3 -c "import sys,json;print(json.load(sys.stdin)['currentVersion'].strip())") && (git checkout "$VER" && git pull --ff-only origin "$VER" || (git checkout -b "$VER" "origin/<devBranch>" && git push -u origin "$VER"))
     ```
2. **Step B · 开工打卡 `🟡 Dev开发中`、同文件聚类与智能阈值并发（零 `.WorkTree`）**：
   - 按派单范围领单（指定清单仅领目标单及未开发前置单，不动其他单；整 Sprint 优先 `🔧 待Dev修复`/`🛡️ 安全`/`🔥 紧急`），先 1 次短前缀 `patch` 置 **`🟡 Dev开发中`**；
   - 抽离公共入口为 `SharedProtectedFiles`，将修改同一核心文件的 Tasks 合为 Cluster，确保各组 **`AllowedFiles` 严格零重叠法则（100% 零交集）**：
     - **`1~2` 个常规轻量组**：免锁免子智能体，直接在 `{x.y.z}` 热上下文写完代码、单测与 `01_DDL`/`02_Seed` SQL；
     - **`>= 3` 个独立组（或 `2` 个跨前后端重型组）**：按 [`references/parallel-cluster-execution.md`](./references/parallel-cluster-execution.md) 先写 **`_sdlc/.parallel-lock`**，在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `agent_type="gzdc-task-coder"` 与 `fork_turns="none"`；若当前 CLI 仅支持内置类型可回退 `agent_type="worker"` 并在 `message` 中附带 `AllowedFiles` 与 `SharedProtectedFiles` 围栏）为所有独立执行组（`Cluster 1..M`）并行创建子智能体，**随后必须调用 `wait_agent`（旧版 CLI 为 `wait`）阻塞等待所有已派发子智能体全部返回**后再单独执行 `rm -f _sdlc/.parallel-lock` 解锁与统一提交（同样调用只读审计子智能体后也必须 `wait_agent` 并在主会话继续完成 `git push`、看板同步与末尾 `👉 交接` 后方可结束本轮）。 返回后**第一步单独 `rm -f _sdlc/.parallel-lock` 删锁**（冲突组仅按 `AllowedFiles` 定点回滚置 `⚠️ 待TL裁决`），主控统一补齐 `SharedProtectedFiles`。
3. **Step C · 单次构建 + `<50ms` `audit-sdlc.py` + 统一提测（第 2 次看板调用）**：
   - 跑 **1 次**全量测试构建 + `python3 "<scripts_dir>/audit-sdlc.py" --mode deliverable`（免冷启动审计子智能体；**严禁将审计 `PASS` 文本当作主会话最终回复提前结束退出**）；
   - `git add` / `commit` / `push origin {x.y.z}`，短前缀批量置为 **`🚀 待Ops部署`** 并输出 **`👉 交接：@Ops`**。

---

## 3. 前置锁单全量预检与接力关卡

- **新增任务与 `/collect`**：飞书群 `@Tech-Lead /collect [补充说明]` 按 [`references/feishu-collect.md`](./references/feishu-collect.md) 执行 5 分流并止步人工门禁；所有方案与 `has_ui` 原型**无论改动大小一律先置 `👀 待PO确认` 停下等确认**。
- **整 Sprint 全量预检**：`fetch` 最新 `sprint{x.y.z}` 核查全部活跃 Tasks 是否存在 `📝/👀`、未锁详情，或**后面由其他人直接添加进 Sprint、还没有 `实施详情` 的 Task**；凡有未锁单立即暂停，由 `@Tech-Lead` 补齐方案置 `👀 待PO确认` 并**集中向人类 PO 确认原型与技术细节**，全部锁为 `⚪ 待Dev开发` 后再派单。

---

## 4. 版本号 (`{x.y.z}`) 与统一 8 列 4 段契约

- **版本号**：纯数字 `{x.y.z}`（默认 `0.1.0`，十进制逢 9 进 1）；**标准 8 列**：`任务ID | 类型 | 任务名称 | 子项目 | 功能模块 | 优先级 | 状态 | 实施详情`（兼容 9 列；ID `{短码}-BL-{4位}` / `{短码}-S{x.y.z}-{3位}` 终身不变；类型 `✨ 需求` / `🐛 缺陷` / `🔧 优化` / `🛡️ 安全`；优先级 `🔥 紧急` / `🔷 正常` / `🔽 较低`）。
- **4 段 `<br>` `实施详情`（禁 `\n` 与裸 `|`）**：
  - **`✨ 需求` / `🔧 优化`**：`1. 原型/流程引用`（`无 UI 变更免出原型`，或指向已完成「存量功能基线补齐 + 1:1 产品保真增量叠加」同步的 `_sdlc/design/<子项目>/index.html` + 点击路径，标 `免出 flow` 或 `需产出 flow-<topic>.html`）`<br>2. 数据与契约变更`（含 `前置依赖：<TaskID>`）`<br>3. 核心改动落点与规则<br>4. 验证标准`；
  - **`🐛 缺陷`**：`1. 复现步骤与现象<br>2. 根因定位<br>3. 修复方案与影响面<br>4. 回归验证点`；
  - **`🛡️ 安全`**：`1. 风险类型与威胁面<br>2. 触发条件与利用路径`（脱敏）`<br>3. 加固方案与权限边界<br>4. 安全验证与回归标准`（正向 + 负向）。
