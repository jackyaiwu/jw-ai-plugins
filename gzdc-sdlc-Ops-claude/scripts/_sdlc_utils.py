#!/usr/bin/env python3
"""Shared workspace discovery, manifest loading, role enforcement, glob matching, and multi-host Hook I/O helpers."""

from __future__ import annotations

import json
import os
import time

if False:  # pragma: no cover
    import re
    from typing import Any, Optional

RE_IGNORECASE = 2
RE_MULTILINE = 8


def _re() -> Any:
    import re as _re_mod

    return _re_mod


class _LazyRegex:
    """Compile regex pattern on first actual match/search/sub/split/findall call to keep Hook startup near 0ms."""

    __slots__ = ("_pat", "_flags", "_compiled")

    def __init__(self, pat: str, flags: int = 0) -> None:
        self._pat = pat
        self._flags = flags
        self._compiled: Optional[re.Pattern[str]] = None

    def _rx(self) -> re.Pattern[str]:
        c = self._compiled
        if c is None:
            c = _re().compile(self._pat, self._flags)
            self._compiled = c
        return c

    def match(self, string: str, pos: int = 0, endpos: int = -1) -> Optional[re.Match[str]]:
        rx = self._rx()
        return rx.match(string, pos) if endpos < 0 else rx.match(string, pos, endpos)

    def search(self, string: str, pos: int = 0, endpos: int = -1) -> Optional[re.Match[str]]:
        rx = self._rx()
        return rx.search(string, pos) if endpos < 0 else rx.search(string, pos, endpos)

    def sub(self, repl: Any, string: str, count: int = 0) -> str:
        return self._rx().sub(repl, string, count)

    def findall(self, string: str) -> list[Any]:
        return self._rx().findall(string)

    def finditer(self, string: str) -> Any:
        return self._rx().finditer(string)

    def split(self, string: str, maxsplit: int = 0) -> list[str]:
        return self._rx().split(string, maxsplit)


def lazy_re(pat: str, flags: int = 0) -> Any:
    return _LazyRegex(pat, flags)


_TURN_CACHE_DEPTH = 0
_TURN_ANCHOR_CACHE: dict[str, str] = {}
_TURN_MAIN_REPO_CACHE: dict[str, str] = {}
_MANIFEST_STAT_CACHE: dict[str, tuple[int, int, dict[str, Any]]] = {}
_GLOB_RX_CACHE: dict[str, Optional[re.Pattern[str]]] = {}


def begin_turn_caches() -> None:
    global _TURN_CACHE_DEPTH
    if _TURN_CACHE_DEPTH == 0:
        _TURN_ANCHOR_CACHE.clear()
        _TURN_MAIN_REPO_CACHE.clear()
    _TURN_CACHE_DEPTH += 1


def end_turn_caches() -> None:
    global _TURN_CACHE_DEPTH
    if _TURN_CACHE_DEPTH > 0:
        _TURN_CACHE_DEPTH -= 1
    if _TURN_CACHE_DEPTH == 0:
        _TURN_ANCHOR_CACHE.clear()
        _TURN_MAIN_REPO_CACHE.clear()

SUPPORTED_HOSTS = ("antigravity", "claude", "codex", "qwen")
SUPPORTED_ROLES = ("solo", "tech-lead", "developer", "ops", "qa")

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
}

ACTIVE_SPRINT_FILE_RE = lazy_re(r"^_sdlc/scrum/sprint\d+\.\d+\.\d+\.md$")
VALID_BOOTSTRAP_FULL_SQL_RE = lazy_re(
    r"^_sdlc/deploy/db/[^/]+/full/full_(?:01_DDL|02_Seed(?:_([A-Za-z0-9_-]+))?)\.sql$"
)
ARCHIVE_LOCK_REL = "_sdlc/.archive-lock"
ARCHIVE_LOCK_MAX_AGE_SECS = 1800
INIT_LOCK_REL = "_sdlc/.init-lock"
INIT_LOCK_MAX_AGE_SECS = 1800
PARALLEL_LOCK_REL = "_sdlc/.parallel-lock"
PARALLEL_LOCK_MAX_AGE_SECS = 1800
PRD_DEPLOY_LOCK_REL = ".agents/.prd-deploy-lock"
ALT_PRD_DEPLOY_LOCK_REL = "_sdlc/.prd-deploy-lock"
PRD_DEPLOY_LOCK_RELS = (PRD_DEPLOY_LOCK_REL, ALT_PRD_DEPLOY_LOCK_REL)
PRD_DEPLOY_LOCK_MAX_AGE_SECS = 900
WORKSPACE_CLI_CONFIG_PREFIXES = (".agents/", ".codex/", ".qwen/", ".claude/")
WORKSPACE_CLI_CONFIG_EXACT = (".agents", ".codex", ".qwen", ".claude", ".mcp.json")
MANAGED_CLI_MAIN_CONFIG_RE = lazy_re(
    r"^(?:\.mcp\.json|\.agents/mcp_config\.json|\.codex/config\.toml|\.qwen/settings\.json|\.claude/settings(?:\.local)?\.json)$"
)
TECHLEAD_EXTRA_ALLOWED_PREFIXES = (*WORKSPACE_CLI_CONFIG_PREFIXES, "doc/", "docs/")
TECHLEAD_EXTRA_ALLOWED_EXACT = (
    ".gitignore",
    *WORKSPACE_CLI_CONFIG_EXACT,
    "doc",
    "docs",
)
TECHLEAD_ALLOWED_DOC_BASENAME_RE = lazy_re(
    r"^(?:README(?:[._-][a-zA-Z0-9_-]+)?|CHANGELOG|AGENTS|CLAUDE)\.md$"
)
SDLC_TEST_PATH_RE = lazy_re(r"^_sdlc/test(?:/.*)?$")
OPS_BLOCKED_TEST_PATH_RE = lazy_re(
    r"^(?:(?!_sdlc/)(?:[a-zA-Z0-9._-]+/)*)(?:(?:e2e|qa|tests|test|__tests__|playwright|playwright-report|cypress|test-results|\.qa)(?:/.*)?|(?:playwright|cypress|vitest\.e2e)\.config\.[a-zA-Z0-9]+)$"
)
QA_ALLOWED_DOC_BASENAME_RE = lazy_re(
    r"^(?:README(?:[._-][A-Za-z0-9_-]+)?|CHANGELOG|CONTRIBUTING)\.md$",
    RE_IGNORECASE,
)
QA_FORBIDDEN_INSTRUCTION_DOC_BASENAMES = frozenset(
    {"agents.md", "claude.md", "gemini.md", "skill.md"}
)
QA_DOC_DIR_NAMES = frozenset({"doc", "docs"})
PROTECTED_ROLE_ANCHOR_RE = lazy_re(r"^\.role\.([a-zA-Z0-9_-]+)\.md$")
PROTECTED_HOOK_TAMPER_RE = lazy_re(
    r"^(?:(?:.+/)?hooks\.json|\.(?:agents|codex|qwen|claude)/(?:.+/)?(?:gzdc-sdlc[^/]*(?:/.*)?|(?:guard-sdlc-paths|guard-dangerous-cmd|_sdlc_utils|session-context|render-sdlc-readme|audit-sdlc|_guard_cmd_core|_guard_paths_core|_session_ctx_core)\.py))$"
)
GLOBAL_OR_LOCAL_HOOK_TAMPER_RE = lazy_re(
    r"(?:/|^)(?:"
    r"gzdc-sdlc[^/]*(?:/.*)?"
    r"|(?:guard-sdlc-paths|guard-dangerous-cmd|_sdlc_utils|session-context|render-sdlc-readme|audit-sdlc|_guard_cmd_core|_guard_paths_core|_session_ctx_core)\.py"
    r"|\.(?:agents|codex|qwen|claude|gemini)/(?:.+/)?hooks\.json"
    r")$"
)
OPS_ALLOWED_DB_DELTA_FILE_RE = lazy_re(
    r"^_sdlc/deploy/db/[^/]+/delta/[^/]+/(?:[^/]+_02_Seed_[A-Za-z0-9_-]+\.sql|[^/]+_03_Data(?:_[A-Za-z0-9_-]+)?\.sql)$"
)
OPS_ALLOWED_DB_DELTA_DIR_RE = lazy_re(
    r"^_sdlc/deploy/db(?:/[^/]+(?:/delta(?:/[^/]+)?)?)?$"
)
OPS_ALLOWED_DB_FULL_ENV_SEED_RE = lazy_re(
    r"^_sdlc/deploy/db/[^/]+/full/full_02_Seed_[A-Za-z0-9_-]+\.sql$"
)
OPS_ALLOWED_DB_FULL_DIR_RE = lazy_re(
    r"^_sdlc/deploy/db(?:/[^/]+(?:/full)?)?$"
)
OPS_ALLOWED_ARCHIVE_RE = lazy_re(
    r"^_sdlc/_archived(?:/[A-Za-z0-9._-]+(?:/deploy(?:/.*)?)?)?$"
)
OPS_ENV_CONFIG_EXTENSIONS = frozenset(
    {"env", "yml", "yaml", "json", "toml", "ini", "conf", "properties"}
)
OPS_ENV_CONFIG_DIR_NAMES = frozenset(
    {"config", "configs", "conf", "env", "envs", "environments", "resources"}
)
OPS_STANDARD_ENV_TOKENS = frozenset(
    {
        "dev",
        "development",
        "test",
        "testing",
        "sit",
        "uat",
        "staging",
        "stage",
        "pre",
        "preprod",
        "cs",
        "prd",
        "prod",
        "production",
    }
)
OPS_NAMED_ENV_CONFIG_STEMS = frozenset(
    {"application", "appsettings", "bootstrap", "config", "settings", "app", "secret", "secrets"}
)
OPS_FORBIDDEN_MANIFEST_BASENAMES = frozenset(
    {
        "package.json",
        "package-lock.json",
        "tsconfig.json",
        "jsconfig.json",
        "composer.json",
        "pyproject.toml",
        "cargo.toml",
    }
)
DEFAULT_WORKTREE_DIR_RE = lazy_re(r"^(.*?/\.worktree)/(.*)$", RE_IGNORECASE)


