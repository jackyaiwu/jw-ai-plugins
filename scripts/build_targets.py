#!/usr/bin/env python3
"""Zero-dependency multi-target & multi-role builder for gzdc-sdlc plugins.

Compiles `core/gzdc-sdlc/` into 20 standalone, ready-to-install plugin directories (5 roles x 4 hosts):
  - Solo (full-stack single-developer):
      gzdc-sdlc-{antigravity,claude,codex,qwen}/
  - 1 Human PO + 4 Core Agents team roles:
      gzdc-sdlc-TechLead-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-Developer-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-Ops-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-QA-{antigravity,claude,codex,qwen}/
  - Plus multi-plugin marketplace manifests:
      .claude-plugin/marketplace.json
      .agents/plugins/marketplace.json

Usage:
  python3 scripts/build_targets.py          # Rebuild all 20 targets in-place
  python3 scripts/build_targets.py --check  # Verify all targets match core/gzdc-sdlc/ (for CI)
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_DIR = REPO_ROOT / "core" / "gzdc-sdlc"

PLUGIN_VERSION = "2.14.0"
REPO_URL = "https://github.com/jackyaiwu/jw-ai-plugins"
GITEE_URL = "https://gitee.com/jackyaiwu/jw-ai-plugins.git"
UNRESOLVED_TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")

HOSTS = ("antigravity", "claude", "codex", "qwen")
ROLES = ("solo", "tech-lead", "developer", "ops", "qa")

ALL_SKILLS = (
    "gzdc-sdlc-init",
    "gzdc-sdlc-migrate-outline",
    "gzdc-sdlc-design",
    "gzdc-sdlc-scrum",
    "gzdc-sdlc-db",
    "gzdc-sdlc-infra",
    "gzdc-sdlc-ops",
    "gzdc-sdlc-qa",
    "gzdc-sdlc-archive",
)
ALL_AGENTS = (
    "gzdc-project-onboarder",
    "gzdc-task-coder",
)

def load_role_rules_section(role: str) -> str:
    role_md = CORE_DIR / "roles" / f"{role}.md"
    if not role_md.is_file():
        raise FileNotFoundError(f"Missing declarative role rules file: {role_md}")
    return role_md.read_text(encoding="utf-8").strip()


ROLE_CONFIGS: dict[str, dict] = {
    "solo": {
        "dir_infix": "",
        "manifest_infix": "",
        "display_suffix": "",
        "role_title": "单兵全栈极速版 · solo",
        "short_desc": "Fast, ultra-lean 4-domain local SDLC workflow & safety hooks (Solo full-stack, zero .WorkTree)",
        "description_tpl": (
            "Fast, ultra-lean multi-subproject SDLC workflow plugin (Solo local full-stack mode) governing _sdlc/manifest.json (Golden Source), rendered _sdlc/README.md, and 4 core folders: "
            "scrum/ (unified 8-column Sprint & Backlog 4-type milestone Task-First sprints via local markdown or Outline MCP with direct hot-context {{x.y.z}} coding without .WorkTree overhead, plus {migrate_cmd}), "
            "design/ (1:1 product-faithful modular offline HTML prototypes with prototype-only helpers isolated in a dual-labeled top bar, synced to local Web Server with domainPrefix preview URLs, tiered confirmation allowing fast-track minor tweaks/bugfixes, and default-exempt flow-*.html), "
            "deploy/ (db/ full/delta baselines + flat infra/ across local/dev/test/uat/cs/prd with live DB migration checks, in-place verification/fix without defect-task ping-pong, <50ms audit-sdlc.py gates, and _ref.md external references), and test/ (centralized acceptance & E2E test suite)."
        ),
        "skills": (
            "gzdc-sdlc-init",
            "gzdc-sdlc-migrate-outline",
            "gzdc-sdlc-design",
            "gzdc-sdlc-archive",
        ),
        "agents": ("gzdc-project-onboarder",),
        "suggested_prompts": [
            "按 gzdc-sdlc 极简规范初始化或接入当前项目的 _sdlc 目录",
            "在当前版本分支直接完成本次需求开发与自测（局部小改免停顿直通，新页面先出 HTML 原型确认），部署到本地/测试环境验证并一步收口",
            "当前版本已正式上线，请执行发版收口（full 合流、Sprint 归档、创建下个迭代、合并分支打 Tag）并运行 audit-sdlc.py --mode post-archive 核验",
        ],
        "readme_intro": "面向 **{host_display}** 的单人本机全栈极速版（`solo`）研发全生命周期治理（SDLC）插件：统一 **产品原型、迭代管理、部署管理、验收测试（`_sdlc/test/`）** 四大标准，专为单人热上下文直通开发深度瘦身（**零 `.WorkTree` 拆合开销、免跨角色中间排队态空转、原型大小改动分级直通、`<50ms` `audit-sdlc.py` 秒级把关**）。",
    },
    "tech-lead": {
        "dir_infix": "TechLead-",
        "manifest_infix": "techlead-",
        "display_suffix": " (TechLead)",
        "role_title": "@Tech-Lead 技术 Leader 版 · tech-lead",
        "short_desc": "SDLC Tech-Lead role plugin: Technical Leader for HTML product prototypes, technical solution design & release closure",
        "description_tpl": (
            "Role-isolated @Tech-Lead (Technical Leader: Product Prototype & Technical Solution Design) SDLC plugin for 1-PO + 4-Agent teams: "
            "confirms Git devBranch, local Web Server directory + domainPrefix, and actual environments/IPs (e.g. dev+prd or uat+prd) with PO, "
            "cuts Sprint {{x.y.z}} branch, designs 1:1 product-faithful _sdlc/design/ offline HTML prototypes (isolating all prototype-only switchers/resets/presets/flow links into a dual-labeled top bar above the real product page) and shares direct preview URLs with PO, audits all Sprint tasks before development starts "
            "(confirming prototypes & technical details with PO via '📝 待TL设计' -> '👀 待PO确认' -> '⚪ 待Dev开发' for any newly added tasks missing '实施详情'), locks concrete unified 8-column 4-type 15-state Scrum contracts (via local markdown or Outline MCP / {migrate_cmd}), "
            "dispatches to @Developer only per PO's chosen action (default register-only into Sprint, targeted single-task dispatch with undeveloped prerequisites, or full-Sprint dispatch after pre-check), summarizes stage completion to PO whenever @QA hands back all-'✅ QA通过({{env}})', and executes post-release archive merge/tag/push/branch-cleanup after PO confirmation — strictly blocked from creating .WorkTree, editing business source code, or running prd deployments."
        ),
        "skills": (
            "gzdc-sdlc-init",
            "gzdc-sdlc-migrate-outline",
            "gzdc-sdlc-design",
            "gzdc-sdlc-scrum",
            "gzdc-sdlc-archive",
        ),
        "agents": ("gzdc-project-onboarder",),
        "suggested_prompts": [
            "按 gzdc-sdlc 规范初始化当前项目（确认 Git 开发分支 devBranch、本机 Web Server 目录与域名前缀、实际环境与 IP 清单），或从 devBranch 切出当前版本分支并锁死本迭代任务技术方案后 git push 派单",
            "为当前需求先补齐完整功能基线并叠加 file:// 离线 HTML 交互原型（自动同步至本机 Web Server 目录并拼接域名前缀预览网址发给 PO 置为 👀 待PO确认；获 PO 确认后按指令仅登记锁单或派单开发）",
            "人类 PO 已确认当前版本在 Prd 部署与 Smoke Test 通过正式上线，请拉取最新版本分支，执行发版收口归档（合流 full、归档 Sprint、合并回 devBranch、打版本 Tag、推送远端并删除本地版本分支）并运行 audit-sdlc.py --mode post-archive 终验",
        ],
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计）** 角色的 **{host_display}** 专用插件：专注与人类 PO 对齐需求、设计离线 HTML 产品原型（自动同步本机 Web Server 目录并拼接域名前缀预览网址发给 PO）与技术/实施方案，完成项目初始化（确认 Git 基准分支、实际环境及对应 IP 清单）、任务契约锁定派单与上线归档合流打 Tag（可维护 `_sdlc/` 与 `doc/` 架构文档），**Hook 硬门禁物理禁止下场修改业务源码或越权执行生产部署**。",
    },
    "developer": {
        "dir_infix": "Developer-",
        "manifest_infix": "developer-",
        "display_suffix": " (Developer)",
        "role_title": "@Developer 实现与自测版 · developer",
        "short_desc": "SDLC Developer role plugin: zero-.WorkTree same-directory AllowedFiles + .parallel-lock cluster coding, unit tests, 01_DDL/02_Seed deltas & self-audit",
        "description_tpl": (
            "Role-isolated @Developer (Full-Stack Engineer + Unit Tester) SDLC plugin for 1-PO + 4-Agent teams: verifies .role.developer.md configRevision parity against Golden Source _sdlc/manifest.json first, "
            "pulls locked Sprint {{x.y.z}} task contracts ('⚪ 待Dev开发') and '🔧 待Dev修复' rework/defect tasks, marks '🟡 Dev开发中' via short-prefix patch, clusters same-file tasks and runs 1~2 lightweight clusters directly in hot context or dispatches parallel gzdc-task-coder subagents "
            "in the same workspace with disjoint AllowedFiles and a physical _sdlc/.parallel-lock protecting shared entry files and blocking premature git commits (zero .WorkTree overhead), unlocks and runs 1 unified full test/build gate + <50ms audit-sdlc.py, "
            "and pushes '🚀 待Ops部署' for @Ops deployment — blocked from altering deploy/infra/, 03_Data migrations, prototypes, manifest/README baselines, or production full/ assets."
        ),
        "skills": (
            "gzdc-sdlc-scrum",
            "gzdc-sdlc-db",
        ),
        "agents": ("gzdc-task-coder",),
        "suggested_prompts": [
            "单条命令同步并检出当前版本分支，先打卡置为 🟡 Dev开发中，免建 .WorkTree 完成业务代码、01_DDL/02_Seed 增量脚本与单测（多组重型任务自动加 _sdlc/.parallel-lock 同目录按 AllowedFiles 并发后删锁统一构建），置为 🚀 待Ops部署后 git push 转交 @Ops 部署",
            "单条命令同步并检出当前版本分支查看 🔧 待Dev修复 任务（@QA 新增的 🐛 缺陷单或 @Ops 打回的业务代码/01_DDL 缺陷），先置为 🟡 Dev开发中，在主工作区修复并补单测，全量自测通过后置为 🚀 待Ops部署并 git push 转交 @Ops",
            "提测 git push 前，直接运行 <50ms 的 audit-sdlc.py --mode deliverable 秒级自检本次改动与 _sdlc 契约是否完全对齐",
        ],
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@Developer`（全栈业务编码 + 单测与 `01_DDL`/`02_Seed` 模型开发者）** 角色的 **{host_display}** 专用插件：在 `{{x.y.z}}` 版本分支下**免建 `.WorkTree`**——开工先短前缀置为 `🟡 Dev开发中`，将修改同一核心文件的任务聚类打包（Cluster）：`1~2` 个常规轻量组直接主会话热上下文一气呵成写完，`>= 3` 个独立组（或 `2` 个跨前后端重型模块组）时先写物理硬锁 `_sdlc/.parallel-lock`（Hook 硬拦截写公共文件与 `git add/commit/checkout/push`）再同目录并发唤起零重叠 `AllowedFiles` 的 `gzdc-task-coder` 子智能体，删锁收尾后统一跑 1 次全量构建自检并推进至 `🚀 待Ops部署` 转交 `@Ops` 部署（部署编排 `deploy/infra/` 与 `03_Data` 存量迁移归 `@Ops` 维护），**Hook 硬门禁禁止篡改原型、部署脚本、项目基线与生产环境**。",
    },
    "ops": {
        "dir_infix": "Ops-",
        "manifest_infix": "ops-",
        "display_suffix": " (Ops)",
        "role_title": "@Ops 编排迁移与部署版 · ops",
        "short_desc": "SDLC Ops role plugin: flat infra & per-env config authoring, DB full/03_Data migrations, Fail-Fast credential halt & multi-env deployment",
        "description_tpl": (
            "Role-isolated @Ops (Infra & Per-Env Config Author + DB Data Migrator + Multi-Env Deployer) SDLC plugin for 1-PO + 4-Agent teams: verifies .role.ops.md configRevision parity against Golden Source _sdlc/manifest.json first (bouncing to @Tech-Lead on drift) "
            "and strictly blocks local deployment in agent-hub workspaces; authors and maintains flat _sdlc/deploy/infra/ scripts plus active-subproject per-env config files (.env.<env>, application-<env>.*, config.<env>.*, appsettings.<Env>.json, secrets_<env>.*), "
            "auto-runs full/ + delta/ on empty non-prod DBs and authors per-env 02_Seed_{{env}}.sql / 03_Data*.sql migrations directly on dev/test/uat/cs (halting 0-retry on '⚠️ 待PO裁决' directly to PO when external configs/credentials are missing without AI-to-AI ping-pong, and bouncing '🔧 待Dev修复' to @Developer only on app code or 01_DDL defects), "
            "gates all prd DB/Infra actions on '⏳ 待PO批准上线' PO confirmation, reports reachable deployed IP/address, marks '🔵 待QA验收({{env}})' and hands off to @QA — strictly read-only on business executable code, prototypes, manifest.json & 01_DDL."
        ),
        "skills": (
            "gzdc-sdlc-ops",
            "gzdc-sdlc-infra",
            "gzdc-sdlc-db",
        ),
        "agents": (),
        "suggested_prompts": [
            "单条命令同步并检出当前版本分支拉取提测代码，检查目标非生产环境（如 Dev/UAT）：新空库自动执行 full/ + delta/ 初始化，存量库按需编写 03_Data 数据迁移脚本并维护 deploy/infra/<env>/ 部署（换环境时将旧脚本归档至 _sdlc/_archived/），完成后汇报可达地址、置为 🔵 待QA验收({env}) 转交 @QA",
            "直接运行 <50ms 的 audit-sdlc.py --mode pre-release 只读核查 Prd 生产库数据与 infra/prd/ 变更清单并准备 03_Data_prd（如有），先置为 ⏳ 待PO批准上线 汇报完整方案，获人类 PO 当轮确认后部署 Prd 并置为 🔵 待QA验收(prd) 通知 @QA 执行无损 Smoke Test",
        ],
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@Ops`（基础设施编排、分环境配置维护、存量数据迁移与远端多环境部署负责人）** 角色的 **{host_display}** 专用插件：负责编写维护扁平化 `_sdlc/deploy/infra/` 部署脚本（旧环境淘汰脚本统一归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`）、活跃子项目下的分环境配置文件（`.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等）、首次新建尚不存在的 `db/<db_id>/full/full_02_Seed_{{env}}.sql` 环境初始种子及 `delta/` 分环境 `02_Seed_{{env}}.sql`、`03_Data*.sql` 数据迁移脚本，执行 `dev / test / uat / cs` 免确认自动部署（缺外置凭证或鉴权失败 0 盲试即置 `⚠️ 待PO裁决` 直报 PO，`agent-hub` 模式硬拦截 `local` 本机部署）与 `prd` 审批部署（必经 `⏳ 待PO批准上线` PO 确认），完成后汇报实际可达地址并置为 `🔵 待QA验收({{env}})` 交接 `@QA`，**Hook 全局锁定业务可执行代码、原型、`manifest.json`、既有 `db/**/full/` 基线与 `01_DDL` 只读**。",
    },
    "qa": {
        "dir_infix": "QA-",
        "manifest_infix": "qa-",
        "display_suffix": " (QA)",
        "role_title": "@QA 独立审查与测试版 · qa",
        "short_desc": "SDLC QA role plugin: delta-focused git diff review, live business verification, Prd read-only Smoke Test & Sprint defect logging",
        "description_tpl": (
            "Role-isolated @QA (Code Reviewer + QA Engineer + Smoke Tester) SDLC plugin for 1-PO + 4-Agent teams: skips duplicate audit-sdlc.py, local compile/Lint/unit tests, and @Ops /health probes, "
            "runs task-scoped delta git diff reviews (skipping static re-review on same-commit cross-env promotions and skipping prototype reads on non-UI tasks) plus live business/API/security verification on non-prod (checking ONLY _sdlc/test/ for automated/E2E test suites and ignoring any in-repo tests/e2e/playwright folders) and change-scoped read-only Smoke Tests on Prd without verbose reports — directly fixes pure Markdown documentation typos/sync issues (README*.md, CHANGELOG.md, doc/**/*.md, docs/**/*.md) on non-prod without bouncing back, logs code/config '🐛 缺陷' tasks directly "
            "into active sprint{{x.y.z}} ('🔧 待Dev修复' on non-prod, '⚠️ 待PO裁决' on Prd; marking tested tasks '❌ QA未通过({{env}})' for severe defects or '✅ QA通过({{env}})' for minor issues) and hands off back to @Tech-Lead whenever all tested tasks in {{env}} reach '✅ QA通过({{env}})' with no pending rework, while strictly read-only on business code, in-project test folders, configs (including .env.example), prototypes, and deploy files."
        ),
        "skills": ("gzdc-sdlc-qa",),
        "agents": (),
        "suggested_prompts": [
            "拉取当前版本分支，对 @Ops 已部署到 Dev 的 🔵 待QA验收(dev) 任务执行按单增量 git diff 契约/安全/边界审查与变更业务实测（采信 @Ops 健康探针，无 UI 变更免读原型，是否有自动化用例只看 _sdlc/test/；全部无问题置 ✅ QA通过(dev) 并交接 @Tech-Lead，有问题在 Sprint 新增 🔧 待Dev修复 缺陷单派回修复）",
            "对同 Commit 跨环境晋级部署到 UAT 的 🔵 待QA验收(uat) 任务跳过重复静态 Code Review，直接聚焦新环境配置/数据联动与核心业务链路实测（全部通过置 ✅ QA通过(uat) 并交接 @Tech-Lead 汇总汇报 PO）",
            "对 @Ops 刚部署完成的 Prd 生产环境（🔵 待QA验收(prd)）跳过已核验的基础 /health 探针，仅针对本版变更涉及的页面路由与只读查询接口执行无损 Smoke Test（全部通过置 ✅ QA通过(prd) 并交接 @Tech-Lead；异常录入 ⚠️ 待PO裁决 立即告警 PO）",
        ],
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **{host_display}** 专用插件：在 `@Ops` 已部署就绪的环境 `{{env}}` 上免重跑 `audit-sdlc.py`/本地编译单测、直接采信 `@Ops` 容器存活与 `/health` 探针，按需定点读原型并执行按单增量 `git diff` 审查（同 commit 跨环境晋级免重审）与变更业务/安全实测（**是否有自动化测试 / E2E 用例要跑仅查看 `_sdlc/test/`，为空时免跑额外测试套件，严禁扫描或运行项目其他目录下的测试**）以及 `Prd` 变更面无损只读 Smoke Test，**不出冗余验收报告，非生产遇到纯说明文档（`README*.md`、`CHANGELOG.md`、`doc/**/*.md`、`docs/**/*.md`）瑕疵直接就地纠偏 push 免打回，发现代码或运行/部署配置问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`）并按严重度标记原任务 `❌ QA未通过({{env}})` / `✅ QA通过({{env}})`**，**Hook 全局锁定业务代码、开发单测、项目其他测试目录、运行/示例配置（含 `.env.example`）、产品原型与部署脚本只读（仅允许写活跃 Sprint、`_sdlc/test/`、非生产纯说明文档及 `/tmp/`）**。",
    },
}

HOST_CONFIGS: dict[str, dict[str, str]] = {
    "antigravity": {
        "HOST_DISPLAY_NAME": "Antigravity",
        "ASK_TOOL_HINT": "优先调用 `ask_question` 工具或输出清晰编号清单",
        "MCP_CONFIG_PATH": ".agents/mcp_config.json",
        "MCP_RELOAD_HINT": "提示用户在 `... > MCP Servers` 刷新启用 `outline` 后回复“继续”",
        "AGENT_TOOLS_READWRITE": "`read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`",
        "AGENT_TOOLS_WORKTREE_CODER": "`read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`（物理剥离 `outline` MCP 与嵌套子智能体）",
        "AGENT_TOOLS_READONLY": "`read_file`, `run_command`, `manage_task`",
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一个回复轮次（Single Turn）**中，为所有独立执行组（`Cluster 1..M`）并行发起多个 `invoke_subagent(TypeName=\"gzdc-task-coder\", Role=\"Cluster <k> Coder\", Prompt=\"...\")` 调用，发完后立即结束当前轮次（不要写轮询循环），由系统在各子智能体全部完成时自动响应式唤醒主控删锁合流。",
        "SHELL_TOOL_NAME": "run_command",
        "MCP_INIT_SETUP_SECTION": """1. **配置 `.agents/mcp_config.json`（如尚未配置）**：
   - 将用户提供的 Outline URL 去掉末尾 `/` 并补齐 `/mcp`（如 `https://outline.example.com/mcp`），在项目根目录 `.agents/mcp_config.json` 中合并写入（保留已有其他 `mcpServers`）：
     ```json
     {
       "mcpServers": {
         "outline": {
           "url": "https://<outline-domain>/mcp",
           "headers": {
             "Authorization": "Bearer <OUTLINE_API_TOKEN>"
           }
         }
       }
     }
     ```
   - **本地配置与依赖软链 `.gitignore` 隔离**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地 MCP 配置、临时锁及不带末尾斜杠的依赖目录（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`）；Outline API Token 仅存于上述 MCP 配置文件，不写入 `_sdlc/scrum/_ref.md`。
   - *(若本次是新写入 `.agents/mcp_config.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户在界面 `... > MCP Servers` 刷新/启用 `outline` 后回复“继续”，再执行下方云端建树。)*""",
    },
    "claude": {
        "HOST_DISPLAY_NAME": "Claude Code",
        "ASK_TOOL_HINT": "优先调用 `AskUserQuestion` 工具或输出清晰编号清单",
        "MCP_CONFIG_PATH": ".mcp.json",
        "MCP_RELOAD_HINT": "提示用户在 Claude Code 中执行 `/mcp` 刷新连接 `outline` 后回复“继续”",
        "AGENT_TOOLS_READWRITE": "`Read`, `Write`, `Edit`, `MultiEdit`, `Grep`, `Glob`, `Bash`, `mcp__outline__*`",
        "AGENT_TOOLS_WORKTREE_CODER": "`Read`, `Write`, `Edit`, `MultiEdit`, `Grep`, `Glob`, `Bash`（`disallowedTools` 禁用 `mcp__outline__*` 与嵌套 `Agent`/`Task`）",
        "AGENT_TOOLS_READONLY": "`Read`, `Grep`, `Glob`, `Bash`, `mcp__outline__*`（禁用一切写文件工具）",
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一个回复轮次（Single Turn）**中，为所有独立执行组（`Cluster 1..M`）并行发出多个 `Agent` / `Task`（`subagent_type=\"gzdc-task-coder\"`）工具调用，使所有子智能体在主工作区各自 `AllowedFiles` 围栏内并发运行后一次性汇总返回。",
        "SHELL_TOOL_NAME": "Bash",
        "MCP_INIT_SETUP_SECTION": """1. **配置项目根目录 `.mcp.json`（如尚未配置）**：
   - 将用户提供的 Outline URL 去掉末尾 `/` 并补齐 `/mcp`（如 `https://outline.example.com/mcp`），在项目根目录 `.mcp.json` 中合并写入（保留已有其他 `mcpServers`）：
     ```json
     {
       "mcpServers": {
         "outline": {
           "type": "http",
           "url": "https://<outline-domain>/mcp",
           "headers": {
             "Authorization": "Bearer <OUTLINE_API_TOKEN>"
           }
         }
       }
     }
     ```
   - **本地配置与依赖软链 `.gitignore` 隔离**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地 MCP 配置、临时锁及不带末尾斜杠的依赖目录（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`）；Outline API Token 仅存于上述 MCP 配置文件，不写入 `_sdlc/scrum/_ref.md`。
   - *(若本次是新写入 `.mcp.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户在 Claude Code 输入 `/mcp` 确认连接 `outline` 后回复“继续”，再执行下方云端建树。)*""",
    },
    "codex": {
        "HOST_DISPLAY_NAME": "OpenAI Codex",
        "ASK_TOOL_HINT": "输出清晰编号清单集中向用户提问确认",
        "MCP_CONFIG_PATH": ".codex/config.toml",
        "MCP_RELOAD_HINT": "提示用户重启或刷新当前 Codex 会话以加载 `outline` MCP 后回复“继续”",
        "AGENT_TOOLS_READWRITE": "Codex Subagent (`.codex/agents/gzdc-project-onboarder.toml`)",
        "AGENT_TOOLS_WORKTREE_CODER": "Codex Same-Dir Parallel Subagent (`.codex/agents/gzdc-task-coder.toml`，禁调 `outline` MCP 与嵌套 `spawn_agent`)",
        "AGENT_TOOLS_READONLY": "Codex Read-Only Subagent (`.codex/agents/*.toml`)",
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `agent_type=\"gzdc-task-coder\"` 与 `fork_turns=\"none\"`；若当前 CLI 仅支持内置类型可回退 `agent_type=\"worker\"` 并在 `message` 中附带 `AllowedFiles` 与 `SharedProtectedFiles` 围栏）为所有独立执行组（`Cluster 1..M`）并行创建子智能体，**随后必须调用 `wait_agent`（旧版 CLI 为 `wait`）阻塞等待所有已派发子智能体全部返回**后再单独执行 `rm -f _sdlc/.parallel-lock` 解锁与统一提交（同样调用只读审计子智能体后也必须 `wait_agent` 并在主会话继续完成 `git push`、看板同步与末尾 `👉 交接` 后方可结束本轮）。",
        "SHELL_TOOL_NAME": "Bash",
        "MCP_INIT_SETUP_SECTION": """1. **配置 `.codex/config.toml`（如尚未配置）**：
   - 将用户提供的 Outline URL 去掉末尾 `/` 并补齐 `/mcp`（如 `https://outline.example.com/mcp`），在项目根目录 `.codex/config.toml` 中合并追加（保留已有配置）：
     ```toml
     [mcp_servers.outline]
     url = "https://<outline-domain>/mcp"
     http_headers = { Authorization = "Bearer <OUTLINE_API_TOKEN>" }
     ```
   - **本地配置与依赖软链 `.gitignore` 隔离**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地 MCP 配置、临时锁及不带末尾斜杠的依赖目录（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`）；Outline API Token 仅存于上述 MCP 配置文件，不写入 `_sdlc/scrum/_ref.md`。
   - *(若本次是新写入 `.codex/config.toml` 且当前会话尚未挂载 `outline` MCP 工具，提示用户重开/刷新 Codex 会话使 MCP 生效后回复“继续”，再执行下方云端建树。)*""",
    },
    "qwen": {
        "HOST_DISPLAY_NAME": "Qwen Code",
        "ASK_TOOL_HINT": "优先调用提问工具或输出清晰编号清单集中向用户确认",
        "MCP_CONFIG_PATH": ".qwen/settings.json",
        "MCP_RELOAD_HINT": "提示用户在 Qwen Code 中刷新 `/mcp` 或重启会话加载 `outline` MCP 后回复“继续”",
        "AGENT_TOOLS_READWRITE": "`read_file`, `write_file`, `edit`, `glob`, `grep_search`, `run_shell_command` 及 `outline` MCP",
        "AGENT_TOOLS_WORKTREE_CODER": "`read_file`, `write_file`, `edit`, `glob`, `grep_search`, `run_shell_command`（`disallowedTools` 禁用嵌套 `task` 与 `outline` MCP）",
        "AGENT_TOOLS_READONLY": "`read_file`, `glob`, `grep_search`, `run_shell_command` 及 `outline` MCP（通过 `disallowedTools` 禁用写文件工具）",
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一个回复轮次（Single Turn）**中，为所有独立执行组（`Cluster 1..M`）并行发出多个 `task`（`subagent_type=\"gzdc-task-coder\"`）工具调用，使各执行组在主工作区各自 `AllowedFiles` 围栏内并发完成编码与定向单测。",
        "SHELL_TOOL_NAME": "run_shell_command",
        "MCP_INIT_SETUP_SECTION": """1. **配置项目根目录 `.qwen/settings.json`（如尚未配置）**：
   - 将用户提供的 Outline URL 去掉末尾 `/` 并补齐 `/mcp`（如 `https://outline.example.com/mcp`），在项目根目录 `.qwen/settings.json` 中合并写入（保留已有其他配置与 `mcpServers`）：
     ```json
     {
       "mcpServers": {
         "outline": {
           "httpUrl": "https://<outline-domain>/mcp",
           "headers": {
             "Authorization": "Bearer <OUTLINE_API_TOKEN>"
           }
         }
       }
     }
     ```
   - **本地配置与依赖软链 `.gitignore` 隔离**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地 MCP 配置、临时锁及不带末尾斜杠的依赖目录（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`、`.venv`、`node_modules`）；Outline API Token 仅存于上述 MCP 配置文件，不写入 `_sdlc/scrum/_ref.md`。
   - *(若本次是新写入 `.qwen/settings.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户刷新或重开 Qwen Code 会话使 MCP 生效后回复“继续”，再执行下方云端建树。)*""",
    },
}


