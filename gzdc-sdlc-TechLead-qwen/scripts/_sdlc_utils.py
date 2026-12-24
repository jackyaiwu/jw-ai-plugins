#!/usr/bin/env python3
"""Shared workspace discovery, manifest loading, role enforcement, glob matching, and multi-host Hook I/O helpers."""

from functools import lru_cache
import json
import os
import re
import subprocess
import time
from typing import Optional

SUPPORTED_HOSTS = ("antigravity", "claude", "codex", "qwen")
SUPPORTED_ROLES = ("solo", "tech-lead", "developer", "ops", "qa", "ba")

ROLE_ALIASES = {
    "solo": "solo",
    "default": "solo",
    "all": "solo",
    "tech-lead": "tech-lead",
    "techlead": "tech-lead",
    "tech_lead": "tech-lead",
    "tl": "tech-lead",
    "developer": "developer",
    "dev": "developer",
    "ops": "ops",
    "devops": "ops",
    "deployer": "ops",
    "qa": "qa",
    "tester": "qa",
    "ba": "ba",
    "business-analyst": "ba",
    "business_analyst": "ba",
    "analyst": "ba",
}

ACTIVE_SPRINT_FILE_RE = re.compile(r"^_sdlc/scrum/sprint\d+\.\d+\.\d+\.md$")
ARCHIVE_LOCK_REL = "_sdlc/.archive-lock"
INIT_LOCK_REL = "_sdlc/.init-lock"
INIT_LOCK_MAX_AGE_SECS = 1800
PRD_DEPLOY_LOCK_REL = ".agents/.prd-deploy-lock"
PRD_DEPLOY_LOCK_MAX_AGE_SECS = 900
WORKSPACE_CLI_CONFIG_PREFIXES = (".agents/", ".codex/", ".qwen/", ".claude/")
WORKSPACE_CLI_CONFIG_EXACT = (".mcp.json", ".agents", ".codex", ".qwen", ".claude")
MANAGED_CLI_MAIN_CONFIG_RE = re.compile(
    r"^(?:\.mcp\.json|\.agents/mcp_config\.json|\.codex/config\.toml|\.qwen/settings\.json|\.claude/settings(?:\.local)?\.json)$"
)
TECHLEAD_EXTRA_ALLOWED_PREFIXES = (*WORKSPACE_CLI_CONFIG_PREFIXES, "doc/", "docs/")
TECHLEAD_EXTRA_ALLOWED_EXACT = (
    ".gitignore",
    *WORKSPACE_CLI_CONFIG_EXACT,
    "doc",
    "docs",
)
TECHLEAD_ALLOWED_DOC_BASENAME_RE = re.compile(
    r"^(?:README(?:[._-][a-zA-Z0-9_-]+)?|CHANGELOG|AGENTS|CLAUDE)\.md$"
)
QA_ALLOWED_QA_PATH_RE = re.compile(
    r"^(?:(?!_sdlc/)(?:[a-zA-Z0-9._-]+/)*)(?:(?:e2e|qa|tests/e2e|tests/qa|playwright|playwright-report|cypress|test-results|\.qa)(?:/.*)?|(?:playwright|cypress|vitest\.e2e)\.config\.[a-zA-Z0-9]+)$"
)
PROTECTED_ROLE_ANCHOR_RE = re.compile(r"^\.role\.[^/]+\.md$")
PROTECTED_HOOK_TAMPER_RE = re.compile(
    r"^(?:(?:.+/)?hooks\.json|\.(?:agents|codex|qwen|claude)/(?:.+/)?(?:gzdc-sdlc[^/]*(?:/.*)?|(?:guard-sdlc-paths|guard-dangerous-cmd|_sdlc_utils|session-context)\.py))$"
)
DEFAULT_WORKTREE_DIR_RE = re.compile(r"^(.*?/\.worktree)/(.*)$", re.IGNORECASE)


