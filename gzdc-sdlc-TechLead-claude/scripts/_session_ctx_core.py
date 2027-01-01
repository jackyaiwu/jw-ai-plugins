#!/usr/bin/env python3
"""Core implementation for SessionStart hook (cached as .pyc via thin session-context.py entrypoint)."""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any, Optional

from _sdlc_utils import (
    build_session_context,
    detect_hub_config_drift,
    detect_hub_role_anchor,
    find_all_sdlc_roots,
    find_hub_anchor_root,
    format_environment_entry,
    get_base_dir,
    get_frozen_patterns,
    inspect_git_repo,
    load_manifest,
    parse_scrum_outline_ref,
    read_git_head_branch,
    recommend_dev_branch,
    resolve_host,
    resolve_role,
    resolve_role_at_sdlc_root,
)

VALID_SPRINT_RE = re.compile(r"^sprint\d+\.\d+\.\d+\.md$")

ROLE_BANNERS = {
    "solo": "当前角色模式：单兵全栈（`solo` · 桌面 IDE 交互版，支持 `local` 与远端环境）。",
    "tech-lead": (
        "当前角色模式：`@Tech-Lead`（技术 Leader · 产品原型、技术方案设计与平台配置统筹，对接人类 PO）—— "
        "启用 Git 时先 `git pull`，以 `_sdlc/manifest.json` 为唯一 Golden Source（改动后跑 `render-sdlc-readme.py` 重绘 `_sdlc/README.md`）；"
        "产出 1:1 产品保真 `_sdlc/design/` 离线纯 HTML/CSS/JS 全功能同壳原型（SPA `pages/*.js` 或多页共享 `shell.js`，禁编译 bundle 与孤立无外壳页、禁把业务导航放进演示顶栏，整目录同步 Web Server 并始终发统一主入口 `index.html` + 产品内点击路径：无论原型改动大小一律先置 `👀 待PO确认` 停下请 PO 预览确认，严禁小改直通）；"
        "拟定方案置 `👀 待PO确认`（禁塞入实施详情列），`@Tech-Lead /collect` 按 5 分流整理人类讨论并止步人工门禁；"
        "PO 确认后默认仅锁死 `⚪ 待Dev开发` 登记到 Sprint 推送分支（不派单），仅在 PO 明确选择「开发当前任务」（指定 TaskID 清单并自动带上未开发前置依赖单）或「执行整个 Sprint」（全量预检无未锁定单后）才输出 `👉 交接：@Developer`（单 Sprint 超 15 单时温和提醒 PO 可适时封版归档）；"
        "收到 `@QA` 回传某环境全量 `✅ QA通过({env})` 交接时，先同步进展向 PO 汇总汇报（非生产止步等指令，不输出交接也不自动派 `@Ops` 跨环境部署；`prd` 冒烟通过请 PO 确认后跑 `gzdc-sdlc-archive` + `audit-sdlc.py --mode post-archive`）；"
        "硬门禁 `deny` 编写业务源码与单测。"
    ),
    "developer": (
        "当前角色模式：`@Developer`（实现与自测 · 业务代码、单测与 `01_DDL`/`02_Seed` 开发者）—— "
        "平台 `configRevision` 一致后，严格按上游派单范围（指定 `<TaskID>` 清单自动带上未开发前置依赖单、不动其他已登记单，或执行整个 Sprint）及已锁定「实施详情」与原型真实产品区（忽略 `data-prototype-only=\"true\"` 顶栏，优先 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`）："
        "开工先短前缀打卡置 `🟡 Dev开发中`；免建 `.WorkTree`——同文件任务聚类（Cluster）后，`1~2` 个常规组直接在 `{x.y.z}` 主工作区热上下文一气呵成写完，`>= 3` 个独立组（或 `2` 个跨前后端重型模块组）时先写临时 `_sdlc/.parallel-lock`（登记公共禁改文件）再同目录并发唤起零重叠 `AllowedFiles` 的 `gzdc-task-coder` 子智能体，返回后立即 `rm -f _sdlc/.parallel-lock` 由主控补齐公共入口（`deploy/infra/`、分环境 `02_Seed_{env}` 与 `03_Data*` 归 `@Ops`，严禁越权）；"
        "统一跑 1 次全量测试构建 + `audit-sdlc.py --mode deliverable` 秒级自检（严禁停在自审 `PASS` 提前退出），短前缀（标准 8 列前 7 列，兼容 9 列旧表前 8 列）置为 `🚀 待Ops部署`、`git commit & push origin {x.y.z}` 并输出 `👉 交接：@Ops`。"
    ),
    "ops": (
        "当前角色模式：`@Ops`（基础设施编排、数据迁移与远端多环境部署负责人）—— "
        "`agent-hub` 模式下严禁部署 `local` 本机环境；全权维护扁平化 `_sdlc/deploy/infra/{dockerfiles,<env>}/`（淘汰旧脚本 `git mv` 归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`，迭代按 `git diff <devBranch>...{x.y.z}` 识别变更资源）、首次新建尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 环境初始种子及 `delta/{x.y.z}/` 分环境 `02_Seed_{env}.sql`、`03_Data*.sql`："
        "`dev/test/uat/cs` 免确认自动部署（新空库自动跑 `full/` + `delta/`，存量库写 `03_Data` 执行推送；仅业务代码或 `01_DDL` 缺陷置 `🔧 待Dev修复` 打回 `@Developer`）；"
        "`prd` 先跑 `audit-sdlc.py --mode pre-release` 与只读预检，置 `⏳ 待PO批准上线` 等 PO 当轮批准后用单次 `.prd-deploy-lock` 执行即删；"
        "就绪后汇报实际可达地址，短前缀置 `🔵 待QA验收({env})` 并输出 `👉 交接：@QA`。"
    ),
    "qa": (
        "当前角色模式：`@QA`（独立审查与测试验证裁判）—— "
        "对 `🔵 待QA验收({env})` 任务免重跑 `audit-sdlc.py` 与本地编译/Lint/单测、直接采信 `@Ops` 容器存活与 `/health` 探针、按需定点读原型（无 UI 变更零读取）："
        "非生产执行按单增量 `git diff` 契约/安全/边界审查（同 commit 跨环境晋级免重做静态审查）+ `{env}` 变更业务正负向实测，`prd` 仅针对本版变更只读入口做无损 Smoke Test；"
        "不出冗余报告——非生产遇到纯说明文档（`README*.md`/`CHANGELOG.md`/`doc/**/*.md`/`docs/**/*.md`，不含 `.env.example` 等任何配置或契约文件）笔误或漏同步时直接就地修改并 `git commit & push` 免提单打回；无代码/配置问题短前缀置 `✅ QA通过({env})`；有代码或配置问题在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重置原任务 `❌ QA未通过({env})`、小问题置 `✅ QA通过({env})`；非生产代码/DDL 缺陷置 `🔧 待Dev修复` 交接 `@Developer`、部署配置缺陷交接 `@Ops`，`prd` 全仓只读且遇异常置 `⚠️ 待PO裁决` 告警 PO）；"
        "当 `{env}` 待测任务全部 `✅ QA通过({env})` 且无在途待修单时，统一输出 `👉 交接：@Tech-Lead` 回传总控汇总汇报 PO。"
    ),
}


