#!/usr/bin/env python3
"""SessionStart hook: Inject lightweight _sdlc/ context and role boundaries across Antigravity, Claude Code, Codex, and Qwen Code."""

import json
import os
import re
import sys

from _sdlc_utils import (
    emit_session_context,
    find_all_sdlc_roots,
    find_hub_anchor_root,
    get_base_dir,
    get_frozen_patterns,
    inspect_git_repo,
    load_manifest,
    recommend_dev_branch,
    resolve_host,
    resolve_role,
)

VALID_SPRINT_RE = re.compile(r"^sprint\d+\.\d+\.\d+\.md$")

ROLE_BANNERS = {
    "solo": "当前角色模式：单兵全栈（`solo` · 桌面 IDE 交互版）。",
    "tech-lead": (
        "当前角色模式：`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计，与人类 PO 深度交互把关）—— "
        "负责向 PO 推荐并确认 Git 开发基准分支 `devBranch`、本机原型预览 Web Server（`designPreview`：本地目录 `targetDir` + 访问域名前缀 `domainPrefix`，无需问是否 `remote`）及实际部署环境与对应 IP 地址（`environments`，不一定有全套环境）；"
        "启用 Git 时先 `git pull` 并从 `devBranch` 切出/同步版本分支 `{x.y.z}`，产出 `_sdlc/design/` 离线 HTML 原型并覆盖同步至本机 Web Server 目录，直接将 `<domainPrefix>/<subproject>/index.html` 网站预览地址发给 PO"
        "（原功能调整或原功能内新增常规增删改查 CRUD：做完原型告知用户网站预览地址后直接继续往下；**新页面**、颠覆性大改版或复杂 `flow-*.html`：必须把预览地址发给用户并等确认）；"
        "**拟定技术方案与实施方案后必须先将状态置为 `👀 待PO确认` 呈请 PO 确认（严禁把待确认写在实施详情里）**，且**每当 PO 让开始开发 Sprint 时，必先拉取最新 `sprint{x.y.z}` 全量检查全部 Tasks（含 `📝 待TL设计` / `👀 待PO确认` 条目）是否都已有完整「实施详情」列——若有后面其他人添加、尚无「实施详情」的裸单，必须先置为 `📝 待TL设计` -> `👀 待PO确认` 与 PO 确认原型与技术细节并补齐锁死**，确认全部待开发 Tasks 均已锁死「实施详情」（顺手在 `依赖/波次` 列标注前置依赖或 `-`）并置为 `⚪ 待Dev开发` 后再 `git push` `{x.y.z}` 派单给 `@Developer`（可同步维护 `doc/` 架构文档）；"
        "经 PO 终验确认正式上线后切至 `{x.y.z}` `git pull`，调用 `gzdc-sdlc-archive` 收口合流回 `devBranch`、打 `{x.y.z}` Tag、推送远端（无 remote 时自动完成本地归档）后删本地 `{x.y.z}` 分支；"
        "硬门禁全局 `deny` 直接编写业务源码与单元测试。"
    ),
    "developer": (
        "当前角色模式：`@Developer`（实现与自测 · 全自动流水线执行）—— 开工前必先 `git fetch origin --prune --tags` 并同步 `devBranch` 获取最新基准版本 `{x.y.z}`（顺手 `git branch -d` 清理本机已合入 `devBranch` 的旧版本分支），再检出并拉取 `origin/{x.y.z}`；"
        "严格按 `sprint{x.y.z}` 已锁定的「实施详情」与 HTML 原型（优先处理 `🔧 待Dev修复` 返修/缺陷单，再处理 `⚪ 待Dev开发` 任务；若发现 `📝 待TL设计` / `👀 待PO确认` 或尚无「实施详情」的裸单，严禁开写并退回 `@Tech-Lead`；编码中遇契约冲突置为 `⚠️ 待TL裁决`）：单任务直接在本机项目同级 `../.WorkTree` 单树开发；多任务开工前在单轮内按「严格零重叠分波法则」算出 `Wave 1..K`，同次更新 `依赖/波次` 列与 `🟡 Dev开发中` 状态，由主控串行建好本波 Worktrees（按需软链复用 `.venv`/`node_modules`）后并发唤起 `gzdc-task-coder` 子智能体在各自 Worktree 独立完成业务源码、定向单测、`deploy/db/**/delta/` 及 `deploy/infra/` 部署脚本提交，"
        "按波次串行合并回本机 `{x.y.z}` 并即刻删除已合并 worktree；全部波次合流后统一跑 1 次全量编译/Lint/单测并调 `gzdc-deliverable-auditor` 自检（确认本机无未合并 worktree），"
        "将任务（修复严重缺陷时含关联的原 `❌ QA未通过({env})` 任务）置为不带环境名的 `🚀 待Ops部署`（严禁自评 `✅ QA通过({env})`）并 `git push origin {x.y.z}`，自动链式转交 `@Ops` 执行环境部署。"
    ),
    "ops": (
        "当前角色模式：`@Ops`（多环境部署与数据库存量影响核查员 · 非生产与 Prd 部署执行）—— 部署前必先 `git fetch origin --prune --tags` 并同步 `devBranch` 获取最新基准版本 `{x.y.z}`（顺手 `git branch -d` 清理已归档旧分支），再检出并拉取最新 `origin/{x.y.z}`；"
        "先对比 `deploy/db/**/delta/{x.y.z}/` 与目标环境 `{env}` 数据库真实存量数据，检查是否需补充/修正 `03_Data` 迁移脚本（严禁新建/删除 Sprint 任务或改实施详情，仅更新状态列）："
        "`local`、`dev`、`test`、`uat` 统一免确认自动部署——若发现需补 `03_Data` 迁移或部署脚本/DDL 报错，将任务状态置为 `🔧 待Dev修复` 并打回 `@Developer` 修复（`@Developer` 连续修改 2 次仍未通过则置为 `⚠️ 待PO裁决` 中断部署并通知 PO）；"
        "仅 `prd` 生产部署必先调用 `gzdc-release-gatekeeper (pre-release)`：未获 PO 当轮确认前先将任务置为 `⏳ 待PO批准上线` 汇报等待拍板，获 PO 当轮确认后（无头模式创建 `.agents/.prd-deploy-lock` 放行并在部署完立即删除）执行部署（若 `prd` 发现需补 `03_Data` 迁移或部署报错，置为 `⚠️ 待PO裁决` 立即中断并通知 PO 决策）；"
        "硬门禁全局 `deny` 建 `.WorkTree` 及写入任何仓库业务代码、原型或 `deploy/` 脚本（仅允许更新活跃 `sprint{x.y.z}` 状态列、操作 `.agents/` 等本机 CLI 目录与 `/tmp/`）；目标环境 `{env}` 部署成功后将任务状态更新为 `🔵 待QA验收({env})`（本地模式同步 commit & push `sprint{x.y.z}.md`），并在回复末尾单独写 `👉 交接：@QA` 触发下游验收。"
    ),
    "qa": (
        "当前角色模式：`@QA`（独立审查与测试验证裁判 · Code Review + 功能实测 + Prd Smoke Test）—— 测试前必先 `git fetch origin --prune --tags` 并同步 `devBranch` 获取最新基准版本 `{x.y.z}`（顺手 `git branch -d` 清理已归档旧分支），再检出并拉取最新 `origin/{x.y.z}`；"
        "在 `@Ops` 已部署就绪的目标环境 `{env}` 上执行独立审查与实测（`local / dev / test / uat` 非生产环境统一对 `🔵 待QA验收({env})` 任务执行 `git diff devBranch...{x.y.z}` 审查 + 全量功能/接口/安全正负向实测，跨环境晋级时做回归冒烟；`prd` 生产环境对 `🔵 待QA验收(prd)` 任务仅限无损只读/健康 Smoke Test）："
        "不出冗余二合一报告——无问题直接将任务置为 `✅ QA通过({env})`；发现问题则在 `sprint{x.y.z}`（本地文件或 Outline MCP）新增 `🐛 缺陷` 任务（严重缺陷将原被测任务置为 `❌ QA未通过({env})`，小问题将原被测任务置为 `✅ QA通过({env})`；非生产环境新增缺陷单初始置为 `🔧 待Dev修复` 并在回复末尾写 `👉 交接：@Developer` 派回立即修复，`Prd` 冒烟异常新增缺陷单初始置为 `⚠️ 待PO裁决` 并立即告警 PO 决策回滚或热修）；"
        "允许在多层子项目黑盒测试目录 `**/e2e/`、`**/qa/`、`**/tests/e2e/`、`**/tests/qa/`、`**/playwright/`、`test-results/`、`.qa/`、`/tmp/` 写自动化测试脚本，硬门禁全局 `deny` 修改任何业务代码、开发单测、原型与部署/DB 脚本及执行 `prd` 部署。"
    ),
    "ba": (
        "当前角色模式：`@BA`（业务需求分析师 · 可选团队角色：静默监听人类讨论 + 主动 `@BA` 需求梳理）—— 每次动作前必先 `git fetch origin --prune --tags` 并同步 `devBranch` 获取最新基准版本 `{x.y.z}`（顺手 `git branch -d` 清理已归档旧分支），再按需检出 `origin/{x.y.z}`（若远端尚无 `{x.y.z}` 分支且为 Outline 云端 Scrum 模式则保持在 `devBranch` 只读代码库）；"
        "负责从群聊人类讨论中识别「新增业务需求」与「已有需求确认/变更」，结合只读代码库核实所属活跃子项目、功能模块并写出干净的业务规则、验收口径与初步技术改动落点参考（严禁在 `实施详情` 列混写 `[待TL复核]` 等等待状态标签）："
        "① 群内已达成共识的新需求写入当前活跃 `sprint{x.y.z}`，第 7 列状态置为 `📝 待TL设计`；② 仅发散探讨或意见分歧未收敛的想法写入 `Backlog`（`📥 待排期`），发简短无 `@` 归档回执；③ 命中尚未开写代码的规划期任务（`📝 待TL设计` / `👀 待PO确认` / `⚪ 待Dev开发`）发生需求补充或变更时，原地更新详情并统一归位回 `📝 待TL设计`；④ 命中已进入编码及后续阶段（`🟡`/`🔧`/`⚠️`/`🚀`/`🔵`/`❌`/`✅`/`⏳`/`🟢`/`🚫`）的任务发生需求变更时，不改原单状态，在活跃 `sprint{x.y.z}` 新建关联原单 ID 的增量任务（置为 `📝 待TL设计`）；⑤ 若群聊仅是对 `👀 待PO确认` 现成方案的纯拍板同意（零需求变更）或决定砍掉某未开工任务，不越权直改 `⚪`/`🚫`，总结结论并在末尾输出 `👉 交接：@Tech-Lead` 交由 `@Tech-Lead` 锁状态；"
        "凡涉及当前活跃 `sprint{x.y.z}` 的新增、变更或确认（或项目尚未初始化 `_sdlc/`），在回复末尾单独写 `👉 交接：@Tech-Lead` 唤醒跟进（严禁向 `@Developer` / `@Ops` / `@QA` 派单）；后台静默巡检若判定人类对话纯属闲聊/运维无关需求，仅输出 `[BA_NO_REQUIREMENT]` 供平台静默跳过零打扰；"
        "硬门禁全局 `deny` 建 `.WorkTree` 及修改任何业务源码、单测、`_sdlc/design/` 原型、`_sdlc/deploy/` 脚本与 `manifest.json`。"
    ),
}