def normalize_role(raw: str) -> str:
    cleaned = (raw or "").strip().lower()
    return ROLE_ALIASES.get(cleaned, "")


def resolve_role(
    argv: list[str],
    base_dir: str = "",
    *,
    skip_upward_anchor_scan: bool = False,
) -> str:
    """Determine active SDLC role from GZDC_SDLC_ROLE env var, '--role <name>' CLI flag, or workspace `.role.<role>.md` anchor."""
    env_raw = os.environ.get("GZDC_SDLC_ROLE", "")
    if env_raw.strip():
        env_role = normalize_role(env_raw)
        if env_role in SUPPORTED_ROLES:
            return env_role

    cli_role = ""
    if "--role" in argv:
        idx = argv.index("--role")
        if idx + 1 < len(argv):
            cand = normalize_role(argv[idx + 1])
            if cand in SUPPORTED_ROLES:
                cli_role = cand

    if cli_role and cli_role != "solo":
        return cli_role

    if skip_upward_anchor_scan:
        return cli_role or "solo"

    if base_dir:
        _, anchor_file = find_hub_anchor_root(base_dir)
        if anchor_file:
            m = PROTECTED_ROLE_ANCHOR_RE.match(anchor_file)
            if m:
                anchor_role = normalize_role(m.group(1))
                if anchor_role in SUPPORTED_ROLES:
                    return anchor_role

    return cli_role or "solo"


def resolve_role_at_sdlc_root(role: str, root: str) -> str:
    """O(1) direct anchor check at a known `_sdlc/` root (or its linked main repo) without upward directory walks."""
    if role != "solo" or not root or os.environ.get("GZDC_SDLC_ROLE", "").strip():
        return role
    anchor_file = detect_hub_role_anchor(root)
    if anchor_file:
        m = PROTECTED_ROLE_ANCHOR_RE.match(anchor_file)
        if m:
            anchor_role = normalize_role(m.group(1))
            if anchor_role in SUPPORTED_ROLES:
                return anchor_role
    return role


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


def build_pre_tool_decision(
    host: str,
    allow: bool,
    reason: str = "",
    *,
    hard_deny: bool = False,
    catastrophic: bool = False,
    role: str = "",
) -> dict[str, Any]:
    """Build PreToolUse permission response dict matching the target host's wire protocol."""
    if (
        not allow
        and not hard_deny
        and not catastrophic
        and os.environ.get("GZDC_SDLC_ALLOW_PROTECTED") == "1"
    ):
        allow = True

    if host in ("claude", "qwen"):
        if allow:
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow",
                }
            }
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny" if hard_deny else "ask",
                "permissionDecisionReason": reason,
            }
        }

    if host == "codex":
        if allow:
            return {}
        if hard_deny or catastrophic:
            codex_reason = reason
        elif role == "solo":
            codex_reason = (
                f"{reason}"
                "（Codex PreToolUse 不支持弹窗二次确认；如已获用户明确批准执行上线 `full/` 合流或受保护路径写入，"
                "请由用户在终端以环境变量 GZDC_SDLC_ALLOW_PROTECTED=1 启动会话。）"
            )
        else:
            codex_reason = (
                f"{reason}"
                "（Codex 下如需执行已获用户明确批准的上线合流或受保护操作，"
                "请使用 `_sdlc/.archive-lock` / `_sdlc/.prd-deploy-lock` 或由用户在终端以环境变量 GZDC_SDLC_ALLOW_PROTECTED=1 启动会话。）"
            )
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": codex_reason,
            }
        }

    # Default: Antigravity
    if allow:
        return {"decision": "allow"}
    if hard_deny:
        return {"decision": "deny", "reason": reason}
    return {"decision": "force_ask", "reason": reason}


def emit_pre_tool_decision(
    host: str,
    allow: bool,
    reason: str = "",
    *,
    hard_deny: bool = False,
    catastrophic: bool = False,
    role: str = "",
) -> None:
    """Emit PreToolUse permission response matching the target host's wire protocol."""
    out = build_pre_tool_decision(
        host,
        allow,
        reason,
        hard_deny=hard_deny,
        catastrophic=catastrophic,
        role=role,
    )
    print(json.dumps(out, ensure_ascii=False))


def build_session_context(host: str, message: str) -> dict[str, Any]:
    """Build SessionStart context injection dict matching the target host's wire protocol."""
    if host in ("claude", "codex", "qwen"):
        return {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": message,
            }
        }

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": message,
                }
            }
        ]
    }


def emit_session_context(host: str, message: str) -> None:
    """Emit SessionStart context injection matching the target host's wire protocol."""
    print(json.dumps(build_session_context(host, message), ensure_ascii=False))


def strip_leading_dot_slash(path_str: str) -> str:
    s = path_str.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/").rstrip("/")


def resolve_git_main_repo_from_worktree(repo_or_wt: str) -> str:
    """If `repo_or_wt` is a linked `git worktree` (`.git` file pointing to `<main>/.git/worktrees/<id>`), return `<main>`."""
    if not repo_or_wt:
        return ""
    if _TURN_CACHE_DEPTH > 0 and repo_or_wt in _TURN_MAIN_REPO_CACHE:
        return _TURN_MAIN_REPO_CACHE[repo_or_wt]
    dot_git = os.path.join(repo_or_wt, ".git")
    res = ""
    if os.path.isfile(dot_git):
        try:
            with open(dot_git, "r", encoding="utf-8") as gf:
                first = gf.readline().strip()
            if first.lower().startswith("gitdir:"):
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
                        res = os.path.abspath(main_root)
        except Exception:
            res = ""
    if _TURN_CACHE_DEPTH > 0:
        _TURN_MAIN_REPO_CACHE[repo_or_wt] = res
    return res


def resolve_policy_root(root_dir: str) -> str:
    """Resolve effective policy root (mapping linked `.WorkTree` back to main repo where git-ignored anchors & locks live)."""
    if not root_dir:
        return ""
    return resolve_git_main_repo_from_worktree(root_dir) or root_dir


CANONICAL_ROLE_ANCHORS = (
    ".role.tech-lead.md",
    ".role.developer.md",
    ".role.ops.md",
    ".role.qa.md",
    ".role.solo.md",
)


def detect_hub_role_anchor(root_dir: str) -> str:
    """Return the `.role.<role>.md` filename in `root_dir` or its linked main repo."""
    if not root_dir:
        return ""
    if _TURN_CACHE_DEPTH > 0 and root_dir in _TURN_ANCHOR_CACHE:
        return _TURN_ANCHOR_CACHE[root_dir]
    found = ""
    for cand in dict.fromkeys((root_dir, resolve_policy_root(root_dir))):
        if not cand or not os.path.isdir(cand):
            continue
        for fn in CANONICAL_ROLE_ANCHORS:
            if os.path.isfile(os.path.join(cand, fn)):
                found = fn
                break
        if found:
            break
        if os.path.exists(os.path.join(cand, ".git")) or os.path.isdir(os.path.join(cand, "_sdlc")):
            try:
                for fname in sorted(os.listdir(cand)):
                    if fname.startswith(".role.") and PROTECTED_ROLE_ANCHOR_RE.match(fname) and os.path.isfile(os.path.join(cand, fname)):
                        found = fname
                        break
            except Exception:
                continue
        if found:
            break
    if _TURN_CACHE_DEPTH > 0:
        _TURN_ANCHOR_CACHE[root_dir] = found
    return found