def get_target_names(role: str, host: str) -> tuple[str, str, str]:
    """Return (dir_name, manifest_name, display_name) for a (role, host) pair."""
    rcfg = ROLE_CONFIGS[role]
    dir_name = f"gzdc-sdlc-{rcfg['dir_infix']}{host}"
    manifest_name = f"gzdc-sdlc-{rcfg['manifest_infix']}{host}"
    display_name = f"GZDC SDLC{rcfg['display_suffix']}"
    return dir_name, manifest_name, display_name


def get_migrate_slash_cmd(host: str, manifest_name: str) -> str:
    if host == "claude":
        return f"/{manifest_name}:gzdc-sdlc-migrate-outline"
    if host == "codex":
        return "$gzdc-sdlc-migrate-outline"
    return "/gzdc-sdlc-migrate-outline"


def build_layout_tree(host: str, role: str, dir_name: str) -> str:
    rcfg = ROLE_CONFIGS[role]
    skill_count = len(rcfg["skills"])
    agent_count = len(rcfg["agents"])

    if host == "antigravity":
        rules_desc = "极简激活边界指针（<300B；完整规范由 SessionStart 在 _sdlc/ 或 .role.*.md 仓库按需注入）"
        hooks_desc = (
            "Hook 绑定配置（python3 -S SessionStart 按需注入 + PreToolUse 路径写门禁，--role solo）"
            if role == "solo"
            else f"Hook 绑定配置（python3 -S SessionStart + PreToolUse 写/命令门禁，--role {role}）"
        )
        skills_branch = "└──" if agent_count == 0 else "├──"
        agents_line = f"\n└── agents/                             # {agent_count} 个 Antigravity Markdown 专职子智能体" if agent_count else ""
        return f"""{dir_name}/
├── plugin.json                         # Antigravity 插件清单（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # {rules_desc}
├── hooks.json                          # {hooks_desc}
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 与秒级 audit-sdlc.py 脚本
{skills_branch} skills/                             # {skill_count} 个按角色装配的 SOP 技能 / 命令{agents_line}"""

    if host == "claude":
        skills_branch = "└──" if agent_count == 0 else "├──"
        agents_line = f"\n└── agents/                             # {agent_count} 个 Claude Code Subagents（含工具隔离）" if agent_count else ""
        return f"""{dir_name}/
├── .claude-plugin/
│   └── plugin.json                     # Claude Code 插件清单（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库自动按需注入）
├── hooks/
│   └── hooks.json                      # Claude Code Hook 配置（python3 -S 基于 ${{CLAUDE_PLUGIN_ROOT}}，--role {role}）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
{skills_branch} skills/                             # {skill_count} 个按角色装配的 SOP 技能 / Slash 命令{agents_line}"""

    if host == "codex":
        codex_hooks_desc = (
            "Codex 插件 Hook 配置（python3 -S SessionStart 按需注入 + apply_patch/Edit/Write 写门禁，--role solo）"
            if role == "solo"
            else f"Codex 插件 Hook 配置（python3 -S 拦截 apply_patch / Bash / 角色越界，--role {role}）"
        )
        skills_branch = "└──" if agent_count == 0 else "├──"
        agents_line = f"\n└── agents/                             # {agent_count} 个 Codex 原生 TOML 自定义 Subagents" if agent_count else ""
        return f"""{dir_name}/
├── .codex-plugin/
│   └── plugin.json                     # OpenAI Codex 插件清单（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── install.py                          # 可选本地安装器（自动链接 skills/agents 并合并 hooks.json）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库按需注入）
├── hooks.json                          # {codex_hooks_desc}
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
{skills_branch} skills/                             # {skill_count} 个按角色装配的 Agent Skills（支持 $gzdc-sdlc-* 调用）{agents_line}"""

    skills_branch = "└──" if agent_count == 0 else "├──"
    agents_line = f"\n└── agents/                             # {agent_count} 个 Qwen Code Subagents（含工具隔离）" if agent_count else ""
    return f"""{dir_name}/
├── qwen-extension.json                 # Qwen Code 扩展清单与内联生命周期 Hooks（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── README.md                           # 扩展快速说明与安装方式
├── assets/
│   └── logo.svg                        # 扩展图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库按需注入）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
{skills_branch} skills/                             # {skill_count} 个按角色装配的 Agent Skills（支持 /gzdc-sdlc-* 调用）{agents_line}"""