def load_bundled_rules() -> str:
    """Load ../rules/AGENTS.md for hosts (Claude Code, Codex, Qwen Code) that do not auto-mount plugin rules."""
    rules_path = os.path.normpath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules", "AGENTS.md")
    )
    if not os.path.isfile(rules_path):
        return ""
    try:
        with open(rules_path, "r", encoding="utf-8") as rf:
            return rf.read().strip()
    except Exception:
        return ""


def summarize_git_state(root: str, manifest: dict, role: str) -> str:
    git_cfg = manifest.get("git")
    cur_ver = manifest.get("currentVersion")
    ver_hint = cur_ver.strip() if isinstance(cur_ver, str) and cur_ver.strip() else "{x.y.z}"

    if isinstance(git_cfg, dict) and isinstance(git_cfg.get("enabled"), bool):
        if not git_cfg["enabled"]:
            return "Git 工作流：已禁用（纯本地文件修改模式，跳过分支/worktree/tag/push 操作）。"
        dev_branch = str(git_cfg.get("devBranch") or "").strip()
        wt_root = str(git_cfg.get("worktreeRoot") or "../.WorkTree").strip() or "../.WorkTree"
        if dev_branch:
            info = inspect_git_repo(root)
            cur_br_note = f"，当前分支：`{info['current_branch']}`" if info.get("current_branch") else ""
            header = f"Git 工作流：已启用（开发基准分支：`{dev_branch}`，Worktree 根目录：`{wt_root}`{cur_br_note}）。"
            if role == "tech-lead":
                return (
                    f"{header}"
                    f"`@Tech-Lead` 职责：新 Sprint 从 `{dev_branch}` 切出 `{ver_hint}` 分支锁死契约与原型后推送派单（不建 worktree 改源码）；"
                    f"上线归档时拉取最新 `{ver_hint}`，收口后合并回 `{dev_branch}`、打 `{ver_hint}` tag、推送远端 `{dev_branch}` 并删本地 `{ver_hint}` 分支。"
                )
            if role == "developer":
                return (
                    f"{header}"
                    f"`@Developer` 跨机职责：先 `git fetch origin --prune` 并同步 `{dev_branch}` 获取最新版本号（防止本机停留在旧版本分支，并 `git branch -d` 清理已归档旧分支），"
                    f"再检出 `{ver_hint}`，各 Task 在本机 `{wt_root}` 建 worktree 独立开发并合并回本机 `{ver_hint}` 后删 worktree，"
                    f"确认本机无残留未合并 worktree、置为 `🚀 待Ops部署` 后推送 `origin/{ver_hint}`（不执行归档合入 `{dev_branch}` 或打 tag）。"
                )
            if role == "ops":
                return (
                    f"{header}"
                    f"`@Ops` 跨机职责：先 `git fetch origin --prune` 并同步 `{dev_branch}` 获取最新版本号（防止停留在旧版本分支，并 `git branch -d` 清理已归档旧分支），"
                    f"再检出 `{ver_hint}` 拉取最新提交，核查 DB 存量数据影响并按环境规则执行 `local`/`dev`/`test`/`uat`（免确认）或 `prd`（需 PO 确认）只读部署，"
                    f"仅在 `sprint{ver_hint}` 更新任务状态列（如 `🔵 待QA验收({{env}})` / `🔧 待Dev修复` / `⏳ 待PO批准上线` / `⚠️ 待PO裁决`，本地模式同步推送 `origin/{ver_hint}`）后通知 `@QA`（不建 worktree、不改任何业务源码或部署脚本、不执行归档合并）。"
                )
            if role == "qa":
                return (
                    f"{header}"
                    f"`@QA` 跨机职责：先 `git fetch origin --prune` 并同步 `{dev_branch}` 获取最新版本号（防止停留在旧版本分支，并 `git branch -d` 清理已归档旧分支），"
                    f"再检出 `{ver_hint}` 拉取最新提测提交，对比 `{dev_branch}...{ver_hint}` 独立审查并在已部署环境 `{{env}}` 执行实测/Smoke Test，"
                    f"仅在 `sprint{ver_hint}` 更新 `✅ QA通过({{env}})`/`❌ QA未通过({{env}})` 状态及新增 `🐛 缺陷` 任务后推送 `origin/{ver_hint}`（不建 worktree、不改业务源码与部署脚本、不执行归档合并）。"
                )
            if role == "ba":
                return (
                    f"{header}"
                    f"`@BA` 跨机职责：先 `git fetch origin --prune` 并同步 `{dev_branch}` 获取最新版本号（防止停留在旧版本分支），"
                    f"若 `origin/{ver_hint}` 已存在则检出拉取最新代码用于只读检索代码落点，仅在 `sprint{ver_hint}`（置 `📝 待TL设计`）或 `Backlog`（置 `📥 待排期`）维护需求（本地模式同步 commit & push `_sdlc/scrum/`），"
                    f"严禁建 worktree、严禁改任何业务源码/原型/部署脚本或执行归档合并。"
                )
            return (
                f"{header}"
                f"新 Sprint 从 `{dev_branch}` 切出 `{ver_hint}` 分支，各 Task 在 `{wt_root}` 建 worktree 开发并合并回本地 `{ver_hint}` 后删 worktree；"
                f"归档时合并回 `{dev_branch}`、打 `{ver_hint}` tag、推送远端 `{dev_branch}` 后删本地 `{ver_hint}` 分支。"
            )

    if role in ("developer", "ops", "qa", "ba"):
        return (
            f"Git 状态（待 `@Tech-Lead` 初始化）：`_sdlc/manifest.json` 尚未配置 `git` 字段。"
            f"当前角色 `{role}` 受门禁保护无权修改 `manifest.json` / `_sdlc/README.md`，"
            "开工前请先暂停并通知 `@Tech-Lead` 与人类 PO 确认是否启用 Git 及选定开发基准分支 `devBranch`。"
        )

    info = inspect_git_repo(root)
    if not info["is_repo"]:
        return (
            "Git 状态（待确认）：当前工作区未初始化 Git。"
            "开工前请先询问用户是否需要 `git init` 以及是否切出分支作为开发基准分支；"
            "若用户不需要启用 Git，请将 `_sdlc/manifest.json` 记为 `git.enabled: false`（仅本地文件修改）。"
        )

    branches = info["branches"]
    cur_br = info["current_branch"]
    rec_br = recommend_dev_branch(branches, cur_br)
    if len(branches) <= 1:
        only_br = branches[0] if branches else (cur_br or "main")
        return (
            f"Git 状态（待确认）：当前仅有 1 个本地分支 `{only_br}`（建议直接使用 `{only_br}` 或切出新分支 `dev` 作为开发基准分支）。"
            f"开工前请先给出该建议并向用户确认是直接用 `{only_br}` 还是切出新分支，"
            "确认后写入 `_sdlc/manifest.json`（`git.enabled` / `git.devBranch`）与 `_sdlc/README.md`。"
        )

    br_list = ", ".join(f"`{b}`" for b in branches)
    cur_note = f"（当前位于 `{cur_br}`）" if cur_br else ""
    return (
        f"Git 状态（待确认）：检测到多个本地分支 {br_list}{cur_note}（推荐优先使用 `{rec_br}` 作为开发基准分支）。"
        "开工前请附带该推荐分支向用户确认指定哪个分支作为开发基准分支，"
        "确认后写入 `_sdlc/manifest.json`（`git.enabled` / `git.devBranch`）与 `_sdlc/README.md`。"
    )


