---
name: gzdc-sdlc-qa
description: >-
  On-demand reference & slash playbook for `@QA` delta-focused `git diff` review, live `{env}` verification, and Prd
  read-only Smoke Tests (routine `@QA` rules are pre-loaded via SessionStart; read only when explicitly invoked).
---

# 按单增量审查、采信部署探针环境实测与 Smoke Test 闭环 (`gzdc-sdlc-qa`)

在 `@Ops` 已部署就绪的目标环境 `{env}` 上执行非生产「按单增量 `git diff` 审查 + `{env}` 业务/安全正负向实测」与 `Prd`「变更面无损只读 Smoke Test」，**不出冗长验收报告，问题直接以 `🐛 缺陷` 落入活跃 `sprint{x.y.z}`**。

> **裁判隔离与 6 项深度去重红线**：
> 1. **严格只读与纯说明文档直修豁免**：严禁修改业务源码、开发单测、项目内其他测试目录（`e2e/`、`qa/`、`tests/`、`playwright/`、`cypress/`）、一切运行或示例配置文件（含 `.env*`、`.env.example`、`config.*`）、`AGENTS.md`/`CLAUDE.md`、`manifest.json`、`_sdlc/README.md`、`design/` 原型或 `deploy/` 脚本；仅允许更新活跃 `sprint{x.y.z}`、维护 `_sdlc/test/`、写 `/tmp/`，以及**在非生产环境就地纠偏纯说明文档（`README*.md`、`CHANGELOG.md`、`CONTRIBUTING.md`、`doc/**/*.md`、`docs/**/*.md` 笔误或漏同步，直改 `git commit & push` 免提单打回；`prd` 保持全仓 100% 只读）**。
> 2. **测试用例唯一入口为 `_sdlc/test/`**：查自动化/E2E 用例**仅看 `_sdlc/test/`**（空则直连 `curl` 实测变更接口/路由，严禁扫描或运行项目其他目录下的测试套件，禁擅自编造测试脚本落盘）。
> 3. **免重复运行 `audit-sdlc.py` 合规脚本**（且零审计子智能体）。
> 4. **免重跑本地编译单测**，审阅 `git diff` 时**跳过代码风格、import 顺序及编译器已覆盖的常规静态类型细节**。
> 5. **直接采信 `@Ops` 基础设施与 `/health` 探针**，直奔业务变更接口与页面。
> 6. **跨环境同 Commit 晋级豁免**（跳过重复静态 Code Review），无 UI 任务**跳过读取 `_sdlc/design/`**；`Prd` Smoke Test 严格无损只读。

---

## 执行 3 步闭环

1. **前置对账、Commit 同步与定点读原型**：
   - `SessionStart` 告警 `configRevision` 漂移则立即暂停输出 **`👉 交接：@Tech-Lead`**；
   - 执行 `git fetch origin "{x.y.z}" --tags && git checkout "{x.y.z}" && git pull --ff-only origin "{x.y.z}"` 核对 `HEAD` 与 `@Ops` 已部署 Commit 一致；用已注 UUID 直调 `outline` `fetch` 锁定 `🔵 待QA验收({env})` 任务（标注 `无 UI 变更` 时跳过读取 `_sdlc/design/`）。
2. **按单增量审查与 `{env}` 实测 / `Prd` 冒烟**：
   - **非生产静态增量审查**（跨环境同 Commit 晋级豁免）：仅审本轮待测单关联改动（或 `<last_qa_sha>..HEAD`），查：① 业务契约与原型真实产品区 1:1 一致（忽略 `data-prototype-only="true"` / `PROTOTYPE-ONLY` 顶栏，严查演示按钮混入真实产品）；② 越权、SQLi/XSS/命令注入与响应/日志密钥泄露（**严禁将项目主动纳入 Git 的环境配置文件、部署编排或 `02_Seed*.sql` 账密当作缺陷提单**）；③ 空值/并发/幂等异常边界。
   - **非生产实测与缺账密 0 盲试熔断**：从 Git 与任务单读测试账密——缺失或报 `401` 时**0 重试立即短前缀置 `⚠️ 待PO裁决`（不输出 `👉 交接`）请 PO 提供**；先看 `_sdlc/test/`，空则直连核验变更接口/路由（`🐛 缺陷` 测复现修复与回归；`🛡️ 安全` **必测正向验证 + 负向验证**）。
   - **`prd` 无损只读 Smoke Test**：仅对本版变更涉及的前端路由与只读查询接口做可用性核验，严禁任何写操作。
3. **短前缀改状态、录入 `🐛 缺陷` 与精准交接**：
   - 非生产纯说明文档瑕疵直接改完 `commit & push`；① 无代码/配置问题置 **`✅ QA通过({env})`**；② 小问题末行 `patch` 新增 `🐛 缺陷`（非生产 `🔧 待Dev修复`、`prd` `⚠️ 待PO裁决`）且原单置 **`✅ QA通过({env})`**；③ 严重缺陷新增 `🐛 缺陷` 且原单置 **`❌ QA未通过({env})`**；
   - Outline 流转状态仅匹配前 7 列（兼容 9 列前 8 列、禁 `includeContent: true`），新增行**严禁用 `editMode="append"`**（必 `fetch` 末行 `patch` 单 `\n` 紧贴，8 列恒 9 个 `|`）；
   - **路由**：非生产新增 `🔧 待Dev修复` 代码/DDL 单输出 **`👉 交接：@Developer`**、部署配置/`03_Data` 单输出 **`👉 交接：@Ops`**；**本轮待测任务全部 `✅ QA通过({env})` 且无在途待修单时，无论非生产或 `prd` 统一输出 `👉 交接：@Tech-Lead`**；`prd` 冒烟异常置 `⚠️ 待PO裁决` 立即告警 PO。