def build_token_map(host: str, role: str) -> dict[str, str]:
    hcfg = HOST_CONFIGS[host]
    rcfg = ROLE_CONFIGS[role]
    dir_name, manifest_name, display_name = get_target_names(role, host)
    tokens = dict(hcfg)
    if role == "solo" and "MCP_INIT_SETUP_SECTION" in tokens:
        tokens["MCP_INIT_SETUP_SECTION"] = (
            tokens["MCP_INIT_SETUP_SECTION"]
            .replace("四端本地 MCP 配置、临时锁及不带末尾斜杠的依赖目录", "四端本地 MCP 配置及不带末尾斜杠的依赖目录")
            .replace("、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`", "")
        )
    tokens.update(
        {
            "PLUGIN_ID": dir_name,
            "MANIFEST_NAME": manifest_name,
            "PLUGIN_DISPLAY_NAME": display_name,
            "ROLE_ID": role,
            "ROLE_TITLE": rcfg["role_title"],
            "ROLE_RULES_SECTION": load_role_rules_section(role),
            "MIGRATE_SLASH_CMD": get_migrate_slash_cmd(host, manifest_name),
            "PLUGIN_LAYOUT_TREE": build_layout_tree(host, role, dir_name),
        }
    )
    return tokens


def render_placeholders(text: str, tokens: dict[str, str], label: str) -> str:
    rendered = text
    for key, val in tokens.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", val)
    unresolved = UNRESOLVED_TOKEN_RE.findall(rendered)
    if unresolved:
        raise ValueError(f"Unresolved template tokens for {label}: {unresolved}")
    return rendered