def normalize_role(raw: str) -> str:
    cleaned = (raw or "").strip().lower()
    return ROLE_ALIASES.get(cleaned, "")


def resolve_role(argv: list[str]) -> str:
    """Determine active SDLC role from GZDC_SDLC_ROLE env var first, then '--role <name>' CLI flag, defaulting to 'solo'."""
    env_role = normalize_role(os.environ.get("GZDC_SDLC_ROLE", ""))
    if env_role in SUPPORTED_ROLES:
        return env_role

    if "--role" in argv:
        idx = argv.index("--role")
        if idx + 1 < len(argv):
            cli_role = normalize_role(argv[idx + 1])
            if cli_role in SUPPORTED_ROLES:
                return cli_role

    return "solo"


def resolve_host(argv: list[str], payload: dict) -> str:
    """Determine target agent host from CLI '--host <name>' flag or stdin payload shape."""
    if "--host" in argv:
        idx = argv.index("--host")
        if idx + 1 < len(argv):
            candidate = argv[idx + 1].strip().lower()
            if candidate in SUPPORTED_HOSTS:
                return candidate

    if isinstance(payload, dict):
        if "toolCall" in payload:
            return "antigravity"
        if "tool_name" in payload or "hook_event_name" in payload:
            return "claude"
    return "antigravity"


def extract_tool_invocation(payload: dict) -> tuple[str, dict]:
    """Normalize tool name and input arguments across Antigravity, Claude Code, Codex, and Qwen Code."""
    if not isinstance(payload, dict):
        return "", {}

    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        name = str(tool_call.get("name") or "")
        args = tool_call.get("args")
        return name, args if isinstance(args, dict) else {}

    name = str(payload.get("tool_name") or "")
    tool_input = payload.get("tool_input")
    return name, tool_input if isinstance(tool_input, dict) else {}


def emit_pre_tool_decision(
    host: str,
    allow: bool,
    reason: str = "",
    *,
    hard_deny: bool = False,
) -> None:
    """Emit PreToolUse permission response matching the target host's wire protocol.

    - `hard_deny=True`: Unconditional hard block across all 4 hosts (role boundary violations,
      split-brain `_ref.md` writes, or Developer/Ops/QA tampering with `full/` / frozen paths).
      Never bypassed by `GZDC_SDLC_ALLOW_PROTECTED=1` or headless `--dangerously-*` / `--yolo` flags.
    - `hard_deny=False`: Confirmable safety gate (`force_ask` on Antigravity, `ask` on Claude/Qwen,
      `deny` on Codex); can be pre-authorized across all 4 hosts via `GZDC_SDLC_ALLOW_PROTECTED=1`.
    """
    if not allow and not hard_deny and os.environ.get("GZDC_SDLC_ALLOW_PROTECTED") == "1":
        allow = True

    if host in ("claude", "qwen"):
        if allow:
            out = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow",
                }
            }
        else:
            out = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny" if hard_deny else "ask",
                    "permissionDecisionReason": reason,
                }
            }
        print(json.dumps(out, ensure_ascii=False))
        return

    if host == "codex":
        if allow:
            print(json.dumps({}))
        else:
            codex_reason = (
                reason
                if hard_deny
                else (
                    f"{reason}"
                    "（Codex 下如需执行已获用户明确批准的上线合流或受保护操作，"
                    "请由用户在终端以环境变量 GZDC_SDLC_ALLOW_PROTECTED=1 启动 Codex 会话或通过 /hooks 临时放行。）"
                )
            )
            out = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": codex_reason,
                }
            }
            print(json.dumps(out, ensure_ascii=False))
        return

    # Default: Antigravity
    if allow:
        print(json.dumps({"decision": "allow"}))
    elif hard_deny:
        print(json.dumps({"decision": "deny", "reason": reason}, ensure_ascii=False))
    else:
        print(json.dumps({"decision": "force_ask", "reason": reason}, ensure_ascii=False))