def load_bundled_rules(scripts_dir: str, *, host: str = "", role: str = "") -> str:
    """Load full bundled SDLC rules for dynamic SessionStart injection.

    - Claude Code, Codex, Qwen Code: load `../rules/AGENTS.md` (hosts do not auto-mount plugin rules).
    - Antigravity `solo`: on-disk `../rules/AGENTS.md` is a `<300B` activation boundary pointer to avoid
      always-on prompt bloat in non-`_sdlc/` workspaces, so full `solo` rules are loaded from `./solo_rules.md`
      only when `_sdlc/` is present.
    """
    if host == "antigravity":
        if role != "solo":
            return ""
        rules_path = os.path.join(scripts_dir, "solo_rules.md")
    elif host in ("claude", "codex", "qwen"):
        rules_path = os.path.normpath(os.path.join(scripts_dir, "..", "rules", "AGENTS.md"))
    else:
        return ""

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
        if dev_branch:
            cur_br = read_git_head_branch(root)
            cur_br_note = f"，当前分支：`{cur_br}`" if cur_br else ""
            header = f"Git 工作流：已启用（开发基准分支：`{dev_branch}`{cur_br_note}）。"
            if role == "solo":
                return (
                    f"{header}"
                    f"新 Sprint 从 `{dev_branch}` 切出 `{ver_hint}` 分支并在该分支热上下文直通开发（免建 `.WorkTree`）；"
                    f"归档时合并回 `{dev_branch}`、打 `{ver_hint}` tag 推送后删本地 `{ver_hint}` 分支。"
                )
            if role == "tech-lead":
                return (
                    f"{header}"
                    f"`@Tech-Lead` 职责：从 `{dev_branch}` 切出 `{ver_hint}` 锁死契约推送派单（不建 worktree 改源码）；"
                    f"上线归档时拉取 `{ver_hint}` 合流回 `{dev_branch}`、打 `{ver_hint}` tag 推送并删 `{ver_hint}` 分支。"
                )
            if role == "developer":
                return (
                    f"{header}"
                    f"`@Developer` 职责：先 `git fetch origin --prune --tags` + `git show origin/{dev_branch}:_sdlc/manifest.json` 免切分支读最新版本号，"
                    f"检出 `{ver_hint}`（免建 `.WorkTree`：1~2 个常规任务组直接在主工作区热上下文写完；>= 3 个聚类组或 2 个跨端重型组时写临时 `_sdlc/.parallel-lock` 同目录并发唤起 `gzdc-task-coder`，删锁后统一构建提交），"
                    f"置为 `🚀 待Ops部署` 推送 `origin/{ver_hint}`（不执行归档合入 `{dev_branch}`）。"
                )
            if role == "ops":
                return (
                    f"{header}"
                    f"`@Ops` 职责：先 `git fetch origin --prune --tags` + `git show origin/{dev_branch}:_sdlc/manifest.json` 同步 `{ver_hint}`，"
                    f"在 `{ver_hint}` 分支维护 `_sdlc/deploy/infra/`（旧脚本归档至 `_sdlc/_archived/<YYYYMMDD>/deploy/infra/`）及 `02_Seed_{{env}}.sql`/`03_Data*.sql` 并按环境规则部署（严禁建 worktree 或修改业务源码）。"
                )
            if role == "qa":
                return (
                    f"{header}"
                    f"`@QA` 职责：先 `git fetch origin --prune` 拉取 `{ver_hint}` 分支并核对已部署 Commit，按单增量审查待测改动（同 commit 跨环境晋级免重审）与环境变更面实测，"
                    f"非生产纯说明文档瑕疵可直接就地纠偏 push，代码/配置问题更新状态及新增 `🐛 缺陷` 任务（不建 worktree、不改业务源码与配置文件）。"
                )
            return (
                f"{header}"
                f"新 Sprint 从 `{dev_branch}` 切出 `{ver_hint}` 分支并在主工作区开发（免建 `.WorkTree`）；"
                f"归档时合并回 `{dev_branch}`、打 `{ver_hint}` tag 推送后删本地 `{ver_hint}` 分支。"
            )

    if role in ("developer", "ops", "qa"):
        return (
            f"Git 状态（待 `@Tech-Lead` 初始化）：`_sdlc/manifest.json` 尚未配置 `git` 字段。"
            f"当前角色 `{role}` 受门禁保护无权修改 `manifest.json` / `_sdlc/README.md`，请暂停并通知 `@Tech-Lead` 初始化。"
        )

    info = inspect_git_repo(root)
    if not info["is_repo"]:
        return (
            "Git 状态（待确认）：当前工作区未初始化 Git。"
            "开工前请询问用户是否 `git init` 及指定开发基准分支；若不启用 Git，记 `git.enabled: false`。"
        )

    branches = info["branches"]
    cur_br = info["current_branch"]
    rec_br = recommend_dev_branch(branches, cur_br)
    if len(branches) <= 1:
        only_br = branches[0] if branches else (cur_br or "main")
        return (
            f"Git 状态（待确认）：当前仅有 1 个本地分支 `{only_br}`（建议直接使用 `{only_br}` 或切出新分支 `dev` 作为开发基准分支），"
            "请向用户确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。"
        )

    br_list = ", ".join(f"`{b}`" for b in branches)
    cur_note = f"（当前位于 `{cur_br}`）" if cur_br else ""
    return (
        f"Git 状态（待确认）：检测到多个本地分支 {br_list}{cur_note}（推荐优先使用 `{rec_br}` 作为开发基准分支），"
        "请向用户确认后写入 `_sdlc/manifest.json` 与 `_sdlc/README.md`。"
    )