def parse_core_agent(md_path: Path) -> tuple[str, str, str, str]:
    """Parse core agent markdown into (name, description, access, body)."""
    raw = md_path.read_text(encoding="utf-8")
    if not raw.startswith("---\n"):
        raise ValueError(f"Missing frontmatter in {md_path}")
    _, rest = raw.split("---\n", 1)
    fm_raw, body = rest.split("\n---\n", 1)

    name = ""
    access = "readonly"
    desc_lines: list[str] = []
    in_desc = False

    for line in fm_raw.splitlines():
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip()
            in_desc = False
        elif line.startswith("access:"):
            access = line.split(":", 1)[1].strip()
            in_desc = False
        elif line.startswith("description:"):
            after = line.split(":", 1)[1].strip()
            in_desc = True
            if after and after not in (">-", ">", "|", "|-"):
                desc_lines.append(after)
        elif in_desc and (line.startswith("  ") or not line.strip()):
            if line.strip():
                desc_lines.append(line.strip())
        else:
            in_desc = False

    description = " ".join(desc_lines).strip()
    if not name or not description:
        raise ValueError(f"Failed to parse name/description in {md_path}")
    return name, description, access, body.strip()


def format_yaml_folded_desc(description: str) -> str:
    words = description.split()
    lines: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for w in words:
        if cur and cur_len + 1 + len(w) > 96:
            lines.append("  " + " ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += (1 if cur_len else 0) + len(w)
    if cur:
        lines.append("  " + " ".join(cur))
    return "description: >-\n" + "\n".join(lines)


def build_agent_file(
    target_dir: Path, host: str, tokens: dict[str, str], md_path: Path, label: str
) -> None:
    name, description, access, body = parse_core_agent(md_path)
    rendered_body = render_placeholders(body, tokens, label)
    agents_dir = target_dir / "agents"
    agents_dir.mkdir(parents=True, exist_ok=True)

    is_parallel_coder = access in ("parallel_coder", "worktree_coder")

    if host == "antigravity":
        tools = (
            "[read_file, write_file, edit_file, run_command, manage_task]"
            if (access == "readwrite" or is_parallel_coder)
            else "[read_file, run_command, manage_task]"
        )
        content = (
            f"---\n"
            f"name: {name}\n"
            f"{format_yaml_folded_desc(description)}\n"
            f"subagent: true\n"
            f"mainAgent: false\n"
            f"tools: {tools}\n"
            f"---\n\n"
            f"{rendered_body}\n"
        )
        (agents_dir / f"{name}.md").write_text(content, encoding="utf-8")
        return

    if host == "claude":
        if access == "readwrite":
            tools_block = (
                "tools:\n"
                "  - Read\n"
                "  - Write\n"
                "  - Edit\n"
                "  - MultiEdit\n"
                "  - Grep\n"
                "  - Glob\n"
                "  - Bash\n"
                "  - mcp__outline__*"
            )
        elif is_parallel_coder:
            tools_block = (
                "tools:\n"
                "  - Read\n"
                "  - Write\n"
                "  - Edit\n"
                "  - MultiEdit\n"
                "  - Grep\n"
                "  - Glob\n"
                "  - Bash\n"
                "disallowedTools:\n"
                "  - Agent\n"
                "  - Task\n"
                "  - mcp__outline__*"
            )
        else:
            tools_block = (
                "tools:\n"
                "  - Read\n"
                "  - Grep\n"
                "  - Glob\n"
                "  - Bash\n"
                "  - mcp__outline__*\n"
                "disallowedTools:\n"
                "  - Write\n"
                "  - Edit\n"
                "  - MultiEdit\n"
                "  - NotebookEdit\n"
                "  - mcp__outline__create_document\n"
                "  - mcp__outline__update_document\n"
                "  - mcp__outline__delete_document\n"
                "  - mcp__outline__move_document\n"
                "  - mcp__outline__restore_document\n"
                "  - mcp__outline__create_collection\n"
                "  - mcp__outline__update_collection\n"
                "  - mcp__outline__delete_collection\n"
                "  - mcp__outline__create_comment\n"
                "  - mcp__outline__update_comment\n"
                "  - mcp__outline__delete_comment"
            )
        content = (
            f"---\n"
            f"name: {name}\n"
            f"{format_yaml_folded_desc(description)}\n"
            f"{tools_block}\n"
            f"---\n\n"
            f"{rendered_body}\n"
        )
        (agents_dir / f"{name}.md").write_text(content, encoding="utf-8")
        return

    if host == "qwen":
        if access == "readwrite":
            content = (
                f"---\n"
                f"name: {name}\n"
                f"{format_yaml_folded_desc(description)}\n"
                f"---\n\n"
                f"{rendered_body}\n"
            )
        elif is_parallel_coder:
            disallowed_block = (
                "disallowedTools:\n"
                "  - task\n"
                "  - Task\n"
                "  - Agent\n"
                "  - mcp__outline__*"
            )
            content = (
                f"---\n"
                f"name: {name}\n"
                f"{format_yaml_folded_desc(description)}\n"
                f"{disallowed_block}\n"
                f"---\n\n"
                f"{rendered_body}\n"
            )
        else:
            disallowed_block = (
                "disallowedTools:\n"
                "  - write_file\n"
                "  - edit\n"
                "  - Write\n"
                "  - Edit\n"
                "  - MultiEdit\n"
                "  - mcp__outline__create_document\n"
                "  - mcp__outline__update_document\n"
                "  - mcp__outline__delete_document\n"
                "  - mcp__outline__move_document\n"
                "  - mcp__outline__restore_document\n"
                "  - mcp__outline__delete_collection"
            )
            content = (
                f"---\n"
                f"name: {name}\n"
                f"{format_yaml_folded_desc(description)}\n"
                f"{disallowed_block}\n"
                f"---\n\n"
                f"{rendered_body}\n"
            )
        (agents_dir / f"{name}.md").write_text(content, encoding="utf-8")
        return

    if host == "codex":
        escaped_desc = json.dumps(description, ensure_ascii=False)
        codex_body = rendered_body
        if is_parallel_coder:
            wt_guard = (
                "> **[同目录文件围栏并发编码子智能体硬约束 · Same-Directory AllowedFiles Parallel Coder]** "
                "你仅允许在主工作区内父级分配的专属 `AllowedFiles` 围栏内读写代码与运行轻量定向单测（零 `.WorkTree`）；"
                "严禁修改 `SharedProtectedFiles` 公共受保护文件或 `_sdlc/.parallel-lock`、严禁调用 `outline` MCP 或 `spawn_agent`、严禁执行 `git add`/`git commit`/`git checkout`/`git merge`/`git push`/`git worktree`！\n\n"
            )
            codex_body = wt_guard + codex_body
        elif access != "readwrite":
            ro_guard = (
                "> **[只读子智能体硬约束 · Read-Only Subagent]** 你处于严格的 100% 只读审计/守门沙箱模式："
                "严禁调用 `apply_patch` / `Write` / `Edit` 修改任何文件，严禁通过 Shell 执行任何写文件、改分支或部署命令！\n\n"
            )
            codex_body = ro_guard + codex_body
        if "'''" not in codex_body:
            toml_content = (
                f"name = {json.dumps(name)}\n"
                f"description = {escaped_desc}\n"
                f"developer_instructions = '''\n"
                f"{codex_body}\n"
                f"'''\n"
            )
        else:
            toml_content = (
                f"name = {json.dumps(name)}\n"
                f"description = {escaped_desc}\n"
                f"developer_instructions = {json.dumps(codex_body, ensure_ascii=False)}\n"
            )
        (agents_dir / f"{name}.toml").write_text(toml_content, encoding="utf-8")
        return


def copy_and_render_tree(
    src_dir: Path,
    dst_dir: Path,
    tokens: dict[str, str],
    label: str,
    *,
    role: str = "",
) -> None:
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = sorted(
            d
            for d in dirs
            if d != "__pycache__"
            and not (role == "solo" and src_dir.name == "gzdc-sdlc-scrum" and d == "references")
        )
        rel_root = Path(root).relative_to(src_dir)
        target_root = dst_dir / rel_root
        target_root.mkdir(parents=True, exist_ok=True)
        for fname in sorted(files):
            if fname.endswith((".pyc", ".DS_Store", ".solo.md", ".solo.tpl", ".antigravity-solo.md", ".antigravity-team.md")):
                continue
            if role == "solo" and src_dir.name == "scripts" and fname in (
                "guard-dangerous-cmd.py",
                "_guard_cmd_core.py",
            ):
                continue
            src_file = Path(root) / fname
            if role == "solo" and src_file.suffix in (".md", ".tpl"):
                solo_override = Path(root) / f"{src_file.stem}.solo{src_file.suffix}"
                if solo_override.is_file():
                    src_file = solo_override
            dst_file = target_root / fname
            if src_file.suffix in (".md", ".tpl", ".json", ".toml"):
                raw = src_file.read_text(encoding="utf-8")
                dst_file.write_text(render_placeholders(raw, tokens, label), encoding="utf-8")
            else:
                shutil.copy2(src_file, dst_file)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def get_role_description(role: str, host: str, manifest_name: str) -> str:
    migrate_cmd = get_migrate_slash_cmd(host, manifest_name)
    return ROLE_CONFIGS[role]["description_tpl"].format(migrate_cmd=migrate_cmd)


def write_host_manifests_and_hooks(target_dir: Path, host: str, role: str) -> None:
    rcfg = ROLE_CONFIGS[role]
    dir_name, manifest_name, display_name = get_target_names(role, host)
    desc = get_role_description(role, host, manifest_name)
    prompts = list(rcfg["suggested_prompts"])

    if host == "antigravity":
        write_json(
            target_dir / "plugin.json",
            {
                "name": manifest_name,
                "displayName": display_name,
                "version": PLUGIN_VERSION,
                "description": desc,
                "author": {
                    "name": "jackyaiwu",
                    "url": "https://github.com/jackyaiwu",
                },
                "logo": "assets/logo.svg",
                "repository": REPO_URL,
                "suggestedPrompts": prompts,
            },
        )
        agy_hooks: dict = {
            "sdlc-session-context": {
                "SessionStart": [
                    {
                        "type": "command",
                        "command": f"python3 -S ./scripts/session-context.py --host antigravity --role {role}",
                        "timeout": 5,
                    }
                ]
            },
            "guard-sdlc-paths": {
                "PreToolUse": [
                    {
                        "matcher": "edit_file|write_file|replace_file_content|multi_replace_file_content|write_to_file",
                        "hooks": [
                            {
                                "type": "command",
                                "command": f"python3 -S ./scripts/guard-sdlc-paths.py --host antigravity --role {role} --mode write",
                                "timeout": 5,
                            }
                        ],
                    }
                ]
            },
        }
        if role != "solo":
            agy_hooks["guard-dangerous-cmd"] = {
                "PreToolUse": [
                    {
                        "matcher": "run_command",
                        "hooks": [
                            {
                                "type": "command",
                                "command": f"python3 -S ./scripts/guard-dangerous-cmd.py --host antigravity --role {role}",
                                "timeout": 5,
                            }
                        ],
                    }
                ]
            }
        write_json(target_dir / "hooks.json", agy_hooks)
        return

    if host == "claude":
        write_json(
            target_dir / ".claude-plugin" / "plugin.json",
            {
                "name": manifest_name,
                "version": PLUGIN_VERSION,
                "description": desc,
                "author": {"name": "jackyaiwu"},
                "repository": REPO_URL,
                "license": "MIT",
            },
        )
        claude_pre_tool = [
            {
                "matcher": "Edit|MultiEdit|Write|NotebookEdit",
                "hooks": [
                    {
                        "type": "command",
                        "command": f'python3 -S "${{CLAUDE_PLUGIN_ROOT}}/scripts/guard-sdlc-paths.py" --host claude --role {role} --mode write',
                        "timeout": 5,
                    }
                ],
            }
        ]
        if role != "solo":
            claude_pre_tool.append(
                {
                    "matcher": "Bash",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f'python3 -S "${{CLAUDE_PLUGIN_ROOT}}/scripts/guard-dangerous-cmd.py" --host claude --role {role}',
                            "timeout": 5,
                        }
                    ],
                }
            )
        write_json(
            target_dir / "hooks" / "hooks.json",
            {
                "hooks": {
                    "SessionStart": [
                        {
                            "matcher": "startup|resume|clear|compact",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -S "${{CLAUDE_PLUGIN_ROOT}}/scripts/session-context.py" --host claude --role {role}',
                                    "timeout": 5,
                                }
                            ],
                        }
                    ],
                    "PreToolUse": claude_pre_tool,
                }
            },
        )
        return

    if host == "codex":
        write_json(
            target_dir / ".codex-plugin" / "plugin.json",
            {
                "name": manifest_name,
                "version": PLUGIN_VERSION,
                "description": desc,
                "author": {
                    "name": "jackyaiwu",
                    "url": "https://github.com/jackyaiwu",
                },
                "homepage": REPO_URL,
                "repository": REPO_URL,
                "license": "MIT",
                "keywords": [
                    "sdlc",
                    "scrum",
                    "monorepo",
                    "prototype",
                    "database",
                    "deployment",
                    "gatekeeper",
                    "outline",
                    role,
                ],
                "skills": "./skills/",
                "hooks": "./hooks.json",
                "interface": {
                    "displayName": display_name,
                    "shortDescription": rcfg["short_desc"],
                    "longDescription": desc,
                    "developerName": "jackyaiwu",
                    "category": "Developer Tools",
                    "capabilities": ["Interactive", "Read", "Write"],
                    "websiteURL": REPO_URL,
                    "privacyPolicyURL": f"{REPO_URL}/blob/main/LICENSE",
                    "termsOfServiceURL": f"{REPO_URL}/blob/main/LICENSE",
                    "defaultPrompt": prompts,
                    "brandColor": "#0F766E",
                    "composerIcon": "./assets/logo.svg",
                    "logo": "./assets/logo.svg",
                    "screenshots": [],
                },
            },
        )
        codex_pre_tool = [
            {
                "matcher": "apply_patch|Edit|Write",
                "hooks": [
                    {
                        "type": "command",
                        "command": f'python3 -S "${{PLUGIN_ROOT}}/scripts/guard-sdlc-paths.py" --host codex --role {role} --mode write',
                        "timeout": 5,
                    }
                ],
            }
        ]
        if role != "solo":
            codex_pre_tool.append(
                {
                    "matcher": "Bash",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f'python3 -S "${{PLUGIN_ROOT}}/scripts/guard-dangerous-cmd.py" --host codex --role {role}',
                            "timeout": 5,
                        }
                    ],
                }
            )
        write_json(
            target_dir / "hooks.json",
            {
                "hooks": {
                    "SessionStart": [
                        {
                            "matcher": "startup|resume",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -S "${{PLUGIN_ROOT}}/scripts/session-context.py" --host codex --role {role}',
                                    "timeout": 5,
                                }
                            ],
                        }
                    ],
                    "PreToolUse": codex_pre_tool,
                }
            },
        )
        write_codex_installer(target_dir / "install.py", dir_name, manifest_name)
        return

    if host == "qwen":
        qwen_pre_tool = [
            {
                "matcher": "write_file|edit|Edit|MultiEdit|Write|apply_patch",
                "hooks": [
                    {
                        "type": "command",
                        "name": "guard-sdlc-paths-write",
                        "command": f'python3 -S "${{extensionPath}}/scripts/guard-sdlc-paths.py" --host qwen --role {role} --mode write',
                        "timeout": 5000,
                    }
                ],
            }
        ]
        if role != "solo":
            qwen_pre_tool.append(
                {
                    "matcher": "run_shell_command|Bash",
                    "hooks": [
                        {
                            "type": "command",
                            "name": "guard-dangerous-cmd",
                            "command": f'python3 -S "${{extensionPath}}/scripts/guard-dangerous-cmd.py" --host qwen --role {role}',
                            "timeout": 5000,
                        }
                    ],
                }
            )
        write_json(
            target_dir / "qwen-extension.json",
            {
                "name": manifest_name,
                "version": PLUGIN_VERSION,
                "description": desc,
                "hooks": {
                    "SessionStart": [
                        {
                            "matcher": "*",
                            "hooks": [
                                {
                                    "type": "command",
                                    "name": "sdlc-session-context",
                                    "command": f'python3 -S "${{extensionPath}}/scripts/session-context.py" --host qwen --role {role}',
                                    "timeout": 5000,
                                }
                            ],
                        }
                    ],
                    "PreToolUse": qwen_pre_tool,
                },
            },
        )
        return


