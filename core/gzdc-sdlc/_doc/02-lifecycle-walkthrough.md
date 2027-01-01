# 02 - 端到端研发全生命周期实战流转指南 (v2.6 · {{HOST_DISPLAY_NAME}} · {{ROLE_TITLE}})

本文档按研发时间线，展示 `{{PLUGIN_ID}}` 在极简三域（`scrum` / `design` / `deploy`）下的完整闭环流转。

---

## 全流程闭环时序图

```mermaid
sequenceDiagram
    autonumber
    actor User as 开发者 / 用户
    participant Hook as Python Hooks (门禁与注入)
    participant Main as 主 Agent (8 条铁律 + 按角色裁剪 Skills)
    participant Sub as 专职 Subagents (接入 / 审计 / 守门)

    Note over User,Sub: 阶段 1：代码自动识别 + 三域初始化 / 老项目统一迁入 _sdlc/
    Hook->>Main: SessionStart 注入版本、冻结路径、活跃 sprint 及按角色分权的 Git 状态
    User->>Main: "按 gzdc-sdlc 极简规范初始化或接入当前项目"
    Main->>Main: 自动扫描代码识别子项目、has_ui、数据库实例与 AGENTS.md 冻结目录
    alt agent-hub 团队环境（存在 .role.*.md）
        Main->>Main: 读取 .role.*.md 预配参数，100% 零询问直通初始化（老项目调 onboarder 统一迁入 _sdlc/ 并汇报 原路径 -> _sdlc 新路径）并推送 devBranch
    else 个人 solo 模式（全新或已有项目）
        opt 已有老项目含存量 SQL / 部署脚本 / 原型
            Main->>Sub: 调用 gzdc-project-onboarder (discover 只读盘点存量资产与全仓引用脚本)
            Sub-->>Main: 返回存量资产与引用清单
        end
        Main->>User: 仅对未指定的 devBranch + 短码 + 本机 Web Server 目录与域名前缀 + 实际环境与 IP + Scrum 后端集中确认一次
        User-->>Main: 确认参数（若不启用 Git 则记 git.enabled: false 仅改本地文件）
        Main->>Sub: 生成 _sdlc/（老项目由 onboarder apply 统一物理迁入 _sdlc/、更新全仓引用并向用户汇报 原路径 -> _sdlc 新路径 清单）
    end

    Note over User,Sub: 阶段 2：从 devBranch 切出版本分支 {x.y.z}、锁死「实施详情」列（及前置依赖）与 HTML 原型
    User->>Main: 添加条目 (需求/缺陷/优化/安全) / 提出修改 / 或指令"开始做整个 Sprint"
    Main->>Main: (git.enabled 时) 从 devBranch 切出 1.2.3 版本分支；预检待办条目「实施详情」并同步更新 index.html 原型
    Main->>User: 对待办条目置为 👀 待PO确认，发送同步后的 HTML 原型预览链接与技术方案请用户/PO 拍板确认（无论原型改动大小一律先经确认，严禁直通写码）
    User-->>Main: 拍板确认原型与技术方案（多角色模式下选择「仅登记任务 / 开发当前任务 / 执行整个 Sprint」）
    Main->>Main: 将确定方案与 HTML 路径回填锁死至 sprint1.2.3 统一 8 列看板「实施详情」列并置为 ⚪ 待Dev开发（在 1.2.3 分支提交干净基线）

    Note over User,Sub: 阶段 3：免 .WorkTree 热上下文直通或同目录 AllowedFiles + _sdlc/.parallel-lock 聚类并发开发
    Main->>Sub: 先打卡置为 🟡 Dev开发中；1~2 个常规任务组直通写完，>= 3 个聚类组（或 2 个跨端重型组）加 _sdlc/.parallel-lock 后同目录并发唤起 gzdc-task-coder -> rm -f _sdlc/.parallel-lock 删锁合流 -> 统一跑 1 次全量测试构建 -> 批量置 🚀 待Ops部署并统一 commit & push
    Note right of Hook: 主仓与 ../.WorkTree 内均强制拦截：偷读/修改冻结端 · 误改 full/<br/>_ref.md 双写 · 角色越权写 · 免 TABLE TRUNCATE / Git 强推

    Note over User,Sub: 阶段 4：提交前秒级合规自检、多环境部署 (Ops) 与审查实测/冒烟 (QA)
    Main->>Sub: 运行 audit-sdlc.py --mode deliverable（校验双源一致性 / 零残留并发锁 / scrum 15 态 / HTML / deploy） -> PASS
    Main->>Main: gzdc-sdlc-ops 核查目标环境 {env} 存量数据（按需补 03_Data；仅业务代码或 01_DDL 自身缺陷置 🔧 待Dev修复 打回 @Developer）并免确认自动部署非生产环境 -> 置为 🔵 待QA验收({env})
    Main->>Main: gzdc-sdlc-qa 在非生产环境 {env} 执行 git diff 审查与实测（无问题置 ✅ QA通过({env})；有问题在 sprint 新增 🔧 待Dev修复 缺陷单并标 ❌ QA未通过({env})/✅ QA通过({env}) 后修复）
    Main->>Sub: (部署 Prd 前) 调用 gzdc-release-gatekeeper (pre-release) -> 输出 GO（未获当轮批准前先置 ⏳ 待PO批准上线）
    Main->>Main: 经用户显式确认部署 Prd (🔵 待QA验收(prd)) -> gzdc-sdlc-qa 执行无损只读 Smoke Test 确认全量 ✅ QA通过(prd)

    Note over User,Sub: 阶段 5：上线归档合流（Full 合流 + 归档 Sprint + Merge devBranch + Tag + Push + 删本地与远端版本分支）
    User->>Main: "当前版本已正式上线，请执行发版收口"
    Main->>Hook: gzdc-sdlc-archive 将 DB (含通用 Seed 多环境同步) 与双轨 Infra 合流写入 full/
    Hook->>User: 弹窗确认（无头模式凭 _sdlc/.archive-lock 放行）允许更新生产全量基线 full/
    User-->>Hook: 批准放行
    Main->>Main: 迁出延期任务 -> sprint1.2.3 归档 completed -> 建 sprint1.2.4 同步版本号 -> (git.enabled 时) merge 1.2.3 回 devBranch + 打 1.2.3 Tag + push devBranch 与 refs/tags/1.2.3 + 删本地与远端 1.2.3 分支
    Main->>Sub: 调用 gzdc-release-gatekeeper (post-release) -> 输出 ARCHIVE PASS
```

---

## 常用一键对话 Prompt

1. **初始化 / 老项目接入（自动识别代码子项目与数据库，存量脚本统一迁入 `_sdlc/` 并汇报迁移路径）**：
   > `按 gzdc-sdlc 极简规范初始化或接入当前项目的 _sdlc 目录`
2. **后期将本地 Scrum 一键迁移至 Outline**：
   > `{{MIGRATE_SLASH_CMD}}`（或：`把当前项目的本地 _sdlc/scrum 迁移到 Outline`）
3. **提交代码前交付物合规自检**：
   > `请使用 gzdc-deliverable-auditor 检查当前任务的 _sdlc 产出物（scrum / design / deploy）是否已落实`
4. **版本正式上线后收口归档（含 Git 合流、打 Tag、推送与删版本分支）**：
   > `当前版本已正式上线，请执行发版收口（full 合流、Sprint 归档、创建下个迭代、合并回开发分支打 Tag 推送并删除本地版本分支）并由 gzdc-release-gatekeeper 核验`
