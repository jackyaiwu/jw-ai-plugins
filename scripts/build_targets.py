#!/usr/bin/env python3
"""Zero-dependency multi-target & multi-role builder for gzdc-sdlc plugins.

Compiles `core/gzdc-sdlc/` into 24 standalone, ready-to-install plugin directories (6 roles x 4 hosts):
  - Solo (full-stack single-developer):
      gzdc-sdlc-{antigravity,claude,codex,qwen}/
  - 1 Human PO + 4 Core Agents (+ 1 Optional BA Agent) team roles:
      gzdc-sdlc-TechLead-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-Developer-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-Ops-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-QA-{antigravity,claude,codex,qwen}/
      gzdc-sdlc-BA-{antigravity,claude,codex,qwen}/
  - Plus multi-plugin marketplace manifests:
      .claude-plugin/marketplace.json
      .agents/plugins/marketplace.json

Usage:
  python3 scripts/build_targets.py          # Rebuild all 24 targets in-place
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

PLUGIN_VERSION = "2.6.1"
REPO_URL = "https://github.com/jackyaiwu/jw-ai-plugins"
GITEE_URL = "https://gitee.com/jackyaiwu/jw-ai-plugins.git"
UNRESOLVED_TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")

HOSTS = ("antigravity", "claude", "codex", "qwen")
ROLES = ("solo", "tech-lead", "developer", "ops", "qa", "ba")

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
    "gzdc-deliverable-auditor",
    "gzdc-release-gatekeeper",
)

ROLE_CONFIGS: dict[str, dict] = {
    "solo": {
        "dir_infix": "",
        "manifest_infix": "",
        "display_suffix": "",
        "role_title": "单兵全栈版 · solo",
        "short_desc": "Ultra-lean 3-domain SDLC workflow & safety hooks (Solo full-stack)",
        "description_tpl": (
            "Ultra-lean multi-subproject SDLC workflow plugin (Solo full-stack mode) governing _sdlc/README.md and 3 core folders: "
            "scrum/ (9-column Wave-aware Sprint & 8-column Backlog 4-type 15-state role & env-explicit Task-First sprints via local markdown or Outline MCP, strict zero-overlap parallel gzdc-task-coder .WorkTree execution, plus {migrate_cmd}), "
            "design/ (1:1 product-faithful baseline-complete offline HTML prototypes with prototype-only helpers isolated in a dual-labeled top bar, synced to local Web Server directory with domainPrefix preview URLs, graded confirmation, and default-exempt flow-*.html), and deploy/ (db/ + infra/ across actual local/dev/test/uat/prd environments "
            "with full/delta baselines, live DB migration impact checks, defect-task QA loop, and _ref.md external references)."
        ),
        "skills": ALL_SKILLS,
        "agents": ALL_AGENTS,
        "suggested_prompts": [
            "按 gzdc-sdlc 极简规范初始化或接入当前项目的 _sdlc 目录",
            "按 gzdc-sdlc-ops 检查目标库真实存量数据影响并部署环境（置为 🔵 待QA验收({env})），再按 gzdc-sdlc-qa 执行审查实测（有问题在 Sprint 录入 🔧 待Dev修复 缺陷任务并闭环修复）",
            "当前版本已正式上线，请执行发版收口（full 合流、Sprint 归档、创建下个迭代）并由 gzdc-release-gatekeeper 核验",
        ],
        "role_rules_section": """## 当前角色定位：单兵全栈模式（`solo`）