def write_codex_installer(path: Path, dir_name: str, manifest_name: str) -> None:
    script = f'''#!/usr/bin/env python3
"""Zero-dependency installer/uninstaller for {dir_name} (OpenAI Codex CLI & Desktop).

Installs (via symlinks, falling back to copy on Windows) into ~/.codex or <project>/.codex:
  - skills/gzdc-sdlc-*
  - agents/gzdc-*.toml
  - merges lifecycle hooks with resolved absolute script paths into hooks.json
"""

from __future__ import annotations

import argparse
import compileall
import json
import os
from pathlib import Path
import shutil

PLUGIN_ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = PLUGIN_ROOT / "scripts"
MARKER_SUBSTR = {json.dumps(dir_name)}


def link_or_copy(src: Path, dst: Path) -> None:
    if dst.is_symlink() or dst.exists():
        if dst.is_dir() and not dst.is_symlink():
            shutil.rmtree(dst)
        else:
            dst.unlink()
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(src, dst, target_is_directory=src.is_dir())
    except OSError:
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def remove_path(dst: Path) -> None:
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    elif dst.is_dir():
        shutil.rmtree(dst)


def is_any_sdlc_hook_cmd(cmd_str: str) -> bool:
    low = cmd_str.lower()
    return (
        "gzdc-sdlc" in low
        or MARKER_SUBSTR.lower() in low
        or str(SCRIPTS_DIR).lower() in low
        or "guard-sdlc-paths.py" in cmd_str
        or "guard-dangerous-cmd.py" in cmd_str
        or "session-context.py" in cmd_str
    )


def strip_our_hooks(hooks_data: dict) -> dict:
    raw_events = hooks_data.get("hooks") if isinstance(hooks_data.get("hooks"), dict) else hooks_data
    cleaned_events: dict = {{}}
    if isinstance(raw_events, dict):
        for event_name, groups in raw_events.items():
            if event_name == "hooks" and isinstance(groups, dict):
                continue
            if not isinstance(groups, list):
                cleaned_events[event_name] = groups
                continue
            kept_groups = []
            for grp in groups:
                if not isinstance(grp, dict):
                    kept_groups.append(grp)
                    continue
                inner = grp.get("hooks")
                if isinstance(inner, list):
                    kept_inner = [
                        h
                        for h in inner
                        if not (
                            isinstance(h, dict)
                            and is_any_sdlc_hook_cmd(str(h.get("command", "")))
                        )
                    ]
                    if kept_inner:
                        new_grp = dict(grp)
                        new_grp["hooks"] = kept_inner
                        kept_groups.append(new_grp)
                else:
                    kept_groups.append(grp)
            if kept_groups:
                cleaned_events[event_name] = kept_groups

    out = {{k: v for k, v in hooks_data.items() if k not in ("hooks", "SessionStart", "PreToolUse", "PostToolUse", "Stop", "UserPromptSubmit")}}
    out["hooks"] = cleaned_events
    return out


def merge_hooks(codex_dir: Path, uninstall: bool) -> Path:
    hooks_file = codex_dir / "hooks.json"
    existing: dict = {{}}
    if hooks_file.is_file():
        try:
            loaded = json.loads(hooks_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {{}}

    cleaned_doc = strip_our_hooks(existing)
    cleaned_events = cleaned_doc.setdefault("hooks", {{}})
    if uninstall:
        hooks_file.parent.mkdir(parents=True, exist_ok=True)
        hooks_file.write_text(json.dumps(cleaned_doc, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
        return hooks_file

    tpl_raw = (PLUGIN_ROOT / "hooks.json").read_text(encoding="utf-8")
    scripts_posix = str(SCRIPTS_DIR).replace("\\\\", "/") + "/"
    rendered = json.loads(
        tpl_raw.replace("${{PLUGIN_ROOT}}/scripts/", scripts_posix).replace("./scripts/", scripts_posix)
    )
    events_map = rendered.get("hooks", rendered) if isinstance(rendered, dict) else {{}}
    for event_name, groups in events_map.items():
        cleaned_events.setdefault(event_name, []).extend(groups)

    hooks_file.parent.mkdir(parents=True, exist_ok=True)
    hooks_file.write_text(json.dumps(cleaned_doc, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    return hooks_file


def clean_all_sdlc_agents(codex_dir: Path) -> None:
    agents_root = codex_dir / "agents"
    if agents_root.is_dir():
        for entry in sorted(agents_root.iterdir()):
            if entry.name.lower().startswith("gzdc-") and entry.name.lower().endswith(".toml"):
                remove_path(entry)


def clean_all_sdlc_skills_and_agents(codex_dir: Path) -> None:
    skills_root = codex_dir / "skills"
    if skills_root.is_dir():
        for entry in sorted(skills_root.iterdir()):
            if entry.name.lower().startswith("gzdc-sdlc"):
                remove_path(entry)
    clean_all_sdlc_agents(codex_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Install or uninstall {dir_name} into Codex.")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--global", dest="is_global", action="store_true", help="Install into ~/.codex (default)")
    scope.add_argument("--project", type=Path, help="Install into <project>/.codex")
    parser.add_argument(
        "--agents-only",
        action="store_true",
        help="Install only agents/*.toml without duplicating skills or hooks (use after `codex plugin add`)",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove {dir_name} skills, agents, and hooks")
    args = parser.parse_args()

    codex_dir = (args.project.resolve() / ".codex") if args.project else (Path.home() / ".codex")

    skill_dirs = sorted(p for p in (PLUGIN_ROOT / "skills").iterdir() if p.is_dir()) if (PLUGIN_ROOT / "skills").is_dir() else []
    agent_files = sorted((PLUGIN_ROOT / "agents").glob("*.toml")) if (PLUGIN_ROOT / "agents").is_dir() else []

    if args.uninstall:
        if args.agents_only:
            clean_all_sdlc_agents(codex_dir)
            print(f"[{manifest_name}] Uninstalled agents from {{codex_dir / 'agents'}}.")
            return
        clean_all_sdlc_skills_and_agents(codex_dir)
        hooks_file = merge_hooks(codex_dir, uninstall=True)
        print(f"[{manifest_name}] Uninstalled skills, agents, and hooks from {{codex_dir}} ({{hooks_file}}).")
        return

    if args.agents_only:
        clean_all_sdlc_agents(codex_dir)
        for afile in agent_files:
            link_or_copy(afile, codex_dir / "agents" / afile.name)
        compileall.compile_dir(str(SCRIPTS_DIR), quiet=1)
        print(f"[{manifest_name}] Installed {{len(agent_files)}} agents into {{codex_dir / 'agents'}} (--agents-only).")
        return

    clean_all_sdlc_skills_and_agents(codex_dir)
    for sdir in skill_dirs:
        link_or_copy(sdir, codex_dir / "skills" / sdir.name)
    for afile in agent_files:
        link_or_copy(afile, codex_dir / "agents" / afile.name)
    hooks_file = merge_hooks(codex_dir, uninstall=False)
    compileall.compile_dir(str(SCRIPTS_DIR), quiet=1)

    print(f"[{manifest_name}] Installed into {{codex_dir}}:")
    print(f"  - {{len(skill_dirs)}} skills  -> {{codex_dir / 'skills'}}")
    print(f"  - {{len(agent_files)}} agents  -> {{codex_dir / 'agents'}}")
    print(f"  - hooks     -> {{hooks_file}}")
    print("Tip: Run `/hooks` once inside Codex CLI to review and trust the newly registered local hooks.")


if __name__ == "__main__":
    main()
'''
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)