def summarize_root(root: str, multi: bool, role: str, scripts_dir: str) -> str:
    sdlc_dir = os.path.join(root, "_sdlc")
    readme_exists = os.path.isfile(os.path.join(sdlc_dir, "README.md"))
    manifest = load_manifest(root)

    scrum_dir = os.path.join(sdlc_dir, "scrum")
    scrum_ref_path = os.path.join(scrum_dir, "_ref.md")
    outline_info = parse_scrum_outline_ref(scrum_ref_path)
    has_scrum_ref = bool(outline_info.get("exists"))
    is_outline_scrum = bool(outline_info.get("is_outline"))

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
        f"[gzdc-sdlc] {label}已启用 `_sdlc/` 极简研发工作流（scrum / design / deploy / test）。",
        ROLE_BANNERS.get(role, ROLE_BANNERS["solo"]),
    ]
    if readme_exists:
        parts.append(
            "唯一事实源为 `_sdlc/manifest.json`（`_sdlc/README.md` 为其自动渲染视图，免同时重读两份文件；全局自动忽略 `_sdlc/_archived/`）。"
        )
    else:
        parts.append("警告：缺少总指引 `_sdlc/README.md`，请运行插件 `scripts/render-sdlc-readme.py` 从 `_sdlc/manifest.json` 自动生成。")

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
            meta_bits: list[str] = []
            if outline_info.get("server"):
                meta_bits.append(f"Server=`{outline_info['server']}`")
            if outline_info.get("collection"):
                meta_bits.append(f"Collection=`{outline_info['collection']}`")
            nodes = outline_info.get("nodes") or []
            if nodes:
                node_str = ", ".join(f"{title}=`{uid}`" for title, uid in nodes)
                meta_bits.append(f"直连 Document UUID: [{node_str}]")
            uuid_hint = (
                f"；{'，'.join(meta_bits)} — 开局可直接调用 `outline` MCP `fetch` 免先读 `_ref.md`"
                if meta_bits
                else ""
            )
            parts.append(
                f"Scrum 托管于 Outline（详见 `_sdlc/scrum/_ref.md`{uuid_hint}；改状态仅 patch 前 7 列［兼容存量 9 列旧表前 8 列］且禁传 `includeContent: true`，严禁在本地 `_sdlc/scrum/` 新建实体文件）。"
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
    is_hub_managed = bool(detect_hub_role_anchor(root))
    if isinstance(envs_cfg, dict) and envs_cfg:
        env_items = ", ".join(
            format_environment_entry(str(k), v)
            for k, v in envs_cfg.items()
            if not (is_hub_managed and str(k).strip().lower() == "local")
        )
        if env_items:
            parts.append(f"已登记部署环境：{env_items}。")
    elif role in ("solo", "tech-lead") and not isinstance(envs_cfg, dict):
        parts.append(
            "环境配置（待确认）：`_sdlc/manifest.json` 尚未记录 `environments`，请对齐实际部署环境并重绘 `_sdlc/README.md`。"
        )

    dp_cfg = manifest.get("designPreview")
    if isinstance(dp_cfg, dict):
        tdir = str(dp_cfg.get("targetDir") or "").strip()
        dprefix = str(dp_cfg.get("domainPrefix") or dp_cfg.get("previewUrl") or "").strip().rstrip("/")
        if tdir and tdir.lower() != "none" and str(dp_cfg.get("mode") or "").lower() != "none":
            url_note = (
                f"，域名前缀：`{dprefix}`（原型预览网址：`{dprefix}/<subproject>/index.html`）"
                if dprefix
                else "（尚未配置 `domainPrefix` 域名前缀）"
            )
            parts.append(f"原型预览 Web Server：本机目录 `{tdir}`{url_note}。")
    elif role in ("solo", "tech-lead"):
        parts.append(
            "原型预览配置（待确认）：`_sdlc/manifest.json` 尚未配置 `designPreview`（本机 `targetDir` + `domainPrefix`，不启用记 `none`）。"
        )

    drift = (
        detect_hub_config_drift(root, manifest, is_outline_scrum=is_outline_scrum)
        if is_hub_managed
        else {}
    )
    if drift.get("has_drift"):
        reasons_str = "；".join(drift.get("reasons") or [])
        upd_note = f"（平台更新时间：{drift['configUpdatedAt']}）" if drift.get("configUpdatedAt") else ""
        anchor_file = drift.get("anchorFile") or ".role.*.md"
        anchor_rev = drift.get("anchorRevision") or ""
        if role == "tech-lead":
            render_script = os.path.normpath(os.path.join(scripts_dir, "render-sdlc-readme.py"))
            parts.append(
                f"【平台配置更新待对齐告警】：检测到 `{anchor_file}`{upd_note} 相对 `_sdlc/manifest.json` 发生变更（{reasons_str}；最新 `configRevision`: `{anchor_rev}`）！"
                f"开工前请优先按 `{anchor_file}` 最新配置更新 `_sdlc/manifest.json`（写入 `\"hubConfigRevision\": \"{anchor_rev}\"`，移除 `local` 环境，保留 `_sdlc/deploy/infra/local/` 物理文件不归档），"
                f"运行 `python3 \"{render_script}\"` 自动重绘 `_sdlc/README.md`（若 `scrumBackend` 切为 `outline` 同步执行 `gzdc-sdlc-migrate-outline`）；"
                "若部署环境发生变化，请在活跃 `sprint{x.y.z}` 建立环境迁移任务并推送分支后串行派单（需改多端代码配置派 `@Developer → @Ops → @QA`，纯部署环境与旧脚本归档/新库 `full/` 部署直接派 `@Ops → @QA`）。"
            )
        elif role in ("developer", "ops", "qa"):
            parts.append(
                f"【平台配置更新阻断告警】：检测到 `{anchor_file}`{upd_note} 相对仓库 `_sdlc/manifest.json` 存在未对齐更新（{reasons_str}）！"
                "请立即暂停当前业务开发/部署/测试动作，简要汇报检测到的平台配置更新并在末尾输出 `👉 交接：@Tech-Lead` 由总控先行完成事实源对齐与迁移派单。"
            )
    elif drift.get("anchorFile"):
        anchor_file = drift["anchorFile"]
        anchor_rev = drift.get("anchorRevision") or drift.get("manifestRevision") or "synced"
        parts.append(
            f"平台配置对账：已对齐 (configRevision={anchor_rev}) — 免重复读取 `{anchor_file}` 对账。"
        )

    return " ".join(parts)


def run_with_payload(
    payload: Any,
    argv: list[str],
    *,
    plugin_dir: Optional[str] = None,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}

    scripts_dir = (
        os.path.join(plugin_dir, "scripts")
        if plugin_dir
        else os.path.dirname(os.path.abspath(__file__))
    )
    host = resolve_host(argv, payload)
    base_ws = get_base_dir(payload) or str(payload.get("workspace_root") or os.getcwd())
    role = resolve_role(argv, base_ws, skip_upward_anchor_scan=True)
    roots = find_all_sdlc_roots(payload)
    if not roots:
        if role == "solo":
            return {}
        anchor_root, anchor_file = find_hub_anchor_root(base_ws)
        tl_anchor = os.path.join(anchor_root or base_ws, ".role.tech-lead.md")
        if role == "tech-lead" and os.path.isfile(tl_anchor):
            msg = (
                "[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `.role.tech-lead.md`，但尚未初始化 `_sdlc/` 目录："
                "当人类 PO 发送初始化指令或首次提出业务需求时，请读取 `.role.tech-lead.md` 预配参数，"
                "**100% 免询问**自动调用 `gzdc-sdlc-init` 完成 `_sdlc/` 初始化（老项目迁移前建 `_sdlc/.init-lock`、提交前删除，"
                "并在回复中列出 `原路径 -> _sdlc 新路径` 的迁移对照清单），严禁绕过 `_sdlc/` 直接修改业务源码！"
            )
            rules_text = load_bundled_rules(scripts_dir, host=host, role=role)
            if rules_text:
                msg = f"{msg}\n\n{rules_text}"
        elif role in ("developer", "ops", "qa") and anchor_root:
            msg = (
                f"[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `{anchor_file}`（当前角色：`{role}`），但尚未初始化 `_sdlc/` 目录："
                "硬门禁已开启防抢跑写保护，严禁直接编写业务代码！请提示先由 `@Tech-Lead` 完成初始化，并在末尾输出 `👉 交接：@Tech-Lead`。"
            )
            rules_text = load_bundled_rules(scripts_dir, host=host, role=role)
            if rules_text:
                msg = f"{msg}\n\n{rules_text}"
        else:
            msg = (
                f"[gzdc-sdlc] 当前工作区未启用 `_sdlc/`（当前插件角色：`{role}`）（插件处于待命状态，常规开发请求请正常执行；"
                "仅当用户明确要求初始化或接入 gzdc-sdlc 时，才调用 `gzdc-sdlc-init` 或 `gzdc-project-onboarder`）。"
            )
    else:
        eff_roles = [resolve_role_at_sdlc_root(role, r) for r in roots]
        multi = len(roots) > 1
        msg = "\n".join(
            summarize_root(r, multi, r_role, scripts_dir)
            for r, r_role in zip(roots, eff_roles)
        )
        primary_role = next((er for er in eff_roles if er != "solo"), eff_roles[0])
        rules_text = load_bundled_rules(scripts_dir, host=host, role=primary_role)
        if rules_text:
            msg = f"{msg}\n\n{rules_text}"

    return build_session_context(host, msg)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = None
    print(json.dumps(run_with_payload(payload, sys.argv), ensure_ascii=False))


if __name__ == "__main__":
    main()