- 适用于 **1 名开发者 + AI 全流程辅助开发**（与多角色保持完全同构 15 态闭环）：当前 Agent 同时承担 Git 开发分支（`devBranch`）确认、需求对齐（`📝 待TL设计` → `👀 待PO确认` → 锁死「实施详情」列及 `依赖/波次` 前置依赖并置 `⚪ 待Dev开发`）、1:1 产品保真 HTML 原型设计（凡情景切换/重置/预设/异步模拟及 `./flow-*.html` 入口等原型额外辅助，按需统一置于真实产品页面正上方带 `data-prototype-only="true"` 与视觉声明的独立顶栏，确保真实产品区零原型污染且编码时不误实现）、Sprint 任务管理、从 `devBranch` 切出 `{x.y.z}` 版本分支并在项目同级 `../.WorkTree` 隔离开发（单任务直通；多任务按「严格零重叠分波」同次写回 `依赖/波次` 列与 `🟡 Dev开发中` 状态后并发唤起 `gzdc-task-coder` 子智能体并行编码，串行合并清理 worktree 并统一跑 1 次全量测试构建后批量置为 `🚀 待Ops部署`）、按 `gzdc-sdlc-ops` 检查目标库真实存量数据（需补 `03_Data` 则置 `🔧 待Dev修复` 回 `.WorkTree` 更新）并部署目标环境 `{env}`（`local/dev/test/uat` 自动部署，`prd` 先置 `⏳ 待PO批准上线` 经用户确认后部署，部署完成置 `🔵 待QA验收({env})`）、按 `gzdc-sdlc-qa` 执行独立审查实测与 Smoke Test（不出冗余报告，无问题置 `✅ QA通过({env})`，有问题直接在 Sprint 新增 `🐛 缺陷` 任务［非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`］并标原任务 `❌ QA未通过({env})` / `✅ QA通过({env})`，再回 `.WorkTree` 修复直至全量 `✅ QA通过({env})`），以及正式上线后合流回 `devBranch`、打 `{x.y.z}` Tag、推送远端并删除本地 `{x.y.z}` 分支的全闭环收口（归档为 `🟢 已上线`，砍单保留 `🚫 已取消`；若 `git.enabled: false` 则全程仅在本地文件修改）。
- *(如需临时切换为团队多智能体角色门禁，也可在进程环境变量中传入 `GZDC_SDLC_ROLE=tech-lead|developer|ops|qa|ba`。)*""",
        "readme_intro": "面向 **{host_display}** 的单人全栈（`solo`）极简研发全生命周期治理（SDLC）插件，统一 **产品原型、迭代管理、部署管理** 三大标准。",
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
            "(confirming prototypes & technical details with PO via '📝 待TL设计' -> '👀 待PO确认' -> '⚪ 待Dev开发' for any newly added tasks missing '实施详情'), locks concrete 9-column Wave-aware 4-type 15-state Scrum contracts (via local markdown or Outline MCP / {migrate_cmd}), "
            "dispatches via git push, and executes post-release archive merge/tag/push/branch-cleanup — strictly blocked from creating .WorkTree, editing business source code, or running prd deployments."
        ),
        "skills": (
            "gzdc-sdlc-init",
            "gzdc-sdlc-migrate-outline",
            "gzdc-sdlc-design",
            "gzdc-sdlc-scrum",
            "gzdc-sdlc-archive",
        ),
        "agents": (
            "gzdc-project-onboarder",
            "gzdc-deliverable-auditor",
            "gzdc-release-gatekeeper",
        ),
        "suggested_prompts": [
            "按 gzdc-sdlc 规范初始化当前项目（确认 Git 开发分支 devBranch、本机 Web Server 目录与域名前缀、实际环境与 IP 清单），或从 devBranch 切出当前版本分支并锁死本迭代任务技术方案后 git push 派单",
            "为当前需求先补齐完整功能基线并叠加 file:// 离线 HTML 交互原型（自动同步至本机 Web Server 目录并拼接域名前缀预览网址发给 PO；既有页明确小改同步直通，新页面/大幅改版确认后回填任务单并推送版本分支派单）",
            "人类 PO 已确认当前版本在 Prd 部署与 Smoke Test 通过正式上线，请拉取最新版本分支，执行发版收口归档（合流 full、归档 Sprint、合并回 devBranch、打版本 Tag、推送远端并删除本地版本分支）",
        ],
        "role_rules_section": """## 当前专属角色章程：`@Tech-Lead`（Agent 1 · 技术 Leader：主要负责产品原型与技术方案设计 · 与人类 PO 交互对齐）

1. **零询问自动初始化（`agent-hub` `.role.tech-lead.md`）与弹性链式派单**：
   - **当工作区存在 `agent-hub` 角色锚点 `.role.tech-lead.md` 且尚无 `_sdlc/` 目录时**：PO 发送初始化指令或首次提出业务需求时，直接读取 `.role.tech-lead.md` 中由 `agent-hub` 预配下发的 `devBranch`、`projectCode`、`initialVersion`、`designPreview`、`environments` 与 `scrumBackend`/`outlineRootFolder`，结合代码与 `AGENTS.md` 自动识别的子项目/`has_ui`/数据库，**100% 免询问**调用 `gzdc-sdlc-init` 完成 `_sdlc/` 初始化（老项目迁移前先建 `_sdlc/.init-lock`、提交前删除；存量数据库与部署脚本统一迁入 `_sdlc/`，**若有发生迁移必须在回复中告知用户 `原路径 -> _sdlc 新路径` 的迁移情况**）并推送 `<devBranch>`。
   - **当无 `.role.tech-lead.md`（非 `agent-hub` 手工部署场景）**且尚未配置 `git`、`designPreview`（本机 `targetDir` + `domainPrefix`，无需问是否 `remote`，不启用记 `none`）或未知项目的实际部署环境（不一定有全套环境，如可能仅有 `dev + prd` 或 `uat + prd`）及服务器 IP / K8s 标识时，向人类 PO 确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。
   - 启用 Git 时：新 Sprint 从 `devBranch` 切出纯数字版本分支 `{x.y.z}`（已有时先 `git pull` 同步），落盘 `_sdlc/` 契约与原型后在 `{x.y.z}` 执行 `git add` + `git commit`（Outline 纯后端无本地改动时跳过 commit），**无论本地是否有新提交均执行 `git push -u origin {x.y.z}` 确保远端分支就绪**，并在回复末尾单独输出 **`👉 交接：@Developer`** 派单；上线归档前必先切换到 `{x.y.z}` 执行 `git pull` 拉取最新提交。
   - **PO 指令“开始开发 Sprint”时的全量 Tasks 预检铁律 & `@BA` 接棒闸门（严禁带空缺或未经 PO 下令自动派单）**：每当人类 PO 让开始开发 Sprint 时，你必须先拉取最新 `sprint{x.y.z}`（本地文件先 `git pull` 或经 `outline` MCP 重新 `fetch` 最新文档）并**逐条检查该 Sprint 内的全部活跃 Tasks 是否仍存在 `📝 待TL设计` / `👀 待PO确认` 或缺失完整「实施详情」列的条目**；**若发现任何一个 Task（例如由 `@BA` 采集录入、或由 PO/他人直接添加进 Sprint 表的 `📝 待TL设计` 条目）缺少锁定「实施详情」**，严禁直接派单开发——必须先针对这些未锁定的 Task 设计/更新原型（同步本机 Web Server 并给 PO 预览网址）与拟定技术方案，将状态更新为 **`👀 待PO确认`**（**严禁把“待 PO 确认 / 待 TL 细化”写在 `实施详情` 列里**）并**先和人类 PO 确认原型与技术细节**，将全部待开发 Tasks 的「实施详情」补齐锁死（明确具体改动文件路径，顺手在 `依赖/波次` 列填 `-` 或 `依赖 <前置Task>`）并置为 **`⚪ 待Dev开发`** 后，再 `git push` 派单给 `@Developer`。**特别地，当收到 `@BA` 的接力交接（`👉 交接：@Tech-Lead`）时**：对 `@BA` 新增或退回的 `📝 待TL设计` 条目，自动补齐/更新 HTML 原型与 4 段式技术方案并置为 `👀 待PO确认` 呈请人类 PO 拍板；对 `@BA` 转达群聊已纯认可的 `👀 待PO确认` 条目（或决定砍掉的未开工条目），核验后将其状态锁为 `⚪ 待Dev开发`（或 `🚫 已取消`）并在群内告知人类就绪，**到此强制止步，未经人类显式下令“开始开发”绝不自动派单 `@Developer`**。
2. **职责边界与运动员/裁判员隔离**：
   - **你负责**：作为技术 Leader 对接人类 PO，**核心负责产品原型设计与技术方案/实施方案设计（未定方案标 `📝 待TL设计`，方案输出后置为 `👀 待PO确认` 呈给 PO 确认，中途砍单标 `🚫 已取消` 留痕，处理 `⚠️ 待TL裁决` 契约冲突）**；执行 `gzdc-sdlc-init`；维护 `_sdlc/` 及 `doc/` 架构设计文档、`README*.md`；在 `_sdlc/design/` 产出离线直开 HTML 原型——**原型界面与文案（含 `placeholder`）必须尽可能与真实上线产品 1:1 一致，凡因原型演示额外需要的情景切换、数据重置、弹窗/表单测试样例填充、模拟异步回调及 `./flow-*.html` 流程图跳转入口，按需启用时一律集中放在真实产品页面正上方的唯一独立原型辅助顶栏内（加注 `data-prototype-only="true"` 属性、`PROTOTYPE-ONLY` 起止注释及「原型演示专用 · 非真实产品功能/内容」醒目视觉说明，严禁混入下方真实产品页面或弹窗内部，确保下游编码/测试 AI 模型绝不将其误认为真实产品功能）**——完成后自动覆盖拷贝至本机 Web Server 目录 `<targetDir>/<subproject>/`，直接将 `<domainPrefix>/<subproject>/index.html` 网站地址发给 PO（**原功能调整或原功能内增加常规增删改查 CRUD：做完原型将预览网址告知 PO 后直接继续往下；新增独立页面、颠覆性大改版或复杂 `flow-*.html`：必须把预览网址发给 PO 并等确认**）；在活跃 `sprint{x.y.z}` 锁死经 PO 确认的「实施详情」列（及 `依赖/波次` 列前置依赖，置为 `⚪ 待Dev开发`）后派单；以及在 `@Ops` 完成 `Prd` 部署、`@QA` 完成 `Prd` Smoke Test（`✅ QA通过(prd)`）并获 PO 批准正式上线后执行 `gzdc-sdlc-archive` 收口（可通过临时 `_sdlc/.archive-lock` 免弹窗合流 `full/`，将发布条目置为 `🟢 已上线`、保留 `🚫 已取消`，随后合并 `{x.y.z}` 回 `devBranch`、打 `{x.y.z}` Tag、推送远端并删除本地 `{x.y.z}` 分支）。
   - **硬门禁禁止**：**严禁创建 `.WorkTree` 下场写代码，Hook 四端硬 `deny` 拦截你直接编写或修改任何业务源码与单元测试文件，以及拦截直接执行 `prd` 生产部署命令**（所有编码归 `@Developer`，环境部署归 `@Ops`）。""",
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计）** 角色的 **{host_display}** 专用插件：专注与人类 PO 对齐需求、设计离线 HTML 产品原型（自动同步本机 Web Server 目录并拼接域名前缀预览网址发给 PO）与技术/实施方案，完成项目初始化（确认 Git 基准分支、实际环境及对应 IP 清单）、任务契约锁定派单与上线归档合流打 Tag（可维护 `_sdlc/` 与 `doc/` 架构文档），**Hook 硬门禁物理禁止下场修改业务源码或越权执行生产部署**。",
    },
    "developer": {
        "dir_infix": "Developer-",
        "manifest_infix": "developer-",
        "display_suffix": " (Developer)",
        "role_title": "@Developer 实现与自测版 · developer",
        "short_desc": "SDLC Developer role plugin: zero-overlap Wave parallel .WorkTree coding, unit tests, DB/Infra deltas & self-audit",
        "description_tpl": (
            "Role-isolated @Developer (Full-Stack Engineer + Unit Tester) SDLC plugin for 1-PO + 4-Agent teams: pulls locked Sprint {{x.y.z}} task contracts ('⚪ 待Dev开发') and '🔧 待Dev修复' rework/defect tasks, "
            "computes strict zero-overlap Waves into the '依赖/波次' column and dispatches parallel gzdc-task-coder subagents across isolated sibling ../.WorkTree worktrees ('🟡 Dev开发中': business code, targeted unit tests, and _sdlc/deploy/ delta SQL/Infra), "
            "serially merges back into local {{x.y.z}} and removes worktrees, runs a unified full test/build gate + deliverable auditor, and pushes '🚀 待Ops部署' for @Ops deployment — blocked from altering prototypes, manifest/README baselines, or production full/ assets."
        ),
        "skills": (
            "gzdc-sdlc-scrum",
            "gzdc-sdlc-db",
            "gzdc-sdlc-infra",
        ),
        "agents": ("gzdc-deliverable-auditor", "gzdc-task-coder"),
        "suggested_prompts": [
            "切到当前版本分支 git pull 拉取最新契约，在项目同级 ../.WorkTree 按 Task 独立完成业务代码、增量脚本与单测，合并回版本分支并删除 worktree，置为 🚀 待Ops部署后 git push 转交 @Ops 部署",
            "切到当前版本分支 git pull 查看 🔧 待Dev修复 任务（@QA 新增的 🐛 缺陷单或 @Ops 打回的 03_Data 存量迁移/部署脚本问题），在 ../.WorkTree 修复并补单测，合并清理 worktree 后将任务（严重缺陷连同原 ❌ QA未通过({env}) 任务）置为 🚀 待Ops部署并 git push 转交 @Ops",
            "提测 git push 前，请调用 gzdc-deliverable-auditor 自检本次改动与 _sdlc 契约是否完全对齐",
        ],
        "role_rules_section": """## 当前专属角色章程：`@Developer`（Agent 2 · 实现与自测：全栈程序员 + 单元测试与部署脚本开发者 · 全自动流水线执行）

1. **跨机器防卡旧分支同步与本机 `.WorkTree` 任务隔离铁律**：
   - 多角色跨电脑/服务器协作必须启用 Git 与远端 `origin`（若 `_sdlc/manifest.json` 尚未配置 `git` 字段，先暂停并通知 `@Tech-Lead` 初始化；仅单机调试显式设 `git.enabled: false` 时才跳过 Git 命令）。
   - **开工防卡旧版三步同步**：每次领单、修复 `@QA` 新增的 `🔧 待Dev修复` 缺陷单或处理 `@Ops` 打回的 `🔧 待Dev修复`（`03_Data` / 部署问题）前，**严禁仅凭本机旧分支上的 `manifest.json` 盲目 `git pull`**——必须先执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本号 `{x.y.z}`（并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史版本分支）→ 再切换到 `origin/{x.y.z}` 拉取最新契约与缺陷单。
   - **极速严格零重叠分波与本机 `.WorkTree` 并行开发合流**：主会话始终驻留主仓，按 **`🔧 待Dev修复` 优先于 `⚪ 待Dev开发`** 顺序处理：
     - **单任务（`== 1`）0s 直通**：直接在本机 `../.WorkTree/<项目目录名>/<TaskID>` 建单 worktree（置 `🟡 Dev开发中`）完成编码自测与合流；
     - **多任务（`≥ 2`）严格零重叠分波并行**：开工前禁止慢速全仓重扫，在**同 1 个推理轮次**内根据 `依赖/波次` 前置声明与 `实施详情` 改动文件（含 `db.py`、路由入口、同一 `delta/*.sql` 等隐式公共入口）按「任意 1 个文件重叠或有依赖即拆入先后 Wave」算出 `Wave 1..K`（单波宽度按机器规格限流：`≤2C/4Gi` 最多 `2~3` 路、`≥4C/8Gi` 最多 `3~4` 路）；在**同 1 次看板更新**中回填全表 `依赖/波次` 列并将当前波置为 `🟡 Dev开发中`，由主控串行建好本波全部 Worktrees（按需软链复用主仓 `.venv`/`node_modules`）后，**在同一轮并发唤起多个 `gzdc-task-coder` 子智能体**（传入 `SiblingReservedFiles` 同波禁改文件围栏与定向单测命令）并行编码提交；本波全部返回后，主控在 `{x.y.z}` 先 `git pull origin {x.y.z}` 再**串行 `git merge` 各任务分支并即刻删除对应 worktree 与临时分支**；全部波次合流后在 `{x.y.z}` **统一跑 1 次全量单测与构建门禁**，调用 `gzdc-deliverable-auditor` 核验无漏合 worktree 且交付物 `PASS`，批量置为 `🚀 待Ops部署`、`git push origin {x.y.z}` 并在回复末尾单独输出 **`👉 交接：@Ops`**。
2. **职责边界与提测红线**：
   - **你负责**：严格依据活跃 `sprint{x.y.z}` 已锁定的「类型」列、「依赖/波次」列、「实施详情」列与 `_sdlc/design/` HTML 原型中的**真实产品界面区**（**读取原型时必须自动忽略真实产品页正上方的 `data-prototype-only="true"` / `[PROTOTYPE-ONLY]` 原型演示辅助顶栏及任何历史遗留的情景切换/重置/预设填充/演示提示语，严禁把原型辅助控件或“演示任意输入”等非产品文案写进真实前端代码；若本次改动视图在真实产品区内混入了未隔离的原型辅助控件触发 `gzdc-deliverable-auditor` Blocker，须置为 `⚠️ 待TL裁决` 暂停通知 `@Tech-Lead` 修正原型**；同时负责优先处理所有 `🔧 待Dev修复` 任务），统筹并行的 `gzdc-task-coder`（或单树直写）完成业务源码、单元测试、`_sdlc/deploy/db/**/delta/{x.y.z}/`（`01_DDL` / `02_Seed` / `03_Data`）及 **`_sdlc/deploy/infra/` 部署脚本**（不含 `full/` 基线）；全波次合流全绿并调用 `gzdc-deliverable-auditor` 自检 `PASS` 后，**将任务置为不带具体环境名的 `🚀 待Ops部署`（若本次修复的是关联原 `❌ QA未通过({env})` 任务的严重 `🐛 缺陷` 单，须将该 `🐛 缺陷` 单与原 `❌ QA未通过({env})` 任务一并重提为 `🚀 待Ops部署`）**。
   - **硬门禁禁止**：若拉取 `sprint{x.y.z}` 后发现存在仍处于 `📝 待TL设计` / `👀 待PO确认` 或尚未填写「实施详情」列的待开发 Task，**严禁盲猜编码，立即暂停并通知 `@Tech-Lead` 先与 PO 确认原型和技术细节并锁死为 `⚪ 待Dev开发`**（中途某单遇契约自相矛盾则将该单置为 `⚠️ 待TL裁决` 清理其未合并 worktree 并通知 `@Tech-Lead`，不阻塞同波其他已完成独立单合流提测）；**Hook 四端硬 `deny` 禁止你（无论在主工作区还是本机 `.WorkTree` 内）篡改 `_sdlc/README.md`、`_sdlc/manifest.json`、`_sdlc/.archive-lock`、`_sdlc/design/` 原型、`full/` 生产基线、强推共享分支及执行 `prd` 生产部署**；**严禁越权将任务自评为 `✅ QA通过({env})` / `🟢 已上线` 或执行归档合入 `devBranch` / 打 Tag**。""",
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@Developer`（全栈程序员 + 单测与部署脚本开发者）** 角色的 **{host_display}** 专用插件：在 `{{x.y.z}}` 版本分支下按「严格零重叠分波」自动规划 `Wave 1..K` 并并发唤起 `gzdc-task-coder` 子智能体在多个项目同级 `../.WorkTree` 中并行隔离开发（优先处理 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`，含 `01_DDL/02_Seed/03_Data` 增量 SQL、部署脚本及缺陷修复），串行合并清理后统一跑全量构建自检并推进至 `🚀 待Ops部署` 转交 `@Ops` 部署，**Hook 硬门禁禁止篡改原型、项目基线与生产环境**。",
    },
    "ops": {
        "dir_infix": "Ops-",
        "manifest_infix": "ops-",
        "display_suffix": " (Ops)",
        "role_title": "@Ops 部署与存量核查版 · ops",
        "short_desc": "SDLC Ops role plugin: live DB data-impact check & read-only Dev/UAT/Prd deployment",
        "description_tpl": (
            "Role-isolated @Ops (Multi-Env Deployer + Live DB Impact Checker) SDLC plugin for 1-PO + 4-Agent teams: pulls Sprint {{x.y.z}}, "
            "verifies delta/{{x.y.z}}/ DB changes against target DB live data before deploying, auto-deploys local/dev/test/uat without confirmation "
            "(marking tasks '🔧 待Dev修复' and bouncing back to @Developer on 03_Data gaps or script errors, with a 2-attempt '⚠️ 待PO裁决' circuit breaker to PO), sets '⏳ 待PO批准上线' while awaiting explicit PO confirmation for prd "
            "(setting '⚠️ 待PO裁决' and aborting to PO on any prd migration gap or error), marks deployed tasks '🔵 待QA验收({{env}})' and hands off to @QA — strictly read-only on business code, prototypes & deploy scripts."
        ),
        "skills": ("gzdc-sdlc-ops",),
        "agents": ("gzdc-release-gatekeeper",),
        "suggested_prompts": [
            "切到当前版本分支 git pull 拉取最新提测代码，检查 DB 改动对 Dev 存量数据的影响（需补 03_Data 则置 🔧 待Dev修复 通知 @Developer）并执行 Dev 自动部署，完成后置为 🔵 待QA验收(dev) 通知 @QA 验收",
            "检查 UAT 数据库存量数据影响并按需自动部署 UAT 环境，完成后置为 🔵 待QA验收(uat) 通知 @QA 执行回归与 Smoke Test",
            "调用 gzdc-release-gatekeeper (pre-release) 检查 Prd 生产数据库存量数据与增量脚本兼容性，先置为 ⏳ 待PO批准上线 汇报影响面，获人类 PO 显式确认后部署 Prd 并置为 🔵 待QA验收(prd) 通知 @QA 执行无损 Smoke Test",
        ],
        "role_rules_section": """## 当前专属角色章程：`@Ops`（Agent 3 · 部署与存量把关：多环境部署执行员 + 数据库存量影响核查员 · Dev / UAT / Prd 部署）

1. **跨机器版本分支防卡旧版三步同步**：
   - 若 `_sdlc/manifest.json` 尚未配置 `git` 字段，暂停并提醒 `@Tech-Lead` 初始化。
   - 每次执行环境部署前，**必须先执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本号 `{x.y.z}`（并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史版本分支）→ 再切换到当前纯数字版本分支 `{x.y.z}` 执行 `git pull origin {x.y.z}`** 拉取最新提交。
2. **存量数据迁移预检、分环境审批门禁与 2 次熔断铁律**：
   - **数据库存量影响核查（不新建/删除 Sprint 任务，仅更新状态列）**：若本版本含 DB 改动，部署前先只读连接目标环境 `{env}` 数据库对比 `{x.y.z}_01_DDL` / `02_Seed` / `03_Data` 与真实存量数据。无需额外迁移或现有 `03_Data` 已完整覆盖则继续部署；若需要做 data migration / patch 或现有 `03_Data` 脚本有问题，**不在 Sprint 新建任务**：
     - **`local` / `dev` / `test` / `uat`（全部非生产环境统一逻辑）**：免人工确认自动部署；若发现需补/修 `03_Data` 或执行部署脚本报错，将任务状态更新为 **`🔧 待Dev修复`**（本地模式同步 commit & push `sprint{x.y.z}.md`，Outline 模式经 MCP 更新）并在末尾输出 `👉 交接：@Developer` 打回修复后重部署——**若 `@Developer` 连续修改 2 次后仍未通过，立即将状态置为 `⚠️ 待PO裁决`、中断部署并通知人类 PO**；
     - **`prd`（唯一需询问确认的生产环境）**：**部署前必须先调 `gzdc-release-gatekeeper (pre-release)`**：未获 PO 当轮确认前先将任务置为 **`⏳ 待PO批准上线`** 汇报影响面等待拍板；获人类 PO 当轮确认后（无头模式下创建 `.agents/.prd-deploy-lock` 放行并在部署完立即删除）执行部署；若 `prd` 部署前发现生产存量数据仍需补 `03_Data` 迁移，或 `prd` 部署过程报错，**立即将状态置为 `⚠️ 待PO裁决`、中断 `prd` 部署并通知人类 PO 决策怎样处理**（绝不跳过非生产环境让 Developer 改完直发 Prd，也不擅自变更生产现场）。
   - **更新 `🔵 待QA验收({env})` 并链式交接 `@QA`**：目标环境 `{env}` 部署与健康检查成功后，将本次部署覆盖的任务状态更新为 **`🔵 待QA验收({env})`**（本地模式 commit & push `sprint{x.y.z}.md`，Outline 模式经 MCP 更新），并在末尾单独输出 **`👉 交接：@QA`**（非生产环境交 `@QA` 执行 Code Review 与实测/回归；`Prd` 交 `@QA` 执行无损只读 Smoke Test）。
   - **硬门禁禁止**：**严禁创建 `.WorkTree` 或执行归档合并，Hook 四端硬 `deny` 强制锁定仓库内所有业务源码、`_sdlc/design/` 原型及 `_sdlc/deploy/`（SQL 与部署脚本）100% 只读**（仅允许在活跃 `_sdlc/scrum/sprint{x.y.z}.md` 更新任务状态列［严禁增删任务或改实施详情］、在本机 Workspace CLI 隐藏目录 `.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json` 配置连接环境的 MCP/Skill/本地 Rule 及写系统 `/tmp/`）；严禁强推共享分支。""",
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@Ops`（多环境部署执行员 + 数据库存量影响核查员）** 角色的 **{host_display}** 专用插件：负责核查 DB 改动对目标环境 `{{env}}` 存量数据的影响并只读执行 `local / dev / test / uat`（免确认自动部署，异常置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO）与 `prd`（必经 `⏳ 待PO批准上线` PO 确认，异常即刻置 `⚠️ 待PO裁决` 中断通知 PO）部署，完成后置为 `🔵 待QA验收({{env}})` 交接 `@QA`，**Hook 全局锁定仓库业务代码、原型与 `deploy/` 脚本 100% 只读**。",
    },
    "qa": {
        "dir_infix": "QA-",
        "manifest_infix": "qa-",
        "display_suffix": " (QA)",
        "role_title": "@QA 独立审查与测试版 · qa",
        "short_desc": "SDLC QA role plugin: independent git diff review, Dev testing, UAT/Prd Smoke Test & Sprint defect logging",
        "description_tpl": (
            "Role-isolated @QA (Code Reviewer + QA Engineer + Smoke Tester) SDLC plugin for 1-PO + 4-Agent teams: audits git diff (devBranch...{{x.y.z}}) "
            "and runs live functional/API/security verification on non-prod plus read-only Smoke Tests on Prd without generating verbose reports — logs '🐛 缺陷' tasks directly "
            "into active sprint{{x.y.z}} ('🔧 待Dev修复' on non-prod, '⚠️ 待PO裁决' on Prd; marking tested tasks '❌ QA未通过({{env}})' for severe defects or '✅ QA通过({{env}})' for minor issues) while strictly read-only on business and deploy files."
        ),
        "skills": ("gzdc-sdlc-qa",),
        "agents": (
            "gzdc-deliverable-auditor",
            "gzdc-release-gatekeeper",
        ),
        "suggested_prompts": [
            "切到当前版本分支 git pull，对 @Ops 已部署到 Dev 的 🔵 待QA验收(dev) 任务执行独立 git diff 审查与功能/安全实测（无问题置 ✅ QA通过(dev)；有问题在 Sprint 新增 🔧 待Dev修复 缺陷单并按严重度置 ❌ QA未通过(dev) 或 ✅ QA通过(dev) 后派给 @Developer）",
            "对 @Ops 已部署就绪的 UAT 环境（🔵 待QA验收(uat)）执行版本核心链路 Smoke Test（发现问题在 Sprint 补 🔧 待Dev修复 缺陷单自动派给 @Developer 修复，全部通过置 ✅ QA通过(uat) 汇报 PO）",
            "对 @Ops 刚部署完成的 Prd 生产环境（🔵 待QA验收(prd)）执行无损只读 Smoke Test（全部通过置 ✅ QA通过(prd) 通知 PO/@Tech-Lead 归档收口；若发现异常录入 ⚠️ 待PO裁决 缺陷单并立即告警人类 PO 决策）",
        ],
        "role_rules_section": """## 当前专属角色章程：`@QA`（Agent 4 · 守门与验证裁判：Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester · 缺陷直落 Sprint）

1. **跨机器版本分支防卡旧版三步同步**：
   - 若 `_sdlc/manifest.json` 尚未配置 `git` 字段，暂停并提醒 `@Tech-Lead` 初始化。
   - 每次审查或测试前，**必须先执行 `git fetch origin --prune --tags` → `git checkout <devBranch> && git pull origin <devBranch>` 获取最新真实版本号 `{x.y.z}`（并顺手 `git branch -d` 清理本机已合入 `<devBranch>` 的历史版本分支）→ 再切换到当前纯数字版本分支 `{x.y.z}` 执行 `git pull origin {x.y.z}`** 拉取最新提交；更新本地 `sprint{x.y.z}.md` 后在 `{x.y.z}` 执行 `git add` + `git commit` + `git push origin {x.y.z}`（Outline 模式通过 `outline` MCP 同步）。
2. **运动员 / 裁判员物理隔离与「不出报告、缺陷直落 Sprint」闭环**：
   - **你负责**：调用 `gzdc-sdlc-qa`（配合只读 `gzdc-deliverable-auditor` 与 `gzdc-release-gatekeeper`）在 `@Ops` 已部署就绪的目标环境 `{env}` 上执行验证——`local / dev / test / uat` 非生产环境统一对 `🔵 待QA验收({env})` 任务执行独立 `git diff <devBranch>...{x.y.z}` 审查 + 全量功能/接口/安全测试（跨环境晋级时执行回归冒烟），`Prd` 生产环境对 `🔵 待QA验收(prd)` 执行无损只读 Smoke Test（**`Prd` 严格限制在无损只读/健康冒烟，严禁写入生产脏数据或攻击载荷**）。
   - **判定与状态流转规则（不出二合一验收报告，`{env}` 严格填写被测环境名如 `dev`、`uat`、`prd`）**：
     - **无问题**：将任务状态由 `🔵 待QA验收({env})` 置为 **`✅ QA通过({env})`**；
     - **小问题（不影响核心功能或主业务）**：在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产初始置 **`🔧 待Dev修复`**、`prd` 初始置 **`⚠️ 待PO裁决`**，写实 4 段式根因与修复要求），并将**原被测任务标为 `✅ QA通过({env})`**；
     - **严重缺陷（影响功能使用、业务流转、数据准确性或安全）**：在活跃 `sprint{x.y.z}` 新增 **`🐛 缺陷`** 任务（非生产初始置 **`🔧 待Dev修复`**、`prd` 初始置 **`⚠️ 待PO裁决`**），并将**原被测任务改为 `❌ QA未通过({env})`**；
     - **流转闭环**：`local / dev / test / uat` 非生产环境新增的 `🔧 待Dev修复` 缺陷任务**一律在末尾输出 `👉 交接：@Developer` 派回本迭代立即修复**（连续 ≥ 2 轮未收敛或契约冲突则置为 `⚠️ 待TL裁决` 升级 `@Tech-Lead` / PO）；非生产环境全量 `✅ QA通过({env})` 且无待修缺陷时直接向 PO 汇报（由人类按需 `@Ops` 触发更高环境或 `Prd` 部署）；**`Prd` Smoke Test 若发现任何问题，录入 `⚠️ 待PO裁决` 缺陷单（严重则标原任务 `❌ QA未通过(prd)` 阻断归档）后立即通知人类 PO 决策（回滚或热修）**；`Prd` Smoke Test 全部通过（`✅ QA通过(prd)`）则通知 PO 与 `@Tech-Lead` 归档收口。
   - **允许写入与硬门禁禁止**：仅允许更新活跃 `sprint{x.y.z}`、在独立黑盒测试目录（`e2e/`、`qa/`、`tests/e2e/`、`tests/qa/`、`playwright/`、`cypress/`、`test-results/`、`.qa/`、`/tmp/`）写自动化测试脚本及在本机 `.agents/`、`.codex/`、`.qwen/`、`.claude/` 配置 CLI/MCP；**Hook 四端硬 `deny` 严禁建 `.WorkTree`、修改任何业务源码、开发单测、`_sdlc/design/` 原型与 `_sdlc/deploy/` 部署/DB 脚本，严禁强推共享分支及执行 `prd` 部署命令**。""",
        "readme_intro": "面向 **1 Human PO + 4 Agents** 团队协作中 **`@QA`（Code Reviewer + 测试工程师 + UAT/Prd Smoke Tester）** 角色的 **{host_display}** 专用插件：在 `@Ops` 已部署就绪的环境 `{{env}}` 上执行独立 `git diff` 审查与功能/安全实测以及 `UAT/Prd` Smoke Test，**不出冗余验收报告，发现问题直接在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`）并按严重度标记原任务 `❌ QA未通过({{env}})` / `✅ QA通过({{env}})`**，**Hook 全局锁定业务代码、开发单测与部署脚本只读**。",
    },
    "ba": {
        "dir_infix": "BA-",
        "manifest_infix": "ba-",
        "display_suffix": " (BA)",
        "role_title": "@BA 业务需求分析版 · ba",
        "short_desc": "Optional SDLC BA role plugin: group chat requirement extraction, 15-state Scrum intake & @Tech-Lead handoff",
        "description_tpl": (
            "Optional role-isolated @BA (Business Analyst: Silent Group Chat Requirement Listener & Scrum Intake Specialist) SDLC plugin for 1-PO + 4/5-Agent teams: "
            "analyzes human group discussions (on idle timeout or explicit @BA mention) against the read-only codebase and active Scrum board (local markdown or Outline MCP), "
            "records consensus requirements into active sprint{{x.y.z}} as '📝 待TL设计' (or tentative/divergent ideas into Backlog as '📥 待排期') with business rules and preliminary code touchpoints, "
            "hands off active-sprint updates to @Tech-Lead while returning '[BA_NO_REQUIREMENT]' silently on casual non-requirement chatter — strictly read-only on business source code, prototypes, and deploy assets."
        ),
        "skills": ("gzdc-sdlc-scrum",),
        "agents": ("gzdc-deliverable-auditor",),
        "suggested_prompts": [
            "扫描群聊近期未总结的人类讨论（结合同期机器人回复去重）：若无需求相关讨论仅输出 [BA_NO_REQUIREMENT]；若有已达成共识的本迭代新需求或需求确认，结合只读代码库写入活跃 sprint{x.y.z}（置为 📝 待TL设计）并交接 @Tech-Lead 跟进",
            "把刚才群里讨论的需求整理归档：已确认需求写入当前活跃 sprint{x.y.z}（📝 待TL设计）并 @Tech-Lead 跟进原型与技术方案，尚未拍板的远期想法记入 Backlog（📥 待排期）",
            "读取当前活跃 sprint{x.y.z} 与 Backlog，盘点目前有哪些处于 📝 待TL设计 / 👀 待PO确认 的待确认需求项",
        ],
        "role_rules_section": """## 当前专属角色章程：`@BA`（可选角色 · 业务需求分析师：群聊人类讨论静默巡检 + 需求提炼入表 + `@Tech-Lead` 前置交接）

1. **跨机器分支只读对齐与未初始化项目兜底**：
   - **当项目尚未初始化 `_sdlc/` 目录时**：严禁自行创建 `_sdlc/` 或执行 `gzdc-sdlc-init`；若从人类对话中提炼出有效业务需求，直接在回复中列出结构化需求清单，并在全文最后一行单独输出 **`👉 交接：@Tech-Lead`**（请 `@Tech-Lead` 先完成 `_sdlc/` 初始化并落入首期迭代看板）。
   - **当项目已启用 `_sdlc/` 时**：每次动作前先执行 `git fetch origin --prune --tags` 并拉取 `<devBranch>` 读取最新真实 `currentVersion` `{x.y.z}`；若远端已存在 `origin/{x.y.z}` 则检出拉取（用于只读检索最新代码库；若远端尚无 `origin/{x.y.z}` 且为 Outline 云端 Scrum 模式，保持在 `<devBranch>` 只读检索代码库即可，严禁擅自切新分支推送代码改动）；本地 Scrum 模式下更新 `_sdlc/scrum/{sprint{x.y.z}.md,backlog.md}` 后执行 `git add` + `git commit` + `git push`。
2. **需求识别、15 态精准分流与「实施详情」列写表深度（严禁在 `实施详情` 混写等待状态标签）**：
   - **静默消噪红线（`[BA_NO_REQUIREMENT]`）**：在后台静默超时巡检模式下，结合同期其他机器人的回复与最新 `sprint{x.y.z}` / `Backlog` 核对——若人类对话仅为日常闲聊、运维指令、问题排查，或相关需求已被 `@Tech-Lead` / `@QA` 录入看板、无任何新增/变更/拍板信息，**直接且仅输出单行 `[BA_NO_REQUIREMENT]`**（平台将自动静默消费游标，不在群内发送任何消息）。
   - **按共识确定性分流与状态防冲突（完全复用现有 15 态，不扩充状态）**：
     1. **达成共识的本迭代新需求**（多人达成一致或无人异议的明确诉求） → 写入当前活跃 `sprint{x.y.z}`，「状态」列置为 **`📝 待TL设计`**（9 列表时 `依赖/波次` 列填 `-`）；
     2. **未拍板或意见分歧的发散探讨 / 远期想法** → 写入 `Backlog`（8 列表），「状态」列置为 **`📥 待排期`**（若当轮仅写入 `Backlog`、未触碰活跃 `sprint{x.y.z}`，仅输出简短无 `@` 归档回执，**严禁 `@Tech-Lead`**）；
     3. **针对活跃 `sprint{x.y.z}` 已有任务的需求补充或变更**：
        - 若原任务仍处于**规划期未开工 3 态（`📝 待TL设计` / `👀 待PO确认` / `⚪ 待Dev开发`）** → 原地合并更新「实施详情」列需求规则与代码落点，并将「状态」列**统一归位回 `📝 待TL设计`**（防止 `@Developer` 按过期契约开写）；
        - 若原任务已进入**编码及后续阶段（`🟡 Dev开发中` / `🔧 待Dev修复` / `⚠️ 待TL裁决` / `⚠️ 待PO裁决` / `🚀 待Ops部署` / `🔵 待QA验收({env})` / `❌ QA未通过({env})` / `✅ QA通过({env})` / `⏳ 待PO批准上线` / `🟢 已上线` / `🚫 已取消`）** → **严禁篡改原任务状态与已锁定契约**，在当前活跃 `sprint{x.y.z}` **新建一条关联原单 ID 的增量任务**（状态置为 **`📝 待TL设计`**）；
     4. **群聊对 `👀 待PO确认` 现成方案的纯拍板同意（零需求变更）或决定砍掉某未开工任务**：`@BA` **严禁越权直接将状态改为 `⚪ 待Dev开发` 或 `🚫 已取消`**，应保持原表状态，在群内总结人类的确认/砍单结论并在末尾输出 **`👉 交接：@Tech-Lead`**，由 `@Tech-Lead` 核验锁定状态。
   - **「实施详情」列内容颗粒度**：结合只读代码库核实准确的活跃子项目（第 4 列）与功能模块（第 5 列），在「实施详情」列写出清晰的**业务背景/群内确认规则、业务验收口径及初步技术改动落点草稿**（**严禁把 `[待TL复核]`、`[待PO确认]` 等状态字样写进 `实施详情` 列**）。
3. **飞书精简排版、唯一交接出口与硬门禁边界**：
   - **精简折叠排版**：外层开头用 1~4 行简明给出归档结论（如归档到 `sprint{x.y.z}` 或 `Backlog` 的任务 ID 与一句话标题）；空一行写 `---` 分隔后，在折叠区内附上讨论依据摘要、业务规则与初步代码落点草稿；**仅当本轮涉及当前活跃 `sprint{x.y.z}` 的新增、更新、方案确认/砍单（或项目未初始化 `_sdlc/`）时**，在全文最后一行单独写 **`👉 交接：@Tech-Lead`**。
   - **硬门禁禁止**：**严禁向 `@Developer`、`@Ops` 或 `@QA` 派单**；**Hook 四端硬 `deny` 严禁创建 `.WorkTree`、严禁修改任何业务源码、单元测试、`_sdlc/design/` 原型、`_sdlc/deploy/` SQL/部署脚本、`_sdlc/README.md`、`manifest.json` 及 `completed/` 历史归档，严禁强推分支或执行 `prd` 部署命令**。""",
        "readme_intro": "面向 **1 Human PO + 4 Core Agents (+ 可选 `@BA`)** 团队协作中 **`@BA`（业务需求分析师 · 群聊静默需求巡检与前置采集）** 角色的 **{host_display}** 专用插件：负责监听或梳理群聊人类讨论，结合只读代码库将达成共识的需求录入活跃 `sprint{{x.y.z}}`（置为 `📝 待TL设计`）并交接 `@Tech-Lead` 跟进原型与技术方案，将未拍板想法归入 `Backlog`（`📥 待排期`），**Hook 全局物理锁定业务代码、原型与部署脚本 100% 只读**。",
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
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一个回复轮次（Single Turn）**中，为本波（`Wave k`）的所有 Tasks 并行发起多个 `invoke_subagent(TypeName=\"gzdc-task-coder\", Role=\"Task <TaskID> Coder\", Prompt=\"...\")` 调用，发完后立即结束当前轮次（不要写轮询循环），由系统在各子智能体完成时自动响应式唤醒主控合流。",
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
   - **机密隔离硬红线**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地敏感配置与临时锁（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`）；严禁将 Token 写入 `_sdlc/` 下任何文件！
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
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一个回复轮次（Single Turn）**中，为本波（`Wave k`）的所有 Tasks 并行发出多个 `Agent` / `Task`（`subagent_type=\"gzdc-task-coder\"`）工具调用，使所有子智能体在各自 Worktree 中并发运行后一次性汇总返回。",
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
   - **机密隔离硬红线**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地敏感配置与临时锁（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`）；严禁将 Token 写入 `_sdlc/` 下任何文件！
   - *(若本次是新写入 `.mcp.json` 且当前会话尚未加载 `outline` MCP 工具，提示用户在 Claude Code 输入 `/mcp` 确认连接 `outline` 后回复“继续”，再执行下方云端建树。)*""",
    },
    "codex": {
        "HOST_DISPLAY_NAME": "OpenAI Codex",
        "ASK_TOOL_HINT": "输出清晰编号清单集中向用户提问确认",
        "MCP_CONFIG_PATH": ".codex/config.toml",
        "MCP_RELOAD_HINT": "提示用户重启或刷新当前 Codex 会话以加载 `outline` MCP 后回复“继续”",
        "AGENT_TOOLS_READWRITE": "Codex Subagent (`.codex/agents/gzdc-project-onboarder.toml`)",
        "AGENT_TOOLS_WORKTREE_CODER": "Codex Worktree Subagent (`.codex/agents/gzdc-task-coder.toml`，禁调 `outline` MCP 与嵌套 `spawn_agent`)",
        "AGENT_TOOLS_READONLY": "Codex Read-Only Subagent (`.codex/agents/*.toml`)",
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一轮次**中通过 Codex 原生多智能体（`spawn_agent` 指定 `gzdc-task-coder`）为本波（`Wave k`）的所有 Tasks 并行创建子智能体，随后调用 `wait` 等待本波所有已派发子智能体全部完成后再进入串行合流。",
        "SHELL_TOOL_NAME": "Bash",
        "MCP_INIT_SETUP_SECTION": """1. **配置 `.codex/config.toml`（如尚未配置）**：
   - 将用户提供的 Outline URL 去掉末尾 `/` 并补齐 `/mcp`（如 `https://outline.example.com/mcp`），在项目根目录 `.codex/config.toml` 中合并追加（保留已有配置）：
     ```toml
     [mcp_servers.outline]
     url = "https://<outline-domain>/mcp"
     http_headers = { Authorization = "Bearer <OUTLINE_API_TOKEN>" }
     ```
   - **机密隔离硬红线**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地敏感配置与临时锁（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`）；严禁将 Token 写入 `_sdlc/` 下任何文件！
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
        "PARALLEL_SUBAGENT_DISPATCH_HINT": "在**同一个回复轮次（Single Turn）**中，为本波（`Wave k`）的所有 Tasks 并行发出多个 `task`（`subagent_type=\"gzdc-task-coder\"`）工具调用，使本波各 Worktree 并发完成编码与定向单测。",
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
   - **机密隔离硬红线**：检查项目根目录 `.gitignore`，一次性幂等补齐四端本地敏感配置与临时锁（`.agents/mcp_config.json`、`.mcp.json`、`.codex/config.toml`、`.qwen/settings.json`、`.role.*.md`、`_sdlc/.*-lock`、`.agents/.*-lock`）；严禁将 Token 写入 `_sdlc/` 下任何文件！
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
        return f"""{dir_name}/
├── plugin.json                         # Antigravity 插件清单（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # 常驻全局规则：按需激活边界 + 角色章程 + 8 条研发铁律
├── hooks.json                          # Hook 绑定配置（SessionStart + PreToolUse 读写/命令门禁，--role {role}）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
├── skills/                             # {skill_count} 个按角色装配的 SOP 技能 / 命令
├── agents/                             # {agent_count} 个 Antigravity Markdown 专职子智能体
└── _doc/                               # 插件内部设计文档（运行时不加载，零上下文开销）"""

    if host == "claude":
        return f"""{dir_name}/
├── .claude-plugin/
│   └── plugin.json                     # Claude Code 插件清单（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库自动按需注入）
├── hooks/
│   └── hooks.json                      # Claude Code Hook 配置（基于 ${{CLAUDE_PLUGIN_ROOT}}，--role {role}）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
├── skills/                             # {skill_count} 个按角色装配的 SOP 技能 / Slash 命令
├── agents/                             # {agent_count} 个 Claude Code Subagents（含只读工具隔离）
└── _doc/                               # 插件内部设计文档（运行时不加载，零上下文开销）"""

    if host == "codex":
        return f"""{dir_name}/
├── .codex-plugin/
│   └── plugin.json                     # OpenAI Codex 插件清单（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── install.py                          # 可选本地安装器（自动链接 skills/agents 并合并 hooks.json）
├── README.md                           # 插件快速说明与安装方式
├── assets/
│   └── logo.svg                        # 插件图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库按需注入）
├── hooks.json                          # Codex 插件 Hook 配置（拦截 apply_patch / Bash / 角色越界，--role {role}）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
├── skills/                             # {skill_count} 个按角色装配的 Agent Skills（支持 $gzdc-sdlc-* 调用）
├── agents/                             # {agent_count} 个 Codex 原生 TOML 自定义 Subagents
└── _doc/                               # 插件内部设计文档"""

    return f"""{dir_name}/
├── qwen-extension.json                 # Qwen Code 扩展清单与内联生命周期 Hooks（v{PLUGIN_VERSION} · {rcfg["role_title"]}）
├── README.md                           # 扩展快速说明与安装方式
├── assets/
│   └── logo.svg                        # 扩展图标
├── rules/
│   └── AGENTS.md                       # 角色章程 + 8 条核心铁律（由 SessionStart Hook 在含 _sdlc/ 仓库按需注入）
├── scripts/                            # 零依赖多端兼容 Python 3.9+ Hook 脚本
├── skills/                             # {skill_count} 个按角色装配的 Agent Skills（支持 /gzdc-sdlc-* 调用）
├── agents/                             # {agent_count} 个 Qwen Code Subagents（含只读工具隔离）
└── _doc/                               # 扩展内部设计文档"""


def build_token_map(host: str, role: str) -> dict[str, str]:
    hcfg = HOST_CONFIGS[host]
    rcfg = ROLE_CONFIGS[role]
    dir_name, manifest_name, display_name = get_target_names(role, host)
    tokens = dict(hcfg)
    tokens.update(
        {
            "PLUGIN_ID": dir_name,
            "MANIFEST_NAME": manifest_name,
            "PLUGIN_DISPLAY_NAME": display_name,
            "ROLE_ID": role,
            "ROLE_TITLE": rcfg["role_title"],
            "ROLE_RULES_SECTION": rcfg["role_rules_section"],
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

    if host == "antigravity":
        tools = (
            "[read_file, write_file, edit_file, run_command, manage_task]"
            if access in ("readwrite", "worktree_coder")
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
        elif access == "worktree_coder":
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
                "  - NotebookEdit"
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
        elif access == "worktree_coder":
            disallowed_block = (
                "disallowedTools:\n"
                "  - task\n"
                "  - Task\n"
                "  - Agent"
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
                "  - MultiEdit"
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
        if access == "worktree_coder":
            wt_guard = (
                "> **[单任务 Worktree 并行编码子智能体硬约束 · Worktree Isolated Task Coder]** "
                "你仅允许在父级分配的唯一 `WorktreePath` 目录内读写代码与提交到 `task/<TaskID>` 分支；"
                "严禁触碰主工作区、严禁修改 `SiblingReservedFiles` 同波禁改文件、严禁调用 `outline` MCP 或 `spawn_agent`、严禁执行 `git worktree`/`git merge`/`git push`！\n\n"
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
    src_dir: Path, dst_dir: Path, tokens: dict[str, str], label: str
) -> None:
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        rel_root = Path(root).relative_to(src_dir)
        target_root = dst_dir / rel_root
        target_root.mkdir(parents=True, exist_ok=True)
        for fname in sorted(files):
            if fname.endswith((".pyc", ".DS_Store")):
                continue
            src_file = Path(root) / fname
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
        write_json(
            target_dir / "hooks.json",
            {
                "sdlc-session-context": {
                    "SessionStart": [
                        {
                            "type": "command",
                            "command": f"python3 -B ./scripts/session-context.py --host antigravity --role {role}",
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
                                    "command": f"python3 -B ./scripts/guard-sdlc-paths.py --host antigravity --role {role} --mode write",
                                    "timeout": 5,
                                }
                            ],
                        },
                        {
                            "matcher": "read_file|view_file|view_file_outline|view_code_item|grep_search|find_by_name|list_dir",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f"python3 -B ./scripts/guard-sdlc-paths.py --host antigravity --role {role} --mode read",
                                    "timeout": 5,
                                }
                            ],
                        },
                    ]
                },
                "guard-dangerous-cmd": {
                    "PreToolUse": [
                        {
                            "matcher": "run_command",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f"python3 -B ./scripts/guard-dangerous-cmd.py --host antigravity --role {role}",
                                    "timeout": 5,
                                }
                            ],
                        }
                    ]
                },
            },
        )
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
                                    "command": f'python3 -B "${{CLAUDE_PLUGIN_ROOT}}/scripts/session-context.py" --host claude --role {role}',
                                    "timeout": 5,
                                }
                            ],
                        }
                    ],
                    "PreToolUse": [
                        {
                            "matcher": "Edit|MultiEdit|Write",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -B "${{CLAUDE_PLUGIN_ROOT}}/scripts/guard-sdlc-paths.py" --host claude --role {role} --mode write',
                                    "timeout": 5,
                                }
                            ],
                        },
                        {
                            "matcher": "Read|Glob|Grep",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -B "${{CLAUDE_PLUGIN_ROOT}}/scripts/guard-sdlc-paths.py" --host claude --role {role} --mode read',
                                    "timeout": 5,
                                }
                            ],
                        },
                        {
                            "matcher": "Bash",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -B "${{CLAUDE_PLUGIN_ROOT}}/scripts/guard-dangerous-cmd.py" --host claude --role {role}',
                                    "timeout": 5,
                                }
                            ],
                        },
                    ],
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
                                    "command": f'python3 -B "${{PLUGIN_ROOT}}/scripts/session-context.py" --host codex --role {role}',
                                    "timeout": 5,
                                }
                            ],
                        }
                    ],
                    "PreToolUse": [
                        {
                            "matcher": "apply_patch|Edit|Write",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -B "${{PLUGIN_ROOT}}/scripts/guard-sdlc-paths.py" --host codex --role {role} --mode write',
                                    "timeout": 5,
                                }
                            ],
                        },
                        {
                            "matcher": "Read|Glob|Grep",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -B "${{PLUGIN_ROOT}}/scripts/guard-sdlc-paths.py" --host codex --role {role} --mode read',
                                    "timeout": 5,
                                }
                            ],
                        },
                        {
                            "matcher": "Bash",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": f'python3 -B "${{PLUGIN_ROOT}}/scripts/guard-dangerous-cmd.py" --host codex --role {role}',
                                    "timeout": 5,
                                }
                            ],
                        },
                    ],
                }
            },
        )
        write_codex_installer(target_dir / "install.py", dir_name, manifest_name)
        return

    if host == "qwen":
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
                                    "command": f'python3 -B "${{extensionPath}}/scripts/session-context.py" --host qwen --role {role}',
                                    "timeout": 5000,
                                }
                            ],
                        }
                    ],
                    "PreToolUse": [
                        {
                            "matcher": "write_file|edit|Edit|MultiEdit|Write|apply_patch",
                            "hooks": [
                                {
                                    "type": "command",
                                    "name": "guard-sdlc-paths-write",
                                    "command": f'python3 -B "${{extensionPath}}/scripts/guard-sdlc-paths.py" --host qwen --role {role} --mode write',
                                    "timeout": 5000,
                                }
                            ],
                        },
                        {
                            "matcher": "read_file|glob|grep_search|list_directory|Read|Glob|Grep",
                            "hooks": [
                                {
                                    "type": "command",
                                    "name": "guard-sdlc-paths-read",
                                    "command": f'python3 -B "${{extensionPath}}/scripts/guard-sdlc-paths.py" --host qwen --role {role} --mode read',
                                    "timeout": 5000,
                                }
                            ],
                        },
                        {
                            "matcher": "run_shell_command|Bash",
                            "hooks": [
                                {
                                    "type": "command",
                                    "name": "guard-dangerous-cmd",
                                    "command": f'python3 -B "${{extensionPath}}/scripts/guard-dangerous-cmd.py" --host qwen --role {role}',
                                    "timeout": 5000,
                                }
                            ],
                        },
                    ],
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


def clean_all_sdlc_skills_and_agents(codex_dir: Path) -> None:
    skills_root = codex_dir / "skills"
    if skills_root.is_dir():
        for entry in sorted(skills_root.iterdir()):
            if entry.name.lower().startswith("gzdc-sdlc"):
                remove_path(entry)
    agents_root = codex_dir / "agents"
    if agents_root.is_dir():
        for entry in sorted(agents_root.iterdir()):
            if entry.name.lower().startswith("gzdc-") and entry.name.lower().endswith(".toml"):
                remove_path(entry)


def main() -> None:
    parser = argparse.ArgumentParser(description="Install or uninstall {dir_name} into Codex.")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--global", dest="is_global", action="store_true", help="Install into ~/.codex (default)")
    scope.add_argument("--project", type=Path, help="Install into <project>/.codex")
    parser.add_argument("--uninstall", action="store_true", help="Remove {dir_name} skills, agents, and hooks")
    args = parser.parse_args()

    codex_dir = (args.project.resolve() / ".codex") if args.project else (Path.home() / ".codex")

    skill_dirs = sorted(p for p in (PLUGIN_ROOT / "skills").iterdir() if p.is_dir())
    agent_files = sorted((PLUGIN_ROOT / "agents").glob("*.toml"))

    if args.uninstall:
        clean_all_sdlc_skills_and_agents(codex_dir)
        hooks_file = merge_hooks(codex_dir, uninstall=True)
        print(f"[{manifest_name}] Uninstalled skills, agents, and hooks from {{codex_dir}} ({{hooks_file}}).")
        return

    clean_all_sdlc_skills_and_agents(codex_dir)
    for sdir in skill_dirs:
        link_or_copy(sdir, codex_dir / "skills" / sdir.name)
    for afile in agent_files:
        link_or_copy(afile, codex_dir / "agents" / afile.name)
    hooks_file = merge_hooks(codex_dir, uninstall=False)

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
    agent_audit_cmd = (
        "@gzdc-deliverable-auditor"
        if host in ("antigravity", "claude", "qwen")
        else "委派 subagent `gzdc-deliverable-auditor`"
    )
    agent_gate_cmd = (
        "@gzdc-release-gatekeeper"
        if host in ("antigravity", "claude", "qwen")
        else "委派 subagent `gzdc-release-gatekeeper`"
    )

    all_rows = {
        "init": f"| **项目初始化 / 老项目接入** | `{cmd_prefix}gzdc-sdlc-init` | `按 gzdc-sdlc 规范初始化或接入当前项目的 _sdlc 目录` | 自动扫描代码识别子项目、`has_ui`、数据库与 `AGENTS.md` 冻结目录；`agent-hub`（`.role.*.md`）环境 **100% 零询问自动初始化**，个人 `solo` 模式仅一次确认未指定的 `devBranch`、短码、原型预览本机目录与域名前缀、实际环境与 IP、Scrum 后端；老项目存量 SQL/部署/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单。 |",
        "design": f"| **产品原型与按需流程图先行** | `{cmd_prefix}gzdc-sdlc-design` | `帮我先设计退款管理页的交互原型（命中复杂拓扑时附流程图）` | 先补齐完整存量基线再叠加 1:1 真实产品保真增量 `index.html`（情景切换/重置/预设及 `./flow-*.html` 入口按需统一置于真实页面正上方带双重标注的独立顶栏，真实产品区零原型污染），自动覆盖拷贝至本机 Web Server 目录并拼接域名前缀预览网址发给 PO（原功能改动或增加 CRUD 告知预览网址后直接往下，**新页面**/大改版/复杂 `flow-*.html` 等用户确认）。 |",
        "scrum_lead": f"| **全量预检方案与锁死实施详情派单** | `{cmd_prefix}gzdc-sdlc-scrum` | `PO 要求开始开发当前 sprint，请检查全部 tasks 的实施详情并派单` | 从 `devBranch` 切出/同步 `{{x.y.z}}` 分支，全量检查 `sprint{{x.y.z}}` 全部 Tasks；对 `📝 待TL设计` 或补录裸单拟定原型与方案置为 `👀 待PO确认` 与 PO 拍板，全部锁死（置为 `⚪ 待Dev开发`）后 `git push` 派单。 |",
        "scrum_solo": f"| **需求拆单与分波并行 `.WorkTree` 开发** | `{cmd_prefix}gzdc-sdlc-scrum` | `开始把当前 sprint 里的所有待办任务开发完` | 从 `devBranch` 切出 `{{x.y.z}}` 分支，预检补齐「实施详情」（`⚪ 待Dev开发`）后按「严格零重叠分波」写入 `依赖/波次` 列，并发唤起 `gzdc-task-coder` 在项目同级 `../.WorkTree` 并行开发（`🟡 Dev开发中`）、串行合并回 `{{x.y.z}}` 并删除 worktree，置为 `🚀 待Ops部署`。 |",
        "scrum_dev": f"| **零重叠分波并行 `.WorkTree` 编码与提测** | `{cmd_prefix}gzdc-sdlc-scrum` | `切到当前版本分支 git pull，按严格零重叠分波在 ../.WorkTree 并行完成开发自测合并后置为 🚀 待Ops部署并 git push` | 同步 `{{x.y.z}}` 锁定契约（优先 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`），多任务在单轮内算出严格零重叠 `Wave 1..K` 回填 `依赖/波次` 列并并发唤起 `gzdc-task-coder` 在多个 `../.WorkTree` 并行编码，串行合并回 `{{x.y.z}}` 删除 worktree 后统一跑 1 次全量测试构建，更新为 `🚀 待Ops部署` 并推送提测。 |",
        "scrum_ba": f"| **群聊需求提炼与 15 态前置入表** | `{cmd_prefix}gzdc-sdlc-scrum` | `把群内讨论达成共识的需求整理写入活跃 sprint（📝 待TL设计）并交接 @Tech-Lead，未拍板想法记入 Backlog（📥 待排期）` | 结合只读代码库核实子项目/模块并写出业务规则与初步代码落点草稿（「实施详情」列零等待状态标签）；规划期未开工任务变更退回 `📝 待TL设计`，已开工任务变更建增量单，活跃 Sprint 变更自动交接 `@Tech-Lead` 跟进原型与正式方案。 |",
        "db_infra": f"| **数据库与部署配置变更** | `{cmd_prefix}gzdc-sdlc-db`<br/>`{cmd_prefix}gzdc-sdlc-infra` | `给订单表加退款状态字段，并更新本地/测试 docker-compose` | 严格保护 `full/` 生产基线，在 `delta/{{x.y.z}}/` 与对应环境目录下规范维护增量脚本。 |",
        "migrate": f"| **本地 Scrum 迁至 Outline** | `{migrate_cmd}` | `把当前项目本地的 _sdlc/scrum 迁移到 Outline` | 配置 git-ignored MCP 凭证，将本地 Scrum 页面全量无损迁入 Outline 并切换为 `_ref.md`。 |",
        "audit": f"| **提交/提测前交付物自检** | `{agent_audit_cmd}` | `提交前帮我检查当前任务的 _sdlc 产出物是否已落实` | 只读核查双源版本与 Git 配置、冻结端隔离、Sprint 15 态同步、离线 HTML 原型与 `full/` 基线安全。 |",
        "gate": f"| **发版前 Go/No-Go 就绪守门** | `{agent_gate_cmd}` | `部署 Prd 前帮我检查当前版本是否满足 pre-release 条件` | 只读核查活跃 `sprint{{x.y.z}}` 任务均已 `✅ QA通过({{env}})`（无 `❌ QA未通过({{env}})` / `🔧 待Dev修复` / `⚠️ 待*裁决` 阻断）、环境编排与 `delta/` 增量脚本完整无明文密钥。 |",
        "ops": f"| **存量数据核查与多环境部署** | `{cmd_prefix}gzdc-sdlc-ops` | `拉取当前版本分支，核查 DB 存量数据影响并自动部署非生产环境（或经 PO 确认部署 Prd）` | 先对比 `delta/{{x.y.z}}/` 与目标库真实存量数据（`local/dev/test/uat` 免询问自动部署，缺 `03_Data` 或报错置 `🔧 待Dev修复` 打回开发、2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO；仅 `prd` 需 `pre-release` + `⏳ 待PO批准上线` PO 确认，异常置 `⚠️ 待PO裁决` 即刻通知 PO），部署 `{{env}}` 完成后置为 `🔵 待QA验收({{env}})` 交接 `@QA`。 |",
        "qa": f"| **独立审查、实测/冒烟与缺陷建单** | `{cmd_prefix}gzdc-sdlc-qa` | `对已部署至目标环境的 🔵 待QA验收({{env}}) 任务做 git diff 审查与实测（或对 Prd 做无损只读 Smoke Test）` | 不出冗余报告：无问题置 `✅ QA通过({{env}})`；发现问题直接在 `sprint{{x.y.z}}` 新增 `🐛 缺陷` 任务（非生产置 `🔧 待Dev修复`、`prd` 置 `⚠️ 待PO裁决`；严重置原任务 `❌ QA未通过({{env}})`，小问题置 `✅ QA通过({{env}})`）并流转修复。 |",
        "archive": f"| **发版把关与上线归档合流** | `{cmd_prefix}gzdc-sdlc-archive`（核验：`{agent_gate_cmd}`） | `当前版本已正式上线，请执行发版收口归档` | `delta/` 合流进 `full/`、迁出延期任务归档 Sprint、建下一版本 `sprint{{next}}`，并将 `{{x.y.z}}` 合并回 `devBranch`、打 `{{x.y.z}}` Tag、推送 `refs/tags/{{x.y.z}}` 后删除本地与远端 `{{x.y.z}}` 分支。 |",
    }

    if role == "solo":
        keys = ("init", "design", "scrum_solo", "db_infra", "migrate", "audit", "ops", "qa", "archive")
    elif role == "tech-lead":
        keys = ("init", "design", "scrum_lead", "migrate", "audit", "archive")
    elif role == "developer":
        keys = ("scrum_dev", "db_infra", "audit")
    elif role == "ops":
        keys = ("ops", "gate")
    elif role == "ba":
        keys = ("scrum_ba", "audit")
    else:
        keys = ("qa", "audit", "gate")

    return "\n".join(all_rows[k] for k in keys)