def build_usage_rows(role: str, host: str, manifest_name: str) -> str:
    cmd_prefix = (
        "/"
        if host in ("antigravity", "qwen")
        else (f"/{manifest_name}:" if host == "claude" else "$")
    )
    migrate_cmd = get_migrate_slash_cmd(host, manifest_name)
    audit_cmd = "python3 <scripts>/audit-sdlc.py --mode deliverable"
    gate_cmd = "python3 <scripts>/audit-sdlc.py --mode pre-release"

    all_rows = {
        "init": f"| **项目初始化 / 老项目接入** | `{cmd_prefix}gzdc-sdlc-init` | `按 gzdc-sdlc 规范初始化或接入当前项目的 _sdlc 目录` | 自动扫描代码识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问单次一气呵成初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、原型预览本机目录与域名前缀、实际环境与 IP、Scrum 后端；老项目存量 SQL/部署/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单。 |",
        "design": f"| **产品原型与按需流程图先行** | `{cmd_prefix}gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型（命中复杂拓扑时附流程图）` | 维护子项目全功能集成同壳的可读纯 HTML/CSS/JS 原型（SPA 单壳 `index.html` + `pages/*.js` 或多页共享 `shell.js`，禁编译打包 bundle 与孤立无外壳页；情景切换/重置/预设及 `./flow-*.html` 入口按需统一置于真实页面正上方带双重标注的独立顶栏，禁放业务导航），整目录覆盖同步至本机 Web Server 并始终发送统一主入口 `index.html` + 产品内点击路径给 PO（无论改动大小一律先置 `👀 待PO确认` 等确认后再开发）。 |",
        "design_solo": f"| **产品原型与弹性分级确认** | `{cmd_prefix}gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型` | 维护子项目同壳可读纯 HTML/CSS/JS 离线原型（演示辅助控件与默认免出的 `./flow-*.html` 统一隔离于顶部双重标注辅助栏），同步本机 Web Server 并发统一主入口 `index.html` + 点击路径：新页面/复杂改版先置 `👀 待PO确认` 等拍板，局部微调/修 Bug 免打断直通。 |",
        "scrum_lead": f"| **全量预检方案与锁死实施详情派单** | `{cmd_prefix}gzdc-sdlc-scrum` | `PO 要求开始开发当前 sprint，请检查全部 tasks 的实施详情并派单` | 从 `devBranch` 切出/同步 `{{x.y.z}}` 分支，全量检查 `sprint{{x.y.z}}` 全部 Tasks；对 `📝 待TL设计` 或补录裸单拟定原型与方案置为 `👀 待PO确认` 与 PO 拍板，全部锁死（置为 `⚪ 待Dev开发`）后 `git push` 派单。 |",
        "scrum_solo": "| **需求拆单与热上下文直通开发** | 自然语言直通（规则内建） | `开始把当前 sprint 里的待办任务开发完` | 从 `devBranch` 切出 `{x.y.z}` 分支，**免建 `.WorkTree`、免拆波次、免中间排队态打卡**，直接在当前分支热上下文连续完成代码、单测、增量 SQL 与部署验证，一步更新为 `✅ QA通过({env})` / `✅ 已验证({env})`。 |",
        "scrum_dev": f"| **免 `.WorkTree` 同目录聚类并发编码与提测** | 自然语言直通（按需 `{cmd_prefix}gzdc-sdlc-scrum`） | `同步当前版本分支，完成待开发任务自测后置为 🚀 待Ops部署并 git push` | 单条复合命令同步 `{{x.y.z}}` 锁定契约（优先 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`），先短前缀打卡置 `🟡 Dev开发中`；`1~2` 个常规任务组直接在主工作区热上下文一气呵成写完，`>= 3` 个同文件聚类组（或 `2` 个跨端重型组）时加物理硬锁 `_sdlc/.parallel-lock` 同目录并发唤起零重叠 `AllowedFiles` 的 `gzdc-task-coder`，删锁收尾后统一跑 1 次全量测试构建 + `audit-sdlc.py`，置为 `🚀 待Ops部署` 并统一提交推送提测。 |",
        "db_infra": f"| **数据库与部署配置变更** | `{cmd_prefix}gzdc-sdlc-db`<br/>`{cmd_prefix}gzdc-sdlc-infra` | `给订单表加退款状态字段，并更新本地/测试 docker-compose` | 严格保护 `full/` 生产基线，在 `delta/{{x.y.z}}/` 与对应环境目录下规范维护增量脚本。 |",
        "db_infra_solo": "| **DB 双轨、多环境部署与就地验证** | 自然语言直通（规则内建） | `检查 DB 影响并部署到本地/测试环境验证（或经我确认部署 Prd）` | 保护已提交 `full/` 基线，在 `delta/{x.y.z}/` 与扁平化 `deploy/infra/<env>/` 维护脚本；非生产免确认部署并按 `_sdlc/test/` 直连实测（**问题当场直修重验**，一步置 `✅ QA通过({env})`），`prd` 必过 `audit-sdlc.py --mode pre-release` + 用户确认 + 只读冒烟。 |",
        "migrate": f"| **本地 Scrum 迁至 Outline** | `{migrate_cmd}` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |",
        "audit": f"| **提交/提测前秒级交付物自检** | `{audit_cmd}` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | `<50ms` 确定性核查 `manifest.json <-> README.md`、平台锚点对账、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全（免冷启动审计子智能体）。 |",
        "audit_solo": "| **秒级合规与发版门禁自检** | `python3 <scripts>/audit-sdlc.py` | `提交或发版前检查当前项目的 _sdlc 合规性` | `<50ms` 零依赖确定性核查 `manifest.json <-> README.md`、冻结端隔离、Scrum 表格、离线 HTML 原型与 `full/` 基线安全（`deliverable / pre-release / post-archive`），免冷启动审计子智能体。 |",
        "gate": f"| **发版前秒级 Go/No-Go 就绪守门** | `{gate_cmd}` | `部署 Prd 前帮我检查当前版本是否满足 pre-release 条件` | `<50ms` 只读核查活跃 `sprint{{x.y.z}}` 任务均已 `✅ QA通过({{env}})`（支持 `--scrum-stdin` 直接管道校验）、环境编排齐备与 `delta/` 增量脚本命名合规无空文件。 |",
        "ops": f"| **存量数据核查与多环境部署** | 自然语言直通（按需 `{cmd_prefix}gzdc-sdlc-ops`） | `拉取当前版本分支，核查 DB 存量数据影响并自动部署非生产环境（或经 PO 确认部署 Prd）` | 先对比 `delta/{{x.y.z}}/` 与目标库真实存量数据（`dev/test/uat/cs` 免询问自动部署，缺凭证 0 重试置 `⚠️ 待PO裁决` 直报 PO；代码/DDL 报错置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决`；`prd` 需 `pre-release` + `⏳ 待PO批准上线` PO 确认），部署 `{{env}}` 完成后置为 `🔵 待QA验收({{env}})` 交接 `@QA`。 |",
        "qa": f"| **增量审查、实测/冒烟与缺陷建单** | 自然语言直通（按需 `{cmd_prefix}gzdc-sdlc-qa`） | `对已部署至目标环境的 🔵 待QA验收({{env}}) 任务做按单增量审查与业务实测（或对 Prd 变更面做无损只读 Smoke Test）` | 免重跑 `audit-sdlc.py`/本地编译单测、采信 `@Ops` `/health` 探针、无 UI 变更免读原型、同 commit 跨环境晋级免重审：无问题置 `✅ QA通过({{env}})`（全量通过且无待修单时交接 `@Tech-Lead` 汇总汇报）；有问题直接在 `sprint{{x.y.z}}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复` 派回修复、`prd` 置 `⚠️ 待PO裁决` 告警 PO；严重置原任务 `❌ QA未通过({{env}})`，小问题置 `✅ QA通过({{env}})`）。 |",
        "archive": f"| **发版把关与上线归档合流** | `{cmd_prefix}gzdc-sdlc-archive`（终验：`audit-sdlc.py --mode post-archive`） | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{{next}}`，并将 `{{x.y.z}}` 合并回 `devBranch`、打 `{{x.y.z}}` Tag、推送 `refs/tags/{{x.y.z}}` 后删除本地与远端 `{{x.y.z}}` 分支。 |",
        "archive_solo": f"| **正式上线五步收口归档** | `{cmd_prefix}gzdc-sdlc-archive` | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{{next}}`，合并 `{{x.y.z}}` 回 `devBranch` 打 Tag 删分支，并运行 `audit-sdlc.py --mode post-archive` 秒级终验。 |",
    }

    if role == "solo":
        keys = ("init", "design_solo", "scrum_solo", "db_infra_solo", "migrate", "audit_solo", "archive_solo")
    elif role == "tech-lead":
        keys = ("init", "design", "scrum_lead", "migrate", "audit", "archive")
    elif role == "developer":
        keys = ("scrum_dev", "db_infra", "audit")
    elif role == "ops":
        keys = ("ops", "gate")
    else:
        keys = ("qa",)

    return "\n".join(all_rows[k] for k in keys)