def emit_session_context(host: str, message: str) -> None:
    """Emit SessionStart context injection matching the target host's wire protocol."""
    if host in ("claude", "codex", "qwen"):
        out = {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": message,
            }
        }
        print(json.dumps(out, ensure_ascii=False))
        return

    out = {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": message,
                }
            }
        ]
    }
    print(json.dumps(out, ensure_ascii=False))


def strip_leading_dot_slash(path_str: str) -> str:
    s = path_str.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/").rstrip("/")


def detect_hub_role_anchor(root_dir: str) -> str:
    """Return the `.role.<role>.md` filename in `root_dir` (or empty string if not an agent-hub workspace)."""
    if not root_dir or not os.path.isdir(root_dir):
        return ""
    try:
        for fname in sorted(os.listdir(root_dir)):
            if PROTECTED_ROLE_ANCHOR_RE.match(fname) and os.path.isfile(os.path.join(root_dir, fname)):
                return fname
    except Exception:
        return ""
    return ""


def find_hub_anchor_root(start_path: str) -> tuple[str, str]:
    """Walk up from `start_path` to locate `(anchor_root, anchor_filename)` when `.role.*.md` is present."""
    if not start_path:
        return "", ""
    expanded = os.path.expanduser(start_path)
    cur = os.path.abspath(expanded)
    if not os.path.isdir(cur):
        cur = os.path.dirname(cur)
    while cur and os.path.isdir(cur):
        anchor = detect_hub_role_anchor(cur)
        if anchor:
            return cur, anchor
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return "", ""