def find_hub_anchor_root(start_path: str) -> tuple[str, str]:
    """Walk up from `start_path` (including across linked git worktrees) to locate `(anchor_root, anchor_filename)`."""
    if not start_path:
        return "", ""
    expanded = os.path.expanduser(start_path)
    cur = os.path.abspath(expanded)
    if not os.path.isdir(cur):
        cur = os.path.dirname(cur)
    while cur and os.path.isdir(cur):
        for check_dir in dict.fromkeys((cur, resolve_git_main_repo_from_worktree(cur))):
            if not check_dir:
                continue
            anchor = detect_hub_role_anchor(check_dir)
            if anchor:
                return check_dir, anchor
        if os.path.exists(os.path.join(cur, ".git")) or os.path.isdir(os.path.join(cur, "_sdlc")):
            break
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return "", ""


def check_global_or_anchor_tamper(role: str, target_path: str, base_dir: str = "") -> str:
    """Guard global/workspace Hook scripts, plugin packages, and `.role.*.md` anchors even outside `_sdlc/` workspaces."""
    if not target_path:
        return ""
    expanded = os.path.expanduser(target_path.strip())
    if os.path.isabs(expanded):
        abs_p = os.path.abspath(expanded)
    elif base_dir:
        abs_p = os.path.abspath(os.path.join(base_dir, expanded))
    else:
        abs_p = os.path.abspath(expanded)

    for candidate in dict.fromkeys((abs_p, os.path.realpath(abs_p))):
        norm = candidate.replace("\\", "/").rstrip("/")
        bname = os.path.basename(norm)
        if PROTECTED_ROLE_ANCHOR_RE.match(bname):
            if role != "solo" or os.path.exists(candidate):
                return (
                    f"[gzdc-sdlc · 角色锚点保护] 当前角色 `{role}` 严禁修改或删除由平台托管的角色身份锚点文件 `{bname}`。"
                )
        if role != "solo" and GLOBAL_OR_LOCAL_HOOK_TAMPER_RE.search(norm):
            return (
                f"[gzdc-sdlc · 门禁防篡改保护] 当前角色 `{role}` 严禁修改全局或工作区安全门禁配置及插件脚本 `{norm}`。"
            )
    return ""


