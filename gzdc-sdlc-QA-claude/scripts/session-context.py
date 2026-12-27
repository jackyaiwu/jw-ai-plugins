#!/usr/bin/env python3
"""SessionStart hook: Inject concise _sdlc/ dynamic workspace facts and role boundaries across Antigravity, Claude Code, Codex, and Qwen Code."""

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
        "当前角色模式：`@Tech-Lead`（技术 Leader · 主要负责产品原型与技术方案设计，对接人类 PO）—— "
        "启用 Git 时先 `git pull` 并从 `devBranch` 切出/同步 `{x.y.z}` 分支；产出 1:1 产品保真 `_sdlc/design/` 离线 HTML 原型并同步本机 Web Server 给出预览网址（原功能调整/加 CRUD 告知直通，新页面/大改版/复杂 `flow-*.html` 等确认）；"
        "拟定方案后置为 `👀 待PO确认`（禁塞入实施详情列）；飞书群收到 `@Tech-Lead /collect` 时按 5 分流整理人类讨论并停在人工门禁不自动派开发；"
        "PO 指令开始开发 Sprint 时必先拉取最新 `sprint{x.y.z}` 全量预检全部 Tasks 是否均已锁死「实施详情」为 `⚪ 待Dev开发`（补录裸单必先与 PO 确认原型与技术细节），再 `git push` 派单 `@Developer`；"
        "收到 `@QA` 回传某环境全量 `✅ QA通过({env})` 交接时，先同步最新进展向 PO 汇总汇报（非生产环境止步等指令，不输出交接也不自动派 `@Ops` 跨环境部署；`prd` 冒烟通过后汇报请 PO 确认结项，获确认后执行 `gzdc-sdlc-archive` 收口）；"
        "硬门禁全局 `deny` 直接编写业务源码与单元测试。"
    ),
    "developer": (
        "当前角色模式：`@Developer`（实现与自测 · 全自动流水线执行）—— "
        "开工前依次 `git fetch origin --prune --tags` → 同步 `devBranch` 获取最新 `{x.y.z}`（`git branch -d` 清理旧分支）→ 检出 `origin/{x.y.z}`；"
        "按已锁定「实施详情」与原型真实产品区（忽略 `data-prototype-only=\"true\"` 顶栏，优先 `🔧 待Dev修复` 再做 `⚪ 待Dev开发`，遇未锁定裸单退回 `@Tech-Lead`、冲突置 `⚠️ 待TL裁决`）："
        "单任务直通，多任务单轮严格零重叠分波写回 `依赖/波次` 列与 `🟡 Dev开发中`、建 `../.WorkTree` 并发唤起 `gzdc-task-coder` 编码，串行合并回 `{x.y.z}` 并即刻删除 worktree；"
        "全波次合流后统一跑 1 次全量测试构建 + `gzdc-deliverable-auditor` 自检（Codex `spawn_agent` 后必调 `wait_agent`，严禁停在自审 `PASS` 提前退出），同轮置为 `🚀 待Ops部署`、`git push origin {x.y.z}` 并输出 `👉 交接：@Ops`。"
    ),
    "ops": (
        "当前角色模式：`@Ops`（多环境部署与数据库存量影响核查员）—— "
        "部署前依次 `git fetch origin --prune --tags` → 同步 `devBranch` 获取最新 `{x.y.z}` → 检出 `origin/{x.y.z}`；"
        "只读对比 `delta/{x.y.z}/` 与目标环境 `{env}` 存量数据（仅更新状态列，不增删任务或改实施详情）：`local/dev/test/uat/cs` 免确认自动部署（缺 `03_Data` 或报错置 `🔧 待Dev修复` 打回开发，2 次未过置 `⚠️ 待PO裁决` 熔断通知 PO）；"
        "`prd` 必先过 `gzdc-release-gatekeeper (pre-release)` 并置 `⏳ 待PO批准上线` 等 PO 当轮确认（无头模式用单次 `.prd-deploy-lock` 放行并即刻清理，异常即刻置 `⚠️ 待PO裁决` 通知 PO）；"
        "部署 `{env}` 就绪后置为 `🔵 待QA验收({env})` 并输出 `👉 交接：@QA`；硬门禁锁定业务代码、原型与 `deploy/` 脚本 100% 只读。"
    ),
    "qa": (
        "当前角色模式：`@QA`（独立审查与测试验证裁判）—— "
        "测试前依次 `git fetch origin --prune --tags` → 同步 `devBranch` 获取最新 `{x.y.z}` → 检出 `origin/{x.y.z}`；"
        "对 `🔵 待QA验收({env})` 任务在非生产执行 `git diff devBranch...{x.y.z}` 审查 + 全量正负向实测、在 `prd` 仅做无损只读 Smoke Test："
        "不出冗余报告——无问题置 `✅ QA通过({env})`；有问题在 `sprint{x.y.z}` 新增 `🐛 缺陷` 任务（严重置原任务 `❌ QA未通过({env})`、小问题置 `✅ QA通过({env})`；非生产缺陷置 `🔧 待Dev修复` 并输出 `👉 交接：@Developer`，`prd` 异常置 `⚠️ 待PO裁决` 告警 PO）；"
        "当 `{env}` 本轮待测任务全部 `✅ QA通过({env})` 且无在途 `🔧 待Dev修复` 单时，统一输出 `👉 交接：@Tech-Lead` 回传总控汇总汇报 PO；硬门禁锁定业务源码、开发单测、原型与部署脚本只读。"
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
                    f"`@Tech-Lead` 职责：从 `{dev_branch}` 切出 `{ver_hint}` 锁死契约推送派单（不建 worktree 改源码）；"
                    f"上线归档时拉取 `{ver_hint}` 合流回 `{dev_branch}`、打 `{ver_hint}` tag 推送并删 `{ver_hint}` 分支。"
                )
            if role == "developer":
                return (
                    f"{header}"
                    f"`@Developer` 职责：先 `git fetch origin --prune` 同步 `{dev_branch}` 获取最新版本号，"
                    f"检出 `{ver_hint}` 在本机 `{wt_root}` 建 worktree 独立开发并合并回本机 `{ver_hint}` 后删 worktree，"
                    f"置为 `🚀 待Ops部署` 推送 `origin/{ver_hint}`（不执行归档合入 `{dev_branch}`）。"
                )
            if role == "ops":
                return (
                    f"{header}"
                    f"`@Ops` 职责：先 `git fetch origin --prune` 同步 `{dev_branch}` 与 `{ver_hint}`，"
                    f"核查 DB 存量数据影响并按环境规则只读部署（不改任何业务源码或部署脚本、不建 worktree）。"
                )
            if role == "qa":
                return (
                    f"{header}"
                    f"`@QA` 职责：先 `git fetch origin --prune` 同步 `{dev_branch}` 与 `{ver_hint}`，"
                    f"对比 `{dev_branch}...{ver_hint}` 独立审查与环境实测，更新状态及新增 `🐛 缺陷` 任务（不建 worktree、不改业务源码）。"
                )
            return (
                f"{header}"
                f"新 Sprint 从 `{dev_branch}` 切出 `{ver_hint}` 分支（多任务在 `{wt_root}` 建 worktree 开发合并回 `{ver_hint}` 后删 worktree）；"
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
            "环境与 IP 配置（待确认）：`_sdlc/manifest.json` 尚未记录 `environments`，请向用户确认实际部署环境与对应 IP。"
        )

    dp_cfg = manifest.get("designPreview")
    if isinstance(dp_cfg, dict):
        tdir = str(dp_cfg.get("targetDir") or "").strip()
        dprefix = str(dp_cfg.get("domainPrefix") or dp_cfg.get("previewUrl") or "").strip().rstrip("/")
        if tdir and tdir.lower() != "none":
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
    base_ws = get_base_dir(payload) or str(payload.get("workspace_root") or os.getcwd())
    role = resolve_role(sys.argv, base_ws)
    roots = find_all_sdlc_roots(payload)
    if not roots:
        anchor_root, anchor_file = find_hub_anchor_root(base_ws)
        tl_anchor = os.path.join(anchor_root or base_ws, ".role.tech-lead.md")
        if role == "tech-lead" and os.path.isfile(tl_anchor):
            msg = (
                "[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `.role.tech-lead.md`，但尚未初始化 `_sdlc/` 目录："
                "当人类 PO 发送初始化指令或首次提出业务需求时，请读取 `.role.tech-lead.md` 预配参数，"
                "**100% 免询问**自动调用 `gzdc-sdlc-init` 完成 `_sdlc/` 初始化（老项目迁移前建 `_sdlc/.init-lock`、提交前删除，"
                "并在回复中列出 `原路径 -> _sdlc 新路径` 的迁移对照清单），严禁绕过 `_sdlc/` 直接修改业务源码！"
            )
            if host in ("claude", "codex", "qwen"):
                rules_text = load_bundled_rules()
                if rules_text:
                    msg = f"{msg}\n\n{rules_text}"
        elif role in ("developer", "ops", "qa") and anchor_root:
            msg = (
                f"[gzdc-sdlc] 当前工作区检测到 `agent-hub` 角色锚点 `{anchor_file}`（当前角色：`{role}`），但尚未初始化 `_sdlc/` 目录："
                "硬门禁已开启防抢跑写保护，严禁直接编写业务代码！请提示先由 `@Tech-Lead` 完成初始化，并在末尾输出 `👉 交接：@Tech-Lead`。"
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