def check_role_write_restriction(role: str, rel_posix: str, root: str = "") -> str:
    """Return a non-empty block reason if `role` is forbidden from writing `rel_posix` inside an _sdlc/ workspace."""
    if role == "solo":
        return ""

    clean = strip_leading_dot_slash(rel_posix)
    if not clean or clean == ".":
        return ""

    if PROTECTED_ROLE_ANCHOR_RE.match(clean):
        return (
            f"[gzdc-sdlc · 角色锚点保护] 当前角色 `{role}` 严禁修改由平台托管的角色身份锚点文件 `{clean}`。"
        )

    if PROTECTED_HOOK_TAMPER_RE.match(clean):
        return (
            f"[gzdc-sdlc · 门禁防篡改保护] 当前角色 `{role}` 严禁修改安全门禁配置或插件脚本 `{clean}`。"
        )

    if root and detect_hub_role_anchor(root) and MANAGED_CLI_MAIN_CONFIG_RE.match(clean):
        return (
            f"[gzdc-sdlc · 托管配置防篡改保护] 当前工作区由 `agent-hub` 统一托管（检测到角色锚点），"
            f"角色 `{role}` 严禁在运行期自行修改宿主 CLI/MCP 主配置文件 `{clean}`（扩展与 MCP 统一由 Hub 管理台下发）。"
        )

    if clean == PRD_DEPLOY_LOCK_REL and role != "ops":
        return (
            f"[gzdc-sdlc · 生产部署锁保护] 当前角色 `{role}` 严禁创建或修改生产部署审批锁 `{clean}`（仅限 @Ops 在获人类 PO 显式批准后单次创建并立即清理）。"
        )

    if role == "tech-lead":
        if root and has_active_init_lock(root):
            return ""
        if root:
            manifest = load_manifest(root)
            if has_active_archive_lock(root, manifest) and any(
                matches_sdlc_pattern(clean, pat) for pat in get_protected_full_patterns(manifest)
            ):
                return ""
        if (
            clean == "_sdlc"
            or clean.startswith("_sdlc/")
            or clean in TECHLEAD_EXTRA_ALLOWED_EXACT
            or any(clean.startswith(p) for p in TECHLEAD_EXTRA_ALLOWED_PREFIXES)
            or bool(TECHLEAD_ALLOWED_DOC_BASENAME_RE.match(os.path.basename(clean)))
        ):
            return ""
        return (
            f"[gzdc-sdlc · TechLead 角色门禁] 当前角色为 @Tech-Lead（技术 Leader · 产品原型与技术方案设计），严禁直接修改业务源码或单元测试文件 `{clean}`"
            "（仅允许维护 `_sdlc/` 治理契约与原型、`doc/` 架构文档、`README*.md` 及 MCP 配置；首次存量老项目迁移期间须先创建 `_sdlc/.init-lock`）。"
            "请将确定方案锁定至 `sprint{x.y.z}`「实施详情」列（及 `依赖/波次` 列前置依赖）后 `git push` 派单给 @Developer 执行。"
        )

    if role == "developer":
        if clean in ("_sdlc/README.md", "_sdlc/manifest.json", ARCHIVE_LOCK_REL, INIT_LOCK_REL):
            return (
                f"[gzdc-sdlc · Developer 角色门禁] 当前角色为 @Developer（编码与自测），严禁篡改项目治理事实源、门禁配置或归档/初始化锁 `{clean}`"
                "（版本基线、子项目矩阵与上线归档合流归属 @Tech-Lead 维护）。"
            )
        if clean == "_sdlc/design" or clean.startswith("_sdlc/design/"):
            return (
                f"[gzdc-sdlc · Developer 角色门禁] 当前角色为 @Developer（编码与自测），严禁直接修改已确认的产品原型或流程图 `{clean}`。"
                "如发现交互与契约冲突，请暂停并在群内反馈 @Tech-Lead 对齐。"
            )
        if (
            clean in ("_sdlc/scrum/README.md", "_sdlc/scrum/backlog.md", "_sdlc/scrum/_ref.md")
            or clean == "_sdlc/scrum/completed"
            or clean.startswith("_sdlc/scrum/completed/")
        ):
            return (
                f"[gzdc-sdlc · Developer 角色门禁] 当前角色为 @Developer，仅允许在活跃 `sprint{{x.y.z}}.md` 更新任务状态（`🟡 Dev开发中` / `🚀 待Ops部署` / `⚠️ 待TL裁决`），"
                f"严禁修改路线图总表、需求池或历史归档 `{clean}`。"
            )
        return ""

    if role == "ops":
        if (
            ACTIVE_SPRINT_FILE_RE.match(clean)
            or clean in WORKSPACE_CLI_CONFIG_EXACT
            or any(clean.startswith(p) for p in WORKSPACE_CLI_CONFIG_PREFIXES)
        ):
            return ""
        return (
            f"[gzdc-sdlc · Ops 角色门禁] 当前角色为 @Ops（多环境部署与数据库存量影响核查员），对仓库内所有业务源码、原型及部署/数据库脚本强制只读（严禁写入 `{clean}`；"
            "可写范围仅限活跃 `_sdlc/scrum/sprint{x.y.z}.md` 任务状态列流转［`🔵 待QA验收({env})` / `🔧 待Dev修复` / `⏳ 待PO批准上线` / `⚠️ 待PO裁决`，严禁增删任务或改实施详情］、本机 Workspace CLI 配置目录 `.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json` 及系统 `/tmp/` 临时目录）。"
            "若 `local`/`dev`/`test`/`uat` 部署发现需补充/修正 `03_Data` 迁移脚本或部署脚本报错，请将任务状态置为 `🔧 待Dev修复` 并通知 @Developer 修复（连续 2 次未通过则置为 `⚠️ 待PO裁决` 中断部署并通知 PO）；"
            "若 `prd` 部署前发现需补 `03_Data` 迁移或部署报错，请将状态置为 `⚠️ 待PO裁决` 立即中断并通知 PO 决策。"
        )

    if role == "qa":
        if (
            ACTIVE_SPRINT_FILE_RE.match(clean)
            or QA_ALLOWED_QA_PATH_RE.match(clean)
            or clean in WORKSPACE_CLI_CONFIG_EXACT
            or any(clean.startswith(p) for p in WORKSPACE_CLI_CONFIG_PREFIXES)
        ):
            return ""
        return (
            f"[gzdc-sdlc · QA 角色门禁] 当前角色为 @QA（独立代码审查与测试验证裁判），严禁修改业务源码、开发单元测试、原型或部署/数据库脚本 `{clean}`"
            "（可写范围仅限 `_sdlc/scrum/sprint{x.y.z}.md` 任务状态流转与新增 `🐛 缺陷` 任务、独立黑盒验收测试目录 `e2e/`、`qa/`、`tests/e2e/`、`tests/qa/`、`playwright/`、`cypress/`、`test-results/`、`.qa/`、系统 `/tmp/` 以及本机 Workspace CLI 配置目录 `.agents/`、`.codex/`、`.qwen/`、`.claude/`）。"
            "发现问题请在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置为 `🔧 待Dev修复`、`prd` 置为 `⚠️ 待PO裁决`；严重缺陷将原任务置为 `❌ QA未通过({env})`，小问题将原任务置为 `✅ QA通过({env})`）。"
        )

    if role == "ba":
        if (
            ACTIVE_SPRINT_FILE_RE.match(clean)
            or clean == "_sdlc/scrum/backlog.md"
            or clean in WORKSPACE_CLI_CONFIG_EXACT
            or any(clean.startswith(p) for p in WORKSPACE_CLI_CONFIG_PREFIXES)
        ):
            return ""
        return (
            f"[gzdc-sdlc · BA 角色门禁] 当前角色为 @BA（业务需求分析师 · 可选团队角色），对仓库内所有业务源码、单元测试、`_sdlc/design/` 原型及 `_sdlc/deploy/` 部署/数据库脚本强制 100% 只读（严禁写入 `{clean}`；"
            "可写范围仅限活跃 `_sdlc/scrum/sprint{x.y.z}.md` 与 `_sdlc/scrum/backlog.md` 需求采集/更新［Outline 模式通过 `outline` MCP 读写，严禁在本地双写］、本机 Workspace CLI 配置目录 `.agents/`、`.codex/`、`.qwen/`、`.claude/`、`.mcp.json` 及系统 `/tmp/` 临时目录）。"
            "达成共识的本迭代需求请置为 `📝 待TL设计` 写入当前 Sprint 并在末尾输出 `👉 交接：@Tech-Lead` 跟进原型与技术方案（严禁向 @Developer / @Ops / @QA 越权派单）。"
        )

    return ""