def check_role_write_restriction(role: str, rel_posix: str, root: str = "") -> str:
    """Return a non-empty block reason if `role` is forbidden from writing `rel_posix` inside an _sdlc/ workspace."""
    clean = strip_leading_dot_slash(rel_posix)
    if not clean or clean == ".":
        return ""

    if PROTECTED_ROLE_ANCHOR_RE.match(os.path.basename(clean)) and (
        role != "solo" or (root and detect_hub_role_anchor(root))
    ):
        return (
            f"[gzdc-sdlc · 角色锚点保护] 当前角色 `{role}` 严禁修改由平台托管的角色身份锚点文件 `{clean}`。"
        )

    if role == "solo":
        return ""

    if PROTECTED_HOOK_TAMPER_RE.match(clean) or GLOBAL_OR_LOCAL_HOOK_TAMPER_RE.search("/" + clean):
        return (
            f"[gzdc-sdlc · 门禁防篡改保护] 当前角色 `{role}` 严禁修改安全门禁配置或插件脚本 `{clean}`。"
        )

    if root and detect_hub_role_anchor(root) and MANAGED_CLI_MAIN_CONFIG_RE.match(clean):
        return (
            f"[gzdc-sdlc · 托管配置防篡改保护] 当前工作区由 `agent-hub` 统一托管（检测到角色锚点），"
            f"角色 `{role}` 严禁在运行期自行修改宿主 CLI/MCP 主配置文件 `{clean}`（扩展与 MCP 统一由 Hub 管理台下发）。"
        )

    if clean in PRD_DEPLOY_LOCK_RELS and role != "ops":
        return (
            f"[gzdc-sdlc · 生产部署锁保护] 当前角色 `{role}` 严禁创建或修改生产部署审批锁 `{clean}`（仅限 @Ops 在获人类 PO 显式批准后单次创建并立即清理）。"
        )

    if clean == PARALLEL_LOCK_REL and role in ("tech-lead", "ops", "qa"):
        return (
            f"[gzdc-sdlc · 并发锁保护] 当前角色 `{role}` 严禁创建或修改同目录并发编码锁 `{clean}`（仅限 @Developer 主控在多组并发编码窗口期创建并立即清理）。"
        )

    if role == "tech-lead":
        if root and has_active_init_lock(root):
            return ""
        if SDLC_TEST_PATH_RE.match(clean):
            if is_techlead_initial_sdlc_test_bootstrap(root, clean):
                return ""
            return (
                f"[gzdc-sdlc · TechLead 角色门禁] 当前角色为 @Tech-Lead，对 `_sdlc/test/` 测试域保持只读（目标 `{clean}` 被拦截；"
                "`_sdlc/test/` 测试用例与脚本仅由 @Developer、@QA 或 `solo` 维护；首次初始化期间仅允许创建初始空 `_sdlc/test/.gitkeep` 或先建立 `_sdlc/.init-lock`）。"
            )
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
            "请将确定方案锁定至 `sprint{x.y.z}`「实施详情」列后 `git push` 派单给 @Developer 执行。"
        )

    if role == "developer":
        if clean in ("_sdlc/README.md", "_sdlc/manifest.json", ARCHIVE_LOCK_REL, INIT_LOCK_REL):
            return (
                f"[gzdc-sdlc · Developer 角色门禁] 当前角色为 @Developer（编码与自测），严禁篡改项目唯一事实源、门禁配置或归档/初始化锁 `{clean}`"
                "（版本基线、环境配置对账与上线归档合流归属 @Tech-Lead 维护）。"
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
        if (
            clean == "_sdlc/deploy/infra"
            or clean.startswith("_sdlc/deploy/infra/")
            or clean == "_sdlc/_archived"
            or clean.startswith("_sdlc/_archived/")
            or OPS_ALLOWED_DB_DELTA_FILE_RE.match(clean)
        ):
            return (
                f"[gzdc-sdlc · Developer 角色门禁] 当前角色为 @Developer，仅负责业务源码、单元测试及与代码模型绑定的 `01_DDL.sql` / 通用 `02_Seed.sql`，"
                f"严禁修改部署编排脚本、历史归档或环境存量数据迁移脚本 `{clean}`（`_sdlc/deploy/infra/`、`_sdlc/_archived/`、分环境 `02_Seed_{{env}}.sql` 与 `03_Data*.sql` 统一由拥有目标环境访问权限的 @Ops 编写维护）。"
            )
        return ""

    if role == "ops":
        if clean == "_sdlc/deploy/infra/local" or clean.startswith("_sdlc/deploy/infra/local/"):
            if root and detect_hub_role_anchor(root):
                return (
                    f"[gzdc-sdlc · Ops 角色门禁] 当前为 `agent-hub` AI 团队托管工作区，不存在 `local` 本机部署环境，"
                    f"严禁 @Ops 修改或部署仅供人类个人电脑调试的 `{clean}`。"
                )
        if OPS_ALLOWED_DB_FULL_ENV_SEED_RE.match(clean):
            if is_ops_initial_full_env_seed(root, clean):
                return ""
            return (
                f"[gzdc-sdlc · Ops 角色门禁] 分环境初始种子基线 `{clean}` 已在基准分支落盘锁定，"
                "后续迭代严禁直接覆写既有 `full/` 基线，请改写增量脚本 `delta/{x.y.z}/{x.y.z}_02_Seed_{env}.sql`（正式上线归档时由 @Tech-Lead 合流）。"
            )
        if (
            ACTIVE_SPRINT_FILE_RE.match(clean)
            or clean == ALT_PRD_DEPLOY_LOCK_REL
            or clean == "_sdlc/deploy/infra"
            or clean.startswith("_sdlc/deploy/infra/")
            or OPS_ALLOWED_ARCHIVE_RE.match(clean)
            or OPS_ALLOWED_DB_DELTA_FILE_RE.match(clean)
            or OPS_ALLOWED_DB_DELTA_DIR_RE.match(clean)
            or is_ops_allowed_env_config(root, clean)
            or clean in WORKSPACE_CLI_CONFIG_EXACT
            or any(clean.startswith(p) for p in WORKSPACE_CLI_CONFIG_PREFIXES)
        ):
            return ""
        return (
            f"[gzdc-sdlc · Ops 角色门禁] 当前角色为 @Ops（基础设施编排、数据迁移与多环境部署负责人），严禁修改业务源码、单元测试、原型、`manifest.json`、既有 `db/**/full/` 基线或 `01_DDL.sql` / 通用 `02_Seed.sql`（目标 `{clean}` 被拦截；"
            "可写范围仅限 `_sdlc/deploy/infra/` 部署编排脚本、`_sdlc/_archived/<YYYYMMDD>/deploy/` 旧环境归档、活跃子项目下的分环境配置文件（如 `.env.<env>`、`application-<env>.yml`、`config.<env>.yaml`、`appsettings.<Env>.json`、`secrets_<env>.env` 等）、首次新建尚不存在的 `db/<db_id>/full/full_02_Seed_{env}.sql` 环境初始种子、`delta/{x.y.z}/` 分环境 `02_Seed_{env}.sql` 与 `03_Data*.sql` 数据迁移脚本、活跃 `sprint{x.y.z}.md` 任务状态列、单次生产部署锁、本机 CLI 配置目录及 `/tmp/`）。"
            "若发现业务源码或 `01_DDL.sql` 模型自身缺陷，请将任务置为 `🔧 待Dev修复` 并在末尾交接 `@Developer`。"
        )

    if role == "qa":
        if (
            ACTIVE_SPRINT_FILE_RE.match(clean)
            or SDLC_TEST_PATH_RE.match(clean)
            or is_qa_allowed_doc_path(root, clean)
            or clean in WORKSPACE_CLI_CONFIG_EXACT
            or any(clean.startswith(p) for p in WORKSPACE_CLI_CONFIG_PREFIXES)
        ):
            return ""
        return (
            f"[gzdc-sdlc · QA 角色门禁] 当前角色为 @QA（独立代码审查与测试验证裁判），严禁修改业务源码、开发单元测试、项目内其他测试目录（如 `e2e/`、`qa/`、`playwright/`）、运行/示例配置文件、原型或部署/数据库脚本 `{clean}`"
            "（可写范围仅限 `_sdlc/scrum/sprint{x.y.z}.md` 任务状态流转与新增 `🐛 缺陷` 任务、`_sdlc/test/` 验收与 E2E 测试域、非生产纯说明文档 `README*.md` / `CHANGELOG.md` / `CONTRIBUTING.md` / `doc/**/*.md` / `docs/**/*.md` 就地纠偏、系统 `/tmp/` 以及本机 CLI 配置目录）。"
            "发现业务代码、运行/示例配置或部署脚本问题请在活跃 Sprint 新增 `🐛 缺陷` 任务（非生产置为 `🔧 待Dev修复`、`prd` 置为 `⚠️ 待PO裁决`；严重缺陷将原任务置为 `❌ QA未通过({env})`，小问题将原任务置为 `✅ QA通过({env})`）。"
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
    if clean.lower().endswith("/.worktree"):
        return clean, []
    return None


def resolve_target_root_and_rel(payload: dict, target_path: str) -> tuple[str, str, str]:
    """Resolve target_path into (sdlc_root, rel_posix, abs_target), following in-repo symlinks safely."""
    base_dir = get_base_dir(payload)
    expanded_target = os.path.expanduser(target_path)
    if os.path.isabs(expanded_target):
        abs_target = os.path.abspath(expanded_target)
    elif base_dir:
        abs_target = os.path.abspath(os.path.join(base_dir, expanded_target))
    else:
        abs_target = os.path.abspath(expanded_target)

    root = walk_up_for_sdlc(abs_target)
    real_target = os.path.realpath(abs_target)
    if not root and real_target != abs_target:
        root = walk_up_for_sdlc(real_target)
    if root:
        rel_posix = os.path.relpath(abs_target, root).replace("\\", "/")
        # Prevent in-repo or external symlinks from escaping or pointing into frozenPaths / full/ undetected
        try:
            real_root = os.path.realpath(root)
            if real_target != os.path.abspath(abs_target):
                if real_target == real_root or real_target.startswith(real_root + os.sep):
                    rel_posix = os.path.relpath(real_target, real_root).replace("\\", "/")
        except Exception:
            pass
    else:
        roots = find_all_sdlc_roots(payload)
        wt_info = split_worktree_path(
            abs_target.replace("\\", "/"),
            get_configured_worktree_roots(roots) if roots else None,
        )
        if (
            roots
            and wt_info is not None
            and len(wt_info[1]) >= 2
            and not any(any(ch in seg for ch in "*?[") for seg in wt_info[1][:2])
        ):
            repo_names = {os.path.basename(r.rstrip("/\\")): r for r in roots}
            if wt_info[1][0] in repo_names and len(wt_info[1]) >= 3:
                root = repo_names[wt_info[1][0]]
                rel_posix = "/".join(wt_info[1][2:])
            elif wt_info[1][1] == "_sdlc":
                # 1-level worktree layout: ../.WorkTree/<TaskID>/_sdlc/...
                root = roots[0]
                rel_posix = "/".join(wt_info[1][1:])
            elif len(wt_info[1]) >= 3:
                root = roots[0]
                rel_posix = "/".join(wt_info[1][2:])
            else:
                rel_posix = strip_leading_dot_slash(target_path)
        else:
            rel_posix = strip_leading_dot_slash(target_path)

    return root, rel_posix, abs_target


def load_manifest(root: str) -> dict:
    if not root:
        return {}
    manifest_path = os.path.join(root, "_sdlc", "manifest.json")
    try:
        st = os.stat(manifest_path)
    except OSError:
        _MANIFEST_STAT_CACHE.pop(manifest_path, None)
        return {}
    cached = _MANIFEST_STAT_CACHE.get(manifest_path)
    if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            res = data if isinstance(data, dict) else {}
    except Exception:
        return {}
    if len(_MANIFEST_STAT_CACHE) > 64:
        _MANIFEST_STAT_CACHE.clear()
    _MANIFEST_STAT_CACHE[manifest_path] = (st.st_mtime_ns, st.st_size, res)
    return res


def get_frozen_patterns(manifest: dict) -> list[str]:
    raw = manifest.get("frozenPaths") or []
    if not isinstance(raw, list):
        return []
    return list(dict.fromkeys(p.strip() for p in raw if isinstance(p, str) and p.strip()))


def get_protected_full_patterns(manifest: dict) -> list[str]:
    patterns = ["_sdlc/deploy/db/**/full/"]
    extra = manifest.get("protectedFullPaths") or []
    if isinstance(extra, list):
        patterns.extend(p.strip() for p in extra if isinstance(p, str) and p.strip())
    return list(dict.fromkeys(patterns))


def has_active_archive_lock(root: str, manifest: dict) -> bool:
    """Check if `_sdlc/.archive-lock` is fresh (<= 30m) and matches `manifest.currentVersion` for headless `full/` merge."""
    if not root:
        return False
    for check_root in dict.fromkeys((root, resolve_policy_root(root))):
        lock_path = os.path.join(check_root, "_sdlc", ".archive-lock")
        if not os.path.isfile(lock_path):
            continue
        try:
            age = time.time() - os.path.getmtime(lock_path)
            if age < -60 or age > ARCHIVE_LOCK_MAX_AGE_SECS:
                continue
            with open(lock_path, "r", encoding="utf-8") as lf:
                token = lf.read().strip()
        except Exception:
            continue
        if not token:
            continue
        cur_ver = manifest.get("currentVersion")
        if isinstance(cur_ver, str) and cur_ver.strip():
            if token == cur_ver.strip():
                return True
        elif _SEMVER_TOKEN_RE.match(token):
            return True
    return False


def has_active_init_lock(root: str) -> bool:
    """Check if `_sdlc/.init-lock` is valid for initial brownfield onboarding (0 prior commits of `_sdlc/manifest.json` and mtime <= 30m)."""
    if not root:
        return False
    policy_root = resolve_policy_root(root)
    lock_path = os.path.join(policy_root, "_sdlc", ".init-lock")
    if not os.path.isfile(lock_path):
        return False
    try:
        age = time.time() - os.path.getmtime(lock_path)
        if age < -60 or age > INIT_LOCK_MAX_AGE_SECS:
            return False
    except Exception:
        return False

    ok_repo, is_wt = _run_git(policy_root, ["rev-parse", "--is-inside-work-tree"])
    if ok_repo and is_wt.lower() == "true":
        ok_log, sha = _run_git(policy_root, ["log", "-n", "1", "--format=%H", "--", "_sdlc/manifest.json"])
        if ok_log and sha.strip():
            return False
    return True


def has_active_prd_deploy_lock(root: str) -> bool:
    """Check if `.agents/.prd-deploy-lock` or `_sdlc/.prd-deploy-lock` exists and is fresh (<= 15m)."""
    if not root:
        return False
    for check_root in dict.fromkeys((root, resolve_policy_root(root))):
        for rel_lock in PRD_DEPLOY_LOCK_RELS:
            lock_path = os.path.join(check_root, *rel_lock.split("/"))
            if not os.path.isfile(lock_path):
                continue
            try:
                age = time.time() - os.path.getmtime(lock_path)
                if -60 <= age <= PRD_DEPLOY_LOCK_MAX_AGE_SECS:
                    return True
            except Exception:
                continue
    return False


def resolve_active_parallel_lock_path(root: str) -> str:
    """Return absolute path to active `_sdlc/.parallel-lock` (<= 30m old) if present, else empty string."""
    if not root:
        return ""
    lock_parts = PARALLEL_LOCK_REL.split("/")
    first_path = os.path.join(root, *lock_parts)
    if os.path.isfile(first_path):
        try:
            age = time.time() - os.path.getmtime(first_path)
            if -60 <= age <= PARALLEL_LOCK_MAX_AGE_SECS:
                return first_path
        except Exception:
            pass
    policy_root = resolve_policy_root(root)
    if policy_root and policy_root != root:
        second_path = os.path.join(policy_root, *lock_parts)
        if os.path.isfile(second_path):
            try:
                age = time.time() - os.path.getmtime(second_path)
                if -60 <= age <= PARALLEL_LOCK_MAX_AGE_SECS:
                    return second_path
            except Exception:
                pass
    return ""


def has_active_parallel_lock(root: str) -> bool:
    """Fast O(1) stat check whether `_sdlc/.parallel-lock` is currently active in `root`."""
    return bool(resolve_active_parallel_lock_path(root))


def get_parallel_lock_protected_patterns(root: str) -> list[str]:
    """Parse protected shared file patterns from active `_sdlc/.parallel-lock` (JSON dict/list or plain lines)."""
    lock_path = resolve_active_parallel_lock_path(root)
    if not lock_path:
        return []
    try:
        with open(lock_path, "r", encoding="utf-8", errors="ignore") as lf:
            raw = lf.read().strip()
    except Exception:
        return []
    if not raw:
        return []

    candidates: list[str] = []
    parsed_json = False
    if raw[0] in ("{", "["):
        try:
            obj = json.loads(raw)
            parsed_json = True
            if isinstance(obj, list):
                candidates.extend(x for x in obj if isinstance(x, str))
            elif isinstance(obj, dict):
                for key in ("protectedFiles", "protected_files", "sharedFiles", "shared_files", "files", "paths"):
                    val = obj.get(key)
                    if isinstance(val, str):
                        candidates.append(val)
                    elif isinstance(val, list):
                        candidates.extend(x for x in val if isinstance(x, str))
        except Exception:
            parsed_json = False

    if not parsed_json:
        for line in raw.splitlines():
            s = line.strip()
            if not s or s.startswith(("#", "//")):
                continue
            candidates.append(s)

    cleaned: list[str] = []
    for raw_pat in candidates:
        p = strip_leading_dot_slash(raw_pat)
        if p and p != "." and p not in cleaned:
            cleaned.append(p)
    return cleaned


def match_parallel_lock_protected(
    rel_posix: str,
    patterns: list[str],
    *,
    include_ancestor_dirs: bool = True,
) -> str:
    """Return matching protected pattern if `rel_posix` hits (or, when `include_ancestor_dirs`, encompasses) any pattern."""
    clean_rel = strip_leading_dot_slash(rel_posix)
    if not clean_rel or clean_rel == ".":
        return ""
    for pat in patterns:
        clean_pat = strip_leading_dot_slash(pat)
        if not clean_pat:
            continue
        if matches_sdlc_pattern(clean_rel, clean_pat):
            return clean_pat
        if include_ancestor_dirs:
            # Also block deleting/moving/overwriting a parent directory of a protected file
            glob_cut = len(clean_pat)
            for ch in ("*", "?", "["):
                pos = clean_pat.find(ch)
                if pos != -1 and pos < glob_cut:
                    glob_cut = pos
            lit_prefix = clean_pat[:glob_cut].rstrip("/")
            if lit_prefix and (lit_prefix == clean_rel or lit_prefix.startswith(clean_rel + "/")):
                return clean_pat
    return ""


def is_ops_initial_full_env_seed(root: str, rel_posix: str) -> bool:
    """Allow `@Ops` to bootstrap a brand-new `db/<db_id>/full/full_02_Seed_{env}.sql` when it does not yet
    exist on disk, is untracked, or was newly added on the current Sprint branch (absent from `<devBranch>`).
    Once committed on `<devBranch>`, `full_02_Seed_{env}.sql` is locked read-only and future changes use `delta/`.
    """
    clean = strip_leading_dot_slash(rel_posix)
    if not OPS_ALLOWED_DB_FULL_ENV_SEED_RE.match(clean) or not root:
        return False

    abs_target = os.path.join(root, *clean.split("/"))
    if not os.path.exists(abs_target):
        return True

    ok_repo, is_wt = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    if not (ok_repo and is_wt.lower() == "true"):
        return False

    ok_tracked, _ = _run_git(root, ["ls-files", "--error-unmatch", "--", clean])
    if not ok_tracked:
        return True

    policy_root = resolve_policy_root(root)
    manifest = load_manifest(policy_root)
    git_cfg = manifest.get("git") if isinstance(manifest.get("git"), dict) else {}
    dev_branch = str(git_cfg.get("devBranch") or "").strip()
    cur_branch = read_git_head_branch(root)
    if dev_branch and cur_branch and cur_branch != dev_branch:
        base_ref = ""
        ok_rem, _ = _run_git(root, ["rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{dev_branch}"])
        if ok_rem:
            base_ref = f"origin/{dev_branch}"
        else:
            ok_loc, _ = _run_git(root, ["rev-parse", "--verify", "--quiet", f"refs/heads/{dev_branch}"])
            if ok_loc:
                base_ref = dev_branch
        if base_ref:
            ok_in_base, _ = _run_git(root, ["cat-file", "-e", f"{base_ref}:{clean}"])
            if not ok_in_base:
                return True
    return False


def find_enclosing_git_root(start_path: str) -> str:
    """Walk up from `start_path` in pure Python to find the nearest ancestor containing `.git`."""
    if not start_path:
        return ""
    cur = os.path.abspath(start_path)
    while cur:
        if os.path.exists(os.path.join(cur, ".git")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return ""


def is_uncommitted_or_pre_baseline_full_file(
    root: str,
    rel_posix: str,
    manifest: Optional[dict] = None,
) -> bool:
    """Return True when a `protectedFullPaths` file (e.g. `db/**/full/*.sql`) in a Git repo has not yet landed
    in the committed baseline (`HEAD` / `<devBranch>`), allowing `solo` (and `@Tech-Lead`) to create and edit
    initial onboarding `full/*.sql` files multiple times without requiring `_sdlc/.init-lock`.
    Once `_sdlc/manifest.json` is committed in the baseline, only valid bootstrap baseline SQL filenames
    (`full_01_DDL.sql` / `full_02_Seed[_{env}].sql`) not yet in `HEAD` / `<devBranch>` qualify; committed
    baselines remain locked.
    """
    clean = strip_leading_dot_slash(rel_posix)
    if not root or not clean:
        return False

    policy_root = resolve_policy_root(root) or root
    if not find_enclosing_git_root(root) and not find_enclosing_git_root(policy_root):
        return False

    ok_repo, is_wt = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    if not (ok_repo and is_wt.lower() == "true"):
        return False

    # Pre-SDLC onboarding (including unborn HEAD with 0 commits) before `_sdlc/manifest.json` has ever been committed
    ok_mf_head, _ = _run_git(root, ["cat-file", "-e", "HEAD:./_sdlc/manifest.json"])
    if not ok_mf_head:
        return True

    mf = manifest if isinstance(manifest, dict) else load_manifest(policy_root)
    git_cfg = mf.get("git") if isinstance(mf.get("git"), dict) else {}
    dev_branch = str(git_cfg.get("devBranch") or "").strip()
    cur_branch = read_git_head_branch(root)
    base_ref = ""
    if dev_branch and cur_branch and cur_branch != dev_branch:
        ok_rem, _ = _run_git(
            root, ["rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{dev_branch}"]
        )
        if ok_rem:
            base_ref = f"origin/{dev_branch}"
        else:
            ok_loc, _ = _run_git(
                root, ["rev-parse", "--verify", "--quiet", f"refs/heads/{dev_branch}"]
            )
            if ok_loc:
                base_ref = dev_branch
        if base_ref:
            ok_mf_base, _ = _run_git(root, ["cat-file", "-e", f"{base_ref}:./_sdlc/manifest.json"])
            if not ok_mf_base:
                return True

    # Post-onboarding: align 1:1 with `audit-sdlc.py` — only canonical `full_01_DDL.sql` / `full_02_Seed*.sql`
    # bootstrap filenames not yet committed to HEAD (or `<devBranch>`) allow multi-edit without prompt.
    if not VALID_BOOTSTRAP_FULL_SQL_RE.match(clean):
        return False

    ok_in_head, _ = _run_git(root, ["cat-file", "-e", f"HEAD:./{clean}"])
    if not ok_in_head:
        return True

    if base_ref:
        ok_in_base, _ = _run_git(root, ["cat-file", "-e", f"{base_ref}:./{clean}"])
        if not ok_in_base:
            return True

    return False


def _collect_ops_allowed_env_tokens(root: str) -> set[str]:
    """Return allowed lowercase environment tokens for `@Ops` config file edits."""
    policy_root = resolve_policy_root(root) if root else ""
    is_hub_managed = bool(policy_root and detect_hub_role_anchor(policy_root))
    tokens = set(OPS_STANDARD_ENV_TOKENS)
    if not is_hub_managed:
        tokens.add("local")
    if policy_root:
        manifest = load_manifest(policy_root)
        envs = manifest.get("environments")
        if isinstance(envs, dict):
            for raw_k in envs.keys():
                k = str(raw_k or "").strip().lower()
                if k and (k != "local" or not is_hub_managed):
                    tokens.add(k)
    return tokens


def is_techlead_initial_sdlc_test_bootstrap(root: str, rel_posix: str) -> bool:
    """Allow `@Tech-Lead` to bootstrap an empty `_sdlc/test/` or initial `_sdlc/test/.gitkeep` during initial setup
    when `_sdlc/test/` does not yet contain any files; block all day-to-day `@Tech-Lead` edits to `_sdlc/test/**`.
    """
    clean = strip_leading_dot_slash(rel_posix)
    if clean not in ("_sdlc/test", "_sdlc/test/.gitkeep"):
        return False
    if not root:
        return False
    policy_root = resolve_policy_root(root) or root
    test_dir = os.path.join(policy_root, "_sdlc", "test")
    if not os.path.exists(test_dir):
        return True
    if not os.path.isdir(test_dir):
        return False
    try:
        return len(os.listdir(test_dir)) == 0
    except Exception:
        return False


def is_ops_allowed_env_config_dir(root: str, rel_posix: str) -> bool:
    """Allow `@Ops` `mkdir -p` on active subproject config directories (never under `_sdlc/`, test dirs, or frozen paths)."""
    clean = strip_leading_dot_slash(rel_posix)
    if not clean or clean == "." or clean == "_sdlc" or clean.startswith("_sdlc/") or clean.startswith(".git/"):
        return False
    if OPS_BLOCKED_TEST_PATH_RE.match(clean):
        return False
    policy_root = resolve_policy_root(root) if root else ""
    if policy_root:
        manifest = load_manifest(policy_root)
        if any(matches_sdlc_pattern(clean, pat) for pat in get_frozen_patterns(manifest)):
            return False
    parts = [p for p in clean.split("/") if p]
    return bool(parts) and parts[-1].lower() in OPS_ENV_CONFIG_DIR_NAMES


def is_ops_allowed_env_config(root: str, rel_posix: str) -> bool:
    """Allow `@Ops` to create/edit environment-specific declarative config files in active subprojects
    (e.g. `.env.uat`, `hub-server/config/secrets_uat.env`, `application-uat.yml`, `config.uat.yaml`,
    `appsettings.Uat.json`, `config/uat.yaml`), while blocking `local` in `agent-hub` mode, frozen subprojects,
    test directories, `_sdlc/`, and executable source code.
    """
    clean = strip_leading_dot_slash(rel_posix)
    if not clean or clean == "." or clean == "_sdlc" or clean.startswith("_sdlc/") or clean.startswith(".git/"):
        return False
    if OPS_BLOCKED_TEST_PATH_RE.match(clean):
        return False

    policy_root = resolve_policy_root(root) if root else ""
    if policy_root:
        manifest = load_manifest(policy_root)
        if any(matches_sdlc_pattern(clean, pat) for pat in get_frozen_patterns(manifest)):
            return False

    parts = [p for p in clean.split("/") if p]
    if not parts:
        return False
    bname = parts[-1]
    bname_low = bname.lower()
    if bname_low in OPS_FORBIDDEN_MANIFEST_BASENAMES:
        return False

    allowed_envs = _collect_ops_allowed_env_tokens(root)

    # Pattern 1: Dotenv variants (`.env.<env>`, `.env.<env>.local`, `.env.<env>.example`)
    if bname_low.startswith(".env."):
        rem = bname_low[len(".env.") :]
        for trail in (".example", ".sample", ".template", ".local"):
            if rem.endswith(trail) and len(rem) > len(trail):
                rem = rem[: -len(trail)]
                break
        return rem in allowed_envs

    # Strip optional trailing `.example` / `.sample` / `.template` before checking config extension
    work_name = bname_low
    for trail in (".example", ".sample", ".template"):
        if work_name.endswith(trail) and len(work_name) > len(trail):
            work_name = work_name[: -len(trail)]
            break

    if "." not in work_name:
        return False
    stem, ext = work_name.rsplit(".", 1)
    if not stem or ext not in OPS_ENV_CONFIG_EXTENSIONS:
        return False

    # Pattern 2: `<env>.env` anywhere, or `<env>.<ext>` directly under a config/env directory
    if stem in allowed_envs:
        if ext == "env":
            return True
        if len(parts) >= 2 and parts[-2].lower() in OPS_ENV_CONFIG_DIR_NAMES:
            return True

    # Pattern 3: `<prefix>[._-]<env>.<ext>` (e.g. `application-uat.yml`, `config.uat.yaml`, `appsettings.Uat.json`, `secrets_uat.env`)
    m = _OPS_STEM_ENV_RE.match(stem)
    if m:
        prefix, env_part = m.group(1), m.group(2)
        if prefix in OPS_NAMED_ENV_CONFIG_STEMS and env_part in allowed_envs:
            return True

    return False


def is_qa_allowed_doc_dir(root: str, rel_posix: str) -> bool:
    """Allow `@QA` `mkdir -p` on `doc/` or `docs/` directories in active subprojects (never `_sdlc/`, hidden dirs, or frozen paths)."""
    clean = strip_leading_dot_slash(rel_posix)
    if not clean or clean == "." or clean == "_sdlc" or clean.startswith("_sdlc/"):
        return False
    parts = [p for p in clean.split("/") if p]
    if not parts:
        return False
    if any(p.startswith(".") or p in ("node_modules", "venv") or any(ch in p for ch in "*?[") for p in parts):
        return False
    policy_root = resolve_policy_root(root) if root else ""
    if policy_root:
        manifest = load_manifest(policy_root)
        if any(matches_sdlc_pattern(clean, pat) for pat in get_frozen_patterns(manifest)):
            return False
    return any(p.lower() in QA_DOC_DIR_NAMES for p in parts)


def is_qa_allowed_doc_path(root: str, rel_posix: str) -> bool:
    """Allow `@QA` to directly fix pure project documentation Markdown files (`README*.md`, `CHANGELOG.md`,
    `CONTRIBUTING.md`, `doc/**/*.md`, `docs/**/*.md`) without bouncing back to `@Developer`, while strictly
    blocking `_sdlc/**`, AI instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `SKILL.md`), hidden dirs,
    `.env.example`/config templates, non-Markdown files, and `frozenPaths`.
    """
    clean = strip_leading_dot_slash(rel_posix)
    if not clean or clean == "." or clean == "_sdlc" or clean.startswith("_sdlc/"):
        return False
    parts = [p for p in clean.split("/") if p]
    if not parts:
        return False
    if any(p.startswith(".") or p in ("node_modules", "venv") for p in parts):
        return False

    policy_root = resolve_policy_root(root) if root else ""
    if policy_root:
        manifest = load_manifest(policy_root)
        if any(matches_sdlc_pattern(clean, pat) for pat in get_frozen_patterns(manifest)):
            return False

    bname = parts[-1]
    bname_low = bname.lower()
    if bname_low in QA_FORBIDDEN_INSTRUCTION_DOC_BASENAMES:
        return False

    if QA_ALLOWED_DOC_BASENAME_RE.match(bname):
        return True

    if any(seg.lower() in QA_DOC_DIR_NAMES for seg in parts[:-1]) and bname_low.endswith((".md", ".mdx")):
        return True

    return False


_SEMVER_TOKEN_RE = lazy_re(r"^\d+\.\d+\.\d+$")
_OPS_STEM_ENV_RE = lazy_re(r"^([a-z0-9]+)[._-]([a-z0-9_-]+)$")
_DEV_BRANCH_SKIP_RE = lazy_re(r"^(?:\d+\.\d+\.\d+|task/.+)$")
_SIMPLE_HTTP_URL_RE = lazy_re(r"https?://[A-Za-z0-9._-]+(?::\d+)?")


def glob_to_regex(pattern: str) -> Optional[re.Pattern]:
    """Convert POSIX path glob (supporting **/, /**/, *, ?) into a regex matching the dir or anything inside it."""
    if pattern in _GLOB_RX_CACHE:
        return _GLOB_RX_CACHE[pattern]
    pat = strip_leading_dot_slash(pattern)
    if not pat:
        _GLOB_RX_CACHE[pattern] = None
        return None

    re_mod = _re()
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
            out.append(re_mod.escape(pat[i]))
            i += 1
    out.append(r"(?:/.*)?$")
    compiled = re_mod.compile("".join(out))
    if len(_GLOB_RX_CACHE) > 256:
        _GLOB_RX_CACHE.clear()
    _GLOB_RX_CACHE[pattern] = compiled
    return compiled


def matches_sdlc_pattern(rel_posix: str, pattern: str) -> bool:
    clean_rel = strip_leading_dot_slash(rel_posix)
    if not clean_rel or clean_rel == ".":
        return False
    rx = glob_to_regex(pattern)
    return bool(rx and rx.match(clean_rel))


def read_git_head_branch(root: str) -> str:
    """Read current Git branch directly from `.git/HEAD` (or linked worktree `gitdir`) in <0.1ms without spawning git."""
    if not root or not os.path.isdir(root):
        return ""
    git_root = find_enclosing_git_root(root)
    if not git_root:
        return ""
    dot_git = os.path.join(git_root, ".git")
    git_dir = ""
    if os.path.isdir(dot_git):
        git_dir = dot_git
    elif os.path.isfile(dot_git):
        try:
            with open(dot_git, "r", encoding="utf-8") as gf:
                first = gf.readline().strip()
            if first.lower().startswith("gitdir:"):
                raw_gd = first.split(":", 1)[1].strip()
                git_dir = (
                    os.path.abspath(raw_gd)
                    if os.path.isabs(raw_gd)
                    else os.path.abspath(os.path.join(git_root, raw_gd))
                )
        except Exception:
            return ""
    if not git_dir:
        return ""
    head_file = os.path.join(git_dir, "HEAD")
    if not os.path.isfile(head_file):
        return ""
    try:
        with open(head_file, "r", encoding="utf-8") as hf:
            head_raw = hf.readline().strip()
        if head_raw.startswith("ref:"):
            ref_val = head_raw.split(":", 1)[1].strip()
            if ref_val.startswith("refs/heads/"):
                return ref_val[len("refs/heads/") :].strip()
    except Exception:
        return ""
    return ""


def _run_git(root: str, args: list[str], timeout: float = 2.0) -> tuple[bool, str]:
    import subprocess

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
    if current_branch and not _DEV_BRANCH_SKIP_RE.match(current_branch):
        return current_branch
    for fallback in ("main", "master"):
        if fallback in branches:
            return fallback
    return branches[0] if branches else "main"


def canonicalize_hub_env_map(raw_envs: Any) -> dict[str, dict[str, str]]:
    """Normalize deployment environments into a deterministic infra-only map (excluding `local` and domain `url`s)."""
    if not isinstance(raw_envs, dict):
        return {}
    out: dict[str, dict[str, str]] = {}
    for k in sorted(raw_envs.keys()):
        ek = str(k or "").strip().lower()
        if not ek or ek == "local":
            continue
        item = raw_envs[k]
        if isinstance(item, str):
            val = item.strip()
            if not val:
                continue
            if val.lower().startswith("k8s:"):
                out[ek] = {"kind": "k8s", "kube_context": val.split(":", 1)[1].strip()}
            else:
                out[ek] = {"kind": "docker", "host": val}
        elif isinstance(item, dict):
            kind = str(item.get("kind") or "docker").strip().lower()
            entry: dict[str, str] = {"kind": kind}
            if kind == "k8s":
                for fk in ("kube_context", "namespace", "registry"):
                    fv = str(item.get(fk) or "").strip()
                    if fv:
                        entry[fk] = fv
            else:
                for fk in ("host", "deploy_dir", "registry"):
                    fv = str(item.get(fk) or "").strip()
                    if fv:
                        entry[fk] = fv
            out[ek] = entry
    return out


def canonicalize_design_preview(raw_dp: Any) -> Any:
    """Normalize designPreview into either `{'targetDir': ..., 'domainPrefix': ...}` or `'none'`."""
    if isinstance(raw_dp, dict):
        mode = str(raw_dp.get("mode") or "").strip().lower()
        tdir = str(raw_dp.get("targetDir") or "").strip().rstrip("/")
        if raw_dp.get("targetDir") == "/":
            tdir = "/"
        dpre = str(raw_dp.get("domainPrefix") or raw_dp.get("previewUrl") or "").strip().rstrip("/")
        if mode != "none" and tdir and tdir.lower() != "none" and dpre:
            return {"targetDir": tdir, "domainPrefix": dpre}
    return "none"


def compute_hub_config_revision(
    *,
    dev_branch: str,
    design_preview: Any,
    environments: Any,
    scrum_backend: str,
    outline_root_folder: str = "",
) -> str:
    """Compute the 12-char deterministic SHA-256 revision matching `agent-hub` `.role.*.md`."""
    import hashlib

    norm_scrum = "outline" if str(scrum_backend or "").strip().lower() == "outline" else "local"
    norm_folder = str(outline_root_folder or "项目").strip().strip("/") if norm_scrum == "outline" else ""
    payload = {
        "devBranch": str(dev_branch or "").strip(),
        "designPreview": canonicalize_design_preview(design_preview),
        "environments": canonicalize_hub_env_map(environments),
        "outlineRootFolder": norm_folder,
        "scrumBackend": norm_scrum,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return digest[:12]


_ANCHOR_FIELD_LINE_RE = lazy_re(
    r"^\s*-\s*\*\*[^`]*\(`([A-Za-z0-9_]+)`\)\*\*\s*:\s*`([^`]*)`"
)


def parse_hub_role_anchor(root_dir: str) -> dict[str, Any]:
    """Parse `agent-hub` `.role.<role>.md` metadata (including `configRevision`, `configUpdatedAt`, environments)."""
    if not root_dir:
        return {}
    policy_root = resolve_policy_root(root_dir)
    anchor_name = detect_hub_role_anchor(policy_root)
    if not anchor_name:
        return {}
    anchor_path = os.path.join(policy_root, anchor_name)
    if not os.path.isfile(anchor_path):
        return {}
    try:
        with open(anchor_path, "r", encoding="utf-8") as af:
            text = af.read()
    except Exception:
        return {}

    # Only parse header lines BEFORE `## 配置变更归档` / `## 执行指引` so archived snapshots are never confused with active config
    active_section = text.split("\n## ", 1)[0]
    raw_fields: dict[str, str] = {}
    for line in active_section.splitlines():
        m = _ANCHOR_FIELD_LINE_RE.match(line)
        if m:
            raw_fields[m.group(1)] = m.group(2).strip()

    dp_raw = raw_fields.get("designPreview", "none")
    dp_val: Any = "none"
    if dp_raw and dp_raw.lower() != "none" and dp_raw.startswith("{"):
        try:
            dp_val = json.loads(dp_raw)
        except Exception:
            dp_val = "none"

    envs_raw = raw_fields.get("environments", "{}")
    envs_val: dict[str, Any] = {}
    if envs_raw and envs_raw.startswith("{"):
        try:
            parsed_envs = json.loads(envs_raw)
            if isinstance(parsed_envs, dict):
                envs_val = parsed_envs
        except Exception:
            envs_val = {}

    scrum_backend = raw_fields.get("scrumBackend", "local").lower()
    outline_folder = raw_fields.get("outlineRootFolder", "")
    dev_branch = raw_fields.get("devBranch", "")
    explicit_rev = raw_fields.get("configRevision", "")
    computed_rev = compute_hub_config_revision(
        dev_branch=dev_branch,
        design_preview=dp_val,
        environments=envs_val,
        scrum_backend=scrum_backend,
        outline_root_folder=outline_folder,
    )

    return {
        "anchorFile": anchor_name,
        "anchorPath": anchor_path,
        "role": raw_fields.get("role", ""),
        "projectName": raw_fields.get("projectName", ""),
        "projectCode": raw_fields.get("projectCode", ""),
        "initialVersion": raw_fields.get("initialVersion", ""),
        "devBranch": dev_branch,
        "designPreview": canonicalize_design_preview(dp_val),
        "environments": envs_val,
        "scrumBackend": scrum_backend,
        "outlineRootFolder": outline_folder,
        "configRevision": explicit_rev or computed_rev,
        "hasExplicitRevision": bool(explicit_rev),
        "configUpdatedAt": raw_fields.get("configUpdatedAt", ""),
    }


def detect_hub_config_drift(
    root_dir: str,
    manifest: dict[str, Any],
    *,
    is_outline_scrum: bool = False,
) -> dict[str, Any]:
    """Compare `.role.*.md` platform desired config against `_sdlc/manifest.json` Golden Source."""
    anchor = parse_hub_role_anchor(root_dir)
    if not anchor:
        return {"has_drift": False}

    reasons: list[str] = []
    manifest_envs = manifest.get("environments") if isinstance(manifest.get("environments"), dict) else {}
    if any(str(k).strip().lower() == "local" for k in manifest_envs.keys()):
        reasons.append("`manifest.json` 仍残留个人模式 `local` 环境（`agent-hub` AI 团队模式下须从 `environments` 移除 `local`）")

    anchor_envs_canon = canonicalize_hub_env_map(anchor.get("environments"))
    manifest_envs_canon = canonicalize_hub_env_map(manifest_envs)
    if anchor_envs_canon != manifest_envs_canon:
        a_keys = ", ".join(anchor_envs_canon.keys()) or "无"
        m_keys = ", ".join(manifest_envs_canon.keys()) or "无"
        reasons.append(f"部署环境拓扑/目标变更（平台最新：`[{a_keys}]` vs 仓库现值：`[{m_keys}]`）")

    anchor_dp = anchor.get("designPreview", "none")
    manifest_dp = canonicalize_design_preview(manifest.get("designPreview"))
    if anchor_dp != manifest_dp:
        reasons.append("原型预览 Web Server 配置（`designPreview`）已变更")

    git_cfg = manifest.get("git") if isinstance(manifest.get("git"), dict) else {}
    manifest_br = str(git_cfg.get("devBranch") or "").strip()
    anchor_br = str(anchor.get("devBranch") or "").strip()
    if anchor_br and manifest_br and anchor_br != manifest_br:
        reasons.append(f"Git 开发基准分支（`devBranch`）变更（平台：`{anchor_br}` vs 仓库：`{manifest_br}`）")

    anchor_scrum = anchor.get("scrumBackend", "local")
    manifest_scrum = "outline" if is_outline_scrum else "local"
    if anchor_scrum != manifest_scrum:
        reasons.append(f"Scrum 托管模式变更（平台：`{anchor_scrum}` vs 仓库：`{manifest_scrum}`）")

    anchor_rev = str(anchor.get("configRevision") or "").strip()
    manifest_rev = str(manifest.get("hubConfigRevision") or "").strip()
    if anchor.get("hasExplicitRevision") and anchor_rev and manifest_rev != anchor_rev and not reasons:
        reasons.append(f"平台配置指纹已更新（`{manifest_rev or '未记录'}` -> `{anchor_rev}`）")

    return {
        "has_drift": bool(reasons),
        "anchorFile": anchor.get("anchorFile", ""),
        "anchorRevision": anchor_rev,
        "manifestRevision": manifest_rev,
        "configUpdatedAt": anchor.get("configUpdatedAt", ""),
        "reasons": reasons,
    }


def format_environment_entry(env_name: str, env_val: Any) -> str:
    """Format an environment entry from `manifest.json` cleanly for `SessionStart` injection."""
    if isinstance(env_val, str):
        clean = env_val.strip()
        return f"{env_name} ({clean})" if clean else str(env_name)
    if not isinstance(env_val, dict):
        return str(env_name)

    kind = str(env_val.get("kind") or ("local" if env_name == "local" else "docker")).strip().lower()
    if kind == "k8s":
        ctx = str(env_val.get("kube_context") or env_val.get("target") or "").strip()
        ns = str(env_val.get("namespace") or "").strip()
        reg = str(env_val.get("registry") or "").strip()
        detail = f"k8s:{ctx}" if ctx else "k8s"
        if ns:
            detail += f" ns={ns}"
        if reg:
            detail += f" reg={reg}"
    elif kind == "local":
        host = str(env_val.get("host") or "127.0.0.1").strip()
        detail = f"local:{host}"
    else:
        host = str(env_val.get("host") or env_val.get("target") or "").strip()
        ddir = str(env_val.get("deploy_dir") or "").strip()
        detail = f"{kind}:{host}" if host else kind
        if ddir:
            detail += f" dir={ddir}"

    domains: list[str] = []
    for mk in ("domains", "subprojectUrls"):
        dm = env_val.get(mk)
        if isinstance(dm, dict):
            domains.extend(f"{k}={v}" for k, v in dm.items() if str(v or "").strip())
    if domains:
        detail += f" domains=[{', '.join(domains)}]"
    return f"{env_name} ({detail})"


_UUID_RE = lazy_re(r"\b([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\b")
_OUTLINE_SERVER_LINE_RE = lazy_re(
    r"(?:Outline\s*实例|Server|Base\s*URL)[^:\n]*:\s*`?(https?://[^\s`）)]+)`?",
    RE_IGNORECASE,
)
_OUTLINE_COLLECTION_LINE_RE = lazy_re(
    r"(?:Collection|知识库|空间)[^:\n]*:\s*`?([^`\n|]+)`?",
    RE_IGNORECASE,
)


def parse_scrum_outline_ref(scrum_ref_path: str) -> dict[str, Any]:
    """Parse `_sdlc/scrum/_ref.md` to extract Outline server, collection, and document UUIDs for Turn-0 injection."""
    info: dict[str, Any] = {
        "exists": False,
        "is_outline": False,
        "server": "",
        "collection": "",
        "active_sprint_title": "",
        "active_sprint_id": "",
        "nodes": [],
    }
    if not scrum_ref_path or not os.path.isfile(scrum_ref_path):
        return info
    try:
        with open(scrum_ref_path, "r", encoding="utf-8") as rf:
            text = rf.read()
    except Exception:
        return info

    info["exists"] = True
    info["is_outline"] = "outline" in text.lower()
    if not info["is_outline"]:
        return info

    sm = _OUTLINE_SERVER_LINE_RE.search(text)
    if sm:
        info["server"] = sm.group(1).strip().rstrip("/")
    else:
        url_m = _SIMPLE_HTTP_URL_RE.search(text)
        if url_m:
            info["server"] = url_m.group(0).rstrip("/")

    cm = _OUTLINE_COLLECTION_LINE_RE.search(text)
    if cm:
        cval = cm.group(1).strip()
        if cval and not cval.startswith("<"):
            info["collection"] = cval

    nodes: list[tuple[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("|") or "---" in line:
            continue
        um = _UUID_RE.search(line)
        if not um:
            continue
        doc_id = um.group(1)
        cells = [c.strip().strip("*").strip("`").strip() for c in line.strip("|").split("|")]
        logical = cells[0] if cells else ""
        title = cells[1] if len(cells) >= 2 else logical
        label = title or logical
        if not label:
            continue
        low_logical = logical.lower()
        low_title = title.lower()
        is_archived_row = any(k in low_logical for k in ("归档", "历史", "completed", "archived")) or low_title == "completed"
        if "活跃迭代" in low_logical or "active" in low_logical:
            info["active_sprint_title"] = title
            info["active_sprint_id"] = doc_id
        elif not info["active_sprint_title"] and not is_archived_row and "sprint" in low_title:
            info["active_sprint_title"] = title
            info["active_sprint_id"] = doc_id
        nodes.append((label, doc_id))

    info["nodes"] = nodes
    return info