def build_install_section(host: str, dir_name: str, manifest_name: str) -> str:
    coexist_tip = (
        "> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；"
        "多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` 版本，避免多角色门禁同时叠加）。"
    )

    if host == "antigravity":
        return f"""## 前置要求

- **Google Antigravity**（`agy` CLI 或 Antigravity App / IDE）
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

{coexist_tip}

## 一键安装

### 从 GitHub 安装

```bash
agy plugin install {REPO_URL}/tree/main/{dir_name}
```

### 从 Gitee 国内镜像安装

```bash
git clone --depth 1 {GITEE_URL} /tmp/jw-ai-plugins && agy plugin install /tmp/jw-ai-plugins/{dir_name} && rm -rf /tmp/jw-ai-plugins
```

### 日常管理命令

```bash
agy plugin list                          # 查看已安装状态
agy plugin disable {manifest_name}       # 临时停用
agy plugin enable {manifest_name}        # 重新启用
agy plugin uninstall {manifest_name}     # 卸载插件
```"""

    if host == "claude":
        return f"""## 前置要求

- **Claude Code**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

{coexist_tip}

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
claude plugin marketplace add jackyaiwu/jw-ai-plugins && claude plugin install {manifest_name}@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
claude plugin marketplace add {GITEE_URL} && claude plugin install {manifest_name}@jw-ai-plugins
```

*(若已在 Claude Code 交互会话中，也可直接输入 `/plugin marketplace add <上方源地址>` 与 `/plugin install {manifest_name}@jw-ai-plugins`。)*

### 日常管理命令

```bash
claude plugin list                           # 查看已安装插件
claude plugin uninstall {manifest_name}      # 卸载插件
```"""

    if host == "codex":
        return f"""## 前置要求

- **OpenAI Codex CLI / Codex Desktop**
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

{coexist_tip}

## 一键安装（无需手工保留源码）

### 从 GitHub 安装

```bash
codex plugin marketplace add jackyaiwu/jw-ai-plugins && codex plugin add {manifest_name}@jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
codex plugin marketplace add {GITEE_URL} && codex plugin add {manifest_name}@jw-ai-plugins
```

### 日常管理命令

```bash
codex plugin list                                       # 查看已安装插件
codex plugin marketplace upgrade                        # 拉取插件最新版本
codex plugin remove {manifest_name}@jw-ai-plugins       # 卸载插件
```

- **可选增强（仅补充安装独立 `.toml` Subagents 至 `~/.codex/agents`，避免与 `codex plugin add` 重复注册 Hooks）**：已通过上方 `codex plugin add` 安装插件时，可在克隆仓库后运行 `python3 {dir_name}/install.py --global --agents-only`（若未使用 `codex plugin add` 而采用纯本地目录手动装配，如 `agent-hub` 托管环境，则运行 `python3 {dir_name}/install.py --global` 一次性同步 skills + agents + hooks 并预编译 `.pyc`）。
- **受保护操作放行说明**：Codex `PreToolUse` 对受保护 `full/` 基线与角色越界默认执行严格 `deny` 拦截；正式上线获批合流 `full/` 时，可在终端以 `GZDC_SDLC_ALLOW_PROTECTED=1 codex` 启动会话。"""

    return f"""## 前置要求

- **Qwen Code**（`qwen` CLI）
- **Python 3.9+**（Hook 脚本仅依赖 Python 标准库，零第三方包依赖）

{coexist_tip}

## 一键安装（自动拷贝至 `~/.qwen/extensions/`，无需保留临时目录）

### 从 GitHub 安装

```bash
git clone --depth 1 {REPO_URL}.git /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/{dir_name} && rm -rf /tmp/jw-ai-plugins
```

### 从 Gitee 国内镜像安装

```bash
git clone --depth 1 {GITEE_URL} /tmp/jw-ai-plugins && qwen extensions install /tmp/jw-ai-plugins/{dir_name} && rm -rf /tmp/jw-ai-plugins
```

### 日常管理命令

```bash
qwen extensions disable {manifest_name}     # 临时停用（加 --scope=workspace 可仅当前工作区停用）
qwen extensions enable {manifest_name}      # 重新启用
qwen extensions uninstall {manifest_name}   # 卸载扩展
```
*(在 Qwen Code 交互界面内也可输入 `/extensions` 或 `/extensions list` 管理已安装扩展。)*"""