def walk_up_for_sdlc(start_path: str) -> str:
    """Walk up from a file or directory path (even if not yet created) to find the nearest ancestor containing _sdlc/."""
    if not start_path:
        return ""
    cur = os.path.abspath(start_path)
    while cur:
        if os.path.isdir(os.path.join(cur, "_sdlc")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return ""


def get_base_dir(payload: dict) -> str:
    """Return the best working directory from hook payload (cwd first, then first valid workspacePath)."""
    cwd = payload.get("cwd") or ""
    if isinstance(cwd, str) and os.path.isdir(cwd):
        return os.path.abspath(cwd)
    ws_paths = payload.get("workspacePaths") or []
    if isinstance(ws_paths, list):
        for p in ws_paths:
            if isinstance(p, str) and os.path.isdir(p):
                return os.path.abspath(p)
    return ""


def find_all_sdlc_roots(payload: dict) -> list[str]:
    """Return all unique project roots containing _sdlc/ across workspacePaths and cwd."""
    candidates: list[str] = []
    ws_paths = payload.get("workspacePaths") or []
    if isinstance(ws_paths, list):
        candidates.extend(p.strip() for p in ws_paths if isinstance(p, str) and p.strip())
    cwd = payload.get("cwd") or ""
    if isinstance(cwd, str) and cwd.strip():
        candidates.append(cwd.strip())

    roots: list[str] = []
    for cand in candidates:
        found = walk_up_for_sdlc(cand)
        if found and found not in roots:
            roots.append(found)
    return roots


def resolve_git_main_repo_from_worktree(repo_or_wt: str) -> str:
    """If `repo_or_wt` is a linked `git worktree` (`.git` file pointing to `<main>/.git/worktrees/<id>`), return `<main>`."""
    if not repo_or_wt:
        return ""
    dot_git = os.path.join(repo_or_wt, ".git")
    if not os.path.isfile(dot_git):
        return ""
    try:
        with open(dot_git, "r", encoding="utf-8") as gf:
            first = gf.readline().strip()
        if not first.lower().startswith("gitdir:"):
            return ""
        raw_gitdir = first.split(":", 1)[1].strip()
        abs_gitdir = (
            os.path.abspath(raw_gitdir)
            if os.path.isabs(raw_gitdir)
            else os.path.abspath(os.path.join(repo_or_wt, raw_gitdir))
        )
        norm = abs_gitdir.replace("\\", "/").rstrip("/")
        marker = "/.git/worktrees/"
        if marker in norm:
            main_root = norm.split(marker, 1)[0]
            if main_root and os.path.isdir(main_root):
                return os.path.abspath(main_root)
    except Exception:
        return ""
    return ""


def get_configured_worktree_roots(
    roots: list[str], manifest_cache: Optional[dict[str, dict]] = None
) -> list[str]:
    """Return normalized POSIX absolute paths of configured (`git.worktreeRoot`) and default `.WorkTree` roots."""
    wt_roots: list[str] = []
    expanded_roots: list[str] = []
    for r in roots:
        if not r:
            continue
        if r not in expanded_roots:
            expanded_roots.append(r)
        linked_main = resolve_git_main_repo_from_worktree(r)
        if linked_main and linked_main not in expanded_roots:
            expanded_roots.append(linked_main)

    norm_main_roots = [
        r.replace("\\", "/").rstrip("/")
        for r in expanded_roots
        if not resolve_git_main_repo_from_worktree(r)
    ] or [r.replace("\\", "/").rstrip("/") for r in expanded_roots]

    for r in expanded_roots:
        if not r:
            continue
        base_for_rel = resolve_git_main_repo_from_worktree(r) or r
        if manifest_cache is not None and r in manifest_cache:
            manifest = manifest_cache[r]
        else:
            manifest = load_manifest(r)
            if manifest_cache is not None:
                manifest_cache[r] = manifest

        raw_candidates = ["../.WorkTree"]
        git_cfg = manifest.get("git")
        if isinstance(git_cfg, dict):
            custom_wt = git_cfg.get("worktreeRoot")
            if isinstance(custom_wt, str) and custom_wt.strip():
                raw_candidates.append(custom_wt.strip())

        for raw_wt in raw_candidates:
            exp_wt = os.path.expanduser(raw_wt)
            abs_wt = (
                os.path.abspath(exp_wt)
                if os.path.isabs(exp_wt)
                else os.path.abspath(os.path.join(base_for_rel, exp_wt))
            )
            wt_posix = abs_wt.replace("\\", "/").rstrip("/")
            if not wt_posix or wt_posix == "/":
                continue
            overlaps_main = any(
                wt_posix == mr
                or wt_posix.startswith(mr + "/")
                or mr.startswith(wt_posix + "/")
                for mr in norm_main_roots
            )
            if overlaps_main:
                continue
            if wt_posix not in wt_roots:
                wt_roots.append(wt_posix)

    return wt_roots


def split_worktree_path(
    abs_posix: str, wt_roots: Optional[list[str]] = None
) -> Optional[tuple[str, list[str]]]:
    """If `abs_posix` is under a worktree root, return `(wt_root_posix, parts_after_wt_root)`."""
    if not abs_posix:
        return None
    clean = abs_posix.replace("\\", "/").rstrip("/")
    for wt_r in wt_roots or ():
        if clean == wt_r:
            return wt_r, []
        if clean.startswith(wt_r + "/"):
            after = clean[len(wt_r) + 1 :].strip("/")
            return wt_r, [p for p in after.split("/") if p]

    m = DEFAULT_WORKTREE_DIR_RE.match(clean)
    if m:
        wt_r = m.group(1).rstrip("/")
        after = m.group(2).strip("/")
        return wt_r, [p for p in after.split("/") if p]
    if re.search(r"/\.worktree$", clean, re.IGNORECASE):
        return clean, []
    return None


def resolve_target_root_and_rel(payload: dict, target_path: str) -> tuple[str, str, str]:
    """Resolve target_path into (sdlc_root, rel_posix, abs_target)."""
    base_dir = get_base_dir(payload)
    expanded_target = os.path.expanduser(target_path)
    if os.path.isabs(expanded_target):
        abs_target = os.path.abspath(expanded_target)
    elif base_dir:
        abs_target = os.path.abspath(os.path.join(base_dir, expanded_target))
    else:
        abs_target = os.path.abspath(expanded_target)

    root = walk_up_for_sdlc(abs_target)
    if root:
        rel_posix = os.path.relpath(abs_target, root).replace("\\", "/")
    else:
        roots = find_all_sdlc_roots(payload)
        wt_info = split_worktree_path(
            abs_target.replace("\\", "/"),
            get_configured_worktree_roots(roots) if roots else None,
        )
        if (
            roots
            and wt_info is not None
            and len(wt_info[1]) >= 3
            and not any(any(ch in seg for ch in "*?[") for seg in wt_info[1][:2])
        ):
            repo_seg = wt_info[1][0]
            root = next(
                (r for r in roots if os.path.basename(r.rstrip("/\\")) == repo_seg),
                roots[0],
            )
            rel_posix = "/".join(wt_info[1][2:])
        else:
            rel_posix = strip_leading_dot_slash(target_path)

    return root, rel_posix, abs_target


def load_manifest(root: str) -> dict:
    if not root:
        return {}
    manifest_path = os.path.join(root, "_sdlc", "manifest.json")
    if not os.path.isfile(manifest_path):
        return {}
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def get_frozen_patterns(manifest: dict) -> list[str]:
    raw = manifest.get("frozenPaths") or []
    if not isinstance(raw, list):
        return []
    return list(dict.fromkeys(p.strip() for p in raw if isinstance(p, str) and p.strip()))


def get_protected_full_patterns(manifest: dict) -> list[str]:
    patterns = ["_sdlc/deploy/**/full/"]
    extra = manifest.get("protectedFullPaths") or []
    if isinstance(extra, list):
        patterns.extend(p.strip() for p in extra if isinstance(p, str) and p.strip())
    return list(dict.fromkeys(patterns))


def has_active_archive_lock(root: str, manifest: dict) -> bool:
    """Check if `_sdlc/.archive-lock` is present and matches `manifest.currentVersion` for headless `full/` merge."""
    if not root:
        return False
    lock_path = os.path.join(root, "_sdlc", ".archive-lock")
    if not os.path.isfile(lock_path):
        return False
    try:
        with open(lock_path, "r", encoding="utf-8") as lf:
            token = lf.read().strip()
    except Exception:
        return False
    if not token:
        return False
    cur_ver = manifest.get("currentVersion")
    if isinstance(cur_ver, str) and cur_ver.strip():
        return token == cur_ver.strip()
    return bool(re.match(r"^\d+\.\d+\.\d+$", token))


def has_active_init_lock(root: str) -> bool:
    """Check if `_sdlc/.init-lock` is valid for initial brownfield onboarding (anti-tamper: requires 0 prior commits of `_sdlc/manifest.json` and mtime <= 30m)."""
    if not root:
        return False
    lock_path = os.path.join(root, "_sdlc", ".init-lock")
    if not os.path.isfile(lock_path):
        return False
    try:
        age = time.time() - os.path.getmtime(lock_path)
        if age < -60 or age > INIT_LOCK_MAX_AGE_SECS:
            return False
    except Exception:
        return False

    # Anti-abuse guard: if inside a Git repo, `_sdlc/manifest.json` must NOT have any committed history yet.
    ok_repo, is_wt = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    if ok_repo and is_wt.lower() == "true":
        ok_log, sha = _run_git(root, ["log", "-n", "1", "--format=%H", "--", "_sdlc/manifest.json"])
        if ok_log and sha.strip():
            return False
    return True


def has_active_prd_deploy_lock(root: str) -> bool:
    """Check if `.agents/.prd-deploy-lock` exists and is fresh (<= 15m) after explicit human PO confirmation."""
    if not root:
        return False
    lock_path = os.path.join(root, ".agents", ".prd-deploy-lock")
    if not os.path.isfile(lock_path):
        return False
    try:
        age = time.time() - os.path.getmtime(lock_path)
        return -60 <= age <= PRD_DEPLOY_LOCK_MAX_AGE_SECS
    except Exception:
        return False


@lru_cache(maxsize=128)
def glob_to_regex(pattern: str) -> Optional[re.Pattern]:
    """Convert POSIX path glob (supporting **/, /**/, *, ?) into a regex matching the dir or anything inside it."""
    pat = strip_leading_dot_slash(pattern)
    if not pat:
        return None

    i = 0
    n = len(pat)
    out: list[str] = ["^"]
    while i < n:
        if pat.startswith("/**/", i):
            out.append(r"(?:/|/.+/)")
            i += 4
        elif i == 0 and pat.startswith("**/", i):
            out.append(r"(?:.+/)?")
            i += 3
        elif pat.startswith("/**", i) and i + 3 == n:
            out.append(r"(?:/.*)?")
            i += 3
        elif pat[i] == "*":
            out.append(r"[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append(r"[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    out.append(r"(?:/.*)?$")
    return re.compile("".join(out))


def matches_sdlc_pattern(rel_posix: str, pattern: str) -> bool:
    clean_rel = strip_leading_dot_slash(rel_posix)
    if not clean_rel or clean_rel == ".":
        return False
    rx = glob_to_regex(pattern)
    return bool(rx and rx.match(clean_rel))


def _run_git(root: str, args: list[str], timeout: float = 2.0) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=root,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
        return proc.returncode == 0, (proc.stdout or "").strip()
    except Exception:
        return False, ""


def inspect_git_repo(root: str) -> dict:
    """Inspect local Git repository state for a workspace root without mutating anything."""
    info = {
        "is_repo": False,
        "branches": [],
        "current_branch": "",
        "remotes": [],
    }
    if not root or not os.path.isdir(root):
        return info

    ok, out = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    if not ok or out.lower() != "true":
        return info

    info["is_repo"] = True

    ok_cur, cur = _run_git(root, ["symbolic-ref", "--short", "HEAD"])
    if not ok_cur:
        _, cur = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if cur and cur != "HEAD":
        info["current_branch"] = cur

    ok_br, br_out = _run_git(root, ["branch", "--format=%(refname:short)"])
    branches = [line.strip() for line in br_out.splitlines() if line.strip()] if ok_br else []
    if not branches and info["current_branch"]:
        branches = [info["current_branch"]]
    info["branches"] = branches

    ok_rem, rem_out = _run_git(root, ["remote"])
    if ok_rem and rem_out:
        info["remotes"] = [line.strip() for line in rem_out.splitlines() if line.strip()]

    return info


def recommend_dev_branch(branches: list[str], current_branch: str = "") -> str:
    """Recommend the best candidate development base branch from discovered local Git branches."""
    for preferred in ("dev", "develop"):
        if preferred in branches:
            return preferred
    if current_branch and not re.match(r"^(?:\d+\.\d+\.\d+|task/.+)$", current_branch):
        return current_branch
    for fallback in ("main", "master"):
        if fallback in branches:
            return fallback
    return branches[0] if branches else "main"
