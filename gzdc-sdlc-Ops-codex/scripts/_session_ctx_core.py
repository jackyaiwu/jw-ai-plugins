#!/usr/bin/env python3
"""Core implementation for SessionStart hook (cached as .pyc via thin session-context.py entrypoint)."""

from __future__ import annotations

import json
import os
import sys

if False:  # pragma: no cover
    from typing import Any, Optional

from _sdlc_utils import (
    begin_turn_caches,
    build_session_context,
    detect_hub_config_drift,
    detect_hub_role_anchor,
    end_turn_caches,
    find_all_sdlc_roots,
    find_hub_anchor_root,
    format_environment_entry,
    get_base_dir,
    get_frozen_patterns,
    inspect_git_repo,
    lazy_re,
    load_manifest,
    parse_scrum_outline_ref,
    read_git_head_branch,
    recommend_dev_branch,
    resolve_host,
    resolve_role,
    resolve_role_at_sdlc_root,
)

VALID_SPRINT_RE = lazy_re(r"^sprint\d+\.\d+\.\d+\.md$")

ROLE_BANNERS = {
    "solo": "当前角色模式：单兵全栈（`solo` · 桌面 IDE 交互版，支持 `local` 与远端环境）。",
    "tech-lead": (
        "当前角色模式：`@Tech-Lead`（技术 Leader · 产品原型、技术方案设计与平台配置统筹，对接人类 PO）—— "
        "启用 Git 先 `git pull`；产出 1:1 同壳离线 HTML 原型与方案一律先置 `👀 待PO确认` 请 PO 确认（支持 `@Tech-Lead /collect` 5 分流）；"
        "常规热路径已内建于下方章程，开工免先读 `SKILL.md`；硬门禁 `deny` 编写业务源码与单测。"
    ),
    "developer": (
        "当前角色模式：`@Developer`（实现与自测 · 业务代码、单测与 `01_DDL`/`02_Seed` 开发者）—— "
        "常规热路径已内建于下方章程，开工第 1 轮直接执行单条复合 Git 同步与看板 `fetch`（免先读 `SKILL.md`）："
        "先置 `🟡 Dev开发中`，免建 `.WorkTree` 完成编码自测 + `audit-sdlc.py --mode deliverable`，置 `🚀 待Ops部署` push 并输出 `👉 交接：@Ops`。"
    ),
    "ops": (
        "当前角色模式：`@Ops`（基础设施编排、分环境配置、数据迁移与远端多环境部署负责人）—— "
        "常规热路径已内建于下方章程，开工免先读 `SKILL.md`（`agent-hub` 严禁部署 `local`；非生产免确认自动部署，"
        "`prd` 必过 `audit-sdlc.py --mode pre-release` 置 `⏳ 待PO批准上线` 等 PO 批准；就绪置 `🔵 待QA验收({env})` 并输出 `👉 交接：@QA`）。"
    ),
    "qa": (
        "当前角色模式：`@QA`（独立审查与测试验证裁判）—— "
        "常规热路径已内建于下方章程，开工第 1 轮直接同步分支与 `fetch` 看板（免先读 `SKILL.md`）："
        "免重跑 `audit-sdlc.py`/编译单测/探针，按单增量审查与实测（非生产纯说明文档就地直修 push；代码/配置问题新增 `🐛 缺陷` 置 `🔧 待Dev修复` / `⚠️ 待PO裁决`；"
        "`{env}` 全部 `✅ QA通过({env})` 且无待修单时统一输出 `👉 交接：@Tech-Lead`）。"
    ),
}


def _ensure_pyc_cache(scripts_dir: str) -> None:
    """One-time silent `.pyc` precompilation on first SessionStart for hosts installed without `install.py`."""
    if sys.dont_write_bytecode or not scripts_dir or not os.path.isdir(scripts_dir):
        return
    pycache_dir = os.path.join(scripts_dir, "__pycache__")
    try:
        if os.path.isdir(pycache_dir) and any(
            fn.startswith("_sdlc_utils.") and fn.endswith(".pyc") for fn in os.listdir(pycache_dir)
        ):
            return
        import compileall

        compileall.compile_dir(scripts_dir, maxlevels=1, quiet=2)
    except Exception:
        pass