def build_host_readme(target_dir: Path, host: str, role: str) -> None:
    hcfg = HOST_CONFIGS[host]
    rcfg = ROLE_CONFIGS[role]
    dir_name, manifest_name, display_name = get_target_names(role, host)

    common_tree = f"""```text
<project-root>/
└── _sdlc/
    ├── README.md                            # 自动渲染视图：项目画像、Git 开发分支、原型目录与域名前缀、子项目矩阵、环境与IP表
    ├── manifest.json                        # 唯一事实源（currentVersion / activeSubprojects / protectedFullPaths / frozenPaths / git / designPreview / environments）
    ├── scrum/                               # 1. 敏捷计划（本地模式如下；Outline 模式仅放唯一一个 _ref.md）
    │   ├── README.md                        # 迭代路线图总表（对应 Outline「迭代管理」）
    │   ├── backlog.md                       # 统一需求池 ({{CODE}}-BL-0001，统一标准 8 列)
    │   ├── sprint0.1.0.md                   # 当前活跃迭代（纯数字 {{x.y.z}}，统一标准 8 列，Task ID 终身锁定）
    │   └── completed/                       # 已上线历史迭代归档
    ├── design/                              # 2. 原型与按需流程图（纯 HTML 兼容 file:// 双击直开）
    │   └── <subproject>/
    │       ├── index.html                   # 1:1 真实产品同壳原型（原型辅助控件与 ./flow-*.html 入口按需统一置于页面正上方独立顶栏）
    │       └── flow-refund.html             # （默认免出，高复杂拓扑按需产出）流程图 HTML（带路由/锚点原位返回 ./index.html#refund）
    ├── deploy/                              # 3. 部署脚本（仅分 db 数据 + infra 基础设施两块）
    │   ├── db/<db_id>/                      # 默认 main/（无库项目不建）：full/ + delta/{{x.y.z}}/
    │   └── infra/
    │       ├── dockerfiles/                 # 跨环境共用镜像构建：<subproject>.Dockerfile
    │       ├── local/                       # （按需）本地环境编排
    │       ├── dev/                         # （按实际拥有环境建，不一定有全套）开发联调环境脚本
    │       ├── test/                        # （按需）测试环境脚本
    │       ├── uat/                         # （按需）UAT 验收环境脚本
    │       └── prd/                         # 生产环境脚本
    └── test/                                # 4. 验收与 E2E 测试唯一目录（初始化默认含 .gitkeep）
```"""

    intro = rcfg["readme_intro"].format(host_display=hcfg["HOST_DISPLAY_NAME"])
    usage_rows = build_usage_rows(role, host, manifest_name)
    install_section = build_install_section(host, dir_name, manifest_name)

    readme = f"""# {display_name} — {hcfg["HOST_DISPLAY_NAME"]} 版 (`{dir_name}` · `{manifest_name}` v{PLUGIN_VERSION})

{intro}

---

## 一、角色职责与硬门禁边界

{load_role_rules_section(role)}

---

## 二、项目 `_sdlc/` 统一四域目录结构

启用插件后（支持全新项目初始化，或存量老项目自动盘点并将存量 SQL/部署脚本/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单；`agent-hub` `.role.*.md` 环境支持 100% 零询问自动初始化），项目根目录仅维护以下极简四域结构：

{common_tree}

> 完整的四层组件参考与端到端实战指南请见 **[`docs/commands-and-architecture.md`]({REPO_URL}/blob/main/docs/commands-and-architecture.md)**。

---

## 三、本角色核心用法（支持「使用命令」与「AI 聊天」）

| 研发动作 | 使用命令（显式调用） | AI 聊天（自然语言对话示例） | AI 会自动执行什么？ |
| :--- | :--- | :--- | :--- |
{usage_rows}

---

## 四、怎样安装？

{install_section}
"""
    (target_dir / "README.md").write_text(readme, encoding="utf-8")


def build_marketplaces(root_dir: Path) -> None:
    claude_plugins = []
    for role in ROLES:
        dir_name, manifest_name, _ = get_target_names(role, "claude")
        claude_plugins.append(
            {
                "name": manifest_name,
                "version": PLUGIN_VERSION,
                "description": get_role_description(role, "claude", manifest_name),
                "source": f"./{dir_name}",
            }
        )

    write_json(
        root_dir / ".claude-plugin" / "marketplace.json",
        {
            "$schema": "https://json.schemastore.org/claude-code-marketplace.json",
            "name": "jw-ai-plugins",
            "version": PLUGIN_VERSION,
            "description": "Multi-subproject SDLC governance and role-isolated (Solo / TechLead / Developer / Ops / QA) plugins for Claude Code.",
            "owner": {
                "name": "jackyaiwu",
            },
            "plugins": claude_plugins,
        },
    )

    codex_plugins = []
    for role in ROLES:
        dir_name, manifest_name, _ = get_target_names(role, "codex")
        codex_plugins.append(
            {
                "name": manifest_name,
                "source": {
                    "source": "local",
                    "path": f"./{dir_name}",
                },
                "policy": {
                    "installation": "AVAILABLE",
                    "authentication": "ON_INSTALL",
                },
                "category": "Developer Tools",
            }
        )

    write_json(
        root_dir / ".agents" / "plugins" / "marketplace.json",
        {
            "name": "jw-ai-plugins",
            "interface": {
                "displayName": "JW AI Plugins",
            },
            "plugins": codex_plugins,
        },
    )


def all_target_pairs() -> list[tuple[str, str]]:
    return [(role, host) for role in ROLES for host in HOSTS]


def generate_into(output_root: Path) -> None:
    for role, host in all_target_pairs():
        rcfg = ROLE_CONFIGS[role]
        dir_name, _, _ = get_target_names(role, host)
        label = f"{dir_name} (host={host}, role={role})"
        tokens = build_token_map(host, role)

        target_dir = output_root / dir_name
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        # Copy and render shared runtime trees (_doc stays in core/ only to avoid 80x generated bloat)
        for subdir in ("assets", "rules", "scripts"):
            copy_and_render_tree(
                CORE_DIR / subdir, target_dir / subdir, tokens, label, role=role
            )

        # For Antigravity (all 5 roles): keep on-disk `rules/AGENTS.md` minimal (<300B activation pointer)
        # while placing the full rendered rules at `scripts/solo_rules.md` (`solo`) or `scripts/bundled_rules.md`
        # (team roles) for dynamic SessionStart injection only when `_sdlc/` or `.role.*.md` is present.
        if host == "antigravity":
            full_rules_path = target_dir / "rules" / "AGENTS.md"
            bundled_name = "solo_rules.md" if role == "solo" else "bundled_rules.md"
            (target_dir / "scripts" / bundled_name).write_text(
                full_rules_path.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            ptr_src_name = "AGENTS.antigravity-solo.md" if role == "solo" else "AGENTS.antigravity-team.md"
            minimal_ptr_raw = (CORE_DIR / "rules" / ptr_src_name).read_text(
                encoding="utf-8"
            )
            full_rules_path.write_text(
                render_placeholders(minimal_ptr_raw, tokens, label),
                encoding="utf-8",
            )

        # Copy and render only the skills assigned to this role
        for skill_name in rcfg["skills"]:
            copy_and_render_tree(
                CORE_DIR / "skills" / skill_name,
                target_dir / "skills" / skill_name,
                tokens,
                label,
                role=role,
            )

        # Compile only the host-specific subagents assigned to this role
        for agent_name in rcfg["agents"]:
            agent_md = CORE_DIR / "agents" / f"{agent_name}.md"
            if role == "solo":
                solo_agent_md = CORE_DIR / "agents" / f"{agent_name}.solo.md"
                if solo_agent_md.is_file():
                    agent_md = solo_agent_md
            build_agent_file(target_dir, host, tokens, agent_md, label)

        # Write host manifests, hooks, installer, and README
        write_host_manifests_and_hooks(target_dir, host, role)
        build_host_readme(target_dir, host, role)

    build_marketplaces(output_root)


def dirs_match(dir_a: Path, dir_b: Path) -> list[str]:
    diffs: list[str] = []
    if not dir_a.exists() or not dir_b.exists():
        return [f"Missing directory: {dir_a} or {dir_b}"]

    cmp = filecmp.dircmp(dir_a, dir_b, ignore=["__pycache__", ".DS_Store"])
    for name in cmp.left_only:
        diffs.append(f"Extra in repo: {dir_a / name}")
    for name in cmp.right_only:
        diffs.append(f"Missing in repo: {dir_a / name}")
    for name in cmp.diff_files:
        diffs.append(f"Out of sync: {dir_a / name}")
    for sub in cmp.common_dirs:
        diffs.extend(dirs_match(dir_a / sub, dir_b / sub))
    return diffs


def expected_target_dir_names() -> set[str]:
    return {get_target_names(role, host)[0] for role, host in all_target_pairs()}


def prune_stale_target_dirs(output_root: Path) -> list[str]:
    expected = expected_target_dir_names()
    removed: list[str] = []
    for entry in sorted(output_root.glob("gzdc-sdlc-*")):
        if entry.is_dir() and entry.name not in expected:
            shutil.rmtree(entry)
            removed.append(entry.name)
    return removed


def check_targets() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        generate_into(tmp_root)
        all_diffs: list[str] = []
        expected = expected_target_dir_names()
        for entry in sorted(REPO_ROOT.glob("gzdc-sdlc-*")):
            if entry.is_dir() and entry.name not in expected:
                all_diffs.append(f"Stale target directory in repo: {entry}")
        for role, host in all_target_pairs():
            dir_name, _, _ = get_target_names(role, host)
            all_diffs.extend(dirs_match(REPO_ROOT / dir_name, tmp_root / dir_name))
        all_diffs.extend(
            dirs_match(REPO_ROOT / ".claude-plugin", tmp_root / ".claude-plugin")
        )
        all_diffs.extend(
            dirs_match(REPO_ROOT / ".agents" / "plugins", tmp_root / ".agents" / "plugins")
        )
        if all_diffs:
            print("Target directories are out of sync with core/gzdc-sdlc/:", file=sys.stderr)
            for d in all_diffs:
                print(f"  - {d}", file=sys.stderr)
            print("Run `python3 scripts/build_targets.py` to regenerate.", file=sys.stderr)
            return 1
    print(f"OK: All {len(all_target_pairs())} target directories match core/gzdc-sdlc/.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build multi-host & multi-role gzdc-sdlc plugin targets.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify generated directories are up-to-date without modifying the workspace.",
    )
    args = parser.parse_args()

    if args.check:
        return check_targets()

    removed = prune_stale_target_dirs(REPO_ROOT)
    for rname in removed:
        print(f"Removed stale target -> {rname}/")
    generate_into(REPO_ROOT)
    for role, host in all_target_pairs():
        dir_name, manifest_name, _ = get_target_names(role, host)
        print(f"Generated [{role:9s} | {host:11s}] -> {dir_name}/ (name={manifest_name})")
    print("Generated [claude marketplace] -> .claude-plugin/marketplace.json")
    print("Generated [codex marketplace]  -> .agents/plugins/marketplace.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