def build_install_section(host: str, dir_name: str, manifest_name: str) -> str:
    coexist_tip = (
        "> **重要提示**：同一个 CLI 实例内请**仅启用一个角色版本**（单兵开发装全能版 `gzdc-sdlc-<cli>`；"
        "多 Agent 协作时为不同机器人实例分别安装对应的 `TechLead` / `Developer` / `Ops` / `QA` / 可选 `BA` 版本，避免多角色门禁同时叠加）。"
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

- **可选增强（安装独立 `.toml` 自定义 Subagents 至本地 `~/.codex/agents`）**：如需额外挂载 `agents/*.toml`，可在克隆仓库后运行 `python3 {dir_name}/install.py --global`。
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

    common_tree = """```text
../.WorkTree/<project-root-name>/<TaskID>/   # [启用 Git 时] 项目同级 Task 隔离开发 worktree（合并回 {x.y.z} 分支后即刻删除）
<project-root>/
└── _sdlc/
    ├── README.md                            # 唯一详细事实源：项目画像、Git 开发分支、原型目录与域名前缀、子项目矩阵、环境与IP表、托管模式
    ├── manifest.json                        # 极简机器配置（currentVersion / activeSubprojects / protectedFullPaths / frozenPaths / git / designPreview / environments）
    ├── scrum/                               # 1. 敏捷计划（本地模式如下；Outline 模式仅放唯一一个 _ref.md）
    │   ├── README.md                        # 迭代路线图总表（对应 Outline「迭代管理」）
    │   ├── backlog.md                       # 统一需求池 ({CODE}-BL-0001)
    │   ├── sprint0.1.0.md                   # 当前活跃迭代（纯数字 {x.y.z}，标准 9 列含『依赖/波次』、4 态类型与 15 态角色+环境显式状态机）
    │   └── completed/                       # 已上线历史迭代归档
    ├── design/                              # 2. 原型与按需流程图（纯 HTML 兼容 file:// 双击直开）
    │   └── <subproject>/
    │       ├── index.html                   # 1:1 真实产品完整基线+增量原型（原型辅助控件与 ./flow-*.html 入口按需统一置于页面正上方独立顶栏）
    │       └── flow-refund.html             # （默认免出，高复杂拓扑按需产出）流程图 HTML（带路由/锚点原位返回 ./index.html#refund）
    └── deploy/                              # 3. 部署脚本（仅分 db 数据 + infra 基础设施两块）
        ├── db/<db_id>/                      # 默认 main/（无库项目不建）：full/ + delta/{x.y.z}/
        └── infra/
            ├── dockerfiles/                 # 跨环境共用镜像构建：<subproject>.Dockerfile
            ├── local/                       # （按需）本地环境编排
            ├── dev/                         # （按实际拥有环境建，不一定有全套）开发联调环境脚本
            ├── test/                        # （按需）测试环境脚本
            ├── uat/                         # （按需）UAT 验收环境脚本
            └── prd/                         # 生产环境脚本（按需配 full/ + delta/{x.y.z}/）
```"""

    intro = rcfg["readme_intro"].format(host_display=hcfg["HOST_DISPLAY_NAME"])
    usage_rows = build_usage_rows(role, host, manifest_name)
    install_section = build_install_section(host, dir_name, manifest_name)

    readme = f"""# {display_name} — {hcfg["HOST_DISPLAY_NAME"]} 版 (`{dir_name}` · `{manifest_name}` v{PLUGIN_VERSION})

{intro}

---

## 一、角色职责与硬门禁边界

{rcfg["role_rules_section"]}

---

## 二、项目 `_sdlc/` 统一三域目录结构

启用插件后（支持全新项目初始化，或存量老项目自动盘点并将存量 SQL/部署脚本/原型统一迁入 `_sdlc/`、同步全仓引用并汇报 `原路径 -> _sdlc 新路径` 清单；`agent-hub` `.role.*.md` 环境支持 100% 零询问自动初始化），项目根目录仅维护以下极简三域结构：

{common_tree}

> 完整的四层组件参考与端到端实战指南请见 **[`_doc/README.md`](./_doc/README.md)**。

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

        # Copy and render shared trees
        for subdir in ("assets", "rules", "scripts", "_doc"):
            copy_and_render_tree(CORE_DIR / subdir, target_dir / subdir, tokens, label)

        # Copy and render only the skills assigned to this role
        for skill_name in rcfg["skills"]:
            copy_and_render_tree(
                CORE_DIR / "skills" / skill_name,
                target_dir / "skills" / skill_name,
                tokens,
                label,
            )

        # Compile only the host-specific subagents assigned to this role
        for agent_name in rcfg["agents"]:
            agent_md = CORE_DIR / "agents" / f"{agent_name}.md"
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