def load_bundled_rules(scripts_dir: str, *, host: str = "", role: str = "") -> str:
    """Load full bundled SDLC rules for dynamic SessionStart injection.

    - Antigravity (all 5 roles): on-disk `../rules/AGENTS.md` is a `<300B` activation boundary pointer to avoid
      always-on prompt bloat in non-`_sdlc/` workspaces; full rules are loaded from `./solo_rules.md` (`solo`)
      or `./bundled_rules.md` (team roles) only when `_sdlc/` or `.role.*.md` is present.
    - Claude Code, Codex, Qwen Code: load `../rules/AGENTS.md` (hosts do not auto-mount plugin rules).
    """
    if host == "antigravity":
        fname = "solo_rules.md" if role == "solo" else "bundled_rules.md"
        rules_path = os.path.join(scripts_dir, fname)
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
                    f"`@Developer` 职责：单条命令 `git fetch origin --prune --tags` 零切分支读 `origin/{dev_branch}:_sdlc/manifest.json` 并检出 `{ver_hint}`"
                    f"（免建 `.WorkTree`：1~2 组热上下文直写，>=3 组或跨端重型组加 `_sdlc/.parallel-lock` 同目录并发），"
                    f"置 `🚀 待Ops部署` 推送 `origin/{ver_hint}`（不执行归档合入 `{dev_branch}`）。"
                )
            if role == "ops":
                return (
                    f"{header}"
                    f"`@Ops` 职责：单条命令 `git fetch origin --prune --tags` 同步并检出 `{ver_hint}`，"
                    f"维护 `_sdlc/deploy/infra/` 及 `02_Seed_{{env}}.sql`/`03_Data*.sql` 按环境规则部署（严禁建 worktree 或修改业务源码）。"
                )
            if role == "qa":
                return (
                    f"{header}"
                    f"`@QA` 职责：`git fetch origin --prune` 拉取 `{ver_hint}` 核对已部署 Commit，按单增量审查待测改动与变更面实测，"
                    f"非生产纯说明文档瑕疵直修 push，代码/配置问题改状态及新增 `🐛 缺陷` 任务（不建 worktree、不改业务源码与配置文件）。"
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
    norm_scripts_dir = os.path.normpath(scripts_dir)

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
        f"插件脚本目录：`{norm_scripts_dir}`（直跑 `python3 \"{norm_scripts_dir}/audit-sdlc.py\"` 或 `render-sdlc-readme.py`，免搜索路径）。",
    ]
    if readme_exists:
        parts.append(
            "唯一事实源为 `_sdlc/manifest.json`（`_sdlc/README.md` 为其自动渲染视图，免同时重读两份文件；全局自动忽略 `_sdlc/_archived/`）。"
        )
    else:
        parts.append(
            f"警告：缺少总指引 `_sdlc/README.md`，请直接运行 `python3 \"{norm_scripts_dir}/render-sdlc-readme.py\"` 自动生成。"
        )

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
            render_script = os.path.join(norm_scripts_dir, "render-sdlc-readme.py")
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
    begin_turn_caches()
    try:
        return _run_with_payload_inner(payload, argv, plugin_dir=plugin_dir)
    finally:
        end_turn_caches()


def _run_with_payload_inner(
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
    _ensure_pyc_cache(scripts_dir)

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
                f"[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `.role.tech-lead.md`（脚本目录：`{os.path.normpath(scripts_dir)}`），但尚未初始化 `_sdlc/` 目录："
                "当人类 PO 发送初始化指令或首次提出业务需求时，请读取 `.role.tech-lead.md` 预配参数，"
                "**100% 免询问**自动调用 `gzdc-sdlc-init` 单次一气呵成完成 `_sdlc/` 初始化（老项目迁移前建 `_sdlc/.init-lock`、提交前删除，"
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