def summarize_root(root: str, multi: bool, role: str) -> str:
    sdlc_dir = os.path.join(root, "_sdlc")
    readme_exists = os.path.isfile(os.path.join(sdlc_dir, "README.md"))
    manifest = load_manifest(root)

    scrum_dir = os.path.join(sdlc_dir, "scrum")
    scrum_ref_path = os.path.join(scrum_dir, "_ref.md")
    has_scrum_ref = os.path.isfile(scrum_ref_path)
    is_outline_scrum = False
    if has_scrum_ref:
        try:
            with open(scrum_ref_path, "r", encoding="utf-8") as rf:
                is_outline_scrum = "outline" in rf.read().lower()
        except Exception:
            is_outline_scrum = False

    valid_sprints = []
    invalid_sprints = []
    if os.path.isdir(scrum_dir):
        for fname in sorted(os.listdir(scrum_dir)):
            if fname.startswith("sprint") and fname.endswith(".md"):
                if VALID_SPRINT_RE.match(fname):
                    valid_sprints.append(fname)
                else:
                    invalid_sprints.append(fname)

    label = f"[{os.path.basename(root)}] " if multi else ""
    parts = [
        f"[gzdc-sdlc] {label}已启用 `_sdlc/` 极简研发工作流（scrum / design / deploy）。",
        ROLE_BANNERS.get(role, ROLE_BANNERS["solo"]),
    ]
    if readme_exists:
        parts.append("查子项目边界、环境配置或 `_ref.md` 外部路径请先读 `_sdlc/README.md`。")
    else:
        parts.append("警告：缺少总指引 `_sdlc/README.md`，请尽快补建。")

    cur_ver = manifest.get("currentVersion")
    if isinstance(cur_ver, str) and cur_ver.strip():
        parts.append(f"当前基准版本：{cur_ver.strip()}。")

    active_subs = manifest.get("activeSubprojects") or []
    if isinstance(active_subs, list) and active_subs:
        parts.append(f"活跃子项目：{', '.join(str(s) for s in active_subs)}。")

    frozen = get_frozen_patterns(manifest)
    if frozen:
        parts.append(f"已冻结路径（全局严禁读取、搜索或修改）：{', '.join(frozen)}。")

    if has_scrum_ref:
        if is_outline_scrum:
            parts.append(
                "Scrum 托管于 Outline（详见 `_sdlc/scrum/_ref.md`，须通过 `outline` MCP 核查/更新活跃 `sprint{x.y.z}`，严禁在本地 `_sdlc/scrum/` 新建实体文件）。"
            )
        else:
            parts.append("Scrum 为外部引用模式（详见 `_sdlc/scrum/_ref.md`，严禁在本地 `_sdlc/scrum/` 新建实体文件）。")
        if valid_sprints or invalid_sprints:
            parts.append("双源告警：`_sdlc/scrum/` 已存在 `_ref.md`，请清理残留的本地 `sprint*.md` 防止双写分裂。")
    else:
        if valid_sprints:
            parts.append(f"当前本地活跃迭代：{', '.join(valid_sprints)}。")
        else:
            parts.append("当前 `_sdlc/scrum/` 下无活跃 `sprint{x.y.z}.md`，改码前请先确认或按十进制进位补建迭代文件。")

        if invalid_sprints:
            parts.append(
                f"命名告警：检测到不符合纯数字 `{{x.y.z}}` 规范的迭代文件 `{', '.join(invalid_sprints)}`，请重命名为 `sprint{{x.y.z}}.md`。"
            )

    parts.append(summarize_git_state(root, manifest, role))

    envs_cfg = manifest.get("environments")
    if isinstance(envs_cfg, dict) and envs_cfg:
        env_items = ", ".join(
            f"{k} ({str(v).strip()})" if str(v).strip() else str(k)
            for k, v in envs_cfg.items()
        )
        parts.append(f"已登记部署环境与 IP：{env_items}。")
    elif role in ("solo", "tech-lead") and not isinstance(envs_cfg, dict):
        parts.append(
            "环境与 IP 配置（待确认）：`_sdlc/manifest.json` 尚未记录 `environments`（实际部署环境与对应 IP 地址）。"
            "初始化或未知 `dev/test/uat/prd` 环境时，请向用户询问实际拥有的环境（不一定有全套环境，如可能仅有 `dev+prd` 或 `uat+prd`）并记录对应的 IP 地址。"
        )

    dp_cfg = manifest.get("designPreview")
    if isinstance(dp_cfg, dict):
        tdir = str(dp_cfg.get("targetDir") or "").strip()
        dprefix = str(dp_cfg.get("domainPrefix") or dp_cfg.get("previewUrl") or "").strip().rstrip("/")
        if tdir and tdir.lower() != "none":
            url_note = (
                f"，域名前缀：`{dprefix}`（原型预览网址：`{dprefix}/<subproject>/index.html`）"
                if dprefix
                else "（尚未配置 `domainPrefix` 域名前缀，请向用户补充确认以便设计好原型后直接给出网站预览地址）"
            )
            parts.append(f"原型预览 Web Server：本机目录 `{tdir}`{url_note}。")
    elif role in ("solo", "tech-lead"):
        parts.append(
            "原型预览配置（待确认）：`_sdlc/manifest.json` 尚未配置 `designPreview`。"
            "开始规划或涉及界面工作前，请直接向用户询问本机 Web Server 目录（`targetDir`）与访问域名前缀（`domainPrefix`，无需询问是否 `remote`；不启用记 `none`）并持久化，以便设计好原型后直接把对应网站地址发给 PO。"
        )

    return " ".join(parts)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = None

    if not isinstance(payload, dict):
        print(json.dumps({}))
        return

    host = resolve_host(sys.argv, payload)
    role = resolve_role(sys.argv)
    roots = find_all_sdlc_roots(payload)
    if not roots:
        base_ws = get_base_dir(payload) or str(payload.get("workspace_root") or os.getcwd())
        anchor_root, anchor_file = find_hub_anchor_root(base_ws)
        tl_anchor = os.path.join(anchor_root or base_ws, ".role.tech-lead.md")
        if role == "tech-lead" and os.path.isfile(tl_anchor):
            msg = (
                "[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `.role.tech-lead.md`，但尚未初始化 `_sdlc/` 目录："
                "当人类 PO 发送初始化指令，或首次向你提出业务需求时，请先读取 `.role.tech-lead.md` 中由 `agent-hub` 预配下发的完整参数"
                "（`projectCode`、`initialVersion`、`devBranch`、`designPreview`、`environments`、`scrumBackend` / `outlineRootFolder`），"
                "**100% 免询问**自动调用 `gzdc-sdlc-init` 完成 `_sdlc/` 初始化（迁移存量脚本前先写 `_sdlc/.init-lock`、提交前删除；子项目/`has_ui`/DB 直接看代码与 `AGENTS.md` 识别，存量数据库与部署脚本统一迁入 `_sdlc/` 并推送 `devBranch`；"
                "**若发生了存量脚本迁移，必须在回复中向用户清晰列出 `原路径 -> _sdlc 新路径` 的迁移对照清单**），严禁绕过 `_sdlc/` 直接修改业务源码！"
            )
            if host in ("claude", "codex", "qwen"):
                rules_text = load_bundled_rules()
                if rules_text:
                    msg = f"{msg}\n\n{rules_text}"
        elif role in ("developer", "ops", "qa") and anchor_root:
            msg = (
                f"[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `{anchor_file}`（当前角色：`{role}`），但尚未初始化 `_sdlc/` 目录："
                "硬门禁已开启防抢跑写保护，**严禁绕过 `_sdlc/` 直接编写或修改任何业务代码**！请直接提示先由 `@Tech-Lead` 完成 `gzdc-sdlc-init` 初始化与 Sprint 锁单，并在回复末尾单独输出 `👉 交接：@Tech-Lead`。"
            )
            if host in ("claude", "codex", "qwen"):
                rules_text = load_bundled_rules()
                if rules_text:
                    msg = f"{msg}\n\n{rules_text}"
        else:
            role_note = f"（当前插件角色：`{role}`）" if role != "solo" else ""
            msg = (
                f"[gzdc-sdlc] 当前工作区未启用 `_sdlc/`{role_note}（插件处于待命状态，常规开发请求请正常执行；"
                "仅当用户明确要求初始化或接入 gzdc-sdlc 时，才调用 `gzdc-sdlc-init` 或 `gzdc-project-onboarder`）。"
            )
    else:
        multi = len(roots) > 1
        msg = "\n".join(summarize_root(r, multi, role) for r in roots)
        if host in ("claude", "codex", "qwen"):
            rules_text = load_bundled_rules()
            if rules_text:
                msg = f"{msg}\n\n{rules_text}"

    emit_session_context(host, msg)


if __name__ == "__main__":
    main()
